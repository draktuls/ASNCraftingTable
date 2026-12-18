# Release 11 FDD downlink setup profiles

Choose the downlink route for **DCCH after connection establishment**. The setup message itself travels on DL-CCCH/SRB0. Each file is a complete, editable `RRCConnectionSetup` input. SRB1 uses UM and SRB2–4 use AM in both directions. The dedicated profiles include a RACH/FACH mapping option for each bearer. The UE selects the applicable option for its RRC state.

## Choose a profile

Each row applies its downlink mapping to all four SRBs, so both UM and AM are available on every listed downlink. The uplink column determines where the UE sends responses, including Setup Complete on SRB2.

| Downlink in CELL_DCH | L1 downlink | Uplink DCH | Uplink E-DCH |
|---|---|---|---|
| DCH 1 | DPCH | [DCH/DCH](../../../../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-dch-ul-dch.asn1) | [DCH/E-DCH](../../../../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-dch-ul-e-dch.asn1) |
| HS-DSCH, MAC-hs | HS-PDSCH with DPCH | [DCH uplink](../../../../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-mac-hs-ul-dch.asn1) | [E-DCH uplink](../../../../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-mac-hs-ul-e-dch.asn1) |
| HS-DSCH, MAC-ehs | HS-PDSCH with DPCH | [DCH uplink](../../../../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-mac-ehs-ul-dch.asn1) | [E-DCH uplink](../../../../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-mac-ehs-ul-e-dch.asn1) |
| DCH 1 plus HS-DSCH, MAC-hs | DPCH and HS-PDSCH | [DCH uplink](../../../../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-dch-and-mac-hs-ul-dch.asn1) | [E-DCH uplink](../../../../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-dch-and-mac-hs-ul-e-dch.asn1) |
| DCH 1 plus HS-DSCH, MAC-ehs | DPCH and HS-PDSCH | [DCH uplink](../../../../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-dch-and-mac-ehs-ul-dch.asn1) | [E-DCH uplink](../../../../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-dch-and-mac-ehs-ul-e-dch.asn1) |
| HS-DSCH, MAC-hs | HS-PDSCH with F-DPCH | [DCH uplink](../../../../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-mac-hs-fdpch-ul-dch.asn1) | [E-DCH uplink](../../../../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-mac-hs-fdpch-ul-e-dch.asn1) |
| HS-DSCH, MAC-ehs | HS-PDSCH with F-DPCH | [DCH uplink](../../../../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-mac-ehs-fdpch-ul-dch.asn1) | [E-DCH uplink](../../../../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-mac-ehs-fdpch-ul-e-dch.asn1) |

**To choose either downlink transport for the same bearer**, use a “DCH 1 plus HS-DSCH” row. The ASN.1 uses the single `dch-and-hsdsch` choice. The network scheduler selects the transport for a transmission. F-DPCH carries power-control commands while HS-PDSCH carries the DCCH data.

| Downlink in CELL_FACH | Uplink | Required cell configuration |
|---|---|---|
| [Legacy FACH](../../../../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-fach.asn1) | RACH | S-CCPCH/FACH and PRACH. Use when legacy FACH reception applies. The [normal FDD SIB5](../../../../../examples/r19/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5.asn1) supplies the example transport formats. |
| [Common HS-DSCH, MAC-ehs](../../../../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-common-hs-rach.asn1) | RACH | UE support for HS reception in CELL_FACH and a cell broadcasting HS-DSCH common system information. The [matching SIB5](../../../../../examples/r11/umts/bcch/fdd/SysInfoType5/normal/SysInfoType5--hspa-r11.asn1) uses PRACH uplink. |
| [Common HS-DSCH, MAC-ehs with common E-DCH](../../../../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-common-hs-edch.asn1) | Common E-DCH, with a RACH mapping for fallback | Requires a cell broadcasting both HS-DSCH common system information and common E-DCH resources, including MAC-d flow 0 for DCCH. This profile retains the primary E-RNTI. The supplied common-HS SIB5 covers the RACH row. |

### Mixed bearers

| Profile | SRB1 UM | SRB2 AM | SRB3 AM | SRB4 AM |
|---|---|---|---|---|
| [Mixed MAC-hs](../../../../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-mixed-mac-hs.asn1) or [mixed MAC-ehs](../../../../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-mixed-mac-ehs.asn1) | DCH | DCH + HS-DSCH | HS-DSCH | DCH |
| [Mixed MAC-ehs with two DL logical channels per AM bearer](../../../../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-mixed-mac-ehs-two-lch.asn1) | DCH | DCH + HS-DSCH | HS-DSCH | DCH |

In the mixed profiles, SRB1 and SRB4 use DCH 1 uplink while SRB2 and SRB3 use E-DCH. The first downlink logical channel has the SRB number as its identity. The two-channel profile also gives SRB2, SRB3 and SRB4 identities 6, 7 and 8 respectively. Both logical channels of a given AM bearer use the same transport mapping. A single logical channel suffices for both data and control with AM.

## Encode and inspect

From the portable `generator` directory, choose a file and run the following commands. Substitute the initial identity from the UE's request. The example uses an IMSI. Match all identifiers, frequencies, codes and timing to the cell's allocations before relying on the setup.

```text
./generator ccch examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-mixed-mac-ehs.asn1 --rrc-release r11 --imsi 001010123456789 --out-dir output/selected-setup
./generator decode ./output/selected-setup/DL-CCCH-Message.bin --type DL-CCCH-Message --rrc-release r11
```

In the decoded value, follow `specificationMode.complete.srb-InformationSetupList` to the bearer, then read `rb-MappingInfo` and `dl-LogicalChannelMappingList`. For HS-DSCH, check the matching entry in `dl-AddReconfTransChInfoList`. MAC-hs maps to MAC-d flow 0 served by queue 0. Its size index 0 represents a 192-bit RLC PDU plus the 4-bit C/T header. MAC-ehs maps directly to reordering queue 0. E-DCH uses uplink flow 0 and distinct DDIs. Where a DPCH is retained with no user of its DCH in one direction, that direction's DCH has only the zero-block transport format.

## Choose your own SRB combination

Copy the closest [mixed MAC-ehs profile](../../../../../examples/r11/umts/dl-ccch/fdd/RRCConnectionSetup/normal/hspa-r11-mixed-mac-ehs.asn1) to `chosen.asn1` and edit the bearer mappings. Keep SRB1's UM mapping and use AM for SRB2–4. Uplink and downlink logical-channel mappings can be edited independently.

```powershell
./generator validate chosen.asn1 --rrc-release r11
./generator ccch chosen.asn1 --rrc-release r11 --out-dir output/chosen
```

- Edit the entries in `srb-InformationSetupList` in SRB identity order. The three-bearer profiles omit SRB4.
- For `cell-DCH`, choose the downlink transport in `dl-LogicalChannelMappingList` and the uplink transport in `ul-LogicalChannelMappings`. Keep the HS header choice and transport-channel configuration consistent with the selected profile.
- For `cell-FACH`, use the common-channel profiles above as the starting point. Their mappings depend on the broadcast configuration.
- An AM bearer can use separate logical channels for data and control in either direction. Keep their identities and transport mappings consistent. SRB1 keeps its single UM channel.

These profiles cover **single-serving-cell FDD signalling-bearer routing**. The filenames identify the transport and MAC choices. L1 frequencies, code assignments, grants and power values are example allocations. Capability-dependent MIMO, additional carriers and continuous packet connectivity have separate physical IEs. The DSCH/USCH alternatives are TDD-specific. Broadcast, paging and traffic logical channels have separate procedures. For transparent-mode traffic, use the [R11 CS radio bearer setup](../../../../../examples/r11/umts/dl-dcch/fdd/RadioBearerSetup/normal/hspa-cs-tm.asn1) after the connection is established. See TS 25.331 §§8.1.3, 8.5.21, 8.5.36, 8.6.4.8 and 10.2.40. [Release 11 specification](https://www.3gpp.org/ftp/Specs/archive/25_series/25.331/25331-bi0.zip)
