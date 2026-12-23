"""Run a pinned study in a fresh directory, leaving the references read-only."""

import json
import os
import platform
import subprocess
import sys
from importlib.metadata import distributions

from .archive import BASELINE, RESULTS, prepare_data, workspace


def compare(src, dst, omit=()):
    import numpy as np

    def names(folder):
        return {
            p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()
        }

    expected = names(src) - set(omit)
    actual = names(dst)
    if not expected or expected != actual:
        raise ValueError(f"{dst}: differing file set {expected ^ actual}")
    for name in sorted(expected):
        a, b = src / name, dst / name
        if a.suffix == ".npz":
            with (
                np.load(a, allow_pickle=False) as x,
                np.load(b, allow_pickle=False) as y,
            ):
                if set(x.files) != set(y.files):
                    raise ValueError(f"{b}: array keys differ")
                for key in x.files:
                    ref, new = x[key], y[key]
                    if ref.dtype != new.dtype or not np.array_equal(ref, new):
                        raise ValueError(f"{b}: array {key} differs")
        elif a.read_bytes() != b.read_bytes():
            raise ValueError(f"{b}: differs from {a}")
    print(f"{dst.name}: matched {len(expected)} files", flush=True)


class Run:
    def __init__(self, paper, files, references):
        self.paper = paper
        self.commands = []
        self.work = workspace(
            paper,
            (
                name
                for name in files
                if name.endswith(".py") or name.startswith(("upstream/", *references))
            ),
        )
        prepare_data(paper, work=self.work)

    def python(self, *args):
        args = list(map(str, args))
        env = {
            k: v
            for k, v in os.environ.items()
            if k.upper()
            not in {"PYTHONPATH", "PYTHONHOME", "PYTHONOPTIMIZE", "PYTHONSAFEPATH"}
        }
        cmd = [sys.executable, "-s", "-B", "-X", "utf8", *args]
        print("Running", *args, flush=True)
        with (self.work / "run.log").open("ab") as log:
            log.write(("\n$ python " + " ".join(args) + "\n").encode())
            log.flush()
            result = subprocess.run(
                cmd,
                cwd=self.work,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=False,
            )
        if result.returncode:
            tail = (self.work / "run.log").read_text(encoding="utf8", errors="replace")[
                -1600:
            ]
            raise RuntimeError(
                f"{args[0]} failed ({result.returncode}); see {self.work / 'run.log'}\n{tail}"
            )
        self.commands.append(args)

    def match(self, study, omit=()):
        compare(RESULTS / study, self.work / "output" / study, omit)

    def finish(self):
        report = {
            "paper": self.paper,
            "baseline": BASELINE,
            "python": sys.version,
            "platform": platform.platform(),
            "packages": {d.name: d.version for d in distributions()},
            "commands": self.commands,
        }
        (self.work / "verified.json").write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf8"
        )
        print(f"Verified {self.paper}: {self.work / 'output'}", flush=True)
