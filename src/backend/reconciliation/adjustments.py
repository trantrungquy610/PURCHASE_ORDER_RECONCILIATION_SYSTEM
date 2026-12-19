"""Explicit human corrections on a new, private copy of the run."""

from decimal import Decimal, InvalidOperation, localcontext

EDITABLE = {
    "invoice": {"po", "item", "unit", "qty", "price", "amount", "currency", "mfg"},
    "packing": {"po", "item", "unit", "qty"},
}


def number(text, *, positive=False):
    try:
        n = Decimal(text)
    except InvalidOperation:
        raise ValueError("Cần nhập số thập phân.") from None
    if (
        not n.is_finite()
        or n < 0
        or (positive and n == 0)
        or n.adjusted() > 17
        or n.as_tuple().exponent < -12
        or "_" in text
    ):
        raise ValueError(
            "Kiểm tra giá trị số. Hệ số phải dương, tối đa 12 chữ số thập phân."
        )
    return format(n, "f")


def edit_rows(tables, edits):
    sources = {
        (kind, s["sheet"], s["row"]): s for kind in EDITABLE for s in tables[kind]
    }
    changes = []
    seen = set()
    for edit in edits:
        kind, sheet, row = edit["kind"], edit["sheet"], edit["row"]
        key = kind, sheet, row
        if key not in sources or key in seen:
            raise ValueError("Dòng chỉnh sửa không tồn tại hoặc bị lặp.")
        seen.add(key)
        source = sources[key]
        data = source["data"]
        for field, text in edit["values"].items():
            if field not in EDITABLE[kind]:
                raise ValueError("Trường này không được sửa.")
            value = text.strip().upper()
            if len(value) > 160 or "\x00" in value:
                raise ValueError("Giá trị nhập không hợp lệ hoặc quá dài.")
            if not value and field != "mfg":
                raise ValueError("Không để trống giá trị sửa.")
            if field in {"qty", "price", "amount"}:
                value = number(value)
            old = data.get(field, "")
            if old != value:
                changes.append(
                    {
                        "kind": kind,
                        "sheet": sheet,
                        "row": row,
                        "field": field,
                        "before": old,
                        "after": value,
                    }
                )
                data[field] = value
        if any(
            c["field"] in {"po", "item", "unit"}
            and c["sheet"] == sheet
            and c["row"] == row
            for c in changes
        ):
            for side, rule in source.pop("conversions", {}).items():
                changes.append(
                    {
                        "kind": kind,
                        "sheet": sheet,
                        "row": row,
                        "field": side + "_factor",
                        "before": rule,
                        "after": None,
                    }
                )
    return changes


def conversion_key(source, target):
    data = source["data"]
    return {k: data[k] for k in ("po", "item", "unit")} | {"target": target}


def apply_factor(tables, results, request):
    """Bind only to current unambiguous pairs. Never reuse for a changed item."""
    if request is None:
        return []
    side = request["side"]
    factor = (
        number(request["factor"], positive=True)
        if request["factor"] is not None
        else None
    )
    sources = {(s["sheet"], s["row"]): s for s in tables["invoice"]}
    eligible = []
    anchor = (request["sheet"], request["row"])
    for r in results:
        key = r["sheet"], r["row"]
        source = sources[key]
        evidence = r["evidence"]
        if side == "d365" and r["selected"]:
            target = evidence["d365"][0]["sources"][0]["data"]["unit"]
        elif side == "packing" and r["checks"]["packing"] == "MATCH":
            target = evidence["packing"][0]["data"]["unit"]
        else:
            continue
        unit = source["data"]["unit"]
        if (
            unit
            and target
            and unit != target
            and (unit, target) == (request["unit"], request["target"])
        ):
            eligible.append((key, source, target))
    if not any(k == anchor for k, _, _ in eligible):
        raise ValueError("Cặp đơn vị đã thay đổi. Chạy lại rồi xác nhận hệ số.")
    changes = []
    for key, source, target in eligible:
        if key != anchor and not request["group"]:
            continue
        rules = source.setdefault("conversions", {})
        before = rules.get(side)
        after = conversion_key(source, target) | {"factor": factor} if factor else None
        if before == after:
            continue
        if after:
            rules[side] = after
        else:
            rules.pop(side, None)
        changes.append(
            {
                "kind": "invoice",
                "sheet": key[0],
                "row": key[1],
                "field": side + "_factor",
                "before": before,
                "after": after,
            }
        )
    return changes


def converted(source, side, target):
    rule = source.get("conversions", {}).get(side)
    if not rule or not all(
        rule[k] == v for k, v in conversion_key(source, target).items()
    ):
        return None
    data = source["data"]
    with localcontext() as ctx:
        ctx.prec = 80
        factor = Decimal(rule["factor"])
        result = dict(rule)
        if data.get("qty"):
            result["qty"] = str(Decimal(data["qty"]) * factor)
        if data.get("price") and side == "d365":
            result["price"] = str(Decimal(data["price"]) / factor)
        return result
