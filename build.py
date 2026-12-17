"""Build the native codecs and portable applications using installed tools."""
import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import platform
import runpy
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
PRODUCT_NAME = runpy.run_path(str(ROOT / "src/generator_pkg/__init__.py"))["PRODUCT_NAME"]
PRODUCT_SLUG = "-".join(PRODUCT_NAME.lower().split())
LIVE_NAME = "-".join(PRODUCT_NAME.split())
BUILD = ROOT / "build"
NATIVE = BUILD / ("native-" + sys.platform)
ARCH = {"amd64": "x64", "x86_64": "x64", "aarch64": "arm64"}.get(
    platform.machine().lower(), platform.machine().lower())
RELEASE_PLATFORM = f"{'windows' if sys.platform == 'win32' else sys.platform}-{ARCH}"
RELEASE_DIR = BUILD / "portable-releases" / f"{PRODUCT_SLUG}-{RELEASE_PLATFORM}"
SUFFIX = ".exe" if sys.platform == "win32" else ""
EXECUTABLE = "generator" + SUFFIX
LIVE_EXECUTABLE = LIVE_NAME + SUFFIX
LOCAL_UTILITIES = {
    "scripts/r11_downlink_setup.py", "scripts/sib5_roundtrip.py",
    "scripts/corpus/historical_blocks.py", "src/generator_pkg/r14.py",
    "src/generator_pkg/scheduling.py",
}


def run(*args, env):
    subprocess.run([str(arg) for arg in args], cwd=ROOT, env=env, check=True)


def outside_checkout(path):
    return bool(path) and Path(path).is_absolute() and not Path(path).resolve().is_relative_to(ROOT)


def installed_search_paths():
    return [path for path in sys.path if outside_checkout(path)]


def installed_package(name):
    spec = importlib.util.find_spec(name)
    if spec is None:
        return False
    locations = ([spec.origin] if spec.origin else []) + list(spec.submodule_search_locations or ())
    return bool(locations) and all(outside_checkout(path) for path in locations)


def lookup_tool(name):
    """Search PATH explicitly, excluding the checkout and implicit current directory."""
    candidate = Path(name)
    if candidate.is_absolute():
        candidates = [candidate]
    else:
        if candidate.name != name:
            return None
        extensions = [""]
        if sys.platform == "win32" and not candidate.suffix:
            extensions = os.environ.get("PATHEXT", ".COM;.EXE;.BAT;.CMD").split(os.pathsep)
        candidates = [Path(folder) / (name + extension) for folder in os.get_exec_path()
                      if folder and Path(folder).is_absolute() for extension in extensions]
    for path in candidates:
        if path.resolve().is_relative_to(ROOT):
            continue
        if path.is_file() and (sys.platform == "win32" or os.access(path, os.X_OK)):
            return path.absolute()
    return None


def find_tool(name):
    tool = lookup_tool(name)
    if not tool:
        raise SystemExit(f"Required tool {name!r} was not found on PATH outside the checkout.")
    return tool


def tools_and_environment(packaging):
    if sys.version_info < (3, 10):
        raise SystemExit("Python 3.10 or later is required.")
    if sys.platform not in ("win32", "linux"):
        raise SystemExit("The build supports Windows and Linux.")
    # Ignore legacy checkout-local packages even if PYTHONPATH points to them.
    sys.path[:] = installed_search_paths()
    for module, package in (("pycrate_asn1rt", "pycrate"), ("PyInstaller", "pyinstaller")):
        if module == "PyInstaller" and not packaging:
            continue
        if not installed_package(module):
            raise SystemExit(f"Missing Python package {package}. Install requirements.txt in this Python environment.")
    compiler = find_tool("clang.exe" if sys.platform == "win32" else os.environ.get("CC", "cc"))
    if sys.platform == "win32":
        triple = subprocess.check_output([str(compiler), "-dumpmachine"], text=True).strip().lower()
        if "mingw" not in triple and "windows-gnu" not in triple:
            raise SystemExit(f"Windows requires LLVM-MinGW clang on PATH. {compiler} targets {triple}.")
    cmake, ninja = find_tool("cmake"), find_tool("ninja")
    env = dict(os.environ)
    env["PATH"] = os.pathsep.join(path for path in os.get_exec_path() if outside_checkout(path))
    env["CC"] = str(compiler)
    env["PYTHONPATH"] = os.pathsep.join(map(str, (ROOT, ROOT / "src", ROOT / "scripts", BUILD)))
    return compiler, cmake, ninja, env


def cache_needs_reset(compiler, ninja):
    """Discard cached tool paths when PATH selects a different toolchain."""
    cache = NATIVE / "CMakeCache.txt"
    if not cache.exists():
        return False
    values = {}
    for line in cache.read_text(encoding="utf-8").splitlines():
        if line.startswith(("#", "//")) or "=" not in line or ":" not in line.split("=", 1)[0]:
            continue
        key, value = line.split("=", 1)
        values[key.split(":", 1)[0]] = value
    def same_path(value, expected):
        return bool(value) and os.path.normcase(os.path.realpath(value)) == os.path.normcase(os.path.realpath(expected))
    if not same_path(values.get("CMAKE_C_COMPILER"), compiler):
        return True
    if not same_path(values.get("CMAKE_MAKE_PROGRAM"), ninja):
        return True
    for key in ("CMAKE_AR", "CMAKE_RANLIB", "CMAKE_LINKER", "CMAKE_C_COMPILER_AR", "CMAKE_C_COMPILER_RANLIB"):
        value = values.get(key)
        if not value or value.endswith("-NOTFOUND"):
            continue
        resolved = lookup_tool(Path(value).name)
        if not Path(value).is_file() or not resolved or not same_path(value, resolved):
            return True
    return False


def build_native(compiler, cmake, ninja, env):
    run(sys.executable, "scripts/prepare.py", env=env)
    reset = ["--fresh"] if cache_needs_reset(compiler, ninja) else []
    run(cmake, *reset, "-S", ROOT, "-B", NATIVE, "-G", "Ninja",
        "-DCMAKE_BUILD_TYPE=Release", f"-DCMAKE_C_COMPILER={compiler}",
        f"-DCMAKE_MAKE_PROGRAM={ninja}", f"-DPython3_EXECUTABLE={sys.executable}", env=env)
    run(cmake, "--build", NATIVE, env=env)


def distribution_license(name):
    distribution = importlib.metadata.distribution(name)
    for entry in distribution.files or ():
        parts = entry.parts
        if not any(part.endswith(".dist-info") for part in parts):
            continue
        if entry.name.lower() in ("license", "license.txt", "copying", "copying.txt"):
            path = Path(distribution.locate_file(entry))
            if path.is_file():
                return path
    raise FileNotFoundError(f"License file missing from installed {name} distribution")


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def live_pyinstaller_imports():
    """Hidden imports needed only by the standalone live coder executable."""
    from live_schemas import PYCRATE_NAMESPACES
    return [f"--hidden-import={module}"
            for module in sorted({value[0] for value in PYCRATE_NAMESPACES.values()})]


def live_example_paths(examples_root):
    from live_schemas import SCHEMA_PATHS
    return [path for folder in SCHEMA_PATHS.values()
            for path in sorted((Path(examples_root) / Path(folder)).rglob("*.asn1"))]


def stage_support_files():
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    product = ROOT / "generator"
    manifest = RELEASE_DIR / "MANIFEST.json"
    if manifest.is_file():
        for key, digest in json.loads(manifest.read_text(encoding="utf-8"))["files"].items():
            if not key.startswith(("examples/", "reference/", "docs/", "licenses/")):
                continue
            path = RELEASE_DIR / key
            if not path.resolve().is_relative_to(RELEASE_DIR.resolve()):
                raise ValueError(f"Unexpected release path: {key}")
            if not (product / key).exists() and path.is_file() and sha(path) == digest:
                path.unlink()
    for name in ("README.md", "README.txt", "docs", "licenses", "examples", "reference"):
        source, target = product / name, RELEASE_DIR / name
        if source.is_dir():
            shutil.copytree(source, target, dirs_exist_ok=True)
        else:
            shutil.copy2(source, target)


def freeze_apps(env):
    from generator_pkg.bridge import bridge_filename
    from generator_pkg.network_signalling import PROTOCOLS
    from generator_pkg.release_schema import SCHEMAS
    from live_schemas import SCHEMA_PATHS
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    work = BUILD / "packaging" / RELEASE_PLATFORM
    work.mkdir(parents=True, exist_ok=True)
    env = dict(env, PYINSTALLER_CONFIG_DIR=str(work / "cache"))
    common = ["--noconfirm", "--clean", "--onefile", "--console",
              "--distpath", str(RELEASE_DIR), "--workpath", str(work / "work"),
              "--specpath", str(work), "--paths", str(ROOT / "src"), "--paths", str(BUILD),
              "--collect-submodules", "pycrate_asn1rt", "--exclude-module", "tkinter",
              "--exclude-module", "numpy", "--exclude-module", "matplotlib"]
    for release in SCHEMAS:
        common.extend(["--hidden-import", "rrc_r19" if release == "r19" else f"rrc_{release}_ref"])
    signalling = [f"--hidden-import=pycrate_asn1dir.{p.package}" for p in PROTOCOLS.values()]
    run(sys.executable, "-m", "PyInstaller", *common, "--name", "generator", *signalling,
        "--add-binary", f"{NATIVE / bridge_filename()}{os.pathsep}.", ROOT / "src/generator.py", env=env)
    examples = ROOT / "generator/examples"
    with tempfile.TemporaryDirectory(dir=work) as staging:
        archive = Path(staging) / "rrc-examples.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as out:
            for path in live_example_paths(examples):
                out.write(path, path.relative_to(examples).as_posix())
        icon = ["--icon", str(ROOT / "src/assets/crafting-table.ico")] if sys.platform == "win32" else []
        live_imports = live_pyinstaller_imports()
        run(sys.executable, "-m", "PyInstaller", *common, "--name", LIVE_NAME, *icon,
            *live_imports,
            "--add-data", f"{ROOT / 'src/live_coder_web'}{os.pathsep}src/live_coder_web",
            "--add-data", f"{archive}{os.pathsep}resources", ROOT / "src/live_coder.py", env=env)


def source_bundle():
    # The source archive includes project sources and generated schema modules.
    # Installed Python distributions remain external dependencies.
    own = ["README.md", "CHANGELOG.md", "CMakeLists.txt", "build.py", "requirements.txt",
           ".gitignore", ".gitattributes", "src", "scripts", "docs", "tests",
           "generator/README.md", "generator/README.txt", "generator/docs",
           "generator/examples", "generator/reference", "generator/licenses"]
    from generator_pkg.release_schema import SCHEMAS
    generated = []
    for release in SCHEMAS:
        generated.extend(("rrc_r19.py", "schema.sha256") if release == "r19" else
                         (f"rrc_{release}_ref.py", f"{release}-reference.sha256"))
    from live_schemas import PYCRATE_CLASS_PREFIXES, PYCRATE_NAMESPACES
    for release in PYCRATE_CLASS_PREFIXES:
        generated.extend((Path(PYCRATE_NAMESPACES[release][0] + ".py").name,
                          release + "-reference.sha256"))
    with zipfile.ZipFile(RELEASE_DIR / "source.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as out:
        for name in own:
            path = ROOT / name
            for file in path.rglob("*") if path.is_dir() else [path]:
                if include_source(file):
                    out.write(file, file.relative_to(ROOT).as_posix())
        for name in generated:
            out.write(BUILD / name, "build/" + name)


def include_source(path):
    return (path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
            and path.relative_to(ROOT).as_posix() not in LOCAL_UTILITIES)


def release_files():
    names = [EXECUTABLE, LIVE_EXECUTABLE, "README.md", "README.txt", "source.zip",
             "licenses/PyCrate-LGPL-2.1.txt", "licenses/PyInstaller.txt",
             "licenses/Python.txt", "licenses/asn1c.txt"]
    for folder in ("docs", "examples", "reference"):
        names.extend(path.relative_to(ROOT / "generator").as_posix()
                     for path in (ROOT / "generator" / folder).rglob("*") if path.is_file())
    return sorted(set(names))


def package(env):
    freeze_apps(env)
    stage_support_files()
    licenses = RELEASE_DIR / "licenses"
    shutil.copyfile(distribution_license("pycrate"), licenses / "PyCrate-LGPL-2.1.txt")
    shutil.copyfile(distribution_license("pyinstaller"), licenses / "PyInstaller.txt")
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    if python_license.is_file():
        shutil.copyfile(python_license, licenses / "Python.txt")
    elif not (licenses / "Python.txt").is_file():
        raise FileNotFoundError("Python license notice is missing")
    source_bundle()
    from generator_pkg import PRODUCT_NAME, VERSION
    files = {}
    for name in release_files():
        files[name] = sha(RELEASE_DIR / name)
    manifest = RELEASE_DIR / "MANIFEST.json"
    manifest.write_text(json.dumps({"product": PRODUCT_NAME, "version": VERSION,
        "platform": RELEASE_PLATFORM, "files": files}, indent=2) + "\n", encoding="utf-8")
    destination = RELEASE_DIR.with_suffix(".zip")
    with tempfile.TemporaryDirectory(dir=destination.parent) as staging:
        archive = Path(staging) / destination.name
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as out:
            for name in sorted([*files, "MANIFEST.json"]):
                out.write(RELEASE_DIR / name, RELEASE_DIR.name + "/" + name)
        archive.replace(destination)
    print(f"Built {destination}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codecs-only", action="store_true", help="Build native codecs without packaging")
    parser.add_argument("--validate", action="store_true", help="Run tests and portable release checks")
    parser.add_argument("--regenerate-examples", action="store_true", help="Regenerate checked-in corpus data")
    parser.add_argument("--compare", action="store_true", help="Run codec differential comparisons")
    args = parser.parse_args()
    if args.codecs_only and (args.validate or args.regenerate_examples):
        parser.error("--codecs-only cannot be combined with --validate or --regenerate-examples")
    compiler, cmake, ninja, env = tools_and_environment(not args.codecs_only)
    build_native(compiler, cmake, ninja, env)
    if args.regenerate_examples:
        sys.path.insert(0, str(ROOT / "scripts"))
        from corpus import DEFAULT_STAGES
        for stage in DEFAULT_STAGES:
            run(sys.executable, "-u", "-m", "corpus." + stage, env=env)
    if args.compare:
        run(sys.executable, "-u", "scripts/compare_codecs.py", env=env)
        run(sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_asn1_value.py", "-v", env=env)
    if args.validate:
        run(sys.executable, "-m", "unittest", "discover", "-v", "-s", "tests", env=env)
    if not args.codecs_only:
        # Import project code only after the generated schema and native build exist.
        sys.path[:0] = [str(ROOT / "src"), str(BUILD)]
        package(env)
        if args.validate:
            run(sys.executable, "scripts/verify_generator_release.py", env=env)


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.CalledProcessError, importlib.metadata.PackageNotFoundError) as exc:
        raise SystemExit(f"Build failed: {exc}") from exc
