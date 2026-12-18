"""Check the R11 ceiling and the HSPA fixtures used by the portable wrappers."""
import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from example_checks import check_wire

from asn1_value import ROOT, decode_value, encode_value
from generator_pkg.bcch import wrap_block
from generator_pkg.downlink import unwrap_payload, wrap_file


REFERENCE = ROOT / 'generator/reference'
EXAMPLES = ROOT / 'generator/examples'


class Release11Tests(unittest.TestCase):
    def test_full_capability_information_preserves_embedded_uper(self):
        source = EXAMPLES / 'r11/umts/ul-dcch/common/UECapabilityInformation/extreme/procedure-profile.asn1'
        payload, info = encode_value(source.read_text(), engine='compare', rrc_release='r11')
        self.assertTrue(info['match'])
        check_wire(source, payload)

        pdu, wrapped, _ = wrap_file(source, 'ul-dcch', rrc_release='r11',
                                     integrity_mac=bytes.fromhex('44556677'), integrity_sequence=0)
        self.assertTrue(wrapped['match'])
        check_wire(source, pdu, pdu=True)
        recovered, extracted, text = unwrap_payload(pdu, 'ul-dcch', bits=wrapped['bits'])
        self.assertEqual((recovered, extracted['bits']), (payload, info['bits']))
        self.assertIn('UE-CapabilityContainer-IEs:', text)
        self.assertIn('supportOfCommonERGCHBasedInterferenceControl true', text)

    def test_setup_and_bearers_decode_in_release_11(self):
        import rrc_r11_ref
        for folder, name, channel, container, bits in (
            (EXAMPLES / 'r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11.asn1', 'RRCConnectionSetup', 'ccch', 'DL-CCCH-Message', 1365),
            (EXAMPLES / 'r11/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-ps.asn1', 'RadioBearerSetup', 'dcch', 'DL-DCCH-Message', 379),
            (EXAMPLES / 'r11/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-cs-tm.asn1', 'RadioBearerSetup', 'dcch', 'DL-DCCH-Message', 388),
        ):
            with self.subTest(folder=folder, name=name):
                data, info, _ = wrap_file(folder, channel, rrc_release='r11')
                self.assertEqual(info['rrc_release_audit']['reference_bits'], bits)
                check_wire(folder, bytes.fromhex(info['payload_hex']))
                check_wire(folder, data, pdu=True)
                ref = getattr(rrc_r11_ref.R11Ref_Class_definitions, container.replace('-', '_'))
                ref.from_uper(data)
                self.assertEqual((ref.to_uper(), ref._to_per_ws().get_bl()), (data, bits))
                self.assertIn('-r11 {', decode_value(data, container, rrc_release='r11'))

    def test_shared_broadcast_vectors(self):
        folder = REFERENCE / 'r19/bcch/hspa'
        for name, subdir in [('SysInfoType5', 'sib5-bcch'), ('MasterInformationBlock', 'mib-bcch')]:
            source = EXAMPLES / 'r11/umts/bcch/fdd' / name / 'normal' / (name + '--hspa-r11.asn1')
            data, info = encode_value(source.read_text(), engine='compare', rrc_release='r11')
            packets, report = wrap_block(data, info['bits'], name, schedule=folder / 'schedule.json', rrc_release='r11')
            self.assertEqual(report['source_release_audit']['standard'], '3GPP TS 25.331 V11.18.0')
            check_wire(source, data)
            expected = {
                'sib5-bcch': '1e6e593d4f3654f7241810b575d6711d1d182b1a738ba92979ba249e791513cd',
                'mib-bcch': '1331d81ec65bb53b54ef8d7d5dd82a3cd10d068b4d956c9f37706051bdd45e10',
            }
            wire = b''.join(packet['data'] for packet in packets)
            self.assertEqual(hashlib.sha256(wire).hexdigest(), expected[subdir])

    def test_rejects_newer_critical_extensions_and_enumerators(self):
        for folder, name, channel in [(EXAMPLES / 'r19/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r12.asn1', 'RRCConnectionSetup', 'ccch'),
                                      (EXAMPLES / 'r14/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-ps.asn1', 'RadioBearerSetup', 'dcch')]:
            with TemporaryDirectory() as temp:
                raw = Path(temp) / 'input.uper'
                release = 'r19' if name == 'RRCConnectionSetup' else None
                raw.write_bytes(encode_value(folder.read_text(), rrc_release=release)[0])
                for path in (folder, raw):
                    with self.subTest(path=path), self.assertRaisesRegex(ValueError, 'Release 11'):
                        wrap_file(path, channel, name, rrc_release='r11')
        with self.assertRaisesRegex(ValueError, 'Release 11'):
            encode_value('v AccessStratumReleaseIndicator ::= rel-12', rrc_release='r11')
