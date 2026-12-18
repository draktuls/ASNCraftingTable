"""Tests for the allowlisted local RRC example index."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
from zipfile import ZIP_DEFLATED, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import live_coder_examples as examples


class ExampleIndexTests(unittest.TestCase):
    def test_release_18_roots_keep_distinct_ids_and_searchable_labels(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fixtures = {
                "lte-r18": ("r18/lte", "LTE-PDU", "LTEThing"),
                "nb-iot-r18": ("r18/nb-iot", "NBIOT-PDU", "NBThing"),
                "nr-r18": ("r18/nr", "NR-PDU", "NRThing"),
            }
            for release, (folder, module, name) in fixtures.items():
                path = root / folder / "sample.asn1"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(f"message {module}.{name} ::= NULL\n", encoding="utf-8")
            with mock.patch.object(examples, "_roots", return_value=[("dir", root)]):
                result = examples.search_examples(limit=10)
                self.assertEqual(result["total"], 3)
                self.assertEqual({row["release"] for row in result["examples"]}, set(fixtures))
                self.assertEqual(len({row["id"] for row in result["examples"]}), 3)
                self.assertEqual(examples.search_examples(query="5G NR")["total"], 1)
                for entry in result["examples"]:
                    self.assertEqual(examples.load_example(entry["id"])["release"], entry["release"])

    def test_directory_index_distinguishes_profiles_and_uses_opaque_ids(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for profile, value in (("normal", "1"), ("extreme", "7")):
                path = root / "r19" / "umts" / "dl-dcch" / "fdd" / "RadioBearerSetup" / profile / "sample.asn1"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(f"message PDU-definitions.RadioBearerSetup ::= {value}\n", encoding="utf-8")
            with mock.patch.object(examples, "_roots", return_value=[("dir", root)]):
                result = examples.search_examples(query="extreme", schema_release="r19", limit=10)
                self.assertEqual(result["total"], 1)
                entry = result["examples"][0]
                self.assertEqual((entry["release"], entry["module"], entry["type"], entry["profile"]),
                                 ("r19", "PDU-definitions", "RadioBearerSetup", "extreme"))
                self.assertNotIn("path", entry)
                self.assertEqual(examples.load_example(entry["id"])["text"],
                                 "message PDU-definitions.RadioBearerSetup ::= 7\n")
                with self.assertRaises(KeyError):
                    examples.load_example("../README.md")

    def test_zip_fallback_indexes_only_supported_release_asn1_members(self):
        with tempfile.TemporaryDirectory() as temp:
            archive_path = Path(temp) / "rrc-examples.zip"
            with ZipFile(archive_path, "w", ZIP_DEFLATED) as archive:
                archive.writestr("r11/umts/ul-dcch/fdd/UplinkDirectTransfer/normal/sample.asn1", "message InformationElements.UplinkDirectTransfer ::= NULL\n")
                archive.writestr("network/rua/RUA-PDU.asn1", "message RUA-PDU ::= NULL\n")
                archive.writestr("r19/umts/../../outside.asn1", "not allowed\n")
            with mock.patch.object(examples, "_roots", return_value=[("zip", archive_path)]):
                result = examples.search_examples(query="UplinkDirectTransfer", limit=10)
                self.assertEqual(result["total"], 1)
                self.assertEqual(result["examples"][0]["release"], "r11")
                self.assertIn("UplinkDirectTransfer", examples.load_example(result["examples"][0]["id"])["text"])


if __name__ == "__main__":
    unittest.main()
