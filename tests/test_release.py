"""Check the release as a reader would, without installing research packages."""

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit

from research_tools.archive import ROOT, STUDY
from research_tools.headlines import check


class ReleaseTests(unittest.TestCase):
    def test_local_document_links(self):
        docs = [ROOT / "README.md"]
        for folder in ("docs", "papers", "study"):
            docs.extend((ROOT / folder).rglob("*.md"))
        checked = 0
        for doc in docs:
            for href in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf8")):
                url = urlsplit(href)
                if url.scheme or not url.path:
                    continue
                dest = (doc.parent / unquote(url.path)).resolve()
                self.assertTrue(
                    dest.is_relative_to(ROOT) and dest.exists(), f"{doc}: {href}"
                )
                checked += 1
        print(f"{checked} local links resolve")

    def test_offline_from_another_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [sys.executable, "-B", "-S", str(ROOT / "research.py"), "check", "all"],
                cwd=tmp,
                text=True,
                capture_output=True,
                check=True,
            )
        for expected in (
            "20/20 declines",
            "76 layers",
            "9,600 replies",
            "both on floor",
        ):
            self.assertIn(expected, result.stdout)

    def test_changed_observation_fails_numerical_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp) / "v52/runs.csv"
            dst.parent.mkdir()
            shutil.copyfile(STUDY / "volume_results/v52/runs.csv", dst)
            rows = dst.read_text().splitlines()
            header = rows[0].split(",")
            i = header.index("loss")
            n = next(j for j, line in enumerate(rows) if ",greedy," in line)
            fields = rows[n].split(",")
            fields[i] = str(float(fields[i]) + 0.01)
            rows[n] = ",".join(fields)
            dst.write_text("\n".join(rows) + "\n")
            with self.assertRaises(ValueError):
                check("sampling", Path(tmp))

    def test_missing_and_corrupt_inputs_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "clean checkout"
            copy.mkdir()
            for name in ("research_tools", "papers", "docs"):
                shutil.copytree(
                    ROOT / name,
                    copy / name,
                    ignore=shutil.ignore_patterns("__pycache__"),
                )
            shutil.copyfile(ROOT / "research.py", copy / "research.py")
            for line in (ROOT / "docs/baseline.sha256").read_text().splitlines():
                name = line.split("  ", 1)[1]
                new = copy / "study" / name
                new.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(STUDY / name, new)

            def reject(action, paper, reason):
                result = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        "-S",
                        str(copy / "research.py"),
                        action,
                        paper,
                    ],
                    cwd=tmp,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(reason, result.stderr)
                self.assertNotIn("Verified ", result.stdout)

            reject("reproduce", "sampling", "fetch sampling")
            raw = copy / "data/planner/2dslam.zip"
            raw.parent.mkdir(parents=True)
            raw.write_bytes(b"bad download")
            reject("fetch", "control", "SHA-256 mismatch")
            self.assertEqual(raw.read_bytes(), b"bad download")
            (copy / "study/v50.py").write_bytes(b"changed")
            reject("check", "inference", "study/v50.py")


if __name__ == "__main__":
    unittest.main()
