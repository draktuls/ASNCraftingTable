# UMTS network signalling examples

The examples are standalone ASN.1 values with their protocol's outer PDU. They use the schemas shipped with PyCrate 0.8.1. RANAP, NBAP, RNSAP, HNBAP and RUA use aligned PER. MAP is carried in ITU TCAP and uses BER. The CLI selects the codec from the example's protocol folder or the `--protocol` option. [PyCrate ASN.1 schema library](https://github.com/pycrate-org/pycrate) · [RAN3 signalling specifications](https://portal.etsi.org/new3g/tb/ran/ran3/specs.htm) · [MAP TS 29.002](https://portal.3gpp.org/desktopmodules/Specifications/SpecificationDetails.aspx?specificationId=1585) · [ITU-T Q.773](https://www.itu.int/rec/T-REC-Q.773/)

```text
examples/network/<protocol>/<container>/<category>/<message>/<profile>/<variant>.asn1
```

| Protocol | Interface | ASN.1 container | Reference |
| --- | --- | --- | --- |
| `ranap` | Iu | `RANAP-PDU` | [TS 25.413](https://www.etsi.org/deliver/etsi_ts/125400_125499/125413/16.00.00_60/ts_125413v160000p.pdf) |
| `nbap` | Iub | `NBAP-PDU` | [TS 25.433](https://www.3gpp.org/ftp/Specs/archive/25_series/25.433/) |
| `rnsap` | Iur | `RNSAP-PDU` | [TS 25.423](https://www.3gpp.org/ftp/Specs/archive/25_series/25.423/) |
| `hnbap` | Iuh | `HNBAP-PDU` | [TS 25.469](https://portal.3gpp.org/desktopmodules/Specifications/SpecificationDetails.aspx?specificationId=1222) |
| `rua` | Iuh | `RUA-PDU` | [TS 25.468](https://www.3gpp.org/ftp/Specs/archive/25_series/25.468/) |
| `map` | Core network | `TCAP-MAP-Message` | [TS 29.002](https://portal.3gpp.org/desktopmodules/Specifications/SpecificationDetails.aspx?specificationId=1585) · [Q.773](https://www.itu.int/rec/T-REC-Q.773/) |

Minimal includes the required fields for the selected branch. Normal is a representative message. Extreme adds compatible optional fields, meaningful choice alternatives, or several list items. Fixed-format outcomes may repeat the same value across profiles. Categories group duplex-specific values, circuit-switched or packet-switched values, and other distinct branches. Each example uses synthetic data and is intended for offline encoding and decoding.

- RANAP covers CS and PS transfer and paging, bearer setup and release, mixed assignment outcomes, and relocation success, failure and cancellation.
- NBAP and RNSAP cover FDD and TDD radio links, including synchronized preparation and commit, and unsynchronized request and response.
- HNBAP registration exercises IMSI and temporary identity choices. RUA connects its CS and PS examples to the corresponding RANAP values.
- MAP covers location and GPRS location updates, authentication information, subscriber data, and mobile-originated and mobile-terminated SMS forwarding. These fixtures exercise TCAP Begin and End components with the dialogue portion left unset.

From the generator directory, list examples by protocol, message, category, or profile. [Reference index](index.json)

```text
./generator list --protocol all --profile normal
./generator list --protocol ranap --type Paging --profile normal
./generator list --protocol nbap --category fdd --profile extreme
./generator validate --all --protocol all
```

Pass the path returned by `list` to `encode`. For a copied input or raw bytes, select its protocol explicitly. The `--type` for `decode` is the outer ASN.1 type, such as `RANAP-PDU` or `TCAP-MAP-Message`. The RUA examples pair the outer PDU with a corresponding embedded RANAP message. The MAP examples pair each operation with its TCAP Invoke or Return Result component.

```text
./generator encode ./examples/network/ranap/RANAP-PDU/cs/Paging/normal/normal.asn1 -o ./paging.bin --format hex
./generator decode ./paging.bin --protocol ranap --type RANAP-PDU
```
