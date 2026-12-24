"""Compile only the requested paper and compare page content to the release."""

import subprocess
import sys

import pymupdf

from .archive import ROOT, STUDY, workspace


def build(paper, files):
    names = [paper]
    if paper != "sampling":
        names.append(paper + "_supplement")
    selected = {stem + ".typ" for stem in names}
    mains = {
        stem + ".typ"
        for stem in (
            "inference",
            "control",
            "sampling",
            "inference_supplement",
            "control_supplement",
        )
    }
    work = workspace(
        "build-" + paper,
        (
            name
            for name in files
            if name == "split_typeset.py"
            or name.endswith(".svg")
            or (name.endswith(".typ") and (name not in mains or name in selected))
        ),
    )
    with (work / "typeset.log").open("wb") as log:
        subprocess.run(
            [sys.executable, "-I", "-X", "utf8", "split_typeset.py"],
            cwd=work,
            stdout=log,
            check=True,
        )
    for stem in names:
        pdf = stem + ".pdf"
        with pymupdf.open(STUDY / pdf) as ref, pymupdf.open(work / pdf) as new:
            if len(ref) != len(new):
                raise ValueError(f"{pdf} page count differs")
            for i, page in enumerate(ref):
                actual = new[i]
                if (
                    page.rect != actual.rect
                    or page.get_text() != actual.get_text()
                    or page.get_pixmap().samples != actual.get_pixmap().samples
                ):
                    raise ValueError(
                        f"{pdf} page {i + 1}: text, dimensions or pixels differ"
                    )
            print(f"{pdf}: {len(ref)} pages match text and pixels")


def manuscript(paper):
    """Render the revision without replacing the review copy."""
    import typst

    folder = ROOT / "papers" / paper / "revision"
    work = workspace("manuscript-" + paper, ())
    output, warnings = typst.compile_with_warnings(
        str(folder / "paper.typ"), root=str(ROOT)
    )
    if warnings:
        raise ValueError(f"{paper}: {warnings}")
    path = work / (paper + ".pdf")
    path.write_bytes(output)
    with pymupdf.open(folder / "paper.pdf") as ref, pymupdf.open(path) as actual:
        if not len(ref) or len(ref) != len(actual):
            raise ValueError(f"{paper}: page count differs")
        for i, page in enumerate(actual):
            baseline = ref[i]
            if (
                page.rect != baseline.rect
                or page.get_text() != baseline.get_text()
                or page.get_pixmap().samples != baseline.get_pixmap().samples
            ):
                raise ValueError(
                    f"{paper}: page {i + 1} differs in dimensions, text, or pixels"
                )
        print(f"{paper}: {len(actual)} revised pages match text and pixels")
