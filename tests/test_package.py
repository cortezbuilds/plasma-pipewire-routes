import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from tools.package import ROOT, archive


class PackageTest(unittest.TestCase):
    def test_build_is_reproducible_and_excludes_local_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            shutil.copytree(ROOT / "package", root / "package")
            shutil.copy(ROOT / "LICENSE", root)
            bundle = root / "routes.plasmoid"
            archive(root, bundle)
            expected = bundle.read_bytes()
            ui = root / "package/contents/ui"
            (ui / "Scratch.qml").write_text("local notes")
            os.utime(ui / "main.qml", (1600000000, 1600000000))
            (ui / "main.qml").chmod(0o755)
            archive(root, bundle)
            self.assertEqual(bundle.read_bytes(), expected)

            (ui / "main.qml").unlink()
            with self.assertRaises(ValueError):
                archive(root, bundle)
            (ui / "main.qml").symlink_to(ui / "Scratch.qml")
            with self.assertRaises(ValueError):
                archive(root, bundle)
            self.assertEqual(bundle.read_bytes(), expected)

    def test_arch_version_matches_metadata(self):
        version = json.loads((ROOT / "package/metadata.json").read_text())["KPlugin"][
            "Version"
        ]
        self.assertRegex(version, r"^[0-9]+\.[0-9]+\.[0-9]+$")
        self.assertIn(f"pkgver={version}", (ROOT / "PKGBUILD").read_text().splitlines())

    def test_install_payload_stands_alone(self):
        with tempfile.TemporaryDirectory(prefix="routes test ") as tmp:
            base = Path(tmp)
            destination = base / "routes.plasmoid"
            archive(ROOT, destination)
            with ZipFile(destination) as bundle:
                self.assertEqual(
                    set(bundle.namelist()),
                    {
                        "metadata.json",
                        "LICENSE",
                        "contents/code/routes.py",
                        "contents/ui/main.qml",
                        "contents/ui/RouteStatus.qml",
                        "contents/ui/Dashboard.qml",
                        "contents/ui/Routes.qml",
                        "contents/ui/Diagnostics.qml",
                    },
                )
                self.assertEqual(len(bundle.namelist()), 8)
                bundle.extractall(base)
            plugin = json.loads((base / "metadata.json").read_text())["KPlugin"]
            self.assertEqual(plugin["Id"], "com.cortezbuilds.hdmihealth")
            for path in (base / "contents").rglob("*"):
                if path.is_file():
                    for token in (
                        "/home/",
                        "/Projects/",
                        ".worktrees/",
                        "hdmi-audio-report",
                        "index.html",
                    ):
                        self.assertNotIn(token, path.read_text())
            # Even without PipeWire installed the public entry point explains the problem.
            run = subprocess.run(
                [sys.executable, "-I", str(base / "contents/code/routes.py")],
                cwd=tmp,
                capture_output=True,
                check=True,
                env={**os.environ, "PATH": tmp, "HOME": tmp},
            )
            result = json.loads(run.stdout)
            self.assertEqual(result["state"], "unknown")
            self.assertIn("pw-dump", result["reason"])
            self.assertEqual(result["tools"], {})
