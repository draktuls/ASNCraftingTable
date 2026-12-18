# Release 14 FDD HSPA

Use `--rrc-release r14` to validate the selected ASN.1 fields, alternatives and enumerated values against 3GPP TS 25.331 V14.5.0. The codec independently encodes the value with the historical schema and compares both the UPER bytes and the meaningful bit count. In the default compare mode, the native asn1c encoder must also agree. An incompatible input fails before the CLI writes the output. [Release 14 specification](https://www.etsi.org/deliver/etsi_ts/125300_125399/125331/14.05.00_60/ts_125331v140500p.pdf)

| Input | Release 14 encoding |
| --- | --- |
| [Connection setup](../../examples/r14/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r12.asn1) | The explicit setup body is `r12` in both schemas. With the example identifiers, the shared DL-CCCH vector is 1,369 bits. |
| [Packet-switched bearer setup](../../examples/r14/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-ps.asn1) | The `r13` body adds RB5 and RB6 for UM and AM on E-DCH and HS-DSCH. The DL-DCCH PDU is 389 bits. |
| [Circuit-switched bearer setup](../../examples/r14/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-cs-tm.asn1) | The `r13` body adds RB7 in TM on DCH. The DL-DCCH PDU is 401 bits. |
| [Common HS-DSCH SIB5](../../examples/r14/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5--hspa-r11.asn1) and [MIB](../../examples/r14/umts/bcch/fdd/MasterInformationBlock/normal/MasterInformationBlock--hspa-r11.asn1) | Both profiles encode SIB5 in 513 bits and the MIB in 254 bits. Use the shared schedule for this example cell. |

From the portable `generator/` directory, run these commands in PowerShell or a Linux shell. Match the initial UE identity to the connection request and the identifiers and channel assignments to the cell.

```text
./generator ccch ./examples/r14/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r12.asn1 --rrc-release r14 --imsi 001010123456789 --srnc-identity 1 --s-rnti 1 --c-rnti 1 --transaction-id 0 --dpch-offset-chips 0 --out-dir ./output/r14-setup
./generator dcch ./examples/r14/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-ps.asn1 --rrc-release r14 --out-dir ./output/r14-ps
./generator dcch ./examples/r14/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-cs-tm.asn1 --rrc-release r14 --out-dir ./output/r14-cs

./generator bcch examples/r14/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5--hspa-r11.asn1 --rrc-release r14 --schedule reference/r19/bcch/hspa/schedule.json --out-dir output/r14-sib5
./generator bcch examples/r14/umts/bcch/fdd/MasterInformationBlock/normal/MasterInformationBlock--hspa-r11.asn1 --rrc-release r14 --schedule reference/r19/bcch/hspa/schedule.json --out-dir output/r14-mib
```

To check an edited message or inspect an existing PDU, run

```text
./generator validate ./examples/r14/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-ps.asn1 --rrc-release r14
./generator decode ./output/r14-setup/DL-CCCH-Message.bin --type DL-CCCH-Message --rrc-release r14
```

The release selector checks compatibility and preserves the supplied value. Use the two bearer inputs linked above when selecting R14. The `r15` alternatives in the parent directory fail the R14 check. For BCCH, use the complete SIB as the wrapper input so the check covers its contents and the segment envelopes. Opaque RRC extension bits cannot establish Release 14 compatibility. NAS payloads have their own protocol definitions. UE acceptance also depends on its advertised capabilities and the cell configuration.
