# Release 19 FDD HSPA bearer configuration

The [Release 19 RRC corpus](rrc/README.md) covers all active channel/message pairs, including connected-mode commands and responses, paging, MBMS, and TDD shared control messages.

For a Release 11 UE, use the [R11 connection setup and bearer messages](../r11/README.md). The common HS-DSCH SIB5 and MIB are shared.

For a Release 14 UE, use the [R14 guide and bearer messages](../r14/README.md). The connection setup, common HS-DSCH SIB5 and companion MIB are shared across the two profiles.

This single-serving-cell example configures HSDPA and HSUPA in `CELL_DCH`. The [connection setup](../../examples/r19/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r12.asn1) establishes four signalling radio bearers and the high-speed transport and physical channels. The [packet-switched bearer setup](../../examples/r19/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-ps.asn1) adds RB5 and RB6. The [circuit-switched bearer setup](../../examples/r19/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-cs-tm.asn1) adds RB7 and updates the dedicated transport format combinations. TS 25.331 §8.6.4.2 requires the RABs in each bearer setup to belong to one core-network domain. The newest explicit bodies in the Release 19 schema are named `rrcConnectionSetup-r12` and `radioBearerSetup-r15`. [3GPP TS 25.331 V19.0.1](https://www.etsi.org/deliver/etsi_ts/125300_125399/125331/19.00.01_60/ts_125331v190001p.pdf)

| Bearer | Logical channel | RLC in UL and DL | Uplink in CELL_DCH | Downlink in CELL_DCH | Common-channel option |
| --- | --- | --- | --- | --- | --- |
| SRB1 | DCCH | UM | E-DCH flow 0, DDI 1 | HS-DSCH queue 0 | RACH / FACH |
| SRB2 | DCCH | AM | E-DCH flow 0, DDI 2 | HS-DSCH queue 0 | RACH / FACH |
| SRB3, SRB4 | DCCH | AM | DCH 1, logical IDs 3 and 4 | DCH 1, logical IDs 3 and 4 | RACH / FACH |
| RB5 | DTCH | UM | E-DCH flow 1, DDI 5 | HS-DSCH queue 1 | RACH / FACH |
| RB6 | DTCH | AM | E-DCH flow 1, DDI 6 | HS-DSCH queue 1 | RACH / FACH |
| RB7 | DTCH | TM | DCH 2 | DCH 2 | Dedicated only |

The initial setup configures two scheduled uplink MAC-d flows on a 10 ms E-DCH and two downlink MAC-ehs reordering queues with eight HARQ processes. The serving radio link includes E-AGCH, E-HICH and E-RGCH. The physical-channel IEs configure E-DPCCH, E-DPDCH, HS-SCCH monitoring and HS-DPCCH feedback. HS-PDSCH resources are scheduled dynamically. The packet-switched bearers use the existing high-speed flows and queues. The circuit-switched TM bearer uses a 160-bit transport block on a separate 20 ms DCH in each direction. TS 25.331 §8.6.4.8 requires the UE to reject a TM logical-channel mapping to HS-DSCH or E-DCH. [TS 25.331, RB mapping rules](https://www.etsi.org/deliver/etsi_ts/125300_125399/125331/19.00.01_60/ts_125331v190001p.pdf)

The RACH/FACH entries are alternate mappings for common-channel operation. The uplink entries select RACH size index 1. The [normal FDD SIB5](../../examples/r19/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5.asn1) advertises a matching 192-bit RLC size on RACH and FACH. CCCH carries the initial setup. BCCH and PCCH carry cell information and paging. Those channels have cell-wide configuration outside the per-bearer lists.

## Broadcast SIB5 with common HS-DSCH

Use this optional FDD profile when the cell provides CCCH over common HS-DSCH during access. The [editable SIB5](../../examples/r19/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5--hspa-r11.asn1) retains the normal FDD PRACH and FACH parameters. Its `hs-dsch-CommonSystemInformation` maps CCCH to logical channel 2 and MAC-ehs queue 0, and SRB1 to logical channel 1 and queue 1. It specifies HS-SCCH codes 20 and 21, eight HARQ processes, common H-RNTI `0x1234`, and BCCH-specific H-RNTI `0x1235`. The separate `hsdpa-CellIndicator` supplies the coverage display indication.

A UE supporting HS-DSCH reception in CELL_FACH can start monitoring the advertised common HS-DSCH for the setup response. The Node B must support that delivery path and the configured resources. The CCCH wrapper produces the RRC PDU; MAC scheduling and physical-channel transmission happen in the radio stack. [TS 25.331 §§8.1.3.2, 8.5.37 and 10.3.6.36c](https://www.etsi.org/deliver/etsi_ts/125300_125399/125331/19.00.01_60/ts_125331v190001p.pdf)

The [SIB5 payload](../../examples/r19/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5--hspa-r11.asn1) contains 513 meaningful bits in 65 bytes. It needs three BCH segments. The [companion MIB](../../examples/r19/umts/bcch/fdd/MasterInformationBlock/normal/MasterInformationBlock--hspa-r11.asn1) schedules those segments at SFNs 172, 174 and 180 modulo 1024. Its MIB value tag and SIB5 reference value tag are both 3. The other blocks keep their normal FDD schedule. These positions and identifiers belong to this example cell. When integrating with an existing cell, use that cell's broadcast plan, value tags and allocated resources.

To reproduce the SIB5 and MIB BCCH segments, run these commands from the portable `generator` directory.

```text
./generator bcch examples/r19/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5--hspa-r11.asn1 --schedule reference/r19/bcch/hspa/schedule.json --out-dir output/hs-sib5
./generator bcch examples/r19/umts/bcch/fdd/MasterInformationBlock/normal/MasterInformationBlock--hspa-r11.asn1 --schedule reference/r19/bcch/hspa/schedule.json --out-dir output/hs-mib
./generator bcch-reassemble ./output/hs-sib5/messages.json -o ./output/hs-sib5.uper
```

## Encode and decode

Run these commands from the portable `generator/` directory.

```text
./generator ccch ./examples/r19/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r12.asn1 --rrc-release r19 --out-dir ./output/hspa-setup
./generator dcch ./examples/r19/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-ps.asn1 --out-dir ./output/hspa-bearers
./generator dcch ./examples/r19/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-cs-tm.asn1 --out-dir ./output/tm-bearer
./generator decode ./output/hspa-setup/DL-CCCH-Message.bin --type DL-CCCH-Message
./generator decode ./output/hspa-bearers/DL-DCCH-Message.bin --type DL-DCCH-Message
./generator decode ./output/tm-bearer/DL-DCCH-Message.bin --type DL-DCCH-Message
```

Use `generator encode` with `--format raw` to produce UPER. Meaningful bits exclude final octet padding.

| Value | Meaningful bits | File bytes |
| --- | ---: | ---: |
| [RRCConnectionSetup](../../examples/r19/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r12.asn1) | 1365 | 171 |
| [DL-CCCH-Message](../../examples/r19/umts/dl-ccch/fdd/DL-CCCH-Message/normal/RRCConnectionSetup--hspa-r12.asn1) | 1369 | 172 |
| [PS RadioBearerSetup](../../examples/r19/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-ps.asn1) | 384 | 48 |
| [PS DL-DCCH-Message](../../examples/r19/umts/dl-dcch/fdd/DL-DCCH-Message/normal/RadioBearerSetup--hspa-ps.asn1) | 390 | 49 |
| [CS RadioBearerSetup](../../examples/r19/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-cs-tm.asn1) | 396 | 50 |
| [CS DL-DCCH-Message](../../examples/r19/umts/dl-dcch/fdd/DL-DCCH-Message/normal/RadioBearerSetup--hspa-cs-tm.asn1) | 402 | 51 |

These are offline codec vectors with example identifiers, channel codes and power settings. Verification covers ASN.1 encoding, decoding, meaningful bit lengths, bearer mappings and exact wrapper extraction. RF operation and UE acceptance depend on matching cell resources and UE capabilities and have not been tested.
