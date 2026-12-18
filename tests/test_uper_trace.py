"""Checks that live field offsets come from the Pycrate UPER work tree."""
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from live_coder_codec import encode
from pycrate_core.base import Buf
from pycrate_core.base import Uint
from pycrate_core.elt import Envelope
from uper_trace import field_trace


class UperTraceTests(unittest.TestCase):
    def test_choice_control_and_zero_bit_alternative(self):
        result = encode("one : NULL", type_name="NumberOfTransportBlocks")
        fields = {field["path"]: field for field in result["fields"]}
        self.assertEqual((fields["NumberOfTransportBlocks.$choice-selector"]["start"],
                          fields["NumberOfTransportBlocks.$choice-selector"]["end"]), (0, 2))
        self.assertEqual((fields["NumberOfTransportBlocks.one"]["start"],
                          fields["NumberOfTransportBlocks.one"]["end"]), (2, 2))

    def test_large_choice_payload_has_exact_unpadded_range(self):
        result = encode("large : 512", type_name="NumberOfTransportBlocks")
        fields = {field["path"]: field for field in result["fields"]}
        self.assertEqual((fields["NumberOfTransportBlocks.large"]["start"],
                          fields["NumberOfTransportBlocks.large"]["end"]), (2, 11))

    def test_optional_bitmap_exposes_each_presence_bit(self):
        path = (Path(__file__).resolve().parents[1] / "generator" / "examples" / "r19" / "umts" /
                "dl-dcch" / "fdd" / "RadioBearerSetup" / "normal" / "tutorial-rb5.asn1")
        result = encode(path.read_text(encoding="utf-8"), schema_release="r19")
        flags = [field for field in result["fields"] if field["name"].endswith(" presence")]
        self.assertTrue(flags)
        self.assertTrue(all(field["end"] == field["start"] + 1 for field in flags))
        self.assertTrue(any(field["value"] == "true" for field in flags))
        self.assertEqual(len({field["path"] for field in result["fields"]}), len(result["fields"]))

    def test_containing_bit_string_keeps_enclosing_trace_field(self):
        value = ("UE-CapabilityContainer-IEs", {"capability": "nested"})
        node = SimpleNamespace(TYPE="BIT STRING", _name="ueCapabilityContainer",
                               get_val=lambda: value)
        structure = Envelope("ueCapabilityContainer", GEN=(Buf("V", val=b"\x80", bl=1),))
        fields = field_trace(node, 1, structure)
        self.assertEqual(len(fields), 1)
        self.assertEqual(fields[0]["path"], "ueCapabilityContainer")
        # A CONTAINING tuple is kept visible without interpreting it as the
        # raw `(integer, bit_length)` BIT STRING representation.
        self.assertIn("UE-CapabilityContainer-IEs", fields[0]["value"])

    def test_trace_visits_wire_leaves_once_without_recursive_envelope_lengths(self):
        from asn1_value import parse_value
        _, obj = parse_value("large : 512", "NumberOfTransportBlocks")
        structure = obj._to_per_ws()
        expected_leaves = []

        def find_leaves(element):
            if isinstance(element, Envelope):
                for child in element:
                    find_leaves(child)
            elif isinstance(element, Uint):
                expected_leaves.append(element)

        find_leaves(structure)
        visited = []
        original_get_bl = Uint.get_bl

        def counted_get_bl(element):
            visited.append(element)
            return original_get_bl(element)

        with mock.patch.object(Envelope, "get_bl", side_effect=AssertionError("recursive get_bl")), \
             mock.patch.object(Uint, "get_bl", new=counted_get_bl):
            fields = field_trace(obj, 11, structure)
        self.assertEqual(len(visited), len(expected_leaves))
        self.assertEqual((fields[0]["start"], fields[0]["end"]), (0, 11))


if __name__ == "__main__":
    unittest.main()
