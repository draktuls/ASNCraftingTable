# Build and test ASN Crafting Table

## Prerequisites

Use Python 3.10+ with pip, CMake 3.24+, Ninja and a C compiler. Windows x64 requires LLVM-MinGW's plain `clang.exe` on PATH. Linux x64 needs a C compiler, binutils and shared libpython. Build on a glibc distribution compatible with your target systems.

Install Python, LLVM-MinGW, CMake and Ninja on Windows with WinGet.

```powershell
winget install --exact --architecture x64 Python.Python.3.13 MartinStorsjo.LLVM-MinGW.UCRT Kitware.CMake Ninja-build.Ninja
```

Reopen the terminal and ensure the LLVM-MinGW `bin` directory is on PATH. If several Clang installations exist, put LLVM-MinGW first. Visual Studio is unnecessary. Check the resolved tools with `Get-Command clang, cmake, ninja` after installing the Python requirements.

On Debian or Ubuntu, install Python and native build tools.

```sh
sudo apt-get update && sudo apt-get install -y python3 python3-pip python3-venv python3-dev build-essential binutils cmake ninja-build
```

## Install Python dependencies and build

From the repository root, install `requirements.txt` into the Python environment you intend to use. It includes PyCrate and PyInstaller. Ensure CMake and Ninja are on PATH. Ubuntu 22.04 and older may need a newer CMake.

```powershell
python -m pip install -r requirements.txt
python build.py
```

```sh
python3 -m pip install -r requirements.txt
python3 build.py
```

Use a virtual environment if your distribution requires one or to keep packages isolated. For example, on Linux

```sh
python3 -m venv "$HOME/.venvs/asn-crafting-table" && . "$HOME/.venvs/asn-crafting-table/bin/activate"
```

On Windows, create and activate one with `python -m venv "$HOME/.venvs/asn-crafting-table"` and `& "$HOME/.venvs/asn-crafting-table/Scripts/Activate.ps1"`, then run the install and build commands above.

On WSL, clone or copy the checkout to the Linux filesystem before building. Installing packages under a Windows-mounted `/mnt/c` checkout can fail.

The build uses tools on PATH and Python packages in the active interpreter. It performs no dependency downloads or installations. The portable folder and ZIP are written to `build/portable-releases/`.

## Build options

| Command | Result |
| --- | --- |
| `python build.py --codecs-only` | Prepare schemas and compile native codecs without packaging. |
| `python build.py --validate` | Run regression tests and verify the packaged release. |
| `python build.py --codecs-only --compare` | Run differential codec comparisons without packaging. |
| `python build.py --regenerate-examples` | Regenerate the example corpus and audit records before packaging. |

Example regeneration writes into `generator/`. Keep personal edits outside the generated catalog before using it. The default build packages the existing examples. On Linux, use `python3` if `python` is unavailable.

Set `CMAKE_BUILD_PARALLEL_LEVEL` to control compilation jobs. For example, in PowerShell

```powershell
$env:CMAKE_BUILD_PARALLEL_LEVEL = "4"
python build.py
```

Native output is under `build/native-win32/` or `build/native-linux/`. For a separate test run after building, use `python -m unittest discover -s tests -v` in the same environment.

## Launch the workbench

The live workbench uses PyCrate schemas for UMTS R3/R11/R14/R19, LTE R11/R18, NB-IoT R13/R18 and 5G NR R15/R18. Its two sessions select Standard and Release independently. Release 19 is the UMTS default and R18 is the default for LTE, NB-IoT and NR. The portable workbench includes earlier schema examples under `examples/{r11/lte,r13/nb-iot,r15/nr}` and Release 18 examples under `examples/r18/{lte,nb-iot,nr}`. The `generator` CLI and native `asn1c` bridge remain UMTS-specific.

From the repository root after building, launch the packaged workbench.

```powershell
./build/portable-releases/asn-crafting-table-windows-x64/ASN-Crafting-Table.exe
```

```sh
./build/portable-releases/asn-crafting-table-linux-x64/ASN-Crafting-Table
```

To launch from source after building the codecs, run `python src/live_coder.py`.

The workbench defaults to `127.0.0.1:8765`. Use `--host` (alias `--ip`) and `--port` to change the bind address and port. Use `--port 0` for an available port and `--no-browser` to skip opening a browser.

```powershell
./build/portable-releases/asn-crafting-table-windows-x64/ASN-Crafting-Table.exe --host 192.168.1.20 --port 8080
```

```sh
./build/portable-releases/asn-crafting-table-linux-x64/ASN-Crafting-Table --ip 192.168.1.20 --port 8080
```

Replace the example address with one assigned to your computer. Non-loopback bindings allow network clients to connect. The workbench has no authentication. Use a trusted network only. For a wildcard bind such as `0.0.0.0`, connect using the computer's actual network address. Stop the server with Ctrl+C.

The adjacent `generator` executable provides the CLI. Append `.exe` on Windows. Run commands from the portable folder to use its bundled examples.

```text
./generator encode examples/r19/umts/codec/common/NumberOfTransportBlocks/normal/large.asn1 --format hex
./generator validate --all
```

The first command prints `fdc0`. See the [usage guide](usage.md) for decoding and channel wrapping.

## Troubleshooting

| Symptom | Resolution |
| --- | --- |
| CMake, Ninja or Python packages are missing | Activate the environment where you installed `requirements.txt` and check PATH. |
| Windows compiler errors | Ensure `clang.exe` resolves to LLVM-MinGW with its Windows headers and runtime. |
| R19 archive or schema hash fails | Restore the matching files under `src/asn1/` from the same revision. |
| CMake reports a cache from another directory | Remove the affected `build/native-win32/` or `build/native-linux/` directory and rerun the build. |
| Python cannot load the codec | Rebuild with `--codecs-only` using an interpreter matching the native architecture. |

The R19 schema and bundled asn1c archive are checked against their recorded hashes during preparation. For codec comparison details see the [comparison guide](codec-comparison.txt). The separate corrected bridge supports cross-decoding checks.
