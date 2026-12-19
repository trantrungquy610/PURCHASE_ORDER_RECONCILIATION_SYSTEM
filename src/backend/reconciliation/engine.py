from decimal import Decimal, localcontext
from difflib import SequenceMatcher

from ..mapping.indexes import index_rows, references
from .adjustments import converted

PRIORITY = ("NOT_FOUND", "MISMATCH", "REVIEW", "MISSING", "MATCH")


def compare(*values, numeric=False):
    if not all(values):
        return "MISSING"
    return (
        "MATCH"
        if len(set(map(Decimal, values) if numeric else values)) == 1
        else "MISMATCH"
    )


def lookup(rows):
    if not rows:
        return "NOT_FOUND"
    return "MATCH" if len(rows) == 1 else "REVIEW"


def suggest(a, candidates, invoices):
    """Unallocated lines in the same PO. Suggestions never become matches."""
    choices = []
    for (po, item), entries in candidates.items():
        if po != a["po"] or not item or (po, item) in invoices:
            continue
        for entry in entries:
            if entry["conflicts"]:
                continue
            data = entry["sources"][0]["data"]
            similarity = SequenceMatcher(None, a["item"], item, autojunk=False).ratio()
            equal = [
                k
                for k in ("qty", "price", "amount")
                if compare(a[k], data[k], numeric=True) == "MATCH"
            ]
            if similarity >= 0.75 or len(equal) == 3:
                choices.append(
                    {
                        "item": item,
                        "line": entry["line"],
                        "similarity": round(similarity, 3),
                        "equal_numbers": equal,
                        "unit": data["unit"],
                        "currency": data["currency"],
                    }
                )
    return sorted(
        choices, key=lambda x: (-x["similarity"], -len(x["equal_numbers"]), x["line"])
    )[:3]


def reconcile(tables):
    with localcontext() as context:
        context.prec = 100
        return _reconcile(tables)


def _reconcile(tables):
    candidates, parts = references(tables["d365"], tables["ecus"])
    invoices = index_rows(tables["invoice"], "po", "item")
    packing = index_rows(tables["packing"], "po", "item")
    pos = {po for po, _ in candidates}
    results = []
    for inv in tables["invoice"]:
        a = inv["data"]
        key = a["po"], a["item"]
        d = candidates.get(key, []) if all(key) else []
        p = packing.get(key, []) if all(key) else []
        e = parts.get((a["item"],), []) if a["item"] else []
        suggestions = (
            suggest(a, candidates, invoices)
            if not d and all(key) and key[0] in pos
            else []
        )
        conversions = {}
        checks = {
            "po": ("MATCH" if a["po"] in pos else "NOT_FOUND")
            if a["po"]
            else "MISSING",
            "line": lookup(d) if all(key) else "MISSING",
            "packing": lookup(p) if all(key) else "MISSING",
            "ecus": lookup(e) if a["item"] else "MISSING",
        }
        if len(invoices[key]) > 1:
            for field in ("line", "packing"):
                if checks[field] == "MATCH":
                    checks[field] = "REVIEW"
        if len(d) == 1 and d[0]["conflicts"]:
            checks["line"] = "REVIEW"
        if len(e) == 1:
            for field in ("hs", "customs", "hq_unit"):
                checks[field] = "MATCH" if e[0]["data"].get(field) else "MISSING"
        if all(a.get(k) for k in ("qty", "price", "amount")):
            checks["arithmetic"] = (
                "MATCH"
                if Decimal(a["qty"]) * Decimal(a["price"]) == Decimal(a["amount"])
                else "MISMATCH"
            )
        else:
            checks["arithmetic"] = "MISSING"
        if checks["packing"] == "MATCH":
            b = p[0]["data"]
            if any("!" in v for v in p[0]["formulas"].values()):
                checks["independent_pl"] = "REVIEW"
            checks["pl_unit"] = compare(a["unit"], b["unit"])
            pl = converted(inv, "packing", b["unit"])
            if pl:
                conversions["packing"] = pl
                checks["pl_unit"] = "MATCH"
            if checks["pl_unit"] == "MISMATCH":
                checks["pl_unit"] = "REVIEW"
            checks["pl_qty"] = (
                compare((pl or a).get("qty"), b["qty"], numeric=True)
                if checks["pl_unit"] == "MATCH"
                else checks["pl_unit"]
            )
        selected = None
        if checks["line"] == "MATCH":
            selected = d[0]["line"]
            c = d[0]["sources"][0]["data"]
            checks["mfg"] = compare(a.get("mfg"), c.get("mfg"))
            checks["unit"] = compare(a["unit"], c["unit"])
            rule = converted(inv, "d365", c["unit"])
            if rule:
                conversions["d365"] = rule
                checks["unit"] = "MATCH"
            if checks["unit"] == "MISMATCH":
                checks["unit"] = "REVIEW"
            checks["currency"] = compare(a["currency"], c["currency"])
            for field in ("qty", "price", "amount"):
                gates = []
                if field != "amount":
                    gates.append(checks["unit"])
                if field != "qty":
                    gates.append(checks["currency"])
                value = a[field]
                expected = c[field]
                if rule and field == "qty":
                    value = rule.get("qty")
                if rule and field == "price" and expected:
                    # Cross multiply instead of comparing a rounded quotient.
                    expected = str(Decimal(expected) * Decimal(rule["factor"]))
                checks[field] = (
                    compare(value, expected, numeric=True)
                    if all(g == "MATCH" for g in gates)
                    else "MISSING"
                    if "MISSING" in gates
                    else "REVIEW"
                )
        results.append(
            {
                "sheet": inv["sheet"],
                "row": inv["row"],
                "selected": selected,
                "status": next(s for s in PRIORITY if s in checks.values()),
                "checks": checks,
                "evidence": {
                    "invoice": inv,
                    "packing": p,
                    "d365": d,
                    "ecus": e,
                    "suggestions": suggestions,
                    "converted": conversions,
                },
            }
        )
    warnings = {
        "unpaired_packing": sum(
            len(v) for k, v in packing.items() if k not in invoices
        ),
        "conflicting_lines": len(
            {
                (po, r["line"])
                for (po, _), rows in candidates.items()
                for r in rows
                if r["conflicts"]
            }
        ),
    }
    return candidates, results, warnings
