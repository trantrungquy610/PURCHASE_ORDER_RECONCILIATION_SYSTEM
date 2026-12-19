"""Evaluate detected item cells locally. Never log predictions or labels."""

import argparse
import json
from pathlib import Path

from src.backend.extraction.excel import extract
from src.backend.extraction.pdf import normalize, read_document
from src.backend.extraction.review import initial_value


def distance(expected, actual):
    previous = list(range(len(actual) + 1))
    for i, left in enumerate(expected, 1):
        row = [i]
        for j, right in enumerate(actual, 1):
            row.append(
                min(row[-1] + 1, previous[j] + 1, previous[j - 1] + (left != right))
            )
        previous = row
    return previous[-1]


def observations(paths):
    result = {}
    seen = set()
    for path in paths:
        document, _ = read_document(path.read_bytes())
        digest = document["sha256"]
        if digest in seen:
            raise ValueError("PDF trùng nội dung.")
        seen.add(digest)
        for page in document["pages"]:
            kind = page["kind"]
            if kind == "unknown" or not page["rows"]:
                raise ValueError("Trang chưa phân loại hoặc không có dòng.")
            for number, row in enumerate(page["rows"], 1):
                cell = row[2]
                result[(digest, kind, page["page"], number)] = {
                    "po": initial_value("po", row[1]),
                    "baseline": normalize("item", cell["text"]),
                    "draft": initial_value("item", cell),
                    "expanded": normalize("item", cell["expanded"]["text"]),
                }
    if not result:
        raise ValueError("Không tìm thấy dữ liệu.")
    return result


def template(records):
    return [
        {"sha256": d, "kind": k, "page": p, "row": r, "item": "", "verified": False}
        for d, k, p, r in records
    ]


def verified_labels(records, entries):
    seen = set()
    labels = {}
    if not isinstance(entries, list):
        raise TypeError("Cần danh sách nhãn.")
    for entry in entries:
        if not isinstance(entry, dict):
            raise TypeError("Nhãn sai cấu trúc.")
        key = tuple(entry.get(k) for k in ("sha256", "kind", "page", "row"))
        if (
            not isinstance(key[0], str)
            or not isinstance(key[1], str)
            or type(key[2]) is not int
            or type(key[3]) is not int
            or key not in records
            or key in seen
        ):
            raise ValueError("Nhãn trùng hoặc sai nguồn, trang, dòng.")
        seen.add(key)
        if type(entry.get("verified")) is not bool or not isinstance(
            entry.get("item"), str
        ):
            raise ValueError("Cần item dạng chuỗi và verified dạng boolean.")
        if entry["verified"]:
            value = normalize("item", entry["item"])
            if not value:
                raise ValueError("Thiếu mã đã xác minh.")
            labels[key] = value
    if seen != records.keys():
        raise ValueError("Mẫu nhãn không phủ đủ dòng. Giữ dòng chưa xác minh.")
    return labels


def report(records, labels, pairs=None):
    items = {v for _, v in pairs or () if v}
    result = {}
    for kind in sorted({key[1] for key in records}):
        rows = {key: r for key, r in records.items() if key[1] == kind}
        checked = [(rows[k], labels[k]) for k in rows if k in labels]
        summary = {"detected": len(rows), "verified": len(checked)}
        for field in ("baseline", "draft"):
            stats = {"nonempty": sum(bool(r[field]) for r in rows.values())}
            if pairs is not None:
                stats["catalog_item_hits"] = sum(
                    r[field] in items for r in rows.values()
                )
                stats["catalog_pair_hits"] = sum(
                    bool(r[field]) and (r["po"], r[field]) in pairs
                    for r in rows.values()
                )
            if checked:
                stats["exact_rate"] = sum(r[field] == v for r, v in checked) / len(
                    checked
                )
                stats["cer"] = sum(distance(v, r[field]) for r, v in checked) / sum(
                    len(v) for _, v in checked
                )
            summary[field] = stats
        if checked:
            summary["either_crop_rate"] = sum(
                v in (r["baseline"], r["expanded"]) for r, v in checked
            ) / len(checked)
            summary["regressions"] = sum(
                r["baseline"] == v != r["draft"] for r, v in checked
            )
        result[kind] = summary
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--d365", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--template", type=Path)
    group.add_argument("--labels", type=Path)
    args = parser.parse_args()
    if args.template:
        target = args.template.resolve()
        if (
            target.suffix != ".json"
            or not target.is_relative_to(Path("data").resolve())
            or target.exists()
        ):
            parser.error("Chọn tệp JSON mới trong data/.")
    records = observations(sorted(args.directory.glob("*.pdf")))
    if args.template:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("x", encoding="utf-8") as out:
            json.dump(template(records), out, indent=2)
    labels = (
        verified_labels(
            records, json.loads(args.labels.read_text(encoding="utf-8-sig"))
        )
        if args.labels
        else {}
    )
    pairs = None
    if args.d365:
        sheets, _ = extract(args.d365.read_bytes(), ["d365"])
        pairs = {
            (normalize("po", r["data"]["po"]), normalize("item", r["data"]["item"]))
            for r in sheets["d365"]
        }
    print(json.dumps(report(records, labels, pairs), indent=2))


if __name__ == "__main__":
    main()
