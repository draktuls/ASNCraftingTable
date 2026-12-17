"""Exercise the network PDU catalog and APER/BER codecs through their entry points."""
from contextlib import redirect_stdout
from io import StringIO
import hashlib
import json
import unittest

from asn1_value import ROOT
from generator import main
from generator_pkg import network_signalling as network
from generator_pkg.profiles import PROFILES


PRODUCT = ROOT / 'generator'


class NetworkSignallingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = json.loads((PRODUCT / network.INDEX).read_text(encoding='utf-8'))

    def test_examples_are_indexed_and_have_all_three_profiles(self):
        rows = self.index['examples']
        paths = {row['path'] for row in rows}
        sources = {path.relative_to(PRODUCT).as_posix() for path in (PRODUCT / network.EXAMPLE_ROOT).rglob('*')
                   if path.is_file()}
        self.assertEqual(len(rows), len(paths))
        self.assertEqual(paths, sources)
        self.assertTrue(all(path.endswith('.asn1') for path in sources))
        actual = {(row['protocol'], row['category'], row['message'], row['profile']) for row in rows}
        families = {key[:3] for key in actual}
        self.assertEqual(actual, {(*key, profile) for key in families for profile in PROFILES})
        self.assertEqual({row['protocol'] for row in rows}, set(network.PROTOCOLS))

    def test_cli_profiles_and_implicit_protocol_selection(self):
        listing = StringIO()
        with redirect_stdout(listing):
            main(['list', '--protocol', 'all', '--profile', 'normal', '--json'])
        rows = json.loads(listing.getvalue())
        self.assertEqual({row['protocol'] for row in rows}, set(network.PROTOCOLS))
        for protocol, spec in network.PROTOCOLS.items():
            with self.subTest(protocol=protocol):
                row = next(row for row in rows if row['protocol'] == protocol)
                encoded = StringIO()
                with redirect_stdout(encoded):
                    main(['encode', str(PRODUCT / row['path']), '--format', 'hex'])
                wire = bytes.fromhex(encoded.getvalue())
                self.assertEqual(hashlib.sha256(wire).hexdigest(), row['sha256'])
                notation = network.decode(wire, protocol, spec.container)
                data, details = network.encode(notation, protocol)
                self.assertEqual((data, details['message'], details['encoding']), (wire, row['message'], spec.encoding))
                with self.assertRaisesRegex(ValueError, 'Trailing data'):
                    network.decode(wire + b'\x00', protocol, spec.container)


if __name__ == '__main__':
    unittest.main()
