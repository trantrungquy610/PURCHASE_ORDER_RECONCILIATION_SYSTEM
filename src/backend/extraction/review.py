"""Keep OCR observations immutable and turn reviewed pages into canonical lines."""

from .pdf import FIELDS, NUMBERS, normalize

HEADER = (
    "vendor",
    "buyer",
    "invoice_no",
    "date",
    "currency",
    "total",
    "net",
    "gross",
    "package",
)


def initial_value(key, cell):
    if cell.get("merged"):
        return ""
    if key in ("po", "amount") and cell.get("refined"):
        return cell["refined"]
    if key == "item" and cell.get("use_expanded"):
        return normalize(key, cell["expanded"]["text"])
    return normalize(key, cell["text"])


def draft(original):
    pages = []
    for p in original:
        kind = p["kind"]
        rows = []
        for row in p["rows"]:
            keys = FIELDS.get(kind, [""] * 9)
            rows.append([initial_value(k, c) for k, c in zip(keys, row)] + [""])
        pages.append(
            {
                "kind": kind,
                "header": {
                    k: normalize(k, p["header"].get(k, {}).get("text", ""))
                    for k in HEADER
                },
                "rows": rows,
            }
        )
    return pages


def changes(before, after):
    if len(before) != len(after):
        raise ValueError("Số trang không hợp lệ.")
    log = []
    for page, (a, b) in enumerate(zip(before, after), 1):

        def record(field, old, new, number=None, page=page):
            if old != new:
                log.append(
                    {
                        "page": page,
                        "row": number,
                        "field": field,
                        "before": old,
                        "after": new,
                    }
                )

        record("kind", a["kind"], b["kind"])
        if set(b["header"]) != set(HEADER) or len(b["rows"]) != len(a["rows"]):
            raise ValueError("Cấu trúc dữ liệu đã thay đổi.")
        for field in HEADER:
            record(field, a["header"][field], b["header"][field])
        for n, (left, right) in enumerate(zip(a["rows"], b["rows"]), 1):
            if len(right) != 10:
                raise ValueError("Sai số cột.")
            names = FIELDS.get(b["kind"], list(range(1, 10))) + ["mfg"]
            for field, x, y in zip(names, left, right):
                record(field, x, y, n)
    return log


def prepared(original, pages):
    tables = {"invoice": [], "packing": []}
    headers = {}
    if len(original) != len(pages):
        raise ValueError("Thiếu trang.")
    for index, (p, raw) in enumerate(zip(pages, original), 1):
        kind = p["kind"]
        if kind not in FIELDS or not p["rows"]:
            raise ValueError(f"Trang {index} chưa phân loại hoặc không có bảng hỗ trợ.")
        info = headers.setdefault(str(raw["file"]), {})
        info.update({k: v for k, v in p["header"].items() if v})
    for index, (p, raw) in enumerate(zip(pages, original), 1):
        kind = p["kind"]
        keys = FIELDS[kind]
        for n, (values, cells) in enumerate(
            zip(p["rows"], raw["rows"], strict=True), 1
        ):
            data = {k: normalize(k, v) for k, v in zip(keys, values)}
            for k, v in zip(keys, values):
                if k in NUMBERS and v and not data[k]:
                    raise ValueError(f"Trang {index}, dòng {n}: kiểm tra cột {k}.")
            if kind == "invoice":
                data["currency"] = headers[str(raw["file"])].get("currency", "").upper()
                data["mfg"] = normalize("mfg", values[9])
            tables[kind].append(
                {
                    "sheet": index,
                    "row": n,
                    "page": raw["page"],
                    "file": raw["file"],
                    "raw": {k: c["text"] for k, c in zip(keys, cells)},
                    "formulas": {},
                    "data": data,
                    "ocr": {
                        k: {"box": c["box"], "score": c["score"]}
                        for k, c in zip(keys, cells)
                    },
                }
            )
    if not all(tables.values()):
        raise ValueError("Cần đủ cả Invoice và Packing List.")
    return tables, headers
