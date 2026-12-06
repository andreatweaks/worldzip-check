from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
import warnings
from zipfile import ZipFile, ZipInfo

from worldzip import inspect

class WorldZipTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "backup.zip"

    def archive(self, pairs):
        with ZipFile(self.path, "w") as z:
            for name, content in pairs:
                z.writestr(name, content)

    def test_instance_with_world_and_regions(self):
        self.archive([("instance.cfg", b"x"), ("mmc-pack.json", b"{}"),
                      (".minecraft/saves/Cabin/level.dat", b"marker"),
                      (".minecraft/saves/Cabin/region/r.-2.0.mca", b"region")])
        result = inspect(self.path, ["Cabin"], verify=True)
        self.assertEqual(result["issues"], [])
        self.assertEqual(result["formats"], ["Possible Prism/MultiMC instance"])
        self.assertEqual(result["worlds"][0]["region_files"], 1)
        self.assertEqual(result["crc"], "passed")

    def test_pack_without_saves(self):
        self.archive([("manifest.json", b"{}"), ("overrides/options.txt", b"x")])
        result = inspect(self.path, ["Cabin"])
        self.assertEqual(result["formats"], ["Possible CurseForge pack"])
        self.assertEqual(result["missing_expected"], ["Cabin"])
        self.assertFalse(result["worlds"])

    def test_flat_and_old_only(self):
        self.archive([("level.dat", b"marker"), ("old/level.dat_old", b"marker")])
        result = inspect(self.path)
        self.assertEqual([(w["path"], w["level_dat"]) for w in result["worlds"]],
                         [(".", "present"), ("old", "missing")])

    def test_empty_level_dat_does_not_satisfy_expected(self):
        self.archive([("saves/Cabin/level.dat", b"")])
        self.assertEqual(inspect(self.path, ["Cabin"])["missing_expected"], ["Cabin"])

    def test_unsafe_duplicate_and_symlink(self):
        link = ZipInfo("linked/level.dat")
        link.create_system = 3
        link.external_attr = 0o120777 << 16
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            self.archive([("../level.dat", b"x"), ("ok/level.dat", b"x"),
                          ("ok/level.dat", b"x"), (link, b"target")])
        result = inspect(self.path)
        self.assertEqual([w["name"] for w in result["worlds"]], ["ok"])
        self.assertEqual(len(result["issues"]), 3)

    def test_corrupt_payload_crc(self):
        payload = b"unique uncompressed test bytes"
        self.archive([("Cabin/level.dat", payload)])
        data = self.path.read_bytes().replace(payload, b"x" + payload[1:], 1)
        self.path.write_bytes(data)
        self.assertEqual(inspect(self.path, verify=True)["crc"], "failed")

    def test_cli_unreadable_exit_2(self):
        run = subprocess.run([sys.executable, "worldzip.py", str(self.path)], capture_output=True)
        self.assertEqual(run.returncode, 2)
        self.assertIn(b"Cannot read archive", run.stderr)

if __name__ == "__main__":
    unittest.main()
