# ASN Crafting Table

An offline ASN.1 workbench and CLI for cellular radio protocols. The live browser workbench supports UMTS, LTE, NB-IoT and 5G NR.

## Programs

- **`generator`** encodes, decodes and validates values, wraps and unwraps channel messages, and exports raw bytes, hex, C arrays and Python data.
- **`ASN-Crafting-Table`** opens an offline browser workbench with two independent sessions. Search and collapse field trees, select fields to highlight bytes and bits, and compare fields when the schema, module and type match.

## Features

- The live workbench supports UMTS TS 25.331 Releases '99, 11, 14 and 19 (default 19), LTE Releases 11 and 18, NB-IoT Releases 13 and 18, and 5G NR Releases 15 and 18. R18 is the default for LTE, NB-IoT and NR. The workbench uses PyCrate for these standards.
- UMTS RRC schemas for the `generator` CLI, including PyCrate and asn1c comparison for supported Release 19 types.
- Workbench examples use release-first folders: UMTS R11 is under `generator/examples/r11/umts`, LTE R11 under `generator/examples/r11/lte`, NB-IoT R13 under `generator/examples/r13/nb-iot`, and NR R15 under `generator/examples/r15/nr`. Release 18 examples are under `generator/examples/r18/`.
- Editable FDD, TDD and mixed examples with minimal, normal and extreme profiles.
- BCCH scheduling and reassembly, plus CCCH and DCCH channel wrappers.
- CLI network signalling for RANAP, NBAP, RNSAP, HNBAP and RUA using APER, and MAP/TCAP using BER.
- Portable Windows and Linux x64 releases run without Python.

## Run a portable release

Extract the ZIP for your platform and open a shell in the extracted folder.

| Platform | ZIP | Workbench |
| --- | --- | --- |
| Windows x64 | `asn-crafting-table-windows-x64.zip` | `./ASN-Crafting-Table.exe` |
| Linux x64 | `asn-crafting-table-linux-x64.zip` | `./ASN-Crafting-Table` |

The workbench defaults to `127.0.0.1:8765`. Set `--host` (alias `--ip`) and `--port` to change the listening address and port. Use `--port 0` for an available port and Ctrl+C to stop it. Binding beyond loopback exposes the workbench to the network. Use a trusted network only.

From the extracted folder, try the CLI. On Windows, use `./generator.exe` in place of `./generator`.

```sh
./generator --help
./generator encode examples/r19/umts/codec/common/NumberOfTransportBlocks/normal/large.asn1 --engine compare --format hex
```

The example prints `fdc0`. Keep `examples/` and `reference/` beside the executables.

## Build from source

Install the tools once, then reopen the terminal.

| Platform | Install once | Build |
| --- | --- | --- |
| Windows x64 | `winget install --exact --architecture x64 Python.Python.3.13 MartinStorsjo.LLVM-MinGW.UCRT Kitware.CMake Ninja-build.Ninja` | `python build.py` |
| Debian/Ubuntu x64 | `sudo apt-get update && sudo apt-get install -y python3 python3-pip python3-venv python3-dev build-essential binutils cmake ninja-build` | `python3 build.py` |

From the repository root, install the pinned Python dependencies into your chosen environment with `python -m pip install -r requirements.txt` on Windows or `python3 -m pip install -r requirements.txt` on Linux. An activated virtual environment is optional.

The build uses CMake, Ninja and the compiler on PATH. Windows needs LLVM-MinGW `clang.exe` first on PATH and no Visual Studio. Use Python 3.10+ and CMake 3.24+. On WSL, build from the Linux filesystem.

The portable folder and ZIP are written to `build/portable-releases/`. Add `--validate` to run tests and release checks, or `--codecs-only` to prepare schemas and build native codecs only. See the [build guide](docs/build.md) and [requirements](requirements.txt).

## Guides

- [CLI usage and channel wrapping](docs/usage.md)
- [Python and process APIs](docs/api.md)
- [RRC example catalog](generator/reference/README.md)
- [Network signalling examples](generator/reference/network/README.md)
- [Changelog](CHANGELOG.md)
