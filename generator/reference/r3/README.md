# Connection setup and connected-mode examples

The [Release 3 examples](../../examples/r3/umts/) contain editable inner messages and complete ASN.1 channel PDUs. Choose a **wrapped PDU** for a channel decoder. The [machine-readable index](rrc/index.json) records file paths relative to `generator/`, message choices, meaningful bit counts, and SHA-256 digests.

These are independent codec examples. Success and failure responses illustrate alternative outcomes. For the pre-Security Mode portion of a PS attach, see the Attach Request and the Authentication and Ciphering Request and Response. Their channel PDUs omit RRC integrity fields. The authentication values are synthetic. GMM Information and Attach Complete illustrate later NAS messages, with Attach Complete assuming a separate Attach Accept.

| Editable payload | Wrapped PDU | Example values |
| --- | --- | --- |
| [RRCConnectionSetup](../../examples/r3/umts/dl-ccch/fdd/RRCConnectionSetup/normal/r3-authored.asn1) | [DL-CCCH](../../examples/r3/umts/dl-ccch/fdd/DL-CCCH-Message/normal/RRCConnectionSetup--r3-authored.asn1) | FDD setup, transaction 0 |
| [RRCConnectionSetupComplete](../../examples/r3/umts/ul-dcch/fdd/RRCConnectionSetupComplete/normal/worked.asn1) | [UL-DCCH](../../examples/r3/umts/ul-dcch/fdd/UL-DCCH-Message/normal/RRCConnectionSetupComplete--worked.asn1) | Acknowledges transaction 0 |
| [InitialDirectTransfer](../../examples/r3/umts/ul-dcch/common/InitialDirectTransfer/normal/procedure.asn1) | [UL-DCCH](../../examples/r3/umts/ul-dcch/common/UL-DCCH-Message/normal/InitialDirectTransfer--procedure.asn1) | GMM Attach Request using the setup fixture’s test IMSI |
| [DownlinkDirectTransfer](../../examples/r3/umts/dl-dcch/common/DownlinkDirectTransfer/normal/authentication.asn1) | [DL-DCCH](../../examples/r3/umts/dl-dcch/common/DL-DCCH-Message/normal/DownlinkDirectTransfer--authentication.asn1) | GMM Authentication and Ciphering Request before Security Mode |
| [UplinkDirectTransfer](../../examples/r3/umts/ul-dcch/common/UplinkDirectTransfer/normal/authentication.asn1) | [UL-DCCH](../../examples/r3/umts/ul-dcch/common/UL-DCCH-Message/normal/UplinkDirectTransfer--authentication.asn1) | GMM Authentication and Ciphering Response with the same A&C reference |
| [DownlinkDirectTransfer](../../examples/r3/umts/dl-dcch/common/DownlinkDirectTransfer/normal/procedure.asn1) | [DL-DCCH](../../examples/r3/umts/dl-dcch/common/DL-DCCH-Message/normal/DownlinkDirectTransfer--procedure.asn1) | GMM Information with a UTC time-zone offset of zero |
| [UplinkDirectTransfer](../../examples/r3/umts/ul-dcch/common/UplinkDirectTransfer/normal/procedure.asn1) | [UL-DCCH](../../examples/r3/umts/ul-dcch/common/UL-DCCH-Message/normal/UplinkDirectTransfer--procedure.asn1) | GMM Attach Complete |
| [SecurityModeCommand](../../examples/r3/umts/dl-dcch/common/SecurityModeCommand/normal/procedure.asn1) | [DL-DCCH](../../examples/r3/umts/dl-dcch/common/DL-DCCH-Message/normal/SecurityModeCommand--procedure.asn1) | Starts UIA1 integrity protection, transaction 1 |
| [SecurityModeComplete](../../examples/r3/umts/ul-dcch/common/SecurityModeComplete/normal/procedure.asn1) | [UL-DCCH](../../examples/r3/umts/ul-dcch/common/UL-DCCH-Message/normal/SecurityModeComplete--procedure.asn1) | Success response for transaction 1 |
| [SecurityModeFailure](../../examples/r3/umts/ul-dcch/common/SecurityModeFailure/normal/procedure.asn1) | [UL-DCCH](../../examples/r3/umts/ul-dcch/common/UL-DCCH-Message/normal/SecurityModeFailure--procedure.asn1) | Alternative response, unsupported configuration |
| [UECapabilityEnquiry](../../examples/r3/umts/dl-dcch/common/UECapabilityEnquiry/normal/procedure.asn1) | [DL-DCCH](../../examples/r3/umts/dl-dcch/common/DL-DCCH-Message/normal/UECapabilityEnquiry--procedure.asn1) | Requests an FDD capability update, transaction 2 |
| [UECapabilityInformation](../../examples/r3/umts/ul-dcch/common/UECapabilityInformation/normal/procedure.asn1) | [UL-DCCH](../../examples/r3/umts/ul-dcch/common/UL-DCCH-Message/normal/UECapabilityInformation--procedure.asn1) | Reports FDD capabilities for transaction 2 |
| [RadioBearerSetup](../../examples/r3/umts/dl-dcch/common/RadioBearerSetup/normal/procedure.asn1) | [DL-DCCH](../../examples/r3/umts/dl-dcch/common/DL-DCCH-Message/normal/RadioBearerSetup--procedure.asn1) | Configures RB5, transaction 0 |
| [RadioBearerSetupComplete](../../examples/r3/umts/ul-dcch/common/RadioBearerSetupComplete/normal/procedure.asn1) | [UL-DCCH](../../examples/r3/umts/ul-dcch/common/UL-DCCH-Message/normal/RadioBearerSetupComplete--procedure.asn1) | Success response for transaction 0 |
| [RadioBearerSetupFailure](../../examples/r3/umts/ul-dcch/common/RadioBearerSetupFailure/normal/procedure.asn1) | [UL-DCCH](../../examples/r3/umts/ul-dcch/common/UL-DCCH-Message/normal/RadioBearerSetupFailure--procedure.asn1) | Alternative response, unsupported configuration |
| [RadioBearerReconfiguration](../../examples/r3/umts/dl-dcch/common/RadioBearerReconfiguration/normal/procedure.asn1) | [DL-DCCH](../../examples/r3/umts/dl-dcch/common/DL-DCCH-Message/normal/RadioBearerReconfiguration--procedure.asn1) | Changes the uplink MAC priority of the existing FDD RB5 on DCH 1 to 2 |
| [MeasurementControl](../../examples/r3/umts/dl-dcch/common/MeasurementControl/normal/procedure.asn1) | [DL-DCCH](../../examples/r3/umts/dl-dcch/common/DL-DCCH-Message/normal/MeasurementControl--procedure.asn1) | Requests a periodic CPICH RSCP report for measurement identity 1 |
| [MeasurementReport](../../examples/r3/umts/ul-dcch/common/MeasurementReport/normal/procedure.asn1) | [UL-DCCH](../../examples/r3/umts/ul-dcch/common/UL-DCCH-Message/normal/MeasurementReport--procedure.asn1) | Measurement identity 1, primary scrambling code 100, encoded RSCP value 70 |
| [RRCConnectionReleaseComplete](../../examples/r3/umts/ul-dcch/fdd/RRCConnectionReleaseComplete/normal/worked.asn1) | [UL-DCCH](../../examples/r3/umts/ul-dcch/fdd/UL-DCCH-Message/normal/RRCConnectionReleaseComplete--worked.asn1) | Standalone UE acknowledgement of a separate release procedure |

## Bearer reconfiguration response profiles

| Profile | `RadioBearerReconfigurationComplete` | `RadioBearerReconfigurationFailure` |
| --- | --- | --- |
| Minimal | [Acknowledge the RB5 priority change](../../examples/r3/umts/ul-dcch/common/RadioBearerReconfigurationComplete/minimal/procedure-profile.asn1) | [Reject a simultaneous reconfiguration](../../examples/r3/umts/ul-dcch/common/RadioBearerReconfigurationFailure/minimal/procedure-profile.asn1) |
| Normal | [Report TDD timing advance](../../examples/r3/umts/ul-dcch/common/RadioBearerReconfigurationComplete/normal/procedure-profile.asn1) | [Report a missing required IE](../../examples/r3/umts/ul-dcch/common/RadioBearerReconfigurationFailure/normal/procedure-profile.asn1) |
| Full | [TDD timing advance and PS-domain START](../../examples/r3/umts/ul-dcch/common/RadioBearerReconfigurationComplete/extreme/procedure-profile.asn1) | [Report the bearers that could have been reconfigured](../../examples/r3/umts/ul-dcch/common/RadioBearerReconfigurationFailure/extreme/procedure-profile.asn1) |

All six responses use transaction ID `1` from the [supplied FDD command](../../examples/r3/umts/dl-dcch/common/RadioBearerReconfiguration/normal/procedure.asn1). The minimal completion directly acknowledges that command. The minimal failure assumes an incompatible reconfiguration is already in progress. The normal and full completions assume separate synchronous 3.84 Mcps TDD handovers with timing advance enabled. The full completion also assumes an AM RLC PDU size change on a PS bearer. [TS 25.331, §§8.2.2.3–8.2.2.4 and 8.6.6.26](https://www.etsi.org/deliver/etsi_ts/125300_125399/125331/03.18.00_60/ts_125331v031800p.pdf)

The normal failure models a separate command with a protocol error. The full failure assumes RB5, RB6 and RB7 were affected and only RB7 had an unsupported configuration. The optional list identifies RB5 and RB6 as bearers that would have succeeded. [TS 25.331, §§8.2.2.6 and 8.2.2.9–8.2.2.13](https://www.etsi.org/deliver/etsi_ts/125300_125399/125331/03.18.00_60/ts_125331v031800p.pdf)

See the index for the matching UL-DCCH PDU and payload paths. The wrappers use fixed test MACs `778899aa` for completions and `8899aabb` for failures, with sequence number `0`. [Encoding index](rrc/index.json)

## Downlink command profiles

Each link opens an editable payload. Find the corresponding wrapper under `DL-DCCH-Message/`. The [index](rrc/index.json) records the file paths and bit lengths.

| Message | Minimal | Normal | Full |
| --- | --- | --- | --- |
| `SecurityModeCommand` | [Start UIA1 integrity protection](../../examples/r3/umts/dl-dcch/common/SecurityModeCommand/minimal/procedure-profile.asn1) | [Start UIA1 and UEA1 with per-bearer activation times](../../examples/r3/umts/dl-dcch/common/SecurityModeCommand/normal/procedure-profile.asn1) | [Refresh CS security keys with DPCH timing and GSM capability replay](../../examples/r3/umts/dl-dcch/common/SecurityModeCommand/extreme/procedure-profile.asn1) |
| `UECapabilityEnquiry` | [UTRA FDD](../../examples/r3/umts/dl-dcch/common/UECapabilityEnquiry/minimal/procedure-profile.asn1) | [UTRA FDD and GSM](../../examples/r3/umts/dl-dcch/common/UECapabilityEnquiry/normal/procedure-profile.asn1) | [UTRA FDD, 3.84 Mcps TDD, and GSM](../../examples/r3/umts/dl-dcch/common/UECapabilityEnquiry/extreme/procedure-profile.asn1) |
| `MeasurementControl` | [Release measurement identity 2](../../examples/r3/umts/dl-dcch/common/MeasurementControl/minimal/procedure-profile.asn1) | [Request one periodic CPICH RSCP report](../../examples/r3/umts/dl-dcch/common/MeasurementControl/normal/procedure-profile.asn1) | [Configure two FDD neighbours, filtering, and event 1d reporting for up to three cells](../../examples/r3/umts/dl-dcch/common/MeasurementControl/extreme/procedure-profile.asn1) |

The profiles are independent. Release refers to an existing measurement identity. The full Security Mode profile assumes an established CS connection with a transparent-mode bearer and a UE that previously reported the shown GSM capability. Each profile's wrapped PDU contains a fixed test MAC and sequence number `0`. The [index](rrc/index.json) records the MAC for each PDU. [3GPP TS 25.331, §8.1.12](https://www.etsi.org/deliver/etsi_ts/125300_125399/125331/11.16.00_60/ts_125331v111600p.pdf#page=147)

## Security mode response profiles

| Profile | `SecurityModeComplete` | `SecurityModeFailure` |
| --- | --- | --- |
| Minimal | [Integrity activation for the integrity-only command](../../examples/r3/umts/ul-dcch/common/SecurityModeComplete/minimal/procedure-profile.asn1) | [Invalid initial configuration](../../examples/r3/umts/ul-dcch/common/SecurityModeFailure/minimal/procedure-profile.asn1) |
| Normal | [Integrity and ciphering activation for SRBs 1–4](../../examples/r3/umts/ul-dcch/common/SecurityModeComplete/normal/procedure-profile.asn1) | [Incompatible simultaneous security reconfiguration](../../examples/r3/umts/ul-dcch/common/SecurityModeFailure/normal/procedure-profile.asn1) |
| Full | [Uplink activation times for a CS key refresh](../../examples/r3/umts/ul-dcch/common/SecurityModeComplete/extreme/procedure-profile.asn1) | [Protocol error with a type 1 missing-IE diagnostic](../../examples/r3/umts/ul-dcch/common/SecurityModeFailure/extreme/procedure-profile.asn1) |

The completions correspond to the [minimal](../../examples/r3/umts/dl-dcch/common/SecurityModeCommand/minimal/procedure-profile.asn1), [normal](../../examples/r3/umts/dl-dcch/common/SecurityModeCommand/normal/procedure-profile.asn1), and [full](../../examples/r3/umts/dl-dcch/common/SecurityModeCommand/extreme/procedure-profile.asn1) commands. All responses use transaction ID `1`. The failure fixtures model separate rejected commands. In the full success case, the transparent-mode bearer uses the DPCH activation time from the command. [TS 25.331, §8.1.12](https://www.etsi.org/deliver/etsi_ts/125300_125399/125331/03.18.00_60/ts_125331v031800p.pdf#page=93)

Find the corresponding wrappers under `UL-DCCH-Message/`. The completion wrappers use test MAC `55667788`. The normal and full failures assume prior integrity protection and use test MAC `66778899`. The protected fixtures use sequence number `0`. The minimal failure assumes an initial attempt and omits the integrity field. [Encoding index](rrc/index.json)

## UE capability information profiles

| Profile | Editable `UECapabilityInformation` | Wrapped UL-DCCH |
| --- | --- | --- |
| Minimal | [UTRA FDD Band I](../../examples/r3/umts/ul-dcch/common/UECapabilityInformation/minimal/procedure-profile.asn1) | [ASN.1 PDU](../../examples/r3/umts/ul-dcch/common/UL-DCCH-Message/minimal/UECapabilityInformation--procedure-profile.asn1) |
| Normal | [UTRA FDD Band I and GSM classmarks 2 and 3](../../examples/r3/umts/ul-dcch/common/UECapabilityInformation/normal/procedure-profile.asn1) | [ASN.1 PDU](../../examples/r3/umts/ul-dcch/common/UL-DCCH-Message/normal/UECapabilityInformation--procedure-profile.asn1) |
| Full | [UTRA FDD Band I, 3.84 Mcps TDD band a, GSM, and compressed-mode measurement settings](../../examples/r3/umts/ul-dcch/common/UECapabilityInformation/extreme/procedure-profile.asn1) | [ASN.1 PDU](../../examples/r3/umts/ul-dcch/common/UL-DCCH-Message/extreme/UECapabilityInformation--procedure-profile.asn1) |

Each reply echoes transaction ID `2` from the enquiry profiles. Each wrapped PDU uses fixed test MAC `44556677` and sequence number `0`. The [index](rrc/index.json) lists both ASN.1 values, their checksums, and their meaningful bit lengths. [3GPP TS 25.331, §8.1.6](https://www.etsi.org/deliver/etsi_ts/125300_125399/125331/11.16.00_60/ts_125331v111600p.pdf#page=132)

## Measurement report profiles

| Profile | Editable `MeasurementReport` | Related `MeasurementControl` | Wrapped UL-DCCH |
| --- | --- | --- | --- |
| Minimal | [Identity 2 with no measured results available for this reporting interval](../../examples/r3/umts/ul-dcch/common/MeasurementReport/minimal/procedure-profile.asn1) | [Later release of identity 2](../../examples/r3/umts/dl-dcch/common/MeasurementControl/minimal/procedure-profile.asn1) | [ASN.1 PDU](../../examples/r3/umts/ul-dcch/common/UL-DCCH-Message/minimal/MeasurementReport--procedure-profile.asn1) |
| Normal | [One periodic CPICH RSCP result for PSC 100](../../examples/r3/umts/ul-dcch/common/MeasurementReport/normal/procedure-profile.asn1) | [Periodic setup for identity 1](../../examples/r3/umts/dl-dcch/common/MeasurementControl/normal/procedure-profile.asn1) | [ASN.1 PDU](../../examples/r3/umts/ul-dcch/common/UL-DCCH-Message/normal/MeasurementReport--procedure-profile.asn1) |
| Full | [Event 1d for new best PSC 101, with RSCP and Ec/N0 for three cells](../../examples/r3/umts/ul-dcch/common/MeasurementReport/extreme/procedure-profile.asn1) | [Event 1d setup for identity 1](../../examples/r3/umts/dl-dcch/common/MeasurementControl/extreme/procedure-profile.asn1) | [ASN.1 PDU](../../examples/r3/umts/ul-dcch/common/UL-DCCH-Message/extreme/MeasurementReport--procedure-profile.asn1) |

The minimal example assumes earlier periodic reporting on identity 2 and occurs before the release command. The normal and full examples use alternative setups for identity 1. The full control selects up to three active or monitored cells, and the event result identifies the new best cell. Wrapped PDUs use fixed test MAC `55667799` and sequence number `0`. [TS 25.331, §§8.6.7.8–8.6.7.9](https://www.etsi.org/deliver/etsi_ts/125300_125399/125331/03.18.00_60/ts_125331v031800p.pdf#page=293) · [TS 25.331, §14.1.2.4](https://www.etsi.org/deliver/etsi_ts/125300_125399/125331/03.18.00_60/ts_125331v031800p.pdf#page=786)

## Decode, wrap and extract

From the portable `generator/` directory, inspect the shipped UE setup completion, wrap its ASN.1 payload again, then extract the inner payload. The supplied completion has 49 meaningful bits. Its UL-DCCH PDU has 55 meaningful bits in seven storage bytes.

```text
./generator ul-dcch examples/r3/umts/ul-dcch/fdd/RRCConnectionSetupComplete/normal/worked.asn1 --out-dir output/setup-complete --format hex
./generator decode output/setup-complete/UL-DCCH-Message.bin --type UL-DCCH-Message --schema-release r3
./generator unwrap ./output/setup-complete/UL-DCCH-Message.bin --channel ul-dcch -o ./output/recovered.uper --format raw
```

Use `generator ccch` for DL-CCCH, `generator dcch` for DL-DCCH and `generator ul-dcch` for UL-DCCH. For raw payload input, pass the inner ASN.1 type with `--type`. For a complete PDU, pass its outer container type to `decode`, or its channel to `unwrap`.

The Security Mode Command, Security Mode Complete, and Radio Bearer Reconfiguration PDUs include fixed example integrity fields. Their MACs are `11223344`, `55667788`, and `21314151`, respectively. To reproduce one of these PDUs, pass its MAC with `--integrity-mac` and set `--integrity-sequence 0`. A live connection needs a MAC calculated from its security context.

The release build compares PyCrate and asn1c on the payloads and PDUs, recovers the original payload bytes and bit counts, and checks each PDU with the native decoder and the Release-1999 reference schema.
