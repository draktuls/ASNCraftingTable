# Release 11 FDD HSPA

[Choose a downlink setup by SRB, transport channel, and MAC header](dl-ccch/hspa/variants/README.md). The profiles include DCH, HS-DSCH, simultaneous DCH plus HS-DSCH, and CELL_FACH.

Use these inputs for a UE whose highest supported release is 11. Both the initial connection setup and the two traffic bearer setups use explicit `r11` critical extensions. The codec checks the complete selected ASN.1 value and its UPER bytes and meaningful bit count against the pinned historical schema. Later branches and fields fail validation before the CLI writes output. [3GPP TS 25.331 V11.18.0](https://www.etsi.org/deliver/etsi_ts/125300_125399/125331/11.18.00_60/ts_125331v111800p.pdf)

| Editable message | Allocation | Channel PDU |
| --- | --- | --- |
| [RRCConnectionSetup](../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11.asn1) | Four SRBs with uplink E-DCH, downlink HS-DSCH and dedicated DCH mappings | [DL-CCCH, 1,365 bits](../../examples/r11/umts/dl-ccch/fdd/DL-CCCH-Message/normal/RRCConnectionSetup--hspa-r11.asn1) |
| [Packet-switched RadioBearerSetup](../../examples/r11/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-ps.asn1) | RB5 in UM and RB6 in AM, using E-DCH and HS-DSCH | [DL-DCCH, 379 bits](../../examples/r11/umts/dl-dcch/fdd/DL-DCCH-Message/normal/RadioBearerSetup--hspa-ps.asn1) |
| [Circuit-switched RadioBearerSetup](../../examples/r11/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-cs-tm.asn1) | RB7 in TM on bidirectional DCH 2 | [DL-DCCH, 388 bits](../../examples/r11/umts/dl-dcch/fdd/DL-DCCH-Message/normal/RadioBearerSetup--hspa-cs-tm.asn1) |

From the portable `generator/` directory, run these commands in PowerShell or a Linux shell. Set the initial identity to the one in the UE's connection request and use the identifiers and resources allocated by the cell.

```text
./generator ccch examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11.asn1 --rrc-release r11 --imsi 001010123456789 --srnc-identity 1 --s-rnti 1 --c-rnti 1 --transaction-id 0 --dpch-offset-chips 0 --out-dir output/r11-setup
./generator dcch examples/r11/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-ps.asn1 --rrc-release r11 --out-dir output/r11-ps
./generator dcch examples/r11/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-cs-tm.asn1 --rrc-release r11 --out-dir output/r11-cs
./generator decode ./output/r11-setup/DL-CCCH-Message.bin --type DL-CCCH-Message --rrc-release r11
```

The [common HS-DSCH SIB5](../../examples/r11/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5--hspa-r11.asn1) and [companion MIB](../../examples/r11/umts/bcch/fdd/MasterInformationBlock/normal/MasterInformationBlock--hspa-r11.asn1) encode identically under Release 11. For cells using this common-channel configuration, generate the scheduled BCCH segments with

```text
./generator bcch examples/r11/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5--hspa-r11.asn1 --rrc-release r11 --schedule reference/r19/bcch/hspa/schedule.json --out-dir output/r11-sib5
./generator bcch examples/r11/umts/bcch/fdd/MasterInformationBlock/normal/MasterInformationBlock--hspa-r11.asn1 --rrc-release r11 --schedule reference/r19/bcch/hspa/schedule.json --out-dir output/r11-mib
```

Use `validate <input> --rrc-release r11` after editing a message. The selector checks the authored branch, so point it at the setup in this directory. The packaged examples cover codec compatibility. UE acceptance depends on the supported radio features and matching cell configuration.

## Bearer reconfiguration and NAS transfer

| Editable message | Example values | Channel PDU |
| --- | --- | --- |
| [RadioBearerReconfiguration](../../examples/r11/umts/dl-dcch/common/RadioBearerReconfiguration/normal/procedure.asn1) | Explicit `r11` branch. Changes the uplink MAC priority of the HSPA example’s existing RB5 from 5 to 4, with both its E-DCH/HS-DSCH and RACH/FACH mappings. | [DL-DCCH](../../examples/r11/umts/dl-dcch/common/DL-DCCH-Message/normal/RadioBearerReconfiguration--procedure.asn1) |
| [InitialDirectTransfer](../../examples/r11/umts/ul-dcch/common/InitialDirectTransfer/normal/procedure.asn1) | GMM Attach Request on the PS domain. | [UL-DCCH](../../examples/r11/umts/ul-dcch/common/UL-DCCH-Message/normal/InitialDirectTransfer--procedure.asn1) |
| [DownlinkDirectTransfer](../../examples/r11/umts/dl-dcch/common/DownlinkDirectTransfer/normal/authentication.asn1) | GMM Authentication and Ciphering Request before Security Mode. | [DL-DCCH](../../examples/r11/umts/dl-dcch/common/DL-DCCH-Message/normal/DownlinkDirectTransfer--authentication.asn1) |
| [UplinkDirectTransfer](../../examples/r11/umts/ul-dcch/common/UplinkDirectTransfer/normal/authentication.asn1) | GMM Authentication and Ciphering Response with the same A&C reference. | [UL-DCCH](../../examples/r11/umts/ul-dcch/common/UL-DCCH-Message/normal/UplinkDirectTransfer--authentication.asn1) |

The Direct Transfer values use fields common to Release ’99 and Release 11 and encode identically in both releases. Their PDUs omit RRC integrity fields. The NAS authentication values are synthetic. The separate bearer reconfiguration PDU uses test MAC `21314151` and sequence number `0`. The [index](rrc/index.json) contains the payload and PDU paths, meaningful bit lengths, and SHA-256 digests.

```text
./generator dcch examples/r11/umts/dl-dcch/common/RadioBearerReconfiguration/normal/procedure.asn1 --rrc-release r11 --integrity-mac 21314151 --integrity-sequence 0 --out-dir output/r11-reconfiguration
./generator dcch examples/r11/umts/dl-dcch/common/DownlinkDirectTransfer/normal/authentication.asn1 --rrc-release r11 --out-dir output/r11-auth-request
./generator ul-dcch examples/r11/umts/ul-dcch/common/UplinkDirectTransfer/normal/authentication.asn1 --rrc-release r11 --out-dir output/r11-auth-response
```

## Bearer reconfiguration response profiles

| Profile | `RadioBearerReconfigurationComplete` | `RadioBearerReconfigurationFailure` |
| --- | --- | --- |
| Minimal | [Acknowledge the RB5 priority change](../../examples/r11/umts/ul-dcch/common/RadioBearerReconfigurationComplete/minimal/procedure-profile.asn1) | [Reject a simultaneous reconfiguration](../../examples/r11/umts/ul-dcch/common/RadioBearerReconfigurationFailure/minimal/procedure-profile.asn1) |
| Normal | [Report TDD timing advance](../../examples/r11/umts/ul-dcch/common/RadioBearerReconfigurationComplete/normal/procedure-profile.asn1) | [Report a missing required IE](../../examples/r11/umts/ul-dcch/common/RadioBearerReconfigurationFailure/normal/procedure-profile.asn1) |
| Full | [Extended TDD timing advance and PS-domain START](../../examples/r11/umts/ul-dcch/common/RadioBearerReconfigurationComplete/extreme/procedure-profile.asn1) | [Report the bearers that could have been reconfigured](../../examples/r11/umts/ul-dcch/common/RadioBearerReconfigurationFailure/extreme/procedure-profile.asn1) |

All six responses use transaction ID `2` from the [supplied FDD command](../../examples/r11/umts/dl-dcch/common/RadioBearerReconfiguration/normal/procedure.asn1). The minimal completion directly acknowledges that command. The minimal failure assumes an incompatible reconfiguration is already in progress. The normal and full completions assume separate synchronous 3.84 Mcps TDD handovers with timing advance enabled. The full completion also assumes an AM RLC PDU size change on a PS bearer. Its timing advance of 80 uses the `v770` non-critical extension. [TS 25.331, §§8.2.2.3–8.2.2.4 and 8.6.6.26](https://www.etsi.org/deliver/etsi_ts/125300_125399/125331/11.16.00_60/ts_125331v111600p.pdf)

The normal failure models a separate command with a protocol error. The full failure assumes RB5, RB6 and RB7 were affected and only RB7 had an unsupported configuration. The optional list identifies RB5 and RB6 as bearers that would have succeeded. [TS 25.331, §§8.2.2.6 and 8.2.2.9–8.2.2.13](https://www.etsi.org/deliver/etsi_ts/125300_125399/125331/11.16.00_60/ts_125331v111600p.pdf)

See the index for the matching UL-DCCH PDU and payload paths. The wrappers use fixed test MACs `778899aa` for completions and `8899aabb` for failures, with sequence number `0`. [Encoding index](rrc/index.json)

## Downlink command profiles

The payload and its DL-DCCH wrapper each have an editable file. The [index](rrc/index.json) records the paths, meaningful bit lengths, and the fixed test MAC for each PDU. The wrapped profiles use sequence number `0`.

| Message | Minimal | Normal | Full |
| --- | --- | --- | --- |
| `SecurityModeCommand` | [Start UIA2 integrity protection](../../examples/r11/umts/dl-dcch/common/SecurityModeCommand/minimal/procedure-profile.asn1) | [Start UIA2 and UEA2 with per-bearer activation times](../../examples/r11/umts/dl-dcch/common/SecurityModeCommand/normal/procedure-profile.asn1) | [Refresh CS security keys with DPCH timing and GSM capability replay](../../examples/r11/umts/dl-dcch/common/SecurityModeCommand/extreme/procedure-profile.asn1) |
| `UECapabilityEnquiry` | [UTRA FDD](../../examples/r11/umts/dl-dcch/common/UECapabilityEnquiry/minimal/procedure-profile.asn1) | [UTRA FDD and GSM](../../examples/r11/umts/dl-dcch/common/UECapabilityEnquiry/normal/procedure-profile.asn1) | [UTRA FDD and TDD, GSM, GERAN Iu, and E-UTRA bands 1 and 3](../../examples/r11/umts/dl-dcch/common/UECapabilityEnquiry/extreme/procedure-profile.asn1) |
| `MeasurementControl` | [Release measurement identity 2](../../examples/r11/umts/dl-dcch/common/MeasurementControl/minimal/procedure-profile.asn1) | [Request one periodic CPICH RSCP report](../../examples/r11/umts/dl-dcch/common/MeasurementControl/normal/procedure-profile.asn1) | [Configure event 1d with cell-individual offsets and reporting for up to three cells](../../examples/r11/umts/dl-dcch/common/MeasurementControl/extreme/procedure-profile.asn1) |

The profiles are independent. `SecurityModeCommand` uses the `r7` branch defined in the Release 11 schema. `UECapabilityEnquiry` uses the `r3` branch with non-critical extensions in the full profile. `MeasurementControl` uses the explicit `r11` branch.

```text
./generator dcch examples/r11/umts/dl-dcch/common/MeasurementControl/extreme/procedure-profile.asn1 --rrc-release r11 --integrity-mac 33445566 --integrity-sequence 0 --out-dir output/r11-measurement-full
```

## Security mode response profiles

| Profile | `SecurityModeComplete` | `SecurityModeFailure` |
| --- | --- | --- |
| Minimal | [Integrity activation for the integrity-only command](../../examples/r11/umts/ul-dcch/common/SecurityModeComplete/minimal/procedure-profile.asn1) | [Invalid initial configuration](../../examples/r11/umts/ul-dcch/common/SecurityModeFailure/minimal/procedure-profile.asn1) |
| Normal | [Integrity and ciphering activation for SRBs 1–4](../../examples/r11/umts/ul-dcch/common/SecurityModeComplete/normal/procedure-profile.asn1) | [Incompatible simultaneous security reconfiguration](../../examples/r11/umts/ul-dcch/common/SecurityModeFailure/normal/procedure-profile.asn1) |
| Full | [Uplink activation times for a CS key refresh](../../examples/r11/umts/ul-dcch/common/SecurityModeComplete/extreme/procedure-profile.asn1) | [Protocol error with a type 1 missing-IE diagnostic](../../examples/r11/umts/ul-dcch/common/SecurityModeFailure/extreme/procedure-profile.asn1) |

The completions match the [minimal](../../examples/r11/umts/dl-dcch/common/SecurityModeCommand/minimal/procedure-profile.asn1), [normal](../../examples/r11/umts/dl-dcch/common/SecurityModeCommand/normal/procedure-profile.asn1), and [full](../../examples/r11/umts/dl-dcch/common/SecurityModeCommand/extreme/procedure-profile.asn1) commands and echo their transaction ID `1`. The responses use fields shared with Release ’99 and encode identically. The failure fixtures represent independent rejection cases. [TS 25.331, §8.1.12](https://www.etsi.org/deliver/etsi_ts/125300_125399/125331/11.16.00_60/ts_125331v111600p.pdf#page=150)

The [index](rrc/index.json) lists the editable payloads, wrapped UL-DCCH PDUs, and UPER bit lengths. The completions use test MAC `55667788` and sequence `0`. The normal and full failures use test MAC `66778899` and sequence `0` for an assumed prior integrity context. The minimal failure omits the integrity field.

```text
./generator ul-dcch examples/r11/umts/ul-dcch/common/SecurityModeComplete/extreme/procedure-profile.asn1 --rrc-release r11 --integrity-mac 55667788 --integrity-sequence 0 --out-dir output/r11-security-mode-complete-full
```

## UE capability information profiles

| Profile | Editable `UECapabilityInformation` | Wrapped UL-DCCH |
| --- | --- | --- |
| Minimal | [UTRA FDD Band I and access-stratum release indicator `rel-11`](../../examples/r11/umts/ul-dcch/common/UECapabilityInformation/minimal/procedure-profile.asn1) | [ASN.1 PDU](../../examples/r11/umts/ul-dcch/common/UL-DCCH-Message/minimal/UECapabilityInformation--procedure-profile.asn1) |
| Normal | [FDD Band I, GSM classmarks, and HS-DSCH category 6](../../examples/r11/umts/ul-dcch/common/UECapabilityInformation/normal/procedure-profile.asn1) | [ASN.1 PDU](../../examples/r11/umts/ul-dcch/common/UL-DCCH-Message/normal/UECapabilityInformation--procedure-profile.asn1) |
| Full | [FDD, 3.84 Mcps TDD, GSM, HSDPA and a structured capability container through `vB50`](../../examples/r11/umts/ul-dcch/common/UECapabilityInformation/extreme/procedure-profile.asn1) | [ASN.1 PDU](../../examples/r11/umts/ul-dcch/common/UL-DCCH-Message/extreme/UECapabilityInformation--procedure-profile.asn1) |

Each reply echoes transaction ID `2` from the enquiry profiles and reports the capabilities of its example UE. The full container includes E-DCH category 6, common E-DCH support and Release 11 common E-RGCH and PRACH fallback fields. The [index](rrc/index.json) lists the paired payload and PDU files. The wrapped PDUs use fixed test MAC `44556677` and sequence number `0`.

```text
./generator ul-dcch examples/r11/umts/ul-dcch/common/UECapabilityInformation/extreme/procedure-profile.asn1 --rrc-release r11 --engine pycrate --integrity-mac 44556677 --integrity-sequence 0 --out-dir output/r11-ue-capability-full
```

## Measurement report profiles

| Profile | Editable `MeasurementReport` | Related `MeasurementControl` | Wrapped UL-DCCH |
| --- | --- | --- | --- |
| Minimal | [Identity 2 with no measured results available for this reporting interval](../../examples/r11/umts/ul-dcch/common/MeasurementReport/minimal/procedure-profile.asn1) | [Later release of identity 2](../../examples/r11/umts/dl-dcch/common/MeasurementControl/minimal/procedure-profile.asn1) | [ASN.1 PDU](../../examples/r11/umts/ul-dcch/common/UL-DCCH-Message/minimal/MeasurementReport--procedure-profile.asn1) |
| Normal | [One periodic CPICH RSCP result for PSC 100](../../examples/r11/umts/ul-dcch/common/MeasurementReport/normal/procedure-profile.asn1) | [Periodic setup for identity 1](../../examples/r11/umts/dl-dcch/common/MeasurementControl/normal/procedure-profile.asn1) | [ASN.1 PDU](../../examples/r11/umts/ul-dcch/common/UL-DCCH-Message/normal/MeasurementReport--procedure-profile.asn1) |
| Full | [Event 1d for new best PSC 101, with RSCP and Ec/N0 for three cells](../../examples/r11/umts/ul-dcch/common/MeasurementReport/extreme/procedure-profile.asn1) | [Event 1d setup for identity 1](../../examples/r11/umts/dl-dcch/common/MeasurementControl/extreme/procedure-profile.asn1) | [ASN.1 PDU](../../examples/r11/umts/ul-dcch/common/UL-DCCH-Message/extreme/MeasurementReport--procedure-profile.asn1) |

The minimal report occurs during earlier periodic reporting, before the release command. All three reports use measurement identities and result fields shared with Release ’99, so their encodings match across releases. Wrapped PDUs use fixed test MAC `55667799` and sequence number `0`. The [index](rrc/index.json) records the wrapped ASN.1 paths and meaningful bit lengths.

```text
./generator ul-dcch examples/r11/umts/ul-dcch/common/MeasurementReport/extreme/procedure-profile.asn1 --rrc-release r11 --integrity-mac 55667799 --integrity-sequence 0 --out-dir output/r11-measurement-report-full
```
