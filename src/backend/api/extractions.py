"""Authenticated PDF drafts, review history, previews and atomic confirmation."""

from typing import Annotated, Literal
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from fastapi import APIRouter, Form, HTTPException, Request, Response, UploadFile
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field

from ..extraction.excel import extract
from ..extraction.pdf import FIELDS, read_document
from ..extraction.review import changes, draft, prepared
from ..reconciliation.engine import reconcile
from .labels import Label, labels, summary, write_label
from .trash import lock_parent


class Page(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    kind: Literal["unknown", "invoice", "packing"]
    header: dict[str, Annotated[str, Field(max_length=1000)]]
    rows: list[list[Annotated[str, Field(max_length=2000)]]]


class ReviewDraft(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    revision: int = Field(ge=0)
    note: str = Field(min_length=1, max_length=500)
    pages: list[Page] = Field(min_length=1, max_length=12)


def read_file(upload):
    blob = upload.file.read(16_000_001)
    if len(blob) > 16_000_000:
        raise HTTPException(413, "Mỗi tệp tối đa 16 MB.")
    return blob


def lock(db, identifier, revision):
    lock_parent(db, identifier)
    record = db.execute(
        "SELECT * FROM extractions WHERE id=%s AND deleted_at IS NULL FOR UPDATE",
        (identifier,),
    ).fetchone()
    if not record:
        raise HTTPException(404, "Không tìm thấy bản OCR.")
    if record["run_id"] or revision != record["revision"]:
        raise HTTPException(409, "Bản này đã thay đổi hoặc đã đối chiếu. Hãy tải lại.")
    return record


def routes(connect, save):
    router = APIRouter(prefix="/api")

    @router.get("/jobs/{job}/extractions")
    def versions(job: int):
        with connect() as db:
            return db.execute(
                "SELECT id,created_at,revision,run_id FROM active_extractions WHERE job_id=%s ORDER BY id DESC",
                (job,),
            ).fetchall()

    @router.post("/jobs/{job}/extractions", status_code=201)
    def scan(job: int, first: UploadFile, second: UploadFile, request: Request):
        with connect() as db:
            if not db.execute(
                "SELECT 1 FROM jobs WHERE id=%s AND deleted_at IS NULL", (job,)
            ).fetchone():
                raise HTTPException(404, "Không tìm thấy bộ.")
        blobs = [read_file(first), read_file(second)]
        if blobs[0] == blobs[1]:
            raise HTTPException(422, "Hai tệp trùng nội dung.")
        pages = []
        images = []
        for i, blob in enumerate(blobs, 1):
            try:
                document, previews = read_document(blob)
            except (
                RuntimeError,
                ValueError,
                TypeError,
                IndexError,
                OverflowError,
                ZeroDivisionError,
            ) as exc:
                raise HTTPException(
                    422,
                    f"Không thể đọc PDF {i}. Kiểm tra định dạng, mật khẩu và giới hạn 6 trang.",
                ) from exc
            for page in document["pages"]:
                pages.append({**page, "file": i, "sha256": document["sha256"]})
            images.extend(previews)
        with connect() as db:
            if not db.execute(
                "SELECT 1 FROM jobs WHERE id=%s AND deleted_at IS NULL FOR UPDATE",
                (job,),
            ).fetchone():
                raise HTTPException(404, "Không tìm thấy bộ.")
            record = db.execute(
                """INSERT INTO extractions(job_id,actor,original,working)
              VALUES (%s,%s,%s,%s) RETURNING id""",
                (job, request.state.actor, Jsonb(pages), Jsonb(draft(pages))),
            ).fetchone()
            for n, image in enumerate(images, 1):
                db.execute(
                    "INSERT INTO extraction_pages VALUES(%s,%s,%s)",
                    (record["id"], n, image),
                )
            return record

    @router.get("/extractions/{identifier}")
    def detail(identifier: int):
        with connect() as db:
            record = db.execute(
                "SELECT * FROM active_extractions WHERE id=%s", (identifier,)
            ).fetchone()
            if not record:
                raise HTTPException(404, "Không tìm thấy bản OCR.")
            record["history"] = db.execute(
                "SELECT * FROM extraction_edits WHERE extraction_id=%s ORDER BY revision DESC",
                (identifier,),
            ).fetchall()
            record["fields"] = FIELDS
            record["assessment"] = labels(db, identifier, record["original"])
            return record

    @router.put("/extractions/{identifier}/labels")
    def label(identifier: int, body: Label, request: Request):
        with connect() as db:
            return write_label(db, identifier, body, request.state.actor)

    @router.get(
        "/extractions/{identifier}/pages/{page}",
        response_class=Response,
        responses={
            200: {
                "content": {
                    "image/jpeg": {"schema": {"type": "string", "format": "binary"}}
                }
            }
        },
    )
    def image(identifier: int, page: int):
        with connect() as db:
            row = db.execute(
                """SELECT preview FROM extraction_pages p JOIN active_extractions e ON p.extraction_id=e.id
                WHERE extraction_id=%s AND page_no=%s""",
                (identifier, page),
            ).fetchone()
            if not row:
                raise HTTPException(404, "Không có ảnh trang.")
            return Response(row["preview"], media_type="image/jpeg")

    @router.put("/extractions/{identifier}")
    def edit(identifier: int, body: ReviewDraft, request: Request):
        with connect() as db:
            record = lock(db, identifier, body.revision)
            pages = [p.model_dump() for p in body.pages]
            try:
                delta = changes(record["working"], pages)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from None
            if not delta:
                raise HTTPException(422, "Chưa có thay đổi.")
            revision = body.revision + 1
            db.execute(
                "INSERT INTO extraction_edits(extraction_id,revision,actor,note,changes) VALUES(%s,%s,%s,%s,%s)",
                (identifier, revision, request.state.actor, body.note, Jsonb(delta)),
            )
            db.execute(
                "UPDATE extractions SET working=%s,revision=%s WHERE id=%s",
                (Jsonb(pages), revision, identifier),
            )
            return {"revision": revision}

    @router.post("/extractions/{identifier}/preview")
    def preview(
        identifier: int, d365: UploadFile, ecus: UploadFile, revision: int = Form(ge=0)
    ):
        return compare(identifier, d365, ecus, revision, None)

    @router.post("/extractions/{identifier}/confirm", status_code=201)
    def confirm(
        identifier: int,
        request: Request,
        d365: UploadFile,
        ecus: UploadFile,
        revision: int = Form(ge=0),
        confirmed: bool = Form(),
    ):
        if not confirmed:
            raise HTTPException(422, "Phải xác nhận đã kiểm tra OCR.")
        return compare(identifier, d365, ecus, revision, request.state.actor)

    def compare(identifier, d365, ecus, revision, actor):
        with connect() as db:
            record = lock(db, identifier, revision)
            try:
                tables, headers = prepared(record["original"], record["working"])
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from None
            manifest = {
                "extraction_id": identifier,
                "ocr_revision": revision,
                "headers": headers,
                "pages": [
                    {
                        "file": p["file"],
                        "page": p["page"],
                        "sha256": p["sha256"],
                        "size": p["size"],
                        "kind": w["kind"],
                    }
                    for p, w in zip(record["original"], record["working"])
                ],
            }
            for role, upload in (("d365", d365), ("ecus", ecus)):
                try:
                    rows, manifest[role] = extract(read_file(upload), [role])
                    tables.update(rows)
                except (
                    BadZipFile,
                    ParseError,
                    ValueError,
                    KeyError,
                    OSError,
                    IndexError,
                    TypeError,
                ):
                    raise HTTPException(422, f"Kiểm tra workbook {role}.") from None
            candidates, results, warnings = reconcile(tables)
            if actor is None:
                return {
                    "summary": summary(db, identifier),
                    "rows": [
                        {k: r[k] for k in ("sheet", "row", "checks")} for r in results
                    ],
                }
            run = save(
                db, record["job_id"], manifest, tables, candidates, results, warnings
            )
            db.execute(
                "UPDATE extractions SET run_id=%s,confirmed_by=%s,confirmed_at=now() WHERE id=%s",
                (run, actor, identifier),
            )
            return {"id": run, "count": len(results)}

    return router
