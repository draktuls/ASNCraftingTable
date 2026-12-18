# ASN Crafting Table 1.0.0

Encode UMTS ASN.1 message values into UPER bytes and wrap or unwrap channel and internode containers. The RRC generator supports the pinned Release '99, 11, 14 and 19 schemas, with asn1c comparison for supported Release 19 types. The CLI also supports network signalling. The separate two-session browser workbench uses PyCrate for LTE R11/R18, NB-IoT R13/R18 and 5G NR R15/R18. Workbench examples are packaged under `examples/{r11/lte,r13/nb-iot,r15/nr}` and `examples/r18/{lte,nb-iot,nr}`.

## Start here

[Release 11 FDD downlink setup profiles](reference/r11/dl-ccch/hspa/variants/README.md) cover FACH, DCH and HS-DSCH with per-SRB mappings and an encoding example.

The RRC corpus includes minimal, normal, and extreme examples for every active message in each supported release. Browse editable channel and internode PDUs with `./generator list --release r19 --kind container --profile normal`. [RRC corpus guide](reference/README.md)

Use `./generator list --protocol all --profile normal` to browse the network signalling PDUs. The CLI encodes RANAP, NBAP, RNSAP, HNBAP and RUA as APER and MAP over TCAP as BER. [Network signalling corpus guide](reference/network/README.md)

Extract the Windows or Linux portable ZIP and open a shell in the included `asn-crafting-table-<platform>/` directory. Run `./ASN-Crafting-Table.exe` on Windows or `./ASN-Crafting-Table` on Linux to open the local workbench. Keep `examples/` and `reference/` beside the executables. The index stores checksums and bit lengths. Generate bytes from any example with `./generator encode <path> --format raw -o message.bin`. After a source build, use `build/portable-releases/asn-crafting-table-<platform>/`. Releases include their runtime and run without a Python installation or PATH changes.

The workbench defaults to `127.0.0.1:8765`. For example, run `./ASN-Crafting-Table.exe --host 192.168.1.20 --port 8080` on Windows or `./ASN-Crafting-Table --ip 192.168.1.20 --port 8080` on Linux. Replace the address with one assigned to your computer. Use `--port 0` for an available port and `--no-browser` to skip opening a browser. Non-loopback bindings allow network clients to connect. The workbench has no authentication, so use a trusted network only.

Every command in this guide runs from that directory in PowerShell or a Linux shell. PowerShell resolves the `.exe` suffix when you run `./generator`. Use quotation marks around paths containing spaces.

```text
./generator --help
./generator --version
./generator encode ./examples/r19/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5.asn1 --out-dir ./output/sib5 --name sib5
```

Open `output/sib5`. It contains the same encoded buffer in every requested representation. The command compares both UPER encoders by default; its metadata contains `"match": true` on success. An error returns a nonzero exit code.

## Commands and files

| Command | Purpose |
| --- | --- |
| `generator --help` | List commands for encoding, decoding, validation, message wrapping and channel recipes |
| `generator bcch` | Wrap one information block in one or more BCCH/BCH messages |
| `generator ccch` | Wrap a downlink CCCH payload in `DL-CCCH-Message` |
| `generator dcch` | Wrap a downlink DCCH payload in `DL-DCCH-Message` |
| `generator ul-dcch` | Wrap an uplink DCCH payload in `UL-DCCH-Message` |

| Directory or file | Contents |
| --- | --- |
| [`examples/`](examples/) | Editable ASN.1 payloads and complete PDUs |
| [`reference/`](reference/README.md) | Guides, schedules and checksum indexes |
| `reference/catalog.json` | Example paths, types, profiles, bit lengths, SHA-256 digests and provenance |
| [RRC reference index](reference/rrc-index.json) | Per-release paths and checksums for payloads and complete PDUs |
| `reference/r19/bcch/schedules/fdd`, `reference/r19/bcch/schedules/tdd` | CSV and JSON acquisition plans for the MIB and scheduling block examples |
| `docs\` | Detailed usage guides |
| `source.zip` | Source code, build scripts, PyCrate and vendored R19 schema/codec inputs |
| [Release ’99 worked procedures](reference/r3/README.md) | Earlier editable payloads, wrapped PDUs, and meaningful bit counts |
| `licenses\`, `MANIFEST.json` | Dependency licenses and release file hashes |

## Encode ASN.1 values and choose a buffer format

The input is a **message value**, not a schema definition. For example, save this as `input.asn1`:

```asn1
blocks NumberOfTransportBlocks ::= large : 512
```

```text
./generator encode ./input.asn1 --out-dir ./output/transport --name transport_blocks
```

For this value both encoders produce hex `fdc0`, with 11 meaningful bits and five final-octet padding bits. A full SIB value follows the same pattern; start by copying an included `.asn1` file and editing its fields.

A value assignment declares its type. A bare value such as `large : 512` needs `--type NumberOfTransportBlocks`. `--module` selects the ASN.1 module if a type name is ambiguous.

```text
./generator encode ./examples/r19/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5.asn1 --format hex
./generator encode ./examples/r19/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5.asn1 --format c --name sib5
./generator encode ./examples/r19/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5.asn1 --format char
./generator encode ./examples/r19/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5.asn1 --format python-list
./generator encode ./examples/r19/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5.asn1 --format python-bytes
./generator encode ./examples/r19/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5.asn1 -o ./sib5.uper --format hex
```

`--format all` is the default and prints every text format. `--out-dir` creates its directory and writes all seven files using the input filename stem:

| Suffix | Representation |
| --- | --- |
| `.bin` | Raw UPER bytes |
| `.hex` | Contiguous hexadecimal buffer |
| `.uint8.h` | C `uint8_t` array, byte length and meaningful bit count |
| `.uchar.h` | C `unsigned char` array, byte length and meaningful bit count |
| `.list.py` | Python list of byte-valued integers |
| `.bytes.py` | Python `b"\x00..."` byte string |
| `.json` | Type, hex, bit/byte lengths, padding and encoder-comparison result |

The C arrays contain no extra NUL terminator. `--name sib5` names the array `sib5` and the metadata constants `sib5_len` and `sib5_bits`; the default name is `message`.

For binary files, use `-o` or `--out-dir`. `--format raw` emits bytes on stdout when neither is set; a shell's text redirection may change those bytes.

`--engine compare` requires identical output from both projects. `--engine pycrate` and `--engine asn1c` select one UPER encoder. All three modes use PyCrate to parse ASN.1 text; asn1c independently serializes the parsed value. The C codec supports the shipped examples and all active downlink payload types. Other concrete R19 types can use `--engine pycrate`.

### Use an exported buffer

After the quick-start command, include the generated C header:

```c
#include "output/sib5/SysInfoType5.uint8.h"
/* sib5[] contains the bytes; sib5_len and sib5_bits describe their length. */
```

For Python, read the binary or load the exported Python byte string:

```python
from pathlib import Path
import runpy

data = Path("output/sib5/SysInfoType5.bin").read_bytes()
exported = runpy.run_path("output/sib5/SysInfoType5.bytes.py")
assert exported["sib5"] == data
meaningful_bits = exported["sib5_bits"]
```

Preserve meaningful bit counts when passing buffers to another protocol layer. Storage bytes include zero padding in their final octet.

## Decode and validate

Raw UPER does not identify its ASN.1 type. Supply the type of the actual bytes, including the outer container if present:

```text
./generator decode ./output/sib5/SysInfoType5.bin --type SysInfoType5 -o ./output/sib5/decoded.asn1
./generator validate ./examples/r19/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5.asn1
./generator validate --all
```

`validate --all` checks the expected payload and PDU bytes and meaningful bit counts using each example's pinned release schema. For Release 19 it also compares both encoders. Add `--schema-release r14` to validate only that release's RRC examples. Decoding rejects trailing data and noncanonical final padding.

## Select FDD, TDD or mixed examples

```text
./generator list --duplex fdd --profile normal
./generator list --duplex tdd --profile minimal
./generator list --duplex mixed --profile extreme --json
```

Every release uses `examples/<release>/umts/<channel>/<fdd|tdd|mixed>/<type>/<minimal|normal|extreme>/<variant>.asn1` for information blocks and RRC connections. Browse [R3](examples/r3/umts/), [R11](examples/r11/umts/), [R14](examples/r14/umts/) or [R19](examples/r19/umts/). Use `bcch` for standalone SIBs, the MIB and scheduling blocks. Use `dl-ccch` for connection setup and its outer PDU. Schema additions appear from the first supported release that defines them.

```text
./generator list --release r11 --container bcch --duplex mixed --profile normal
./generator encode examples/r3/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5.asn1 --out-dir output/r3
./generator bcch examples/r14/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5.asn1 --out-dir output/r14
```

- **Minimal:** mandatory fields with small values and list lengths; RRC setup retains an explicit channel configuration.
- **Normal:** readable representative values and authored channel recipes. The normal R19 MIB/SB examples use the included all-block acquisition plans.
- **Extreme:** SIBs populate applicable optionals in selected CHOICE/extension paths, vary scalar values from low to high, and keep variable lists at up to eight entries. Setup uses a conservative R3 plan with four SRBs/DCHs; it does not enable every optional feature. Fixed/minimum-size vectors retain the required length. RRC setup has at most four SRBs/DCHs; its TFCS can require 16 combinations.

FDD and TDD are exclusive in some CHOICEs, so `mixed` contains a shared value where possible and paired `*-fdd`/`*-tdd` values otherwise. SIB8/9/10 retain broadcast tags in R3. Later supported schemas use dummy tags. TDD-only payloads retained in the FDD catalog are marked not applicable. These are ASN.1 codec examples, not a complete interoperable cell configuration.

## SIBs, MIB and scheduling blocks into BCCH

Use a block payload as input, and a matching schedule when available:

```text
./generator bcch ./examples/r19/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5.asn1 --schedule ./reference/r19/bcch/schedules/fdd/schedule.json --out-dir ./output/bcch
./generator bcch ./examples/r19/umts/bcch/fdd/MasterInformationBlock/normal/MasterInformationBlock.asn1 --schedule ./reference/r19/bcch/schedules/fdd/schedule.json --out-dir ./output/mib-bcch
```

The normal FDD SIB5 has 398 meaningful bits and becomes two BCCH messages. Every BCH message has **246 meaningful bits in 31 storage bytes**, with two final storage-padding bits. Each segment has its own binary, hex, C/Python, metadata and ASN.1 files. `messages.*` contains combined buffers; `messages.json` records segment order and SFNs. `source.uper` preserves the original block bytes.

Inspect a message and reassemble the original block:

```text
./generator decode ./output/bcch/bcch_000.bin --type BCCH-BCH-Message
./generator bcch-reassemble ./output/bcch/messages.json -o ./output/recovered-sib5.uper
```

For TDD, use the matching `examples/r19/umts/bcch/tdd` and `reference/r19/bcch/schedules/tdd` inputs and pass `--duplex tdd`. BCH2 uses the type `BCCH-BCH2-Message` when decoding. The wrapper selects BCH2 for SB3 or from the supplied schedule.

Raw UPER or hex can also be wrapped. Supply a type if no sibling generator metadata file supplies it:

```text
./generator encode examples/r19/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5.asn1 --format raw -o SysInfoType5.bin
./generator bcch SysInfoType5.bin --type SysInfoType5 --start-sfn 100 --out-dir ./output/bcch-raw
```

Without a schedule, `--start-sfn` creates a demonstration timeline. The schedule describes the normal examples; changes that alter segment counts require a schedule update. Some extreme examples exceed the 16-segment limit and are rejected. See [BCCH.txt](docs/BCCH.txt) for bit capacities, explicit SFNs and reassembly rules.

Find the MIB and scheduling block values under `reference/r19/bcch/schedules` and the CSV and JSON acquisition plans under `reference/r19/bcch/schedules`. One radio frame is 10 ms. [Scheduling guide](docs/SCHEDULING.txt)

## Downlink CCCH and DCCH

Wrap the **inner** message. The program selects the correct ASN.1 message CHOICE and removes the inner encoding's final padding before inserting it.

```text
./generator ccch ./examples/r3/umts/dl-ccch/fdd/RRCConnectionSetup/normal/r3-authored.asn1 --out-dir ./output/ccch
./generator dcch ./examples/r19/umts/dl-dcch/fdd/RadioBearerSetup/normal/tutorial-rb5.asn1 --out-dir ./output/dcch
```

Outputs are named `DL-CCCH-Message.*` and `DL-DCCH-Message.*`. They include every buffer representation and the wrapped `.asn1` value. The wrappers support five active CCCH choices and 31 active DCCH choices. Wrong-channel inputs, reserved choices and already wrapped inputs are rejected.

Recover the inner message in all formats:

```text
./generator downlink-unwrap ./output/ccch/DL-CCCH-Message.bin --channel ccch --out-dir ./output/recovered-setup
./generator downlink-unwrap ./output/dcch/DL-DCCH-Message.bin --channel dcch --out-dir ./output/recovered-bearer
```

To wrap raw payload bytes, use `--type RRCConnectionSetup` or `--type RadioBearerSetup`. `.hex` input is recognized automatically; `--input-format hex` selects it explicitly. An optional `--bits` must match the decoded value.

These are variable-length RRC logical-channel PDUs. RLC segmentation, MAC headers, PHY processing and ciphering belong to the transmitting stack. `integrityCheckInfo` is absent by default. Optional integrity CLI fields serialize a caller-supplied MAC; they do not calculate or verify authentication. See [DOWNLINK.txt](docs/DOWNLINK.txt) for those fields and ready-made bundles.

### Set the UE IMSI

Pass `--imsi` to personalize the initial UE identity without editing a template:

```text
./generator ccch ./examples/r3/umts/dl-ccch/fdd/RRCConnectionSetup/normal/r3-authored.asn1 --imsi 001010123456789 --out-dir ./output/ccch-imsi
./generator encode ./examples/r3/umts/dl-ccch/fdd/RRCConnectionSetup/normal/r3-authored.asn1 --imsi 001010123456789 --out-dir ./output/setup-imsi
./generator encode ./examples/r3/umts/dl-ccch/fdd/DL-CCCH-Message/normal/RRCConnectionSetup--r3-authored.asn1 --imsi 001010123456789 --out-dir ./output/existing-ccch-imsi
```

The first command produces the complete CCCH PDU; the second produces a raw RRCConnectionSetup payload. The third edits the identity inside an existing ASN.1 CCCH container. Use your subscriber's digits in place of the example value. Leading zeros are preserved; pass plain decimal digits, without a `0x` prefix, spaces or separators.

The argument accepts **6..15 ASCII decimal digits**: six is the supplied R19 ASN.1 minimum, and fifteen is the IMSI maximum in [TS 23.003, section 2](https://www.etsi.org/deliver/etsi_ts/123000_123099/123003/14.07.00_60/ts_123003v140700p.pdf). The wider ASN.1 size range remains available through hand-authored codec stress values; this CLI option validates IMSI lengths.

`--imsi` selects `initialUE-Identity imsi`, replacing a prior IMSI or another selected initial-identity alternative, such as TMSI. It applies to RRCConnectionSetup and RRCConnectionReject. For the HSPA connection setup, also select `--rrc-release r19`. JSON output records the requested `imsi` and affected `imsi_fields` paths.

The CCCH wrapper accepts the override with ASN.1, binary or hex payload input:

```text
./generator encode examples/r3/umts/dl-ccch/fdd/RRCConnectionSetup/normal/r3-authored.asn1 --format raw -o RRCConnectionSetup.bin
./generator ccch RRCConnectionSetup.bin --type RRCConnectionSetup --imsi 001010123456789 --out-dir ./output/ccch-raw-imsi
```

For raw inputs, `--bits` describes the original payload. Lengths are recalculated after the identity change, and both encoders compare the updated bytes. Extracting the result recovers the personalized payload. Wrapper metadata retains the original payload hex/bit count as `source_payload_hex`/`source_payload_bits` and describes the personalized payload in `payload_hex`/`payload_bits`.

Use the same initial identity that the UE used in RRCConnectionRequest. If that request used a temporary identity, keep its original identity choice when replying. Cell/URA update and CCCH release messages use U-RNTI rather than InitialUE-Identity; supplying `--imsi` for these messages is rejected. BCCH/DCCH wrappers have no `--imsi` option.

### Set SRNC, RNTIs and transaction ID

For SRNC `1`, S-RNTI `1`, transaction ID `0` and an allocated C-RNTI of `1`:

```text
./generator ccch ./examples/r3/umts/dl-ccch/fdd/RRCConnectionSetup/normal/r3-authored.asn1 --srnc-identity 1 --s-rnti 1 --c-rnti 1 --transaction-id 0 --out-dir ./output/ccch-ids
./generator encode ./examples/r3/umts/dl-ccch/fdd/RRCConnectionSetup/normal/r3-authored.asn1 --srnc-identity 1 --s-rnti 1 --c-rnti 1 --transaction-id 0 --out-dir ./output/setup-ids
```

Combine these with `--imsi` when personalizing the initial identity too. The same flags work with `add-srb` and, where the fields exist, the DCCH wrapper. They accept decimal or `0x` hexadecimal values and reject values outside their bit widths.

| Argument | Field | Range |
| --- | --- | --- |
| `--srnc-identity` / `--srnc-id` | SRNC part of `new-U-RNTI` | 0..4095 (12 bits) |
| `--s-rnti` | S-RNTI part of `new-U-RNTI` | 0..1048575 (20 bits) |
| `--u-rnti` | Complete `new-U-RNTI`, alternative to the two components | 0..4294967295 (32 bits) |
| `--c-rnti` | `new-c-RNTI` / `new-C-RNTI`; adds an absent optional leaf IE | 0..65535 (16 bits) |
| `--address-u-rnti` | Current addressing `u-RNTI`, independently of any new allocation | 0..4294967295 (32 bits) |
| `--transaction-id` / `--rrc-transaction-id` | `rrc-TransactionIdentifier` | 0..3 |

`U-RNTI = (SRNC << 20) | S-RNTI`, so SRNC `1` and S-RNTI `1` mean U-RNTI **`0x00100001`**, not integer `1`. Use either `--u-rnti` or its components; combining them is rejected. A component used alone preserves the other existing component. Creating an absent optional `new-U-RNTI` requires both components or a complete value.

The normal setup template already contains SRNC `1` and S-RNTI `1`; its C-RNTI is now `1` and its transaction ID is `0`. OpenBTS normally allocates the same UE number for S-RNTI and C-RNTI, so check the allocated C-RNTI in the live UE context. Setting bytes does not allocate that context or transaction in the network. An unspecified UE rejection does not establish which field caused it.

JSON metadata reports `rnti_values`, `rnti_fields` and `transaction_id`. All source files remain intact. See [RNTI.txt](docs/RNTI.txt) for current/new identity distinctions, raw inputs, OpenBTS configuration checks and rejection troubleshooting.

### Setup release selection

Use `--rrc-release r11` with the [R11 FDD HSPA examples](reference/r11/README.md) for a UE capped at Release 11. The guide covers encoding, validation, decoding, and the scheduled SIB5 and MIB.

For Release 14, pass `--rrc-release r14` to `encode`, `validate`, `decode`, or a channel wrapper. The [R14 guide](reference/r14/README.md) includes connection setup, radio bearer setup and SIB5 commands. The codec checks each selected ASN.1 value and its UPER against the pinned Release 14 schema.

The default setup profile validates the original R3 structure against TS 25.331 V3.21.0. Its `rrc_release_audit` records the historical wire match. Select `--rrc-release r19` when encoding or wrapping the [FDD HSPA configuration](reference/r19/README.md). That profile carries the authored critical extension in the V19.0.1 schema.

```text
./generator ccch ./examples/r3/umts/dl-ccch/fdd/RRCConnectionSetup/normal/r3-authored.asn1 --rrc-release r3 --imsi 001010123456789 --srnc-identity 1 --s-rnti 1 --c-rnti 1 --transaction-id 0 --dpch-offset-chips 0 --out-dir ./output/r3
```

Use your actual IMSI and allocated identities. All authored setups now default to SRNC/S-RNTI/C-RNTI `1` and transaction `0`. FDD timing is explicit. The extreme setup adds four SRBs/DCHs but omits later extensions and feature groups requiring an unprovided capability or procedure context. Its old DL rate-matching restriction was ASN.1-encodable but prohibited by the R99 UE action; it is now removed and rejected.

The basic `utran-DRX-CycleLengthCoeff` is mandatory R3 data and remains present. The logged R7 DTX/DRX getter messages alone do not show that R7 fields were received; the latest excerpt reports DPCH/RL success. A base R3 setup has no per-RL cell-id, so `--cell-identity` is rejected; check the broadcast SIB3/camped-cell context instead of inserting an R4 extension.

Read [R3-SETUP.txt](docs/R3-SETUP.txt), `build/generated/docs/R3-AUDIT.json`, and `build/generated/docs/R3-FIELDS.csv` for presence rules, exact wire checks and limitations. Local checks do not establish live UE/RF interoperability.

## Add an RLC bearer or signalling channel

Add SRB4 to an existing r3 setup, then wrap it in CCCH:

```text
./generator add-srb ./examples/r3/umts/dl-ccch/fdd/RRCConnectionSetup/normal/r3-authored.asn1 --id 4 --transport 1 --mode am -o ./setup-four-srbs.asn1
./generator ccch ./setup-four-srbs.asn1 --out-dir ./output/setup-four-srbs
```

Add `--imsi 001010123456789` to `add-srb` to also set the identity in its output ASN.1 setup recipe.

For application data after connection establishment, generate RadioBearerSetup and wrap it in DCCH:

```text
./generator data-bearer --id 5 --logical-id 5 --transport 1 --mode am -o ./rb5.asn1
./generator dcch ./rb5.asn1 --out-dir ./output/rb5
```

Choose `--mode um` or `--mode tm` for other data RLC modes; use `--duplex tdd` for TDD recipes. Helpers reuse an existing DCH. Bearer IDs, logical-channel IDs and transport IDs are separate namespaces. A new physical/transport allocation needs additional configuration. See [CHANNELS.txt](docs/CHANNELS.txt) for the complete RLC/MAC/transport/PHY editing tutorial.

## Help and common errors

```text
./generator encode --help
./generator bcch --help
./generator ccch --help
./generator dcch --help
./generator downlink-unwrap --help
```

| Symptom | What to check |
| --- | --- |
| Executable is not recognized | Open a shell in the extracted `asn-crafting-table-<platform>/` release directory and run `./generator`. |
| Bare value needs a type | Add `--type`, or include a typed ASN.1 value assignment. |
| Unknown or unsupported C codec type | Check the ASN.1 type name. For another concrete R19 type, choose `--engine pycrate`. |
| Wrong-channel payload | Use BCCH for information blocks, CCCH for RRCConnectionSetup, and DCCH for RadioBearerSetup. |
| Raw input will not decode | Check type, container, exact byte length and padding; supply raw UPER rather than a C array or hex text unless hex input is selected. |
| Schedule segment count changed | Recalculate the MIB/SB scheduling information for the edited payload. |
| More than 16 BCCH segments required | Reduce the information-block contents; some extreme vectors are intentionally too large for broadcast. |
| Catalog validation says an example changed | Keep editable copies outside `examples` so shipped reference files remain available. Validate the edited copy directly. |

## Source rebuild and validation records

Extract `source.zip` into a separate build directory and consult `docs/build.md` for platform prerequisites. From the extracted source root, install `requirements.txt` in your Python environment and run `python build.py`. See the build guide for system tools and options.

The shared build compiles the codecs and packages the shipped examples and offline workbench. Add --validate to run the regression tests. For the Python API or native codecs, add `--codecs-only`. The extracted source includes `docs/api.md` with Python and subprocess examples.

See `build/generated/docs/VALIDATION.json`, `build/generated/docs/BCCH-VALIDATION.json` and `build/generated/docs/DOWNLINK-VALIDATION.json` for recorded checks. The last includes all 36 active downlink choices. Matching encoders and ASN.1 constraints do not establish all state-dependent presence rules or UE/PHY interoperability.
