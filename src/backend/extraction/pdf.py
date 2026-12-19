"""Local OCR for ruled, nine-column SPOX scans. No master data is used."""

import itertools
import re
from collections import Counter
from decimal import Decimal, localcontext
from functools import lru_cache
from hashlib import sha256
from threading import Lock

import cv2
import numpy as np
import pymupdf
from rapidocr_onnxruntime import RapidOCR

LOCK = Lock()
WIDTH = 2380
FIELDS = {
    "invoice": [
        "no",
        "po",
        "item",
        "description",
        "origin",
        "unit",
        "qty",
        "price",
        "amount",
    ],
    "packing": [
        "no",
        "po",
        "item",
        "description",
        "unit",
        "qty",
        "net",
        "gross",
        "package",
    ],
}
NUMBERS = {"qty", "price", "amount", "net", "gross", "total"}


@lru_cache(maxsize=1)
def model():
    return RapidOCR(intra_op_num_threads=3, inter_op_num_threads=1)


def classify(text):
    compact = re.sub(r"[^A-Z]", "", text.upper())
    signals = {
        "invoice": ["COMMERCIALINVOICE", "UNITPRICE", "AMOUNT"],
        "packing": ["PACKINGLIST", "NETWEIGHT", "GROSSWEIGHT", "PACKAGENO"],
    }
    found = {k: [t for t in keys if t in compact] for k, keys in signals.items()}
    hits = [k for k, t in found.items() if len(t) >= 2]
    return hits[0] if len(hits) == 1 else "unknown", found["invoice"] + found["packing"]


def normalize(key, text):
    value = text.strip().upper()
    if key in ("po", "item"):
        return re.sub(r"\s+", "", value)
    if key in NUMBERS:
        value = value.replace(" ", "")
        if re.fullmatch(r"\d{1,3}(,\d{3})+\.\d+", value):
            value = value.replace(",", "")
        elif re.fullmatch(r"\d{1,3}(\.\d{3})+,\d+", value):
            value = value.replace(".", "").replace(",", ".")
        elif re.fullmatch(r"\d+,\d{1,2}", value):
            value = value.replace(",", ".")
        elif key == "total" and re.fullmatch(r"\d{1,3}(\.\d{3})+\.\d{2}", value):
            whole, cents = value.rsplit(".", 1)
            value = whole.replace(".", "") + "." + cents
        return value if re.fullmatch(r"\d{1,16}(\.\d{1,12})?", value) else ""
    return value


def render(page, with_color=False):
    scale = WIDTH / page.rect.width
    if not 0.7 < page.rect.height / page.rect.width < 2:
        raise ValueError("Unsupported page shape")
    pix = page.get_pixmap(
        matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csGRAY
    )
    im = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width)
    small = cv2.resize((im < 160).astype("uint8") * 255, None, fx=0.4, fy=0.4)
    lines = cv2.HoughLinesP(
        small, 1, np.pi / 900, 110, minLineLength=300, maxLineGap=12
    )
    slopes = (
        []
        if lines is None
        else [
            np.degrees(np.arctan2(y2 - y, x2 - x))
            for x, y, x2, y2 in lines.reshape(-1, 4)
            if x2 - x > 300 and abs(y2 - y) < 40
        ]
    )
    angle = float(np.median(slopes)) if slopes else 0
    matrix = cv2.getRotationMatrix2D((pix.width / 2, pix.height / 2), angle, 1)
    size = (pix.width, pix.height)
    gray = cv2.warpAffine(im, matrix, size, borderValue=255)
    if not with_color:
        return gray
    rgb = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csRGB)
    image = np.frombuffer(rgb.samples, np.uint8).reshape(rgb.height, rgb.width, 3)
    return gray, cv2.warpAffine(image, matrix, size, borderValue=(255,) * 3)


def grid(gray):
    bw = (gray < 165).astype("uint8") * 255

    def segments(shape):
        mask = cv2.morphologyEx(bw, cv2.MORPH_OPEN, np.ones(shape, np.uint8))
        return [
            cv2.boundingRect(c)
            for c in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[
                0
            ]
        ]

    vertical = [b for b in segments((65, 1)) if b[3] > 550 and b[0] > 25 and b[2] < 40]
    groups = [[b for b in vertical if abs(b[1] - v[1]) < 22] for v in vertical]
    cluster = max(groups, key=len, default=[])
    xs = sorted(x + w // 2 for x, y, w, h in cluster)
    if len(xs) != 10 or min(np.diff(xs)) < 40:
        return [], []
    top = int(np.median([v[1] for v in cluster]))
    bottom = int(np.median([v[1] + v[3] for v in cluster]))
    ys = [top]
    for mid in sorted(
        y + h // 2 for x, y, w, h in segments((1, 130)) if w > 1150 and h < 35
    ):
        if ys[-1] + 25 < mid < bottom - 20:
            ys.append(mid)
    ys.append(bottom)
    return xs, ys


def strips(cell, *, preserve_marks=False):
    # Separate wrapped text lines first so identifiers are read in visual order.
    dark = cell < 165
    active = np.flatnonzero(dark.sum(axis=1) >= 3)
    groups = np.split(active, np.flatnonzero(np.diff(active) > 3) + 1)
    for index, g in enumerate(groups):
        if len(g) < 6:
            continue
        # An underscore can be a detached, one-pixel stroke below the baseline.
        # Include short marks but stop before the next wrapped line.
        limit = len(cell)
        if preserve_marks:
            for following in groups[index + 1 :]:
                if len(following) >= 6:
                    limit = following[0]
                    break
        end = min(limit, g[-1] + (10 if preserve_marks else 1))
        cols = np.flatnonzero(
            dark[g[0] : end].sum(axis=0) >= (1 if preserve_marks else 2)
        )
        if len(cols) < 3:
            continue
        start = max(0, g[0] - 4)
        if preserve_marks and index:
            start = max(start, groups[index - 1][-1] + 1)
        crop = cell[
            start : min(limit, g[-1] + (12 if preserve_marks else 5)),
            max(0, cols[0] - 4) : cols[-1] + 5,
        ]
        yield cv2.cvtColor(crop, cv2.COLOR_GRAY2BGR)


def recognize(cells, snippets):
    predictions = iter(model().text_rec(snippets)[0]) if snippets else iter(())
    for cell in cells:
        pieces = [next(predictions) for _ in range(cell.pop("count"))]
        cell["text"] = "\n".join(t for t, _ in pieces)
        cell["score"] = round(
            min((float(s) for _, s in pieces if np.isfinite(s)), default=0), 3
        )


def restores_marks(base, candidate):
    if not base or len(candidate) <= len(base):
        return False
    index = 0
    for char in candidate:
        if index < len(base) and char == base[index]:
            index += 1
        elif char != "_":
            return False
    return index == len(base)


def read_cells(gray, xs, bands):
    cells = []
    snippets = []
    items, expanded = [], []
    for top, bottom in bands:
        for column, (left, right) in enumerate(itertools.pairwise(xs)):
            image = gray[top + 6 : bottom - 6, left + 5 : right - 5]
            parts = list(strips(image))
            cells.append({"box": [left, top, right, bottom], "count": len(parts)})
            snippets.extend(parts)
            if column == 2:
                wide = list(strips(image, preserve_marks=True))
                items.append({"count": len(wide)})
                expanded.extend(wide)
    recognize(cells, snippets)
    recognize(items, expanded)
    for cell, wide in zip(cells[2::9], items, strict=True):
        cell["expanded"] = wide
        base = normalize("item", cell["text"])
        candidate = normalize("item", wide["text"])
        # Only restore separators automatically when every other character agrees.
        cell["use_expanded"] = restores_marks(base, candidate)
    return [cells[i : i + 9] for i in range(0, len(cells), 9)]


def reread(rows, gray, rgb):
    readings, images = [], []
    for row in rows:
        for index in (1, 8):
            cell = row[index]
            x, y, right, bottom = cell["box"]
            area = np.s_[y + 6 : bottom - 6, x + 5 : right - 5]
            color = rgb[area]
            variants = {"red": color[:, :, 0], "max": color.max(axis=2)}
            if index == 1:
                variants["blue"] = color[:, :, 2]
                variants.update({f"pad{n}": gray[area] for n in (1, 2, 3)})
            cell["reads"] = {}
            for name, image in variants.items():
                parts = list(strips(image))
                if name.startswith("pad"):
                    n = int(name[-1])
                    parts = [
                        cv2.copyMakeBorder(p, n, n, 2 * n, 2 * n, 0, value=(255,) * 3)
                        for p in parts
                    ]
                reading = {"count": len(parts)}
                cell["reads"][name] = reading
                readings.append(reading)
                images.extend(parts)
    recognize(readings, images)


def refine_invoice(rows):
    # Count only first-pass readings, never propagate a repaired PO.
    counts = Counter(normalize("po", r[1]["text"]) for r in rows)
    for row in rows:
        po = row[1]
        base = normalize("po", po["text"])
        alternatives = {normalize("po", r["text"]) for r in po["reads"].values()}
        supported = [
            s
            for s in alternatives
            if base
            and len(s) == len(base)
            and sum(a != b for a, b in zip(base, s)) == 1
            and counts[s] >= max(3, counts[base] * 4)
        ]
        if len(supported) == 1:
            po["refined"] = supported[0]
        amount = row[8]
        numbers = {normalize("amount", r["text"]) for r in amount["reads"].values()}
        qty = normalize("qty", row[6]["text"])
        price = normalize("price", row[7]["text"])
        if qty and price and len(numbers) == 1 and "" not in numbers:
            candidate = numbers.pop()
            original = normalize("amount", amount["text"])
            with localcontext() as ctx:
                ctx.prec = 64
                if Decimal(candidate) == Decimal(qty) * Decimal(price) and (
                    not original or Decimal(original) != Decimal(candidate)
                ):
                    amount["refined"] = candidate


def tokens(gray, offset=0):
    result, _ = model()(gray)
    return [
        {
            "text": text,
            "score": round(float(score), 3),
            "box": [
                int(box[0][0]),
                int(box[0][1]) + offset,
                int(box[2][0]),
                int(box[2][1]) + offset,
            ],
        }
        for box, text, score in result or []
    ]


def header(words):
    result = {}
    for word in words:
        text = word["text"].strip()
        for key, pattern in {
            "vendor": r"SELLER",
            "buyer": r"BUYER",
            "date": r"DATE",
            "invoice_no": r"INVOICE\s*(?:NO\.?|#)",
            "total": r"TOTAL(?:\s+AMOUNT)?",
        }.items():
            m = re.match(pattern, text, re.IGNORECASE)
            if not m or key in result:
                continue
            val = text[m.end() :].lstrip(" :.-")
            ref = word
            if not val or key == "total":
                near = [
                    w
                    for w in words
                    if w["box"][0] > word["box"][0] + 30
                    and abs(w["box"][1] - word["box"][1]) < 16
                ]
                if near:
                    ref = sorted(near, key=lambda w: w["box"][0])[
                        -1 if key == "total" else 0
                    ]
                    val = ref["text"]
            if val:
                result[key] = {**ref, "text": val}
        currency = re.search(r"\b(USD|EUR|VND|CNY|JPY)\b", text.upper())
        if currency:
            result["currency"] = {**word, "text": currency[1]}
    return result


def packing_totals(words):
    fields = {}
    for word in words:
        label = re.sub("[^A-Z]", "", word["text"].upper())
        if not label.startswith("TOTAL"):
            continue
        name = "net" if "NET" in label else "gross" if "GROSS" in label else "package"
        x, y = word["box"][:2]
        candidates = [
            w
            for w in words
            if w["box"][0] > x + 30
            and abs(w["box"][1] - y) < 24
            and re.match(r"\d", w["text"])
        ]
        if candidates:
            nearest = min(candidates, key=lambda w: w["box"][0])
            value = nearest["text"]
            if name != "package":
                value = re.sub(r"\s*KGS?\.?$", "", value, flags=re.IGNORECASE)
            fields[name] = {**nearest, "text": value}
    return fields


def read_document(blob):
    if not blob.startswith(b"%PDF-") or len(blob) > 16_000_000:
        raise ValueError("Expected PDF")
    pages = []
    previews = []
    with LOCK, pymupdf.open(stream=blob, filetype="pdf") as doc:
        if doc.needs_pass or not 1 <= len(doc) <= 6:
            raise ValueError("Unsupported document")
        for page in doc:
            gray, rgb = render(page, with_color=True)
            xs, ys = grid(gray)
            words = tokens(
                gray[: ys[1] if ys and ys[0] > gray.shape[0] * 0.18 else 440]
                if ys
                else gray
            )
            kind, reasons = classify(" ".join(w["text"] for w in words))
            if ys and ys[-1] < gray.shape[0] * 0.8:
                words += tokens(gray[ys[-1] : ys[-1] + 235], ys[-1])
            if (
                kind == "unknown"
                and not reasons
                and pages
                and xs
                and ys[0] < gray.shape[0] * 0.18
            ):
                previous = pages[-1]
                if (
                    previous["kind"] != "unknown"
                    and len(previous["xs"]) == 10
                    and max(abs(a - b) for a, b in zip(xs, previous["xs"])) < 30
                ):
                    kind = previous["kind"]
                    reasons = ["CONTINUATION_GRID"]
            skip = (
                1
                if ys
                and (
                    ys[0] > gray.shape[0] * 0.18
                    or (reasons and reasons != ["CONTINUATION_GRID"])
                )
                else 0
            )
            bands = [(a, b) for a, b in zip(ys[skip:], ys[skip + 1 :]) if b - a > 65]
            rows = read_cells(gray, xs, bands)
            if kind == "invoice":
                reread(rows, gray, rgb)
            fields = header(words)
            if kind == "packing" and ys:
                # A blank separator across the last two columns indicates merged groups.
                for index in (7, 8):
                    left, right = xs[index] + 8, xs[index + 1] - 8
                    boundaries = [
                        gray[y - 9 : y + 10, left:right] for y, _ in bands[1:]
                    ]
                    if boundaries and all(
                        np.mean(np.min(strip, axis=0) < 150) < 0.6
                        for strip in boundaries
                    ):
                        for row in rows:
                            row[index]["merged"] = True
                totals = [
                    w
                    for w in words
                    if w["text"].upper().startswith("TOTAL")
                    and w["box"][1] >= ys[-1] - 10
                ]
                if totals:
                    y = totals[0]["box"][1]
                    for w in words:
                        if abs(w["box"][1] - y) < 18:
                            for index, name in enumerate(
                                ("net", "gross", "package"), 6
                            ):
                                if xs[index] <= w["box"][0] < xs[index + 1]:
                                    fields[name] = w
                fields.pop("total", None)
                fields.update(
                    packing_totals(
                        totals
                        + [
                            w
                            for w in words
                            if w["box"][1] >= ys[-1] - 10
                            and not w["text"].upper().startswith("TOTAL")
                        ]
                    )
                )
            pages.append(
                {
                    "page": page.number + 1,
                    "kind": kind,
                    "signals": reasons,
                    "xs": xs,
                    "rows": rows,
                    "header": fields,
                    "words": words,
                    "size": [gray.shape[1], gray.shape[0]],
                    "language": "en"
                    if reasons and reasons != ["CONTINUATION_GRID"]
                    else "unknown",
                }
            )
            previews.append(
                cv2.imencode(
                    ".jpg",
                    cv2.resize(gray, None, fx=0.67, fy=0.67),
                    [cv2.IMWRITE_JPEG_QUALITY, 87],
                )[1].tobytes()
            )
    refine_invoice([row for p in pages if p["kind"] == "invoice" for row in p["rows"]])
    return {"sha256": sha256(blob).hexdigest(), "pages": pages}, previews
