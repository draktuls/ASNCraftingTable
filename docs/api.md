# Integrating ASN Crafting Table

## Live workbench HTTP API

The browser workbench and its local JSON API support `schema_release='r3'`, `'r11'`, `'r14'`, `'r19'`, `'lte-r11'`, `'lte-r18'`, `'nb-iot-r13'`, `'nb-iot-r18'`, `'nr-r15'` and `'nr-r18'`. The live workbench uses PyCrate for these schemas. The separate `generator` RRC CLI and native asn1c comparison remain UMTS-specific. The workbench defaults to UMTS R19, and each other standard defaults to R18. Each session independently selects Standard and Release. Examples are organized by release and then standard: UMTS R11 is under `examples/r11/umts`, LTE R11 under `examples/r11/lte`, NB-IoT R13 under `examples/r13/nb-iot`, and NR R15 under `examples/r15/nr`. Release 18 examples are under `examples/r18/lte`, `examples/r18/nb-iot` and `examples/r18/nr`.

The live server exposes `GET /api/types?schema_release=lte-r11`, `GET /api/examples?schema_release=nr-r18` and `POST /api/encode`. Start the workbench on its default loopback address, then run:

```python
import json
from urllib.request import Request, urlopen

request = Request(
    "http://127.0.0.1:8765/api/encode",
    data=json.dumps({
        "schema_release": "lte-r18",
        "text": "value EUTRA-RRC-Definitions.MasterInformationBlock ::= { dl-Bandwidth n50, phich-Config { phich-Duration normal, phich-Resource one }, systemFrameNumber '00'H, schedulingInfoSIB1-BR-r13 0, systemInfoUnchanged-BR-r15 FALSE, partEARFCN-r17 spare : '00'B, spare '0'B }",
    }).encode(),
    headers={"Content-Type": "application/json"},
)
result = json.load(urlopen(request))
print(result["hex"], result["bits"])
```

Supply a complete ASN.1 assignment in `text`; use the matching Release 18 example file as the value source. Responses include the resolved module and type, hexadecimal UPER, meaningful bit count, padding, and field trace. `POST /api/decode` takes `schema_release`, `type`, optional `module`, and hexadecimal `hex`; `POST /api/edit` accepts either `text` or `hex`, plus a field `path` and replacement `value`. Field comparison is available only when both sessions resolve to the same schema, module and type. See `src/live_coder.py` for the precise JSON shapes.

## Python API

Pass `schema_release='r3'`, `'r11'`, or `'r14'` to `encode_value`, `decode_value`, `wrap_file`, `wrap_payload`, or `unwrap_payload` for that release's own ASN.1 schema and wire format. Historical schemas use PyCrate. Release 19 is the default and supports asn1c comparison. [Multirelease fixtures](../generator/reference/README.md)

For a Release 11 UE, pass `rrc_release='r11'` to `encode_value`, `decode_value`, `wrap_payload`, `wrap_file`, or `wrap_block`. Use the [R11 inputs](../generator/reference/r11/README.md) for connection and bearer setup.

Pass `rrc_release='r14'` to `encode_value`, `decode_value`, `wrap_payload`, `wrap_file` or `wrap_block` for Release 14 compatibility. The encoder checks the final value after overrides and records the historical schema and meaningful bit length in `rrc_release_audit`. Broadcast wrapping verifies the complete source block before segmentation. [Release 14 examples](../generator/reference/r14/README.md)

For the [Release 19 HSPA setup](../generator/reference/r19/README.md), pass `rrc_release='r19'` to `encode_value` and `wrap_payload` for the connection setup. This selects the schema for the supplied critical extension. Both companion `RadioBearerSetup` messages use the regular R19 message encoder.

Use the [codecs-only build](build.md#build-options) for both encoders. From the source root, start Python with the codec modules on its import path.

```powershell
$env:PYTHONPATH = "src"
python
```

```sh
PYTHONPATH=src python3
```

Prepare the schema modules and native codec with `python build.py --codecs-only` in the same Python environment. Install `requirements.txt` first. The example below uses both encoders.

At the Python prompt or in a script using that environment:

```python
from asn1_value import decode_value, encode_value
from generator_pkg.formats import render

value = "blocks NumberOfTransportBlocks ::= large : 512"
payload, meta = encode_value(value, engine="compare")
assert payload == bytes.fromhex("fdc0")
assert (meta["bits"], meta["padding_bits"], meta["match"]) == (11, 5, True)

assignment = decode_value(payload, meta["type"], module=meta["module"])
assert encode_value(assignment, engine="compare")[0] == payload
print(render(payload, meta["bits"], name="blocks")["c"])
```

| Function | Inputs and result |
| --- | --- |
| `encode_value(text, type_name=None, module=None, engine="pycrate", ...)` | Pass one ASN.1 assignment as a string, or a bare value with `type_name`. Returns `(bytes, dict)`. Supply `module` to resolve ambiguous type names. |
| `decode_value(data, type_name, module=None)` | Pass raw UPER `bytes` and the exact ASN.1 type. Returns a module-qualified ASN.1 assignment string with a final newline. Checks trailing data and canonical re-encoding, including padding. |
| `render(data, bits, name="message")` | Pass encoded bytes, their meaningful bit count and a C/Python identifier. Returns a dictionary of strings keyed by `hex`, `c`, `char`, `python-list` and `python-bytes`. |

The encoder metadata always includes `module`, `type`, `encoding`, `engine`, `bits`, `bytes`, `padding_bits` and `hex`. With `engine="compare"`, success adds `match=True`. `pycrate` supports concrete types from the compiled R19 schema. `asn1c` selects native encoding for types in the C bridge catalog. `compare` requires both outputs to agree. All modes use PyCrate for ASN.1 text parsing.

For applicable values, `encode_value` also accepts `imsi` as a digit string and keyword arguments `srnc_identity`, `s_rnti`, `u_rnti`, `c_rnti`, `address_u_rnti`, `transaction_id`, `rrc_release`, `dpch_offset_chips` and `cell_identity`. The [command guide](../generator/README.md) describes which fields each message and release permits.

Invalid types, engine names, mismatched declarations or encoder disagreements can raise `ValueError`. Malformed ASN.1, constraint failures and malformed UPER can also raise exceptions from the PyCrate runtime. In a service, serialize in-process codec calls or run them in separate worker processes. Type resolution resets and reuses mutable schema objects.

## Process API

Applications can also invoke the portable executable directly. This Python example runs from the installed `generator` directory and uses only the standard library on the caller side. It lets the CLI encode and validate the value, checks its exit status and reads the metadata and binary from files.

```python
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

exe = Path("generator.exe" if os.name == "nt" else "generator").resolve()
with TemporaryDirectory() as temp:
    folder = Path(temp)
    source = folder / "blocks.asn1"
    source.write_text("blocks NumberOfTransportBlocks ::= large : 512", encoding="utf-8")
    subprocess.run(
        [str(exe), "encode", str(source), "--out-dir", str(folder), "--format", "raw"],
        check=True, capture_output=True,
    )
    payload = (folder / "blocks.bin").read_bytes()
    meta = json.loads((folder / "blocks.json").read_text(encoding="utf-8"))
    assert payload.hex() == meta["hex"] == "fdc0"
```

On failure, `subprocess.run(..., check=True)` raises `CalledProcessError`. Inspect its captured `stderr` and exit code. For catalog queries, `list --json` prints a JSON array. The `sha256` and `pdu_sha256` fields identify the encoded bytes and replace the old `hex` and `pdu_hex` fields. Pass the corresponding `path` or `pdu_path` to `encode --format hex` to produce hex. A successful `validate <file>` prints a JSON object. For encoded bytes on stdout, use `encode <file> --format raw` without `-o` or `--out-dir` and capture stdout in binary mode.

## SIB5 round trip

Run this example from a prepared source checkout with `src` on the Python import path. It reads the [SIB5 input](../generator/examples/r19/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5--codec-sib5.asn1), then checks the PyCrate round trip.

```python
from pathlib import Path
from asn1_value import decode_value, encode_value

source = Path("generator/examples/r19/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5--codec-sib5.asn1")
payload, meta = encode_value(source.read_text(encoding="utf-8"), type_name="SysInfoType5")
decoded = decode_value(payload, meta["type"], module=meta["module"])
recovered, recovered_meta = encode_value(decoded)
assert recovered == payload and recovered_meta["bits"] == meta["bits"]
print(payload.hex(), meta["bits"])
print(decoded)
```

The supplied fixture encodes to **398 meaningful bits in 50 bytes**.
