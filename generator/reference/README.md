# UMTS RRC example corpus

Every release in the examples tree includes editable ASN.1 payloads and complete channel and internode PDUs. Keep `reference/` with the generator for listing, validation and broadcast scheduling. [Examples tree](../examples/)

Network-interface PDUs for RANAP, NBAP, RNSAP, HNBAP, RUA and MAP/TCAP are under `examples/network/`. [Network signalling examples](network/README.md)

```text
examples/<release>/umts/<channel>/<category>/<message-type>/<profile>/<variant>.asn1
examples/<release>/umts/<channel>/<category>/<container-type>/<profile>/<message-type>--<variant>.asn1
```

| Release | Air-interface message pairs | Internode message pairs | Transparent messages | Information blocks | Complete ASN.1 PDUs | Reference index |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Release ’99 (`r3`) | 69 | 9 | 3 | [30](../examples/r3/umts/bcch/) | 406 | [Index](r3/rrc/index.json) |
| Release 11 (`r11`) | 85 | 10 | 4 | [40](../examples/r11/umts/bcch/) | 460 | [Index](r11/rrc/index.json) |
| Release 14 (`r14`) | 86 | 10 | 4 | [45](../examples/r14/umts/bcch/) | 433 | [Index](r14/rrc/index.json) |
| Release 19 (`r19`) | 86 | 10 | 4 | [45](../examples/r19/umts/bcch/) | 473 | [Index](r19/rrc/index.json) |

A message pair is a payload type and its channel or internode envelope. For example, `RadioBearerSetup` has a DL-DCCH form and a target-RNC-to-source-RNC form. Some payload types have a nested CHOICE, including the Release 11 FDD cell update and UE information response. Release ’99 also has an active `SystemInformation-FACH` choice. [3GPP TS 25.331](https://portal.3gpp.org/desktopmodules/Specifications/SpecificationDetails.aspx?specificationId=1180)

The information block links open the SIBs, master information block and scheduling blocks defined by each release. Each block and each of the seven RRC connection message and channel combinations has FDD, TDD and mixed examples. The mixed folder contains a shared value or separate FDD and TDD members. The complete BCCH channel PDUs are separate from these block inputs. Use the generator to encode an edited input into an output directory.

Every active pair and standalone message has `minimal`, `normal`, and `extreme` profiles. The minimum uses the required fields in the selected branch. The normal profile uses a representative configuration or response. The extreme profile exercises more applicable fields, list entries, or release extensions. Some messages have few legal fields and can share values between profiles.

There are complete FDD and TDD profile sets for priority procedures such as connection setup, cell update confirmation, bearer and channel reconfiguration, measurements, and handover to UTRAN. `common` groups message families available in both duplex modes. `mixed` covers inter-RAT or paired mode choices. An individual ASN.1 CHOICE selects one alternative. [Paired connected-mode examples](r19/rrc/README.md#connected-mode-procedure-groups)

## Use the generator

Run the commands from `generator/`.

```text
./generator list --release r11 --container bcch --duplex mixed --profile normal
./generator list --release r11 --container dl-dcch --duplex tdd --profile normal
./generator list --release r19 --kind container --profile normal
./generator list --release r3 --type SystemInformation-FACH --json
./generator validate --all --schema-release r14
```

Use `--kind container --type DL-DCCH-Message` to select one container type. `encode` returns UPER for the type declared in the file. To extract the inner payload, pass the complete PDU to `unwrap` and specify its channel.

```text
./generator encode ./examples/r19/umts/dl-dcch/fdd/DL-DCCH-Message/normal/RadioBearerSetup--am.asn1 --format hex
./generator unwrap ./examples/r19/umts/dl-dcch/fdd/DL-DCCH-Message/normal/RadioBearerSetup--am.asn1 --channel dl-dcch --format hex
```

The generator infers the schema from a path in `examples/`. Use `--schema-release` for copied files and when decoding raw UPER. Use the channel or internode name as the command to wrap a payload. The historical schemas use PyCrate. Release 19 also compares against asn1c.

`--rrc-release` is the Release 19 wire-compatibility check used by the earlier worked examples. It can also select the later Release 19 setup branch for an HSPA setup. `--schema-release` selects the actual schema. [Full generator command guide](../README.md)

The [combined index](rrc-index.json) records paths, profiles, meaningful bit lengths and SHA-256 digests. For wrapped payloads, look up the complete editable PDU in `pdu_path`. Use `generator encode <path> --format raw -o message.bin` for binary output.

Use the [broadcast schedules](r19/bcch/schedules/) with `generator bcch` to generate the segments for a block.

The examples use synthetic data for offline codec and protocol work. UE state, capability, configured resources, and negotiated security determine which values apply in a live procedure.
