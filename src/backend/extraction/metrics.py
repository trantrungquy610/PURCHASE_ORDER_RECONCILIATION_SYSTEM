"""Shared metrics for independent OCR labels."""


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
