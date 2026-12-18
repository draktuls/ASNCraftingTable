"""Schema-guided editing checks for the live UPER codec."""
from pathlib import Path
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from live_coder_codec import decode, edit, encode
from asn1_value import ROOT
from asn1_value import parse_value
import uper_edit


class UperEditTests(unittest.TestCase):
    def test_choice_and_integer_metadata_have_all_options_and_exact_bounds(self):
        result = encode("large : 512", type_name="NumberOfTransportBlocks")
        fields = {field["path"]: field for field in result["fields"]}
        self.assertEqual(fields["NumberOfTransportBlocks"]["edit"]["options"],
                         ["zero", "one", "small", "large"])
        integer = fields["NumberOfTransportBlocks.large"]["edit"]
        self.assertEqual((integer["kind"], integer["min"], integer["max"], integer["current"]),
                         ("integer", "18", "512", "512"))
        self.assertNotIn("text", result)

    def test_raw_assignment_edit_preserves_comment_format_and_other_fields(self):
        path = (ROOT / "generator" / "examples" / "r19" / "umts" / "dl-dcch" / "fdd" /
                "RadioBearerSetup" / "normal" / "tutorial-rb5.asn1")
        text = path.read_text(encoding="utf-8")
        new_text = text.replace("rrc-TransactionIdentifier 0,",
                                "rrc-TransactionIdentifier 3,", 1)
        result = edit(text=text,
                      path="RadioBearerSetup.r3.radioBearerSetup-r3.rrc-TransactionIdentifier",
                      value="3")
        self.assertEqual(result["text"], new_text)
        self.assertEqual(result["bits"], 130)
        self.assertEqual(next(field for field in result["fields"]
                              if field["path"].endswith(".rrc-TransactionIdentifier")
                              )["edit"]["current"], "3")

    def test_edit_parses_updated_source_once_and_reuses_it_for_encoding(self):
        path = (ROOT / "generator" / "examples" / "r19" / "umts" / "dl-dcch" / "fdd" /
                "RadioBearerSetup" / "normal" / "tutorial-rb5.asn1")
        text = path.read_text(encoding="utf-8")
        with mock.patch.object(uper_edit, "parse_value", wraps=parse_value) as parsed:
            result = edit(text=text,
                          path="RadioBearerSetup.r3.radioBearerSetup-r3.rrc-TransactionIdentifier",
                          value="2")
        self.assertEqual(parsed.call_count, 2)
        self.assertEqual(next(field["edit"]["current"] for field in result["fields"]
                              if field["path"].endswith(".rrc-TransactionIdentifier")), "2")

    def test_consecutive_comments_are_not_consumed_as_one_comment(self):
        text = ("-- first separate comment\n-- second separate comment\n"
                "blocks NumberOfTransportBlocks ::= one : NULL\n")
        result = edit(text=text, path="NumberOfTransportBlocks", value="large")
        self.assertTrue(result["text"].startswith(
            "-- first separate comment\n-- second separate comment\n"))
        self.assertIn("blocks NumberOfTransportBlocks ::= large : 18", result["text"])
        self.assertEqual(result["hex"], "c000")

    def test_nested_repeated_list_item_edits_only_requested_path(self):
        path = (ROOT / "generator" / "examples" / "r14" / "umts" / "dl-dcch" / "fdd" /
                "RadioBearerSetup" / "normal" / "hspa-ps.asn1")
        text = path.read_text(encoding="utf-8")
        field_path = next(field["path"] for field in encode(text, schema_release="r14")["fields"]
                          if field["path"].endswith(".rb-Identity") and field["value"] == "5")
        result = edit(text=text, schema_release="r14", path=field_path, value="9")
        identities = [field["value"] for field in result["fields"]
                      if field["path"].endswith(".rb-Identity")]
        self.assertEqual(identities, ["9", "6"])
        self.assertIn("rb-Identity 6", result["text"])

    def test_choice_selection_keeps_same_payload_and_initializes_new_payload(self):
        same = edit(text="large : 512", type_name="NumberOfTransportBlocks",
                    path="NumberOfTransportBlocks", value="large")
        self.assertIn("large : 512", same["text"])
        self.assertEqual(next(field["value"] for field in same["fields"]
                              if field["path"].endswith(".large")), "512")
        changed = edit(text=same["text"], type_name="NumberOfTransportBlocks",
                       path="NumberOfTransportBlocks", value="small")
        self.assertEqual(next(field["value"] for field in changed["fields"]
                              if field["path"].endswith(".small")), "2")
        final = edit(text=changed["text"], type_name="NumberOfTransportBlocks",
                     path="NumberOfTransportBlocks.small", value="12")
        self.assertEqual(next(field["value"] for field in final["fields"]
                              if field["path"].endswith(".small")), "12")

    def test_optional_presence_can_add_and_remove_schema_default(self):
        path = (ROOT / "generator" / "examples" / "r19" / "umts" / "dl-dcch" / "fdd" /
                "RadioBearerSetup" / "normal" / "tutorial-rb5.asn1")
        text = path.read_text(encoding="utf-8")
        source = encode(text)
        absent = next(field["path"] for field in source["fields"]
                      if field["name"].endswith(" presence") and field["value"] == "false")
        added = edit(text=text, path=absent, value="true")
        self.assertTrue(any(field["path"] == absent and field["value"] == "true"
                            for field in added["fields"]))
        removed = edit(text=added["text"], path=absent, value="false")
        self.assertTrue(any(field["path"] == absent and field["value"] == "false"
                            for field in removed["fields"]))

    def test_hex_edit_returns_updated_text_and_reencoded_fields(self):
        result = edit(hex_text="40", type_name="NumberOfTransportBlocks",
                      path="NumberOfTransportBlocks", value="large")
        self.assertIn("large : 18", result["text"])
        self.assertEqual(result["hex"], "c000")
        changed = edit(hex_text=result["hex"], type_name="NumberOfTransportBlocks",
                       path="NumberOfTransportBlocks.large", value="400")
        self.assertIn("large : 400", changed["text"])
        self.assertEqual(next(field["value"] for field in changed["fields"]
                              if field["path"].endswith(".large")), "400")

    def test_invalid_values_paths_and_absent_children_are_rejected(self):
        with self.assertRaises(ValueError):
            edit(text="large : 512", type_name="NumberOfTransportBlocks",
                 path="NumberOfTransportBlocks.large", value="513")
        with self.assertRaises(ValueError):
            edit(text="one : NULL", type_name="NumberOfTransportBlocks",
                 path="NumberOfTransportBlocks", value="not-a-choice")
        with self.assertRaises(ValueError):
            edit(text="one : NULL", type_name="NumberOfTransportBlocks",
                 path="NumberOfTransportBlocks.absent", value="1")
        with self.assertRaises(ValueError):
            edit(text="one : NULL", type_name="NumberOfTransportBlocks",
                 path="NumberOfTransportBlocks[999]", value="1")

    def test_edit_by_enumeration_works_for_every_schema_release(self):
        examples = {
            "r3": ("umts/ul-dcch/common/UplinkDirectTransfer/normal/procedure.asn1", "UplinkDirectTransfer"),
            "r11": ("umts/ul-dcch/common/UplinkDirectTransfer/normal/authentication.asn1", "UplinkDirectTransfer"),
            "r14": ("umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-ps.asn1", "RadioBearerSetup"),
            "r19": ("umts/dl-dcch/fdd/RadioBearerSetup/normal/tutorial-rb5.asn1", "RadioBearerSetup"),
        }
        for release, (relative, type_name) in examples.items():
            with self.subTest(release=release):
                text = (ROOT / "generator" / "examples" / release / relative).read_text(encoding="utf-8")
                result = encode(text, schema_release=release)
                target = next(field for field in result["fields"]
                              if field.get("edit", {}).get("kind") == "enum"
                              and len(field["edit"].get("options", [])) > 1)
                current = target["edit"]["current"]
                new_value = next(option for option in target["edit"]["options"] if option != current)
                changed = edit(text=text, schema_release=release,
                               path=target["path"], value=new_value)
                self.assertEqual(changed["schema_release"], release)
                self.assertNotEqual(changed["hex"], result["hex"])
                self.assertEqual(next(field["edit"]["current"] for field in changed["fields"]
                                      if field["path"] == target["path"]), new_value)

    def test_octet_edit_metadata_matches_accepted_literal(self):
        path = (ROOT / "generator" / "examples" / "r11" / "umts" / "ul-dcch" / "common" /
                "UplinkDirectTransfer" / "normal" / "authentication.asn1")
        result = encode(path.read_text(encoding="utf-8"), schema_release="r11")
        field = next(field for field in result["fields"] if field["name"] == "nas-Message")
        self.assertEqual(field["edit"]["kind"], "octets")
        self.assertTrue(field["edit"]["current"].startswith("0x"))
        self.assertIn("0x", field["edit"]["input_hint"])

    def test_bit_string_edit_and_invalid_fixed_length(self):
        path = (ROOT / "generator" / "examples" / "r19" / "umts" / "ul-dcch" / "fdd" /
                "RRCConnectionSetupComplete" / "extreme" / "main.asn1")
        text = path.read_text(encoding="utf-8")
        result = encode(text, schema_release="r19")
        field = next(field for field in result["fields"]
                     if field.get("edit", {}).get("kind") == "bits")
        field_path = field["path"]
        literal = "'11111111111111111111'B"
        changed = edit(text=text, schema_release="r19", path=field_path, value=literal)
        self.assertEqual(next(field["edit"]["current"] for field in changed["fields"]
                              if field["path"] == field_path), literal)
        with self.assertRaises(ValueError):
            edit(text=text, schema_release="r19", path=field_path, value="'1'B")

    def test_octet_string_edit_and_invalid_minimum_length(self):
        path = (ROOT / "generator" / "examples" / "r11" / "umts" / "ul-dcch" / "common" /
                "UplinkDirectTransfer" / "normal" / "authentication.asn1")
        text = path.read_text(encoding="utf-8")
        field = next(field for field in encode(text, schema_release="r11")["fields"]
                     if field["name"] == "nas-Message")
        field_path = field["path"]
        changed = edit(text=text, schema_release="r11", path=field_path, value="0x0102")
        self.assertEqual(next(field["edit"]["current"] for field in changed["fields"]
                              if field["path"] == field_path), "0x0102")
        with self.assertRaises(ValueError):
            edit(text=text, schema_release="r11", path=field_path, value="0x")


if __name__ == "__main__":
    unittest.main()
