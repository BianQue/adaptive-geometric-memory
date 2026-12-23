"""Compile the articles and supplements; leave the original archive untouched."""

from pathlib import Path

import pymupdf
import typst

for name in (
    "control",
    "inference",
    "sampling",
    "inference_supplement",
    "control_supplement",
):
    if not Path(name + ".typ").exists():
        continue
    try:
        output = typst.compile(name + ".typ")
    except typst.TypstError as e:
        print(e.diagnostic)
        raise
    with pymupdf.open(stream=output, filetype="pdf") as doc:
        for p in doc:
            blocks = [b for b in p.get_text("blocks") if 53 < b[1] < 790]
            assert blocks and all(
                b[0] > 41 and b[2] < p.rect.width - 41 and b[3] < 794 for b in blocks
            ), (
                name,
                p.number,
                [
                    (b[:4], b[4][:44])
                    for b in blocks
                    if b[0] < 42 or b[2] > p.rect.width - 42 or b[3] >= 794
                ],
            )
            print(
                name,
                p.number + 1,
                round(max(b[3] for b in blocks)),
                blocks[0][4][:33].strip(),
                blocks[-1][4][-42:].strip(),
            )
    Path(name + ".pdf").write_bytes(output)
