"""Read the supported XLSX tables without evaluating workbook expressions."""

import re
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

from openpyxl import load_workbook

HEADERS = {
    "invoice": {
        "po": "po no",
        "item": "item code",
        "description": "description",
        "unit": "unit",
        "qty": "qty",
        "price": "unit price",
        "amount": "amount",
    },
    "packing": {
        "po": "po no",
        "item": "item code",
        "description": "description",
        "unit": "unit",
        "qty": "qty",
        "net": "net weight",
        "gross": "gross weight",
        "package": "package no",
    },
    "d365": {
        "po": "purchase order",
        "line": "line number",
        "item": "item number",
        "qty": "quantity",
        "unit": "unit",
        "price": "unit price",
        "amount": "net amount",
        "currency": "currency",
    },
    "ecus": {
        "item": "part number",
        "hs": "hs code",
        "customs": "mã hq",
        "ax": "ax uom",
        "hq_unit": "dvt hq",
    },
}
OPTIONAL = {
    "mfg": "mfg part number",
    "name": "item name",
    "manufacturer": "manufacturer id",
    "vendor": "vendor name",
    "origin": "origin",
    "factor": "đơn vị tính qui đổi",
    "local_name": "tên hàng",
    "group": "item group",
    "description": "description",
    "production": "production code",
    "dvt2": "dvt2",
    "license": "license",
    "notes": "noted",
}


def label(value):
    return " ".join(re.findall(r"\w+", str(value or "").lower()))


def identify(row):
    labels = [label(v) for v in row]
    for kind, required in HEADERS.items():
        columns = {}
        for field, name in (required | OPTIONAL).items():
            for i, text in enumerate(labels):
                if text == name or (
                    field in {"price", "amount", "net", "gross"}
                    and text.startswith(name + " ")
                    and "logs" not in text
                ):
                    columns[field] = i
                    break
        if required.keys() <= columns.keys():
            return kind, columns
    return "unknown", {}


def normalize(value):
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return "" if value is None else str(value).strip().upper()


def numeric(value):
    if not value:
        return None
    try:
        number = Decimal(value)
        if number.is_finite() and abs(number.adjusted()) <= 100:
            return number
    except InvalidOperation:
        pass
    raise ValueError("Invalid numeric cell")


def extract(blob, allowed):
    with ZipFile(BytesIO(blob)) as archive:
        if sum(f.file_size for f in archive.infolist()) > 128_000_000:
            raise ValueError("Workbook too large")
    cached = load_workbook(
        BytesIO(blob), read_only=True, data_only=True, keep_links=False
    )
    formulas = load_workbook(BytesIO(blob), read_only=True, keep_links=False)
    manifest = {"sha256": sha256(blob).hexdigest(), "sheets": []}
    output = {kind: [] for kind in allowed}
    try:
        for sheet, (ws, fs) in enumerate(zip(cached, formulas), 1):
            info = {"sheet": sheet, "kind": "unknown", "visibility": ws.sheet_state}
            manifest["sheets"].append(info)
            columns = {}
            currency = ""
            for n, (row, raw) in enumerate(zip(ws.values, fs.values), 1):
                if not columns:
                    kind, columns = identify(row)
                    if not columns:
                        continue
                    if kind not in allowed:
                        raise ValueError("Wrong workbook role")
                    info.update(
                        kind=kind,
                        header=n,
                        fields={k: i + 1 for k, i in columns.items()},
                    )
                    serial = next(
                        (i for i, v in enumerate(row) if label(v) in {"no", "stt"}),
                        None,
                    )
                    if kind == "invoice":
                        codes = [
                            re.search(
                                r"\b([A-Z]{3})\s*\)?$", normalize(row[columns[k]])
                            )
                            for k in ("price", "amount")
                        ]
                        if all(codes) and codes[0][1] == codes[1][1]:
                            currency = codes[0][1]
                    continue
                data = {k: normalize(row[i]) for k, i in columns.items()}
                numbered = serial is not None and normalize(row[serial]).isdigit()
                if kind in {"invoice", "packing"}:
                    if (
                        serial is not None
                        and not numbered
                        and not (data["po"] and data["item"] and data["qty"])
                    ):
                        continue
                    if not numbered and not (data["po"] or data["item"]):
                        continue
                elif not data["item"] and not data.get("po"):
                    continue
                if kind == "d365" and not (data["po"] and data["line"]):
                    raise ValueError("Missing PO or line")
                if kind == "invoice":
                    data["currency"] = currency
                for key in ("qty", "amount", "price"):
                    if key in data:
                        numeric(data[key])
                source = {
                    "sheet": sheet,
                    "row": n,
                    "data": data,
                    "raw": {
                        k: str(row[i]) if row[i] is not None else None
                        for k, i in columns.items()
                    },
                    "formulas": {
                        k: raw[i]
                        for k, i in columns.items()
                        if isinstance(raw[i], str) and raw[i].startswith("=")
                    },
                }
                output[kind].append(source)
        if not all(output.values()):
            raise ValueError("Missing required data")
        return output, manifest
    finally:
        cached.close()
        formulas.close()
