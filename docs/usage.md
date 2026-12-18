# Using ASN Crafting Table

ASN Crafting Table has a multistandard live workbench and a UMTS-specific `generator` CLI. The live workbench encodes and decodes UMTS, LTE, NB-IoT and 5G NR values with PyCrate. Its two sessions have independent Standard and Release selectors. UMTS offers R3/R11/R14/R19 (default R19), LTE offers R11 and R18 (default R18), NB-IoT offers R13 and R18 (default R18), and NR offers R15 and R18 (default R18). The `generator` CLI, channel wrappers, packaged example CLI and native asn1c comparison remain UMTS-specific. `generator encode` compares PyCrate and asn1c by default for supported R19 types.

## Use the multistandard live workbench

Start `ASN-Crafting-Table` as described below. In either session choose a Standard and Release, then enter an ASN.1 assignment or select a type and enter its value. Type search and examples follow that session's schema. LTE Release 11, NB-IoT Release 13 and NR Release 15 examples are under `examples/r11/lte`, `examples/r13/nb-iot` and `examples/r15/nr`. Release 18 examples are under `examples/r18/lte`, `examples/r18/nb-iot` and `examples/r18/nr`, in addition to UMTS examples. Automatic field differences are available when both sessions use the same schema, module and type.

## Install the portable release

Use the ZIP for your platform. Each includes the runtime and runs without a Python installation. [Build a portable release](build.md#prerequisites)

**Windows x64, in PowerShell**

```powershell
Expand-Archive -LiteralPath ./asn-crafting-table-windows-x64.zip -DestinationPath ./asn-crafting-table
cd ./asn-crafting-table/asn-crafting-table-windows-x64
./ASN-Crafting-Table.exe
```

**Linux x64, in a shell**

```sh
unzip asn-crafting-table-linux-x64.zip -d asn-crafting-table
cd ./asn-crafting-table/asn-crafting-table-linux-x64
./ASN-Crafting-Table
```

### Workbench address and port

The workbench defaults to `127.0.0.1:8765`. Use `--host` or `--ip` with an IPv4 or IPv6 address assigned to the computer, and `--port` to choose a port. Use `--port 0` to select an available port. Add `--no-browser` to print the URL without opening a browser.

```powershell
./ASN-Crafting-Table.exe --host 192.168.1.20 --port 8080
```

```sh
./ASN-Crafting-Table --ip 192.168.1.20 --port 0 --no-browser
```

A non-loopback bind makes the workbench reachable by other clients. It has no authentication. Use a trusted network only. If you bind to `0.0.0.0`, open the computer's actual network address in the browser.

The commands below work in both shells. The extracted release folder contains `generator.exe` (Windows) or `generator` (Linux), and `ASN-Crafting-Table.exe` (Windows) or `ASN-Crafting-Table` (Linux), plus matching `reference/catalog.json`, `examples/`, and `reference/` beside them. Run `./generator --version` to verify the CLI. After a source build, run CLI commands from `build/portable-releases/asn-crafting-table-<platform>/`.

## Encode and decode your first value

The shipped input declares one ASN.1 value and its type.

```text
./generator encode examples/r19/umts/codec/common/NumberOfTransportBlocks/normal/large.asn1 --out-dir output/blocks --format hex
./generator decode output/blocks/transport-blocks.bin --type NumberOfTransportBlocks
```

The encoder prints **`fdc0`**. The output metadata in `output/blocks/transport-blocks.json` records `"bits": 11`, `"bytes": 2`, `"padding_bits": 5` and `"match": true`. The decoder prints an ASN.1 assignment containing `large : 512`. Raw UPER carries no type name, so pass the type of the encoded value to `decode`.

| To get | Encode option |
| --- | --- |
| A binary file for another program | `-o blocks.uper --format raw` |
| Hex or source code on stdout | `--format hex`, `c`, `char`, `python-list` or `python-bytes` |
| All seven output files | `--out-dir output/blocks` writes binary, hex, two C headers, two Python forms and JSON |
| A specific C or Python variable name | `--name blocks` sets the symbol. Filenames use the input stem. |

Use `-o` to save binary data directly. Include the meaningful bit count when passing a non-byte-aligned buffer to another protocol layer.

## Work with a message from the catalog

Copy `examples/r19/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5.asn1` to `my-sib5.asn1` in the current directory.

```text
./generator list --duplex fdd --profile normal
./generator validate my-sib5.asn1
./generator encode my-sib5.asn1 --name sib5 --format hex --out-dir output/sib5
./generator decode output/sib5/my-sib5.bin --type SysInfoType5 -o output/sib5/decoded.asn1
```

Edit your copy and repeat validation and encoding. A bare value needs `--type`. A qualified assignment such as `value InformationElements.SysInfoType5 ::= { ... }` supplies both type and module. The catalog includes FDD, TDD and mixed sets with minimal, normal and extreme profiles. Use `list --json` for machine-readable paths, or `validate --all` to compare the complete shipped catalog against its reference vectors.

Use `list --release r11 --container dl-dcch --duplex tdd --profile normal` to browse connected-mode examples. Add `--type MeasurementControl` to select a payload. Use `list --release r19 --kind container --profile normal` to find complete ASN.1 PDUs and pass their paths directly to `encode`. The generator infers the pinned ASN.1 schema from the release directory in `examples/`. For a copied value or raw UPER, pass `--schema-release`. [RRC corpus guide](../generator/reference/README.md)

Use `list --protocol all --profile normal` to browse network signalling examples. Pass the listed path to `encode` or `validate`. For a copied value or raw bytes, add `--protocol` with the protocol name. [Network signalling corpus guide](../generator/reference/network/README.md)

## Wrap or recover a payload

These examples use the shipped normal FDD schedule and payloads.

```text
./generator bcch ./examples/r19/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5.asn1 --schedule ./reference/r19/bcch/schedules/fdd/schedule.json --out-dir ./output/bcch
./generator bcch-reassemble ./output/bcch/messages.json -o ./output/recovered-sib5.uper

./generator ccch ./examples/r3/umts/dl-ccch/fdd/RRCConnectionSetup/normal/r3-authored.asn1 --out-dir ./output/ccch
./generator downlink-unwrap ./output/ccch/DL-CCCH-Message.bin --channel ccch --out-dir ./output/setup

./generator dcch ./examples/r19/umts/dl-dcch/fdd/RadioBearerSetup/normal/tutorial-rb5.asn1 --out-dir ./output/dcch
./generator downlink-unwrap ./output/dcch/DL-DCCH-Message.bin --channel dcch --out-dir ./output/bearer
```

The normal SIB5 produces two BCCH messages of 246 meaningful bits each. Keep the per-message files with `messages.json` for reassembly. CCCH and DCCH produce variable-length RRC PDUs.

### High-speed channels by UE release

For a UE capped at Release 11, use the [R11 setup, traffic bearers and broadcast commands](../generator/reference/r11/README.md). The initial setup has its own R11 input file.

For a Release 14 UE, use the [Release 14 HSPA commands and bearer messages](../generator/reference/r14/README.md). Select `--rrc-release r14` to check against TS 25.331 V14.5.0.

For enhanced downlink access on CCCH, the [common HS-DSCH broadcast example](../generator/reference/r19/README.md#broadcast-sib5-with-common-hs-dsch) includes SIB5, its matching MIB and a schedule for generating BCCH segments.

The [FDD HSPA configuration](../generator/reference/r19/README.md) includes an initial connection setup with uplink E-DCH and downlink HS-DSCH, a packet-switched bearer setup for UM and AM traffic, and a circuit-switched bearer setup for TM traffic. To encode the three channel PDUs from the portable directory, run

```text
./generator ccch ./examples/r19/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r12.asn1 --rrc-release r19 --out-dir ./output/hspa-setup
./generator dcch ./examples/r19/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-ps.asn1 --out-dir ./output/hspa-bearers
./generator dcch ./examples/r19/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-cs-tm.asn1 --out-dir ./output/tm-bearer
```

### Messages after connection setup

Use `ccch` for the network's `RRCConnectionSetup`, `dcch` for subsequent network commands, and `ul-dcch` for dedicated messages from the UE. The [Release ’99](../generator/reference/r3/README.md) and [Release 11](../generator/reference/r11/README.md#bearer-reconfiguration-and-nas-transfer) examples include editable ASN.1 payloads and PDUs for bearer reconfiguration and pre-Security Mode NAS transfers. To wrap and extract the UE's setup completion from the portable directory, run

```text
./generator ul-dcch examples/r3/umts/ul-dcch/fdd/RRCConnectionSetupComplete/normal/worked.asn1 --out-dir output/uplink --format hex
./generator unwrap output/uplink/UL-DCCH-Message.bin --channel ul-dcch -o output/recovered-complete.uper --format raw
```

Use `add-srb` to edit signalling bearers in a setup recipe and `data-bearer` to create a RadioBearerSetup value. Run `./generator <command> --help` for options. The [full command guide](../generator/README.md) includes worked bearer examples, identity and transaction overrides, raw and hex input, output formats and error diagnosis.

## Troubleshooting

| Symptom | Next step |
| --- | --- |
| The shell cannot find the executable | Enter the extracted `asn-crafting-table-<platform>/` folder and run `./generator`. On Windows you can also run `./generator.exe`. |
| Linux reports permission denied | Extract with `unzip` to preserve executable permissions. If needed, run `chmod +x generator *_wrapper` from the extracted release folder. |
| `list` cannot open `reference/rrc-index.json` | Extract the entire release into a fresh folder and launch the executable there. |
| A bare value needs a type, or a name is ambiguous | Supply `--type` and, if needed, `--module`. The input file should contain one message value. |
| A type is absent from the C catalog | Use `--engine pycrate` for a concrete R19 type outside the native bridge. |
| Decode reports trailing data or padding | Supply the exact binary file and its outermost type. Unwrap or reassemble first if you want the inner payload. |
| An edited block no longer fits its schedule | Check its segment count against the matching schedule. See the [BCCH guide](../generator/docs/BCCH.txt). |

The [portable user guide](../generator/README.md) covers day-to-day operation. For protocol-specific details, see [scheduling](../generator/docs/SCHEDULING.txt), [downlink](../generator/docs/DOWNLINK.txt), [Release 3 setup](../generator/docs/R3-SETUP.txt) and [transport mapping](../generator/docs/TRANSPORT.txt).
