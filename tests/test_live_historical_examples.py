"""Release-checked round trips and edits for LTE, NB-IoT, and NR examples."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from asn1_value import ROOT, parse_value
from live_coder_codec import decode, edit, encode

CORPORA = {
    "lte-r11": ROOT / "generator" / "examples" / "r11" / "lte",
    "nb-iot-r13": ROOT / "generator" / "examples" / "r13" / "nb-iot",
    "nr-r15": ROOT / "generator" / "examples" / "r15" / "nr",
}


class HistoricalRrcExamples(unittest.TestCase):
    def test_corpora_round_trip_and_support_a_field_edit(self):
        for release, corpus in CORPORA.items():
            with self.subTest(release=release):
                files = sorted(corpus.rglob("*.asn1"))
                expected_count = {"lte-r11": 122, "nb-iot-r13": 34, "nr-r15": 84}[release]
                self.assertEqual(len(files), expected_count, f"Unexpected {release} corpus members")
                channels, duplexes = set(), set()
                editable = None
                for path in files:
                    with self.subTest(path=path.relative_to(corpus)):
                        result = encode(path.read_text(encoding="utf-8"), schema_release=release)
                        self.assertGreater(result["bits"], 0)
                        self.assertTrue(result["fields"], f"Missing trace for {path}")
                        decoded = decode(result["hex"], type_name=result["type"],
                                         module=result["module"], schema_release=release)
                        self.assertEqual(decoded["fields"], result["fields"])
                        again = encode(decoded["text"], schema_release=release)
                        self.assertEqual((again["hex"], again["bits"]),
                                         (result["hex"], result["bits"]))
                        relative = path.relative_to(corpus).parts
                        channels.add(relative[0])
                        duplexes.add(relative[1])
                        if editable is None:
                            field = next((f for f in result["fields"]
                                          if f.get("edit", {}).get("kind") == "integer"), None)
                            if field:
                                editable = result, field
                self.assertGreaterEqual(len(channels), 4)
                expected_duplexes = {"fdd"} if release == "nb-iot-r13" else {"fdd", "tdd"}
                self.assertEqual(duplexes, expected_duplexes)
                names = {path.parent.parent.name for path in files}
                self.assertTrue(any(name.endswith(("Message", "Message-NB")) for name in names),
                                f"{release} lacks outer channel containers")
                if release == "lte-r11":
                    mib = corpus / "bcch" / "fdd" / "MasterInformationBlock" / "normal" / "default.asn1"
                    mib_result = encode(mib.read_text(encoding="utf-8"), schema_release=release)
                    self.assertEqual((mib_result["hex"], mib_result["bits"]), ("440000", 24))
                if release == "lte-r11":
                    self.assertTrue({"SystemInformationBlockType12-r9", "SystemInformationBlockType13-r9",
                                     "SystemInformationBlockType14-r11", "SystemInformationBlockType15-r11",
                                     "SystemInformationBlockType16-r11"} <= names)
                if release == "nb-iot-r13":
                    request = corpus / "ul-ccch/fdd/RRCConnectionRequest-NB/normal/default.asn1"
                    wrapped = corpus / "ul-ccch/fdd/UL-CCCH-Message-NB/normal/RRCConnectionRequest-NB--default.asn1"
                    request_val = parse_value(request.read_text(encoding="utf-8"), schema_release=release)[1].get_val()
                    wrapped_val = parse_value(wrapped.read_text(encoding="utf-8"), schema_release=release)[1].get_val()
                    self.assertEqual(wrapped_val["message"][0], "c1")
                    self.assertEqual(wrapped_val["message"][1][0], "rrcConnectionRequest-r13")
                    self.assertEqual(wrapped_val["message"][1][1], request_val)
                self.assertIsNotNone(editable, f"{release} corpus has no editable integer field")
                result, field = editable
                current = int(field["value"])
                maximum = int(field["edit"].get("max", current + 1))
                new_value = current + 1 if current < maximum else current - 1
                changed = edit(hex_text=result["hex"], type_name=result["type"], module=result["module"],
                               schema_release=release, path=field["path"], value=str(new_value))
                self.assertNotEqual(changed["hex"], result["hex"])


if __name__ == "__main__":
    unittest.main()
