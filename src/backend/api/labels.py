"""Independent, versioned item transcriptions for OCR scoring."""

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from ..extraction.metrics import report
from ..extraction.pdf import normalize
from ..extraction.review import initial_value
from .trash import lock_parent


class Label(BaseModel):
    model_config = ConfigDict(extra="forbid")
    page: int = Field(ge=1)
    row: int = Field(ge=1)
    version: int = Field(ge=0)
    item: str | None = Field(max_length=160)


def assessment(original, latest):
    records = {}
    checked = {}
    entries = []
    for index, page in enumerate(original, 1):
        for number, row in enumerate(page["rows"], 1):
            key = (page["sha256"], page["kind"], page["page"], number)
            cell = row[2]
            current = latest.get((index, number), {})
            value = current.get("item") or ""
            if value:
                checked[key] = value
            records[key] = {
                "baseline": normalize("item", cell["text"]),
                "draft": initial_value("item", cell),
                "expanded": normalize("item", cell.get("expanded", cell)["text"]),
            }
            entries.append(
                {
                    "sha256": key[0],
                    "kind": key[1],
                    "page": key[2],
                    "row": number,
                    "sheet": index,
                    "version": current.get("version", 0),
                    "item": value,
                    "verified": bool(value),
                }
            )
    return {"entries": entries, "scores": report(records, checked)}


def labels(db, identifier, original):
    rows = db.execute(
        """SELECT DISTINCT ON(page_no,row_no) page_no,row_no,version,item
        FROM item_labels WHERE extraction_id=%s ORDER BY page_no,row_no,version DESC""",
        (identifier,),
    )
    return assessment(original, {(r["page_no"], r["row_no"]): r for r in rows})


def summary(db, identifier):
    record = db.execute(
        """SELECT original,revision,
        (SELECT COALESCE(sum(jsonb_array_length(changes)),0)
         FROM extraction_edits WHERE extraction_id=extractions.id) AS edits
        FROM extractions WHERE id=%s""",
        (identifier,),
    ).fetchone()
    return {
        "scores": labels(db, identifier, record["original"])["scores"],
        "revision": record["revision"],
        "pages": len(record["original"]),
        "edits": record["edits"],
    }


def write_label(db, identifier, body, actor):
    lock_parent(db, identifier)
    record = db.execute(
        "SELECT original FROM extractions WHERE id=%s AND deleted_at IS NULL FOR UPDATE",
        (identifier,),
    ).fetchone()
    if not record:
        raise HTTPException(404, "Không tìm thấy bản OCR.")
    pages = record["original"]
    if body.page > len(pages) or body.row > len(pages[body.page - 1]["rows"]):
        raise HTTPException(422, "Không có ô mã hàng.")
    item = normalize("item", body.item) if body.item is not None else None
    if item == "":
        raise HTTPException(422, "Nhập mã từ ảnh trước khi xác minh.")
    key = (identifier, body.page, body.row)
    current = db.execute(
        "SELECT version,item FROM item_labels WHERE extraction_id=%s AND page_no=%s AND row_no=%s ORDER BY version DESC LIMIT 1",
        key,
    ).fetchone() or {"version": 0, "item": None}
    if current["version"] != body.version:
        raise HTTPException(409, "Nhãn đã thay đổi. Tải lại bản OCR.")
    if current["item"] == item:
        raise HTTPException(422, "Nhãn chưa thay đổi.")
    db.execute(
        "INSERT INTO item_labels(extraction_id,page_no,row_no,version,item,actor) VALUES(%s,%s,%s,%s,%s,%s)",
        (*key, body.version + 1, item, actor),
    )
    return labels(db, identifier, pages)
