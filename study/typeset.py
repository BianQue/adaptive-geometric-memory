import pymupdf as pdf
from pathlib import Path
import typst

try:
    typst.compile("manuscript.typ", output="manuscript.pdf")
except typst.TypstError as exc:
    print(exc.diagnostic)
    raise
doc = pdf.open("manuscript.pdf")
Path("rerun").mkdir(exist_ok=True)
for i, p in enumerate(doc):
    text = p.get_text().splitlines()
    print(i+1, len(text), text[1:3],text[-3:-1])
    p.get_pixmap(matrix=pdf.Matrix(.9,.9)).save(f"rerun/page{i+1}.png")
