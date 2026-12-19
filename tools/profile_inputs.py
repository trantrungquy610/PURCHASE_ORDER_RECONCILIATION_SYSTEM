"""Read-only audit for this delivery only. Emit counts, never source values."""
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

import numpy as np
from openpyxl import load_workbook
import pymupdf as fitz
from rapidocr_onnxruntime import RapidOCR
import xlrd

ROOT = Path(__file__).resolve().parents[1] / "assignment/original"


def norm(value):
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return "" if value is None else str(value).strip().upper()


def sheets(path):
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        for sheet in wb:
            rows = [tuple(map(norm, row)) for row in sheet.values
                    if any(v is not None for v in row)]
            print(sheet.sheet_state, sheet.max_row, sheet.max_column, "nonempty", len(rows))
            yield rows
    finally:
        wb.close()


def references():
    first, second = [s[1:] for s in sheets(next(ROOT.glob("POD*.xlsx")))]
    master, = [s[1:] for s in sheets(next(ROOT.glob("Ecus*.xlsx")))]
    parts = Counter(r[0] for r in master if r[0])
    print("ECUS keys, repeated", len(parts), sum(n > 1 for n in parts.values()))
    print("ECUS missing customs, conversion, HS", [sum(not r[i] for r in master) for i in (5, 7, 9)])
    left, right = ({r[2:4]: r for r in rows} for rows in (first, second))
    if len(left) != len(first) or len(right) != len(second) or left.keys() != right.keys():
        raise ValueError("D365 key layout changed, inspect sheets separately")
    changes = Counter(i+1 for key in left for i, (a,b) in enumerate(zip(left[key],right[key])) if a != b)
    print("D365 same rows, changed columns", sum(left[k] == right[k] for k in left), changes)
    if set(changes) - {15, 17}:
        raise ValueError("Recheck D365 differences before using the first sheet")
    index = defaultdict(list)
    for r in first:
        index[r[2],r[5]].append(r)
    print("POs, repeated PO/item, missing MFG, ECUS hits", len({r[2] for r in first}),
          sum(len(v)>1 for v in index.values()), sum(not r[15] for r in first),
          sum(r[5] in parts for r in first))
    return first, index, parts


def workbook(index, parts):
    path, = ROOT.glob("*/*.xlsx")
    _, inv, pl = sheets(path)
    rows = [r for r in inv if r[0].isdigit() and r[1] and r[2]]
    packs = [r for r in pl if r[0].isdigit() and r[1] and r[2]]
    print("Invoice lines per PO", sorted(Counter(r[1] for r in rows).values()))
    print("PL lines, equal PO/item/unit/qty multiset", len(packs),
          Counter((r[1],r[2],r[5],r[6]) for r in rows) ==
          Counter((r[1],r[2],r[4],r[5]) for r in packs))
    print("ECUS candidates per row", Counter(parts[r[2]] for r in rows))
    print("D365 candidates per row", Counter(len(index.get(r[1:3], [])) for r in rows))
    pairs = [(r, index[r[1:3]][0]) for r in rows if len(index.get(r[1:3], [])) == 1]
    print("equal qty, price, amount", [sum(Decimal(r[i]) == Decimal(d[j]) for r,d in pairs)
                                       for i,j in ((6,6),(7,8),(8,9))])
    print("same unit, missing MFG", sum(r[5] == d[7] for r,d in pairs), sum(not d[15] for _,d in pairs))
    print("amount arithmetic OK", sum(Decimal(r[6])*Decimal(r[7]) == Decimal(r[8]) for r in rows))
    wb = load_workbook(path, read_only=True, data_only=False)
    try:
        _, invoice, packing = wb.worksheets
        linked = 0
        for number, row in enumerate(packing.iter_rows(min_row=13,max_row=61,max_col=6),13):
            for cell, col in zip(row, "ABCDFG"):
                expected = f"={invoice.title}!{col}{number}"
                linked += str(cell.value).replace("'","").replace("$","") == expected
        print("direct PL references", linked)
    finally:
        wb.close()


def pdf_probe(path, invoice, ocr, pos, index, parts):
    # Geometry is specific to the supplied scans. Never treat OCR votes as corrections.
    def read(page, rect, scale):
        pix = page.get_pixmap(matrix=fitz.Matrix(scale,scale), clip=fitz.Rect(*rect))
        image = np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width,3)
        result, _ = ocr(image,use_det=False,use_cls=False)
        return norm(result[0][0]) if result else ""

    votes = []
    item_hits = pair_hits = 0
    with fitz.open(path) as doc:
        for page in doc:
            words = page.get_text("words")
            for x,y,_,bottom,word,*_ in sorted(words,key=lambda w:w[1]):
                if not (35 < x < 65 and len(word)>10 and sum(c.isdigit() for c in word)>=4
                        and (page.number or y>300)):
                    continue
                rect = (x-2,y-2,x+(64 if invoice else 60),bottom+2)
                candidates = {read(page,rect,s) for s in (4,5,6)} & pos
                votes.append(candidates)
                start = x+(65 if invoice else 61)
                end = start+(84 if invoice else 90)
                lines = sorted({round(b) for a,b,*_ in words if abs(a-start)<3 and y-10<b<y+15})
                item = "".join(read(page,(start-2,b-1,end,b+10),5) for b in lines).replace(" ","")
                item_hits += item in parts
                pair_hits += any((po,item) in index for po in candidates)
    print("Invoice" if invoice else "PL", "anchors, PO hits, ECUS item hits, PO/item hits",
          len(votes), sum(bool(v) for v in votes), item_hits, pair_hits)
    return votes


def main():
    first, index, parts = references()
    workbook(index, parts)
    for path in sorted(ROOT.glob("*/PC*.xls")):
        sheet = xlrd.open_workbook(path).sheet_by_index(0)
        print("auxiliary rows, cols, filled item codes", sheet.nrows-1, sheet.ncols,
              sum(bool(v) for v in sheet.col_values(1)[1:]))
    ocr = RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)
    pos = {r[2] for r in first}
    for kind in ("INV", "PL"):
        path, = ROOT.glob(f"*/*-{kind}*.pdf")
        votes = pdf_probe(path,kind=="INV",ocr,pos,index,parts)
        hits = set().union(*votes)
        subset = [r for r in first if r[2] in hits]
        print("POs, D365 lines, unique ECUS mappings", len(hits), len(subset),
              sum(parts[r[5]] == 1 for r in subset))


if __name__ == "__main__":
    main()
