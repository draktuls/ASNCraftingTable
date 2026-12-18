"""Checks for the installed-tool build entry point."""
import os
import importlib.util
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("project_build", Path(__file__).resolve().parents[1] / "build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


class BuildTests(unittest.TestCase):
    def test_live_packaging_uses_canonical_modules_and_schema_folders(self):
        sys.path.insert(0, str(build.ROOT / "src"))
        try:
            imports = build.live_pyinstaller_imports()
            self.assertEqual(imports, [
                "--hidden-import=pycrate_asn1dir.RRCLTE",
                "--hidden-import=pycrate_asn1dir.RRCNR",
                "--hidden-import=rrc_lte_r11_ref",
                "--hidden-import=rrc_nb_iot_r13_ref",
                "--hidden-import=rrc_nr_r15_ref",
            ])
            with tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                for folder in ("r11/umts", "r11/lte", "r3/umts", "r14/umts", "r19/umts",
                               "r13/nb-iot", "r15/nr", "r18/lte", "r18/nb-iot", "r18/nr"):
                    path = root / folder / "sample.asn1"
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text("x")
                for folder in ("lte/r11", "nb-iot/r13", "nr/r15"):
                    path = root / folder / "legacy.asn1"
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text("legacy")
                paths = build.live_example_paths(root)
                self.assertEqual({path.relative_to(root).as_posix() for path in paths}, {
                    "r11/umts/sample.asn1", "r11/lte/sample.asn1", "r3/umts/sample.asn1",
                    "r14/umts/sample.asn1", "r19/umts/sample.asn1",
                    "r13/nb-iot/sample.asn1", "r15/nr/sample.asn1",
                    "r18/lte/sample.asn1", "r18/nb-iot/sample.asn1", "r18/nr/sample.asn1",
                })
                actual = {p.relative_to(root).as_posix() for p in paths}
                self.assertFalse(any(path.startswith(("lte/r11/", "nb-iot/r13/", "nr/r15/"))
                                     for path in actual))
                self.assertNotIn("rrc_lte-r18_ref", " ".join(imports))
                self.assertNotIn("rrc_nr-r18_ref", " ".join(imports))
        finally:
            sys.path.remove(str(build.ROOT / "src"))

    def test_local_utilities_are_excluded_from_source_bundle(self):
        for name in build.LOCAL_UTILITIES:
            with self.subTest(name=name):
                self.assertFalse(build.include_source(build.ROOT / name))
        self.assertTrue(build.include_source(build.ROOT / "scripts/corpus/schedule_plan.py"))

    def test_windows_rejects_msvc_target_before_configuring(self):
        with patch.object(build.sys, "platform", "win32"), \
             patch.object(build.sys, "path", list(sys.path)), \
             patch.object(build, "installed_package", return_value=True), \
             patch.object(build, "find_tool", return_value=Path("clang.exe")) as find, \
             patch.object(build.subprocess, "check_output", return_value="x86_64-pc-windows-msvc"):
            with self.assertRaisesRegex(SystemExit, "LLVM-MinGW"):
                build.tools_and_environment(False)
            find.assert_called_once_with("clang.exe")

    def test_python_search_excludes_checkout_local_packages(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            checkout, installed = root / "checkout", root / "site-packages"
            legacy = checkout / ".deps"
            legacy.mkdir(parents=True)
            installed.mkdir()
            with patch.object(build, "ROOT", checkout), patch.object(
                    build.sys, "path", [str(legacy), str(checkout), str(installed), ""]):
                self.assertEqual(build.installed_search_paths(), [str(installed)])
                spec = SimpleNamespace(origin=str(legacy / "package/__init__.py"),
                                       submodule_search_locations=[str(legacy / "package")])
                with patch.object(build.importlib.util, "find_spec", return_value=spec):
                    self.assertFalse(build.installed_package("package"))
                spec = SimpleNamespace(origin=str(installed / "package/__init__.py"),
                                       submodule_search_locations=[str(installed / "package")])
                with patch.object(build.importlib.util, "find_spec", return_value=spec):
                    self.assertTrue(build.installed_package("package"))

    def test_tool_lookup_excludes_checkout_and_implicit_current_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            checkout, tools = root / "checkout", root / "tools"
            checkout.mkdir()
            tools.mkdir()
            name = "tool.exe" if os.name == "nt" else "tool"
            for folder in (checkout, tools):
                (folder / name).write_bytes(b"tool")
                (folder / name).chmod(0o755)
            with patch.object(build, "ROOT", checkout), patch.dict(
                    os.environ, {"PATH": os.pathsep.join(("", str(checkout), str(tools)))}):
                self.assertEqual(build.lookup_tool(name), tools / name)
                self.assertIsNone(build.lookup_tool(str(checkout / name)))

    def test_cache_resets_when_compiler_or_ninja_changes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            compiler, ninja = root / "clang", root / "ninja"
            cache = root / "CMakeCache.txt"
            compiler.touch()
            ninja.touch()
            with patch.object(build, "NATIVE", root):
                self.assertFalse(build.cache_needs_reset(compiler, ninja))
                cache.write_text(f"CMAKE_C_COMPILER:FILEPATH={compiler}\n"
                                 f"CMAKE_MAKE_PROGRAM:FILEPATH={ninja}\n")
                self.assertFalse(build.cache_needs_reset(compiler, ninja))
                self.assertTrue(build.cache_needs_reset(root / "other", ninja))
                self.assertTrue(build.cache_needs_reset(compiler, root / "other"))

    def test_manifest_ignores_unmanaged_release_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            release = root / "release"
            product = root / "generator"
            (product / "examples").mkdir(parents=True)
            (release / "examples").mkdir(parents=True)
            (product / "examples/known.asn1").write_text("known")
            (release / "examples/known.asn1").write_text("known")
            (release / "examples/unmanaged.asn1").write_text("unmanaged")
            for name in (build.EXECUTABLE, build.LIVE_EXECUTABLE, "README.md", "README.txt",
                         "source.zip", "licenses/PyCrate-LGPL-2.1.txt",
                         "licenses/PyInstaller.txt", "licenses/Python.txt", "licenses/asn1c.txt"):
                path = release / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("test")
            # Exercise the same source-driven file selection used by packaging.
            with patch.object(build, "ROOT", root), patch.object(build, "RELEASE_DIR", release):
                names = build.release_files()
            self.assertIn("examples/known.asn1", names)
            self.assertNotIn("examples/unmanaged.asn1", names)


if __name__ == "__main__":
    unittest.main()
