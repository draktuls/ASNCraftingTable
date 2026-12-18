"""Exercise historical channel shapes and the published RRC corpus layout."""
import hashlib
import json
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from asn1_value import ROOT, decode_value, encode_value, parse_value
from generator import main
from generator_pkg.downlink import assignment, release_containers, unwrap_file, unwrap_payload, wrap_file, wrap_payload
from generator_pkg.profiles import PROFILES
from generator_pkg.release_schema import SCHEMAS
from generator_pkg.rrc_examples import RRC_INDEX, RRC_ROOT, release_messages, verify_container_example

PRODUCT = ROOT / 'generator'


class RRCExampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.examples = json.loads((PRODUCT / RRC_INDEX).read_text(encoding='utf-8'))['examples']

    def example(self, *, release='r19', profile='normal', **fields):
        return next(r for r in self.examples if r['release'] == release and r['profile'] == profile
                    and all(r[key] == value for key, value in fields.items()))

    def test_release_coverage_and_paths_in_index(self):
        indexed = {r['path'] for r in self.examples}
        pdus = {r['pdu_path'] for r in self.examples if 'pdu_path' in r}
        sources = {p.relative_to(PRODUCT).as_posix() for release in SCHEMAS
                   for p in (PRODUCT / RRC_ROOT / release / 'umts').rglob('*') if p.is_file()}
        self.assertEqual(len(indexed), len(self.examples))
        self.assertEqual(len(pdus), sum(r['container'] is not None for r in self.examples))
        self.assertFalse(indexed & pdus)
        self.assertEqual(indexed | pdus, sources)
        present = {(r['release'], r['channel'], r['type'], r['profile']) for r in self.examples}
        expected = {(release, channel, name, profile) for release in SCHEMAS
                    for channel, names in release_messages(release).items() for name in names
                    for profile in (('normal',) if channel == 'codec' else PROFILES)}
        self.assertEqual(present, expected)
        for row in self.examples:
            path = RRC_ROOT.joinpath(row['release'], 'umts', row['channel'], row['duplex'], row['type'],
                                     row['profile'], row['variant'] + '.asn1')
            self.assertEqual(row['path'], path.as_posix())

    def test_information_blocks_and_connections_have_all_modes_and_profiles(self):
        actual = {(r['release'], r['channel'], r['type'], r['duplex'], r['profile']) for r in self.examples}
        previous = set()
        for release in SCHEMAS:
            families = {(channel, name) for channel, names in release_messages(release).items()
                        for name in names if channel == 'bcch' or name.startswith('RRCConnection')}
            self.assertTrue(previous <= families, previous - families)
            previous = families
            for channel, name in families:
                for mode in ('fdd', 'tdd', 'mixed'):
                    for profile in PROFILES:
                        key = release, channel, name, mode, profile
                        self.assertTrue(key in actual, key)

    def test_bcch_list_encode_wrap_and_reassemble_by_release(self):
        from generator_pkg.bcch import reassemble_manifest
        with TemporaryDirectory() as tmp:
            for release in SCHEMAS:
                with self.subTest(release=release):
                    output = StringIO()
                    with redirect_stdout(output):
                        main(['list', '--release', release, '--container', 'bcch', '--profile', 'normal',
                              '--duplex', 'fdd', '--type', 'SysInfoType5', '--json'])
                    rows = json.loads(output.getvalue())
                    row, = [r for r in rows if r['variant'] == 'SysInfoType5']
                    src = str(PRODUCT / row['path'])
                    folder = Path(tmp) / release
                    with redirect_stdout(StringIO()):
                        main(['encode', src, '--format', 'raw', '-o', str(folder.with_suffix('.uper'))])
                        main(['bcch', src, '--out-dir', str(folder), '--format', 'hex'])
                    data, manifest = reassemble_manifest(folder / 'messages.json')
                    self.assertEqual(data, folder.with_suffix('.uper').read_bytes())
                    self.assertEqual((hashlib.sha256(data).hexdigest(), manifest['source_bits']), (row['sha256'], row['bits']))

    def test_lists_complete_containers_for_every_release_and_profile(self):
        output = StringIO()
        with redirect_stdout(output):
            main(['list', '--kind', 'container', '--json'])
        pdus = json.loads(output.getvalue())
        actual = {(r['release'], r['type'], r['profile']) for r in pdus}
        expected = {(release, name, profile) for release in SCHEMAS
                    for name in release_containers(release).values() for profile in PROFILES}
        self.assertEqual(actual, expected)
        self.assertEqual(len(pdus), sum('pdu_path' in r for r in self.examples))

    def test_outer_asn1_encodes_directly_and_unwraps_to_its_original_payload(self):
        cases = (('r3', 'bcch-fach', 'SystemInformation-FACH'),
                 ('r11', 'ul-dcch', 'UEInformationResponse'),
                 ('r14', 'target-rnc-to-source-rnc', 'DL-DCCH-Message'),
                 ('r19', 'bcch-bch2', 'SystemInformation2-BCH'))
        for release, channel, name in cases:
            with self.subTest(release=release, channel=channel):
                row = self.example(release=release, channel=channel, type=name)
                path = PRODUCT / row['pdu_path']
                verify_container_example(path.read_text(encoding='utf-8'), row)
                payload, metadata, _ = unwrap_file(path, channel, schema_release=release)
                self.assertEqual((hashlib.sha256(payload).hexdigest(), metadata['bits']), (row['sha256'], row['bits']))

        hspa = self.example(type='RRCConnectionSetup', variant='hspa-r12')
        output = StringIO()
        with redirect_stdout(output):
            main(['encode', str(PRODUCT / hspa['pdu_path']), '--format', 'hex'])
        self.assertEqual(hashlib.sha256(bytes.fromhex(output.getvalue())).hexdigest(), hspa['pdu_sha256'])

    def test_nested_message_choices_extract_the_leaf_payload(self):
        cases = (
            ('ul-ccch', 'CellUpdateFDD-r11', 'uL-CCCH-MessageType-r11.cellUpdate'),
            ('ul-dcch', 'UEInformationResponse', 'ul-DCCH-MessageType-ext.ueInformationResponse'),
        )
        for channel, type_name, choice in cases:
            with self.subTest(type=type_name):
                row = self.example(type=type_name)
                pdu, metadata, _ = wrap_file(PRODUCT / row['path'], channel)
                self.assertEqual((metadata['message_choice'], hashlib.sha256(pdu).hexdigest()), (choice, row['pdu_sha256']))
                payload, extracted, _ = unwrap_payload(pdu, channel, bits=row['pdu_bits'])
                self.assertEqual((extracted['type'], extracted['bits'], hashlib.sha256(payload).hexdigest()),
                                 (type_name, row['bits'], row['sha256']))

    def test_bch_messages_have_no_channel_choice_bits(self):
        for channel in ('bcch-bch', 'bcch-bch2'):
            with self.subTest(channel=channel):
                row = self.example(channel=channel)
                pdu, metadata, _ = wrap_file(PRODUCT / row['path'], channel)
                self.assertIsNone(metadata['message_choice'])
                self.assertEqual((metadata['bits'], hashlib.sha256(pdu).hexdigest()), (row['bits'], row['sha256']))
                self.assertEqual(unwrap_payload(pdu, channel)[0], pdu)

    def test_nested_reserved_choice_has_no_payload(self):
        name = 'UL-DCCH-Message'
        text = assignment(name, {'message': ('ul-DCCH-MessageType-ext', ('spare1', 0))})
        pdu, _ = encode_value(text, engine='compare')
        with self.assertRaisesRegex(ValueError, 'is reserved'):
            unwrap_payload(pdu, 'ul-dcch')

    def test_r99_fach_system_information_only_wraps_under_its_schema(self):
        channel = 'bcch-fach'
        row = self.example(release='r3', channel=channel, type='SystemInformation-FACH')
        source = PRODUCT / row['path']
        pdu, metadata, _ = wrap_file(source, channel, schema_release='r3')
        self.assertEqual((metadata['message_choice'], hashlib.sha256(pdu).hexdigest()), ('systemInformation', row['pdu_sha256']))
        recovered, _, _ = unwrap_payload(pdu, channel, schema_release='r3')
        self.assertEqual(hashlib.sha256(recovered).hexdigest(), row['sha256'])
        with self.assertRaisesRegex(ValueError, 'not a payload'):
            wrap_payload(recovered, row['type'], channel)

    def test_internode_round_trips_embedded_dcch_octets(self):
        channel = 'target-rnc-to-source-rnc'
        for release in SCHEMAS:
            with self.subTest(release=release):
                row = self.example(release=release, channel=channel, type='DL-DCCH-Message')
                pdu, meta, _ = wrap_file(PRODUCT / row['path'], channel, schema_release=release)
                self.assertEqual((hashlib.sha256(pdu).hexdigest(), meta['message_choice']), (row['pdu_sha256'], 'dL-DCCHmessage'))
                payload, extracted, _ = unwrap_payload(pdu, channel, schema_release=release)
                self.assertEqual((hashlib.sha256(payload).hexdigest(), extracted['bits']), (row['sha256'], row['bits']))

    def test_decoded_system_information_preserves_embedded_uper(self):
        name = 'System-Information-Container'
        row = self.example(type=name, duplex='fdd')
        _, obj = parse_value((PRODUCT / row['path']).read_text(encoding='utf-8'), name)
        source = PRODUCT / 'examples/r19/umts/bcch/fdd/SysInfoType5/extreme/SysInfoType5.asn1'
        large_sib = encode_value(source.read_text())[0]
        self.assertGreater(len(large_sib), 127)
        obj.set_val(dict(obj.get_val(), sysInfoType5=large_sib))
        data, bits = obj.to_uper(), obj._to_per_ws().get_bl()
        text = decode_value(data, name)
        self.assertIn('sysInfoType5 SysInfoType5:', text)
        encoded, metadata = encode_value(text, engine='compare')
        self.assertEqual((encoded, metadata['bits']), (data, bits))
