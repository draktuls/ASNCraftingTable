"""HTTP contract tests for the offline live workbench server."""
import json
from http.server import ThreadingHTTPServer
from pathlib import Path
import sys
from threading import Thread
from types import SimpleNamespace
import unittest
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import live_coder
import live_coder_codec


class LiveCoderServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer((live_coder.HOST, 0), live_coder.Handler)
        cls.server.daemon_threads = True
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://{live_coder.HOST}:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)

    def get_json(self, path):
        try:
            with urlopen(self.base + path, timeout=30) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except HTTPError as response:
            return response.code, json.loads(response.read().decode("utf-8"))

    def post_json(self, path, body):
        request = Request(self.base + path, data=json.dumps(body).encode("utf-8"),
                          headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urlopen(request, timeout=30) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except HTTPError as response:
            return response.code, json.loads(response.read().decode("utf-8"))

    def test_identical_http_responses_are_cached_as_bytes_with_route_and_release_keys(self):
        live_coder._clear_api_response_cache()
        encode_calls = []
        decode_calls = []
        edit_calls = []
        real_encode, real_decode, real_edit = (live_coder_codec.encode,
                                               live_coder_codec.decode,
                                               live_coder_codec.edit)

        def encode_spy(*args, **kwargs):
            encode_calls.append((args, kwargs))
            return real_encode(*args, **kwargs)

        def decode_spy(*args, **kwargs):
            decode_calls.append((args, kwargs))
            return real_decode(*args, **kwargs)

        def edit_spy(*args, **kwargs):
            edit_calls.append((args, kwargs))
            return real_edit(*args, **kwargs)

        body = {"text": "large : 512", "type": "NumberOfTransportBlocks",
                "schema_release": "r19"}
        with mock.patch.object(live_coder_codec, "encode", side_effect=encode_spy), \
             mock.patch.object(live_coder_codec, "decode", side_effect=decode_spy), \
             mock.patch.object(live_coder_codec, "edit", side_effect=edit_spy):
            responses = []
            for _ in range(2):
                request = Request(self.base + "/api/encode", data=json.dumps(body).encode(),
                                  headers={"Content-Type": "application/json"}, method="POST")
                with urlopen(request, timeout=30) as response:
                    responses.append((response.read(), response.headers.get("Cache-Control")))
            self.assertEqual(responses[0], responses[1])
            self.assertEqual(responses[0][1], "no-store")
            self.post_json("/api/encode", {**body, "schema_release": "r14"})
            self.post_json("/api/decode", {"hex": "fdc0", "type": "NumberOfTransportBlocks",
                                            "schema_release": "r19"})
            edit_body = {"text": "blocks NumberOfTransportBlocks ::= large : 512",
                         "schema_release": "r19", "path": "NumberOfTransportBlocks.large",
                         "value": "511"}
            self.post_json("/api/edit", edit_body)
            self.post_json("/api/edit", edit_body)
            self.post_json("/api/edit", {**edit_body, "value": "510"})
        # Two direct encode requests plus the distinct edit values, whose
        # validated outputs pass through encode exactly once each.
        self.assertEqual(sum(call[0][0] == "large : 512" for call in encode_calls), 2)
        self.assertEqual(len(encode_calls), 4)
        self.assertEqual(len(decode_calls), 1)
        self.assertEqual(len(edit_calls), 2)
        self.assertLessEqual(live_coder._API_RESPONSE_CACHE_BYTES,
                             live_coder.API_CACHE_MAX_BYTES)

    def test_large_http_response_is_not_cached_past_configured_byte_bound(self):
        live_coder._clear_api_response_cache()
        with mock.patch.object(live_coder, "API_CACHE_MAX_BYTES", 1):
            status, result = self.post_json("/api/encode", {
                "text": "large : 512", "type": "NumberOfTransportBlocks",
                "schema_release": "r19",
            })
            self.assertEqual(status, 200)
            self.assertEqual(result["hex"], "fdc0")
            self.assertEqual(live_coder._API_RESPONSE_CACHE_BYTES, 0)
            self.assertEqual(len(live_coder._API_RESPONSE_CACHE), 0)

    def test_examples_are_searchable_paged_and_load_only_by_opaque_id(self):
        for release in ("r3", "r11", "r14", "r19"):
            with self.subTest(release=release):
                status, result = self.get_json(f"/api/examples?{urlencode({'schema_release': release, 'limit': 3})}")
                self.assertEqual(status, 200)
                self.assertEqual(result["limit"], 3)
                self.assertGreater(result["total"], 0)
                self.assertTrue(all(item["release"] == release for item in result["examples"]))
                self.assertTrue(all("path" not in item for item in result["examples"]))

        query = urlencode({"query": "RadioBearerSetup", "schema_release": "r19", "limit": 10})
        _, listing = self.get_json(f"/api/examples?{query}")
        self.assertGreater(listing["total"], 0)
        self.assertTrue(all("RadioBearerSetup" in item["name"] for item in listing["examples"]))
        entry = listing["examples"][0]
        _, detail = self.get_json(f"/api/example?{urlencode({'id': entry['id']})}")
        self.assertEqual((detail["id"], detail["release"], detail["type"]),
                         (entry["id"], "r19", entry["type"]))
        self.assertTrue(detail["text"].strip())
        self.assertEqual(detail["profile"], entry["profile"])

    def test_release_18_http_types_examples_and_legacy_default(self):
        releases = ("lte-r18", "nb-iot-r18", "nr-r18")
        for release in releases:
            with self.subTest(release=release):
                status, inventory = self.get_json(f"/api/types?schema_release={release}")
                self.assertEqual(status, 200)
                self.assertTrue(inventory["types"])
                status, first = self.get_json(f"/api/examples?schema_release={release}&offset=0&limit=2")
                self.assertEqual(status, 200)
                status, second = self.get_json(f"/api/examples?schema_release={release}&offset=2&limit=2")
                self.assertEqual(status, 200)
                self.assertGreater(first["total"], 2)
                self.assertEqual(first["total"], second["total"])
                self.assertFalse(set(x["id"] for x in first["examples"]) &
                                 set(x["id"] for x in second["examples"]))
                detail_status, detail = self.get_json(f"/api/example?id={first['examples'][0]['id']}")
                self.assertEqual(detail_status, 200)
                self.assertEqual(detail["release"], release)
                self.assertTrue(detail["text"].strip())
        # The older client contract defaults to UMTS Release 19.
        self.assertEqual(self.get_json("/api/types")[1]["types"], live_coder_codec.types("r19"))

    def test_only_lte_has_release_11_schema(self):
        status, inventory = self.get_json("/api/types?schema_release=lte-r11")
        self.assertEqual(status, 200)
        self.assertTrue(inventory["types"])
        nb_status, nb_inventory = self.get_json("/api/types?schema_release=nb-iot-r13")
        self.assertEqual(nb_status, 200)
        self.assertTrue(nb_inventory["types"])
        self.assertTrue(all(item["module"].startswith("NBIOT-") for item in nb_inventory["types"]))
        nr_status, nr_inventory = self.get_json("/api/types?schema_release=nr-r15")
        self.assertEqual(nr_status, 200)
        self.assertTrue(nr_inventory["types"])
        for release in ("nb-iot-r11", "nr-r11"):
            with self.subTest(release=release):
                status, error = self.get_json(f"/api/types?schema_release={release}")
                self.assertEqual(status, 400)
                self.assertIn("Unknown live coder schema", error["error"])
        status, listing = self.get_json("/api/examples?schema_release=r11&limit=200")
        self.assertEqual(status, 200)
        self.assertTrue(all(entry["release"] == "r11" for entry in listing["examples"]))
        self.assertFalse(any(entry["release"] == "lte-r11" for entry in listing["examples"]))

    def test_historical_multistandard_quick_sample_pairs(self):
        cases = (
            ("lte-r11", "EUTRA-RRC-Definitions", "RRCConnectionRequest",
             "{ criticalExtensions rrcConnectionRequest-r8 : { ue-Identity s-TMSI : { mmec 'AD'H, m-TMSI '71A2B3C4'H }, establishmentCause CAUSE, spare '0'B } }",
             ("2b5c68acf118", "2b5c68acf100")),
            ("nb-iot-r13", "NBIOT-RRC-Definitions", "RRCConnectionRequest-NB",
             "{ criticalExtensions rrcConnectionRequest-r13 : { ue-Identity-r13 s-TMSI : { mmec 'AD'H, m-TMSI '71A2B3C4'H }, establishmentCause-r13 CAUSE, spare '0000000000000000000000'B } }",
             ("0ad71a2b3c42000000", "0ad71a2b3c44000000")),
            ("nr-r15", "NR-RRC-Definitions", "RRCSetupRequest",
             "{ rrcSetupRequest { ue-Identity randomValue : '001001000110100010101100111100010011010'B, establishmentCause CAUSE, spare '0'B } }",
             ("923456789a40", "923456789a30")),
        )
        for release, module, name, value, expected in cases:
            causes = {"lte-r11": ("mo-Signalling", "emergency"),
                      "nb-iot-r13": ("mo-Signalling", "mo-Data"),
                      "nr-r15": ("mo-Data", "mo-Signalling")}[release]
            for idx, cause in enumerate(causes):
                text = f"value {module}.{name} ::= {value.replace('CAUSE', cause)}"
                with self.subTest(release=release, cause=cause):
                    status, encoded = self.post_json("/api/encode", {
                        "schema_release": release, "module": module, "type": name, "text": text,
                    })
                    self.assertEqual(status, 200, encoded)
                    self.assertEqual(encoded["hex"], expected[idx])
                    status, decoded = self.post_json("/api/decode", {
                        "schema_release": release, "module": module, "type": name, "hex": expected[idx],
                    })
                    self.assertEqual(status, 200, decoded)

    def test_cross_standard_type_selection_is_rejected(self):
        status, error = self.post_json("/api/encode", {
            "text": "1", "type": "AdditionalSpectrumEmission",
            "module": "EUTRA-RRC-Definitions", "schema_release": "nr-r18",
        })
        self.assertEqual(status, 400)
        self.assertIn("AdditionalSpectrumEmission", error["error"])

    def test_release_18_encode_decode_and_edit_routes_use_selected_schema(self):
        cases = (
            ("lte-r18", "EUTRA-RRC-Definitions", "IMSI-Digit"),
            ("nb-iot-r18", "NBIOT-RRC-Definitions", "PDU-SessionID-NB-r16"),
            ("nr-r18", "NR-RRC-Definitions", "AppLayerBufferLevel-r17"),
        )
        for release, module, type_name in cases:
            with self.subTest(release=release):
                status, encoded = self.post_json("/api/encode", {
                    "text": "0", "type": type_name, "module": module,
                    "schema_release": release,
                })
                self.assertEqual(status, 200, encoded)
                self.assertEqual(encoded["schema_release"], release)
                status, decoded = self.post_json("/api/decode", {
                    "hex": encoded["hex"], "type": type_name, "module": module,
                    "schema_release": release,
                })
                self.assertEqual(status, 200, decoded)
                self.assertEqual(decoded["schema_release"], release)
                status, edited = self.post_json("/api/edit", {
                    "text": f"{type_name} ::= 0", "schema_release": release,
                    "path": type_name, "value": "1",
                })
                self.assertEqual(status, 200, edited)
                self.assertEqual(edited["schema_release"], release)

    def test_example_endpoint_rejects_path_like_ids_and_invalid_search(self):
        request = Request(self.base + "/api/example?id=..%2F..%2FREADME.md")
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=10)
        self.assertEqual(caught.exception.code, 404)
        status, error = self.get_json("/api/examples?schema_release=invalid")
        self.assertEqual(status, 400)
        self.assertIn("error", error)
        status, error = self.get_json("/api/examples?limit=999999")
        self.assertEqual(status, 400)
        self.assertIn("error", error)

    def test_large_local_example_fits_encode_and_edit_body_caps(self):
        _, listing = self.get_json("/api/examples?query=SysInfoType6&schema_release=r14&limit=100")
        extreme_entries = [item for item in listing["examples"] if item["profile"] == "extreme"]
        examples = [self.get_json(f"/api/example?{urlencode({'id': item['id']})}")[1] for item in extreme_entries]
        example = max(examples, key=lambda item: len(item["text"].encode("utf-8")))
        self.assertGreater(len(example["text"].encode("utf-8")), 1024 * 1024)
        large_request = json.dumps({"text": example["text"], "schema_release": "r14",
                                    "type": example["type"], "module": example["module"]}).encode("utf-8")
        self.assertGreater(len(large_request), 1024 * 1024)
        self.assertLessEqual(len(large_request), live_coder.MAX_BODY)

        calls = []
        def fake_encode(text, **kwargs):
            calls.append(("encode", text, kwargs, live_coder.CODEC_LOCK.locked()))
            return {"hex": "00", "bits": 1, "text": text}
        def fake_edit(**kwargs):
            calls.append(("edit", kwargs, live_coder.CODEC_LOCK.locked()))
            return {"hex": "00", "bits": 1, "text": kwargs.get("text") or "updated"}
        codec_stub = SimpleNamespace(encode=fake_encode, decode=fake_encode, edit=fake_edit,
                                     types=lambda release: [])
        with mock.patch.dict(sys.modules, {"live_coder_codec": codec_stub}):
            status, encoded = self.post_json("/api/encode", {
                "text": example["text"], "schema_release": "r14", "type": example["type"],
                "module": example["module"],
            })
            self.assertEqual(status, 200)
            self.assertEqual(encoded["text"], example["text"])
            status, edited = self.post_json("/api/edit", {
                "text": example["text"], "schema_release": "r14", "type": example["type"],
                "module": example["module"], "path": "field", "value": "2",
            })
            self.assertEqual(status, 200)
            self.assertEqual(edited["text"], example["text"])
        self.assertEqual([call[0] for call in calls], ["encode", "edit"])
        self.assertTrue(all(call[-1] for call in calls), "codec calls run under CODEC_LOCK")

    def test_edit_validates_exclusive_input_and_forwards_hex_or_text(self):
        calls = []
        def fake_edit(**kwargs):
            calls.append(kwargs)
            return {"hex": "40", "bits": 2, "text": kwargs.get("text") or "decoded"}
        codec_stub = SimpleNamespace(encode=lambda *args, **kwargs: {}, decode=lambda *args, **kwargs: {},
                                     edit=fake_edit, types=lambda release: [])
        valid = {"type": "T", "module": "M", "path": "T.choice", "value": "one", "schema_release": "r19"}
        with mock.patch.dict(sys.modules, {"live_coder_codec": codec_stub}):
            status, result = self.post_json("/api/edit", {**valid, "text": "one : NULL"})
            self.assertEqual(status, 200)
            self.assertEqual((result["hex"], result["bits"]), ("40", 2))
            status, result = self.post_json("/api/edit", {**valid, "hex": "40"})
            self.assertEqual(status, 200)
            self.assertEqual(calls[-1]["hex_text"], "40")
            status, result = self.post_json("/api/edit", {
                "text": "message M.T ::= one : NULL", "schema_release": "r19",
                "path": "T.choice", "value": "one",
            })
            self.assertEqual(status, 200, "text assignments can resolve their type without a separate type field")
            self.assertIsNone(calls[-1]["type_name"])
            for body in (
                valid,
                {**valid, "text": "one", "hex": "40"},
                {**valid, "text": 1},
                {**valid, "text": "one", "path": ""},
                {**valid, "text": "one", "value": 1},
            ):
                status, error = self.post_json("/api/edit", body)
                self.assertEqual(status, 400)
                self.assertIn("error", error)
        self.assertEqual(len(calls), 3)

    def test_edit_endpoint_runs_real_schema_editor_and_returns_reencoded_text(self):
        status, result = self.post_json("/api/edit", {
            "text": "blocks NumberOfTransportBlocks ::= large : 512",
            "schema_release": "r19", "path": "NumberOfTransportBlocks.large", "value": "511",
        })
        self.assertEqual(status, 200)
        self.assertEqual(result["hex"], "fda0")
        self.assertIn("large : 511", result["text"])
        self.assertTrue(any(field["path"] == "NumberOfTransportBlocks.large" and field["value"] == "511"
                            for field in result["fields"]))

        status, result = self.post_json("/api/edit", {
            "hex": "fda0", "type": "NumberOfTransportBlocks", "module": "InformationElements",
            "schema_release": "r19", "path": "NumberOfTransportBlocks.large", "value": "510",
        })
        self.assertEqual(status, 200)
        self.assertEqual(result["hex"], "fd80")
        self.assertIn("large : 510", result["text"])


if __name__ == "__main__":
    unittest.main()
