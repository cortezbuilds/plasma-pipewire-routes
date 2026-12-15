import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile


class PackageTest(unittest.TestCase):
    def test_install_payload_stands_alone(self):
        with tempfile.TemporaryDirectory(prefix="routes test ") as tmp:
            base = Path(tmp)
            subprocess.run(
                ["make", "-f", str(Path("Makefile").resolve()), "package"],
                check=True,
                stdout=subprocess.DEVNULL,
            )
            with ZipFile("dist/plasma-pipewire-routes.plasmoid") as archive:
                self.assertEqual(
                    set(archive.namelist()),
                    {
                        "metadata.json",
                        "LICENSE",
                        "contents/code/routes.py",
                        "contents/ui/main.qml",
                        "contents/ui/Routes.qml",
                        "contents/ui/Diagnostics.qml",
                    },
                )
                archive.extractall(base)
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
