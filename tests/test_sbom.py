import json
import tempfile
import unittest
from pathlib import Path

import pytest

from scripts.generate_sbom import read_lock, write_sbom


class SbomTests(unittest.TestCase):
    @pytest.mark.unit
    @pytest.mark.semantic
    def test_generates_sorted_purls_from_pinned_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lock = root / "requirements.lock"
            output = root / "SBOM.cdx.json"
            lock.write_text("zeta==2.0\nAlpha_Pkg==1.0\n", encoding="utf-8")
            write_sbom(lock, output, "1.2.7")
            data = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual([item["name"] for item in data["components"][:2]], ["Alpha_Pkg", "zeta"])
            self.assertEqual(data["components"][0]["purl"], "pkg:pypi/alpha-pkg@1.0")
            self.assertEqual(data["components"][-2]["name"], "VcXsrv")
            self.assertEqual(data["components"][-1]["name"], "PuTTY plink")

    def test_sbom_includes_vcxsrv_component(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lock = root / "requirements.lock"
            output = root / "SBOM.cdx.json"
            lock.write_text("zeta==2.0\n", encoding="utf-8")
            write_sbom(lock, output, "1.2.7")
            data = json.loads(output.read_text(encoding="utf-8"))
            by_name = {item["name"]: item for item in data["components"]}
            vcxsrv = by_name["VcXsrv"]
            self.assertEqual(vcxsrv["version"], "21.1.16.1")
            self.assertIn({"license": {"id": "GPL-3.0-or-later"}}, vcxsrv["licenses"])
            self.assertTrue(
                any(
                    "https://github.com/marchaesen/vcxsrv" in ref.get("url", "")
                    for ref in vcxsrv["externalReferences"]
                )
            )
            self.assertTrue(
                any(
                    entry.get("alg") == "SHA-256"
                    and entry.get("content")
                    == "DF7FED8F49665D0592528AB6BE9D07111EA73C6848283D128B77690E05B8F90B"
                    for entry in vcxsrv["hashes"]
                )
            )

    def test_sbom_includes_pinned_putty_component(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lock = root / "requirements.lock"
            output = root / "SBOM.cdx.json"
            lock.write_text("zeta==2.0\n", encoding="utf-8")
            write_sbom(lock, output, "1.2.7")
            data = json.loads(output.read_text(encoding="utf-8"))
            putty = {item["name"]: item for item in data["components"]}["PuTTY plink"]
            self.assertEqual(putty["version"], "0.85")
            self.assertEqual(putty["licenses"], [{"license": {"id": "MIT"}}])
            self.assertEqual(
                putty["hashes"],
                [{"alg": "SHA-256", "content": "969f36879d5716aa1a9811f43a6a6510e8f08372dbeb9695b810b9c776f39c75"}],
            )

    @pytest.mark.unit
    @pytest.mark.semantic
    def test_selects_platform_markers_for_mac_intel_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            lock = Path(directory) / "requirements.lock"
            lock.write_text(
                'cryptography==50.0.0; sys_platform != "darwin" or platform_machine != "x86_64"\n'
                'cryptography==48.0.1; sys_platform == "darwin" and platform_machine == "x86_64"\n',
                encoding="utf-8",
            )
            assert read_lock(lock, {"sys_platform": "darwin", "platform_machine": "x86_64"}) == [
                ("cryptography", "48.0.1")
            ]


if __name__ == "__main__":
    unittest.main()
