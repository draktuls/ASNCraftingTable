"""Release 14 compatibility across payloads, enclosing PDUs and broadcast segments."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from example_checks import check_wire

from asn1_value import ROOT, decode_value, encode_value, parse_value
from generator_pkg.bcch import wrap_block
from generator_pkg.downlink import assignment, wrap_file


REFERENCE = ROOT / 'generator/reference'
EXAMPLES = ROOT / 'generator/examples'


class Release14Tests(unittest.TestCase):
    def test_shared_setup_and_distinct_bearer_vectors(self):
        for folder, name, channel, outer in (
            (EXAMPLES / 'r19/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r12.asn1', 'RRCConnectionSetup', 'ccch', 'DL-CCCH-Message'),
            (EXAMPLES / 'r14/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-ps.asn1', 'RadioBearerSetup', 'dcch', 'DL-DCCH-Message'),
            (EXAMPLES / 'r14/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-cs-tm.asn1', 'RadioBearerSetup', 'dcch', 'DL-DCCH-Message'),
        ):
            with self.subTest(folder=folder):
                data, info, _ = wrap_file(folder, channel, rrc_release='r14')
                check_wire(folder, data, pdu=True)
                self.assertEqual(info['rrc_release_audit']['reference_bits'], info['bits'])
                check_wire(folder, bytes.fromhex(info['payload_hex']))
                decode_value(data, outer, rrc_release='r14')

    def test_sib_and_mib_checked_before_segmentation(self):
        folder = REFERENCE / 'r19/bcch/hspa'
        for name in ('SysInfoType5', 'MasterInformationBlock'):
            source = EXAMPLES / 'r14/umts/bcch/fdd' / name / 'normal' / (name + '--hspa-r11.asn1')
            raw, info = encode_value(source.read_text(), engine='compare', rrc_release='r14')
            check_wire(source, raw)
            packets, report = wrap_block(raw, info['bits'], name, schedule=folder / 'schedule.json', rrc_release='r14')
            self.assertEqual(report['source_release_audit']['standard'], '3GPP TS 25.331 V14.5.0')
            self.assertTrue(all(p['result']['rrc_release_audit']['reference_uper_match'] for p in packets))
            with self.assertRaisesRegex(ValueError, 'bit count'):
                wrap_block(raw, info['bits'] - 1, name, rrc_release='r14')

    def test_r15_rejected_for_text_and_binary(self):
        source = EXAMPLES / 'r19/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-ps.asn1'
        with TemporaryDirectory() as temp:
            raw = Path(temp) / 'input.uper'
            raw.write_bytes(encode_value(source.read_text())[0])
            for path in (source, raw):
                with self.assertRaisesRegex(ValueError, 'Release 14'):
                    wrap_file(path, 'dcch', 'RadioBearerSetup', bits=384, rrc_release='r14')
        outer = EXAMPLES / 'r19/umts/dl-dcch/fdd/DL-DCCH-Message/normal/RadioBearerSetup--hspa-ps.asn1'
        data = encode_value(outer.read_text())[0]
        with self.assertRaisesRegex(ValueError, 'Release 14'):
            decode_value(data, 'DL-DCCH-Message', rrc_release='r14')

    def test_later_enum_and_opaque_extension_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Release 14'):
            encode_value('v AccessStratumReleaseIndicator ::= rel-15', rrc_release='r14')
        source = EXAMPLES / 'r19/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r12.asn1'
        _, obj = parse_value(source.read_text())
        value = obj.get_val()
        current = value[1]['criticalExtensions']
        while current[0] == 'criticalExtensions':
            current = current[1]
        current[1]['rrcConnectionSetup-r12-add-ext'] = (1, 1)
        with self.assertRaisesRegex(ValueError, 'opaque extension'):
            encode_value(assignment('RRCConnectionSetup', value), rrc_release='r14')
