"""Regression checks for the live codec adapter against indexed UPER hashes."""
from pathlib import Path
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from asn1_value import ROOT
from example_checks import check_wire
from live_coder_codec import decode, edit, encode, types
from generator_pkg.formats import render


class LiveCodecTests(unittest.TestCase):
    def test_all_r18_examples_trace_decode_reencode_and_edit(self):
        roots = {
            "lte-r18": "lte", "nb-iot-r18": "nb-iot", "nr-r18": "nr",
        }
        seen = set()
        edit_vectors = {}
        for release, directory in roots.items():
            files = sorted((ROOT / "generator" / "examples" / "r18" / directory).rglob("*.asn1"))
            self.assertTrue(files, f"No R18 examples found for {release}")
            for path in files:
                with self.subTest(release=release, path=path):
                    result = encode(path.read_text(encoding="utf-8"), schema_release=release)
                    seen.add(path)
                    self.assertTrue(result["fields"], f"Missing trace for {path}")
                    self.assertEqual(result["fields"][0]["start"], 0)
                    self.assertEqual(result["fields"][0]["end"], result["bits"])
                    self.assertTrue(all(0 <= f["start"] <= f["end"] <= result["bits"]
                                        for f in result["fields"]))
                    self.assertEqual(len({f["path"] for f in result["fields"]}), len(result["fields"]))
                    decoded = decode(result["hex"], type_name=result["type"],
                                     module=result["module"], schema_release=release)
                    self.assertEqual(decoded["fields"], result["fields"])
                    again = encode(decoded["text"], schema_release=release)
                    self.assertEqual((again["hex"], again["bits"]),
                                     (result["hex"], result["bits"]))
                    if release not in edit_vectors:
                        field = next((f for f in result["fields"] if f.get("edit", {}).get("kind") == "integer"), None)
                        if field:
                            edit_vectors[release] = (result, field)
        self.assertEqual(len(seen), 520)
        self.assertEqual(set(edit_vectors), set(roots))
        for release, (result, field) in edit_vectors.items():
            with self.subTest(edit=release):
                changed = edit(
                    hex_text=result["hex"], type_name=result["type"], module=result["module"],
                    schema_release=release, path=field["path"], value=field["edit"]["current"])
                self.assertEqual(changed["schema_release"], release)
                self.assertTrue(changed["fields"])

    def test_extension_open_types_and_extension_groups_are_editable(self):
        root = ROOT / "generator" / "examples" / "r18"
        cases = (
            ("lte-r18", root / "lte/bcch-dl-sch/fdd/SystemInformation/normal/sib13.asn1", "sib13-v920"),
            ("nb-iot-r18", root / "nb-iot/bcch-dl-sch/tdd/SystemInformation-NB/normal/sib33.asn1", "sib33-v1800"),
            ("nr-r18", root / "nr/bcch-dl-sch/tdd/SystemInformation/normal/sib25.asn1", "sib25-v1800"),
            ("lte-r18", root / "lte/bcch-dl-sch/fdd/SystemInformation/normal/sib21.asn1", "anchorCarrierFreqListNR-r16"),
            ("lte-r18", root / "lte/bcch-dl-sch/fdd/SystemInformation/normal/sib32.asn1", "satelliteInfoList-v1830"),
        )
        for release, path, marker in cases:
            with self.subTest(release=release, marker=marker):
                result = encode(path.read_text(encoding="utf-8"), schema_release=release)
                field = next(field for field in result["fields"]
                             if marker in field["path"] and field.get("edit", {}).get("kind") == "integer")
                old = int(field["value"])
                maximum = int(field["edit"].get("max", old + 1))
                changed_value = old + 1 if old < maximum else old - 1
                changed = edit(hex_text=result["hex"], type_name=result["type"], module=result["module"],
                               schema_release=release, path=field["path"], value=str(changed_value))
                self.assertNotEqual(changed["hex"], result["hex"])
                self.assertEqual(next(item for item in changed["fields"]
                                      if item["path"] == field["path"])["value"], str(changed_value))

    def test_nr_containing_octets_have_matching_encode_decode_trace_and_edit(self):
        path = ROOT / "generator" / "examples" / "r18/nr/dl-ccch/tdd/RRCSetup/normal/default.asn1"
        result = encode(path.read_text(encoding="utf-8"), schema_release="nr-r18")
        decoded = decode(result["hex"], type_name=result["type"], module=result["module"],
                         schema_release="nr-r18")
        self.assertEqual(decoded["fields"], result["fields"])
        field = next(field for field in result["fields"] if field["name"] == "masterCellGroup")
        self.assertEqual(field["edit"]["kind"], "octets")
        data = bytes.fromhex(field["value"][2:])
        data = bytes((data[0] ^ 0x80,)) + data[1:]
        changed = edit(hex_text=result["hex"], type_name=result["type"], module=result["module"],
                       schema_release="nr-r18", path=field["path"], value="0x" + data.hex())
        self.assertNotEqual(changed["hex"], result["hex"])

    def test_round_trips_independent_vectors_for_supported_releases(self):
        vectors = {
            "r3": ("umts/ul-dcch/common/UplinkDirectTransfer/normal/procedure.asn1", "UplinkDirectTransfer"),
            "r11": ("umts/ul-dcch/common/UplinkDirectTransfer/normal/authentication.asn1", "UplinkDirectTransfer"),
            "r14": ("umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-ps.asn1", "RadioBearerSetup"),
            "r19": ("umts/dl-dcch/fdd/RadioBearerSetup/normal/tutorial-rb5.asn1", "RadioBearerSetup"),
        }
        for release, (relative_path, type_name) in vectors.items():
            with self.subTest(release=release):
                path = ROOT / "generator" / "examples" / release / relative_path
                self.assertTrue(path.is_file(), f"Missing independent {release} vector: {path}")
                encoded = encode(path.read_text(encoding="utf-8"), schema_release=release)
                data = bytes.fromhex(encoded["hex"])
                check_wire(path, data)
                self.assertEqual(encoded["schema_release"], release)
                self.assertTrue(encoded["fields"])
                self.assertEqual(encoded["fields"][0]["start"], 0)
                self.assertEqual(encoded["fields"][0]["end"], encoded["bits"])
                self.assertTrue(all(0 <= field["start"] <= field["end"] <= encoded["bits"]
                                    for field in encoded["fields"]))
                self.assertEqual(len({field["path"] for field in encoded["fields"]}),
                                 len(encoded["fields"]))
                decoded = decode(data.hex(), type_name=type_name, schema_release=release)
                self.assertEqual(decoded["bits"], encoded["bits"])
                self.assertEqual(decoded["fields"], encoded["fields"])
                self.assertEqual(bytes.fromhex(encode(decoded["text"], schema_release=release)["hex"]), data)

    def test_inventory_contains_resolvable_sample_type_for_every_release(self):
        for release in ("r3", "r11", "r14", "r19"):
            with self.subTest(release=release):
                inventory = types(release)
                self.assertIn({"module": "InformationElements", "type": "NumberOfTransportBlocks"}, inventory)
                self.assertTrue(inventory)

    def test_pycrate_namespace_inventory_is_standard_scoped(self):
        from generator_pkg.release_schema import namespaces
        lte = namespaces("lte-r18")
        nbiot = namespaces("nb-iot-r18")
        nr = namespaces("nr-r18")
        self.assertIn("EUTRA-InterNodeDefinitions", lte)
        self.assertIn("NBIOT-InterNodeDefinitions", nbiot)
        self.assertIn("NR-InterNodeDefinitions", nr)
        self.assertNotIn("NBIOT-RRC-Definitions", lte)
        self.assertNotIn("EUTRA-RRC-Definitions", nbiot)
        self.assertNotIn("NR-RRC-Definitions", lte)
        self.assertIn("PC5-RRC-Definitions", lte)
        self.assertIn("PC5-RRC-Definitions", nr)
        self.assertTrue(any(item["module"] == "PC5-RRC-Definitions" for item in types("lte-r18")))
        self.assertTrue(any(item["module"] == "PC5-RRC-Definitions" for item in types("nr-r18")))
        self.assertFalse(any(item["module"] == "PC5-RRC-Definitions" for item in types("nb-iot-r18")))

    def test_ui_bare_values_and_error_contract(self):
        for value, type_name, expected_hex in (
            ("one : NULL", "NumberOfTransportBlocks", "40"),
            ("large : 512", "NumberOfTransportBlocks", "fdc0"),
        ):
            with self.subTest(value=value):
                result = encode(value, type_name=type_name)
                self.assertEqual(result["hex"], expected_hex)
        with self.assertRaises(ValueError):
            encode("large : 513", type_name="NumberOfTransportBlocks")

    def test_reports_meaningful_bit_length(self):
        result = encode("blocks NumberOfTransportBlocks ::= one : NULL")
        self.assertEqual((result["hex"], result["bits"], result["bytes"], result["padding_bits"]),
                         ("40", 2, 1, 6))

    def test_choice_selector_and_zero_bit_null_alternative(self):
        result = encode("one : NULL", type_name="NumberOfTransportBlocks")
        fields = {field["path"]: field for field in result["fields"]}
        self.assertEqual((fields["NumberOfTransportBlocks.$choice-selector"]["start"],
                          fields["NumberOfTransportBlocks.$choice-selector"]["end"]), (0, 2))
        self.assertEqual(fields["NumberOfTransportBlocks.one"]["value"], "NULL")
        self.assertEqual(fields["NumberOfTransportBlocks.one"]["start"],
                         fields["NumberOfTransportBlocks.one"]["end"])

    def test_optional_presence_and_distinct_nested_list_values_have_exact_ranges(self):
        path = ROOT / "generator" / "examples" / "r14" / "umts" / "dl-dcch" / "fdd" / "RadioBearerSetup" / "normal" / "hspa-ps.asn1"
        result = encode(path.read_text(encoding="utf-8"), schema_release="r14")
        by_path = {field["path"]: field for field in result["fields"]}
        identity_fields = [field for field in result["fields"]
                           if field["path"].endswith(".rb-Identity")]
        self.assertEqual([field["value"] for field in identity_fields], ["5", "6"])
        self.assertNotEqual(identity_fields[0]["path"], identity_fields[1]["path"])
        present_flags = [field for field in result["fields"]
                         if field["name"] == "logicalChannelIdentity presence"]
        self.assertTrue(present_flags)
        self.assertTrue(all(field["end"] - field["start"] == 1 for field in present_flags))
        self.assertTrue(any(flag["path"].removesuffix(".$present") in by_path
                            for flag in present_flags if flag["value"] == "true"))
        present_identity = next(flag for flag in present_flags if flag["value"] == "true")
        semantic = by_path[present_identity["path"].removesuffix(".$present")]
        self.assertEqual(semantic["ranges"], [[present_identity["start"], present_identity["end"]],
                                               [semantic["start"], semantic["end"]]])

    def test_trace_failure_does_not_change_codec_success(self):
        with mock.patch("uper_trace.field_trace", side_effect=RuntimeError("trace unavailable")):
            encoded = encode("large : 512", type_name="NumberOfTransportBlocks")
        self.assertEqual((encoded["hex"], encoded["bits"], encoded["fields"]), ("fdc0", 11, []))
        with mock.patch("live_coder_codec.field_trace", side_effect=RuntimeError("trace unavailable")):
            decoded = decode("fdc0", type_name="NumberOfTransportBlocks")
        self.assertEqual((decoded["bits"], decoded["fields"]), (11, []))

    def test_includes_c_array_using_cli_formatter(self):
        result = encode("blocks NumberOfTransportBlocks ::= large : 512")
        expected = render(bytes.fromhex("fdc0"), 11, "message")["c"]
        self.assertEqual(result["hex"], "fdc0")
        self.assertEqual(result["bits"], 11)
        self.assertEqual(result["c"], expected)
        self.assertIn("static const uint8_t message[]", result["c"])
        self.assertIn("static const size_t message_len = 2;", result["c"])
        self.assertIn("static const size_t message_bits = 11;", result["c"])

    def test_rejects_malformed_hex_and_noncanonical_uper(self):
        for value in ("", "0", "gg", "0x0"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                decode(value, type_name="NumberOfTransportBlocks")
        with self.assertRaises(ValueError):
            decode("41", type_name="NumberOfTransportBlocks")


if __name__ == "__main__":
    unittest.main()
