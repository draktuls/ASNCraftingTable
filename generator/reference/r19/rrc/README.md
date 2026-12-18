# UMTS Release 19 RRC examples

Each of the 86 active air-interface message pairs in the pinned schema has a `minimal`, `normal`, and `extreme` example. The corpus covers 12 logical-channel containers, ten internode message pairs, and four standalone messages. Browse the [editable information blocks](../../../examples/r19/umts/bcch/) and [reference schedules](../bcch/schedules/). [All supported releases](../../README.md) · [3GPP TS 25.331 V19.0.1](https://portal.3gpp.org/desktopmodules/Specifications/SpecificationDetails.aspx?specificationId=1180)

```text
examples/r19/umts/<container>/<category>/<ASN.1 message type>/<profile>/<variant>.asn1
```

`common` groups profiles usable across duplex modes at the message-family level. `fdd` and `tdd` group profiles for a specific serving mode. `mixed` covers paired radio modes and inter-RAT measurements or mobility. Additional mode-specific variants sit under the profile they exercise.

| Profile | Fields and values |
| --- | --- |
| `minimal` | Required fields with a usable CHOICE arm and the smallest applicable lists. |
| `normal` | A representative procedure or a default configuration with a small number of populated optional fields. |
| `extreme` | More applicable fields, larger lists, selected extensions, or representative bounds. CHOICE alternatives have their own variants. Some small messages have the same field set in all profiles. |

## Connected-mode procedure groups

These are messages to explore in the generator once a connection and core-network authentication are in place. Each group links the network-side DL-DCCH command to the corresponding UE-side UL-DCCH message or messages. Timing, transaction identifiers, bearer state, UE capabilities and security state determine applicability. Opaque embedded protocols and sample identifiers are synthetic. Validation covers the ASN.1 values and their UPER encodings. [3GPP TS 25.331, clauses 8 and 10](https://portal.3gpp.org/desktopmodules/Specifications/SpecificationDetails.aspx?specificationId=1180)

| Procedure | Downlink | Uplink |
| --- | --- | --- |
| Access-stratum security | [SecurityModeCommand](../../../examples/r19/umts/dl-dcch/common/SecurityModeCommand/normal/) | [SecurityModeComplete](../../../examples/r19/umts/ul-dcch/common/SecurityModeComplete/normal/), [SecurityModeFailure](../../../examples/r19/umts/ul-dcch/common/SecurityModeFailure/normal/) |
| UE capability | [UECapabilityEnquiry](../../../examples/r19/umts/dl-dcch/common/UECapabilityEnquiry/normal/) | [UECapabilityInformation](../../../examples/r19/umts/ul-dcch/common/UECapabilityInformation/normal/) |
| Measurements | [FDD MeasurementControl](../../../examples/r19/umts/dl-dcch/fdd/MeasurementControl/) | [MeasurementReport](../../../examples/r19/umts/ul-dcch/common/MeasurementReport/), [MeasurementControlFailure](../../../examples/r19/umts/ul-dcch/common/MeasurementControlFailure/) |
| TDD pathloss measurement | [MeasurementControl](../../../examples/r19/umts/dl-dcch/tdd/MeasurementControl/normal/) | [MeasurementReport](../../../examples/r19/umts/ul-dcch/tdd/MeasurementReport/normal/) |
| Bearer counter check | [CounterCheck](../../../examples/r19/umts/dl-dcch/common/CounterCheck/normal/paired.asn1) | [Matching and differing counter responses](../../../examples/r19/umts/ul-dcch/common/CounterCheckResponse/normal/) |
| Radio-link recovery over CCCH | [CellUpdateConfirm-CCCH](../../../examples/r19/umts/dl-ccch/fdd/CellUpdateConfirm-CCCH/normal/radiolink-failure.asn1) | [CellUpdate](../../../examples/r19/umts/ul-ccch/common/CellUpdate/normal/radiolink-failure.asn1) |
| Bearer setup, reconfiguration, and release | [FDD RadioBearerSetup](../../../examples/r19/umts/dl-dcch/fdd/RadioBearerSetup/), [RadioBearerReconfiguration](../../../examples/r19/umts/dl-dcch/fdd/RadioBearerReconfiguration/), [RadioBearerRelease](../../../examples/r19/umts/dl-dcch/fdd/RadioBearerRelease/) | The `Complete` and `Failure` examples in [UL-DCCH](../../../examples/r19/umts/ul-dcch/common/) |
| FDD active set update | [ActiveSetUpdate](../../../examples/r19/umts/dl-dcch/fdd/ActiveSetUpdate/normal/) | [ActiveSetUpdateComplete](../../../examples/r19/umts/ul-dcch/fdd/ActiveSetUpdateComplete/normal/), [ActiveSetUpdateFailure](../../../examples/r19/umts/ul-dcch/fdd/ActiveSetUpdateFailure/normal/) |
| UE diagnostics | [UEInformationRequest](../../../examples/r19/umts/dl-dcch/common/UEInformationRequest/normal/) | [UEInformationResponse](../../../examples/r19/umts/ul-dcch/common/UEInformationResponse/normal/) |
| Connection release | [RRCConnectionRelease](../../../examples/r19/umts/dl-dcch/common/RRCConnectionRelease/normal/) | [RRCConnectionReleaseComplete](../../../examples/r19/umts/ul-dcch/common/RRCConnectionReleaseComplete/normal/) |

Success and failure responses are alternatives. FDD and TDD channel resources, RLC AM/UM/TM setup, release extensions, broadcast segmentation, and nested message choices receive their own representative coverage. The FDD measurement profiles include periodic RSCP and event 1d reports with a shared measurement identity. For a copied HSPA connection setup, pass `--rrc-release r19` when encoding or wrapping it.

In the counter check pair, the matching response omits the optional count list. The differing response reports the one bearer with a different value. [TS 25.331 §8.1.15.3](https://itecspec.com/3gpp/25.331/s/8.1.15.3)

## Use the corpus

Run the commands from `generator/`.

```text
./generator list --release r19 --container dl-dcch --profile normal
./generator list --release r19 --container ul-dcch --type UEInformationResponse --json
./generator list --release r19 --container transparent
./generator validate --all --schema-release r19
```

Use `encode` for the standalone value and the channel name as a command to produce a complete PDU. Pass the channel to `unwrap` to recover the standalone value. The shorter `ccch` and `dcch` commands are aliases for `dl-ccch` and `dl-dcch`. The `bcch-bch` and `bcch-bch2` commands wrap an already structured `SystemInformation` message. Use `bcch` to segment a SIB using its schedule.

```text
./generator ul-ccch examples/r19/umts/ul-ccch/fdd/CellUpdateFDD-r11/normal/default.asn1 --out-dir output/cell-update
./generator unwrap output/cell-update/UL-CCCH-Message.bin --channel ul-ccch --format hex
```

[The reference index](index.json) records each variant path, its payload SHA-256 digest and meaningful bit count, and the same details for the outer PDU when present. Run `python build.py --regenerate-examples` from the source root to regenerate the corpus and indexes. The build compares both encoders, validates extraction, and independently decodes the buffers with the native decoder.
