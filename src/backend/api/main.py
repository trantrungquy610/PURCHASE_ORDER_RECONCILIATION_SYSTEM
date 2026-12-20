"""Local, single-user Excel reconciliation API."""

import logging
from pathlib import Path
from typing import Literal
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

import psycopg
from fastapi import (
    APIRouter,
    Depends,
    FastAPI,
    Form,
    HTTPException,
    Request,
    UploadFile,
)
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field

from ..extraction.excel import extract, numeric
from ..reconciliation.adjustments import apply_factor, edit_rows
from ..reconciliation.engine import reconcile
from .auth import auth, require_user
from .extractions import routes
from .jobs import Job, dashboard, write_job
from .labels import summary
from .trash import routes as trash_routes

app = FastAPI(title="SPOX", version="3.0", docs_url=None, redoc_url=None)
logger = logging.getLogger(__name__)
app.include_router(auth)
protected = APIRouter(dependencies=[Depends(require_user)])


@app.middleware("http")
async def local_only(request: Request, call_next):
    origin = request.headers.get("origin")
    host = request.headers.get("host", "")
    if host.split(":")[0] not in {"localhost", "127.0.0.1", "testserver"} or (
        origin and origin != "http://" + host
    ):
        return JSONResponse({"detail": "Local access only"}, status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(psycopg.Error)
async def db_error(request, exc):
    logger.error("Database error %s", exc.sqlstate)
    return JSONResponse({"detail": "Không thể ghi hoặc đọc dữ liệu."}, status_code=503)


def connect():
    return psycopg.connect(row_factory=dict_row)


def save(db, job, manifest, tables, candidates, results, warnings):
    run = db.execute(
        """INSERT INTO runs(job_id,rules_version,manifest,warnings)
                      VALUES (%s,%s,%s,%s) RETURNING id""",
        (
            job,
            "pdf-v1" if "extraction_id" in manifest else "excel-v2",
            Jsonb(manifest),
            Jsonb(warnings),
        ),
    ).fetchone()["id"]
    with db.cursor() as cursor:
        with cursor.copy("COPY d365_lines FROM STDIN") as stream:
            seen = set()
            for (po, item), group in candidates.items():
                for entry in group:
                    key = po, entry["line"]
                    if key not in seen:
                        stream.write_row(
                            (
                                run,
                                *key,
                                item,
                                Jsonb(entry["sources"]),
                                entry["conflicts"],
                            )
                        )
                        seen.add(key)
        with cursor.copy("COPY ecus_items FROM STDIN") as stream:
            for s in tables["ecus"]:
                stream.write_row(
                    (run, s["sheet"], s["row"], s["data"]["item"], Jsonb(s))
                )
        with cursor.copy("COPY document_lines FROM STDIN") as stream:
            for kind in ("invoice", "packing"):
                for s in tables[kind]:
                    a = s["data"]
                    stream.write_row(
                        (
                            run,
                            s["sheet"],
                            s["row"],
                            kind,
                            a["po"],
                            a["item"],
                            numeric(a["qty"]),
                            a["unit"],
                            numeric(a.get("price")),
                            numeric(a.get("amount")),
                            Jsonb(s),
                        )
                    )
        for r in results:
            po = r["evidence"]["invoice"]["data"]["po"] if r["selected"] else None
            cursor.execute(
                """INSERT INTO results(run_id,sheet_no,row_no,selected_po,selected_line,status,checks,evidence)
                            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                (
                    run,
                    r["sheet"],
                    r["row"],
                    po,
                    r["selected"],
                    r["status"],
                    Jsonb(r["checks"]),
                    Jsonb(r["evidence"]),
                ),
            )
    return run


@protected.get("/api/jobs")
def list_jobs():
    with connect() as db:
        rows = db.execute(
            """SELECT s.* FROM job_summary s JOIN jobs j ON j.id=s.id
               WHERE j.deleted_at IS NULL ORDER BY coalesce(s.processed_at,s.created_at) DESC,s.id DESC"""
        ).fetchall()
    return {"jobs": rows, "dashboard": dashboard(rows)}


@protected.post("/api/jobs", status_code=201)
def create_job(body: Job):
    with connect() as db:
        return write_job(db, body)


@protected.put("/api/jobs/{job_id}")
def update_job(job_id: int, body: Job):
    with connect() as db:
        return write_job(db, body, job_id)


@protected.post("/api/runs", status_code=201)
def create_run(
    documents: UploadFile,
    d365: UploadFile,
    ecus: UploadFile,
    label: str = Form(max_length=80),
    job_id: int | None = Form(None),
    packing: UploadFile | None = None,
):
    if not label.strip():
        raise HTTPException(422, "Cần mã bộ chứng từ.")
    tables, manifest = {}, {}
    inputs = [
        ("documents", documents, ["invoice"] if packing else ["invoice", "packing"]),
        ("d365", d365, ["d365"]),
        ("ecus", ecus, ["ecus"]),
    ]
    if packing:
        inputs.insert(1, ("packing", packing, ["packing"]))
    for role, upload, kinds in inputs:
        blob = upload.file.read(16_000_001)
        if len(blob) > 16_000_000:
            raise HTTPException(413, "Giới hạn 16 MB mỗi file.")
        try:
            rows, manifest[role] = extract(blob, kinds)
        except (
            BadZipFile,
            ParseError,
            KeyError,
            ValueError,
            OSError,
            IndexError,
            TypeError,
        ) as exc:
            logger.warning("Workbook validation: %s %s", role, type(exc).__name__)
            raise HTTPException(
                422, f"{role} • Kiểm tra định dạng XLSX, tiêu đề, khóa và cột số."
            ) from None
        if role == "packing":
            offset = len(manifest["documents"]["sheets"])
            for source in rows["packing"]:
                source["file_sheet"] = source["sheet"]
                source["sheet"] += offset
            manifest[role]["sheet_offset"] = offset
        tables.update(rows)
    candidates, results, warnings = reconcile(tables)
    with connect() as db:
        if job_id is None:
            job_id = write_job(db, Job(label=label))["id"]
        elif not db.execute(
            "SELECT id FROM jobs WHERE id=%s AND label=%s AND deleted_at IS NULL FOR UPDATE",
            (job_id, label.strip()),
        ).fetchone():
            raise HTTPException(404, "Không tìm thấy bộ chứng từ.")
        run = save(db, job_id, manifest, tables, candidates, results, warnings)
    return {"id": run, "job_id": job_id, "count": len(results)}


@protected.get("/api/runs")
def list_runs():
    with connect() as db:
        return db.execute("""SELECT r.id,j.label,j.vendor,r.job_id,r.created_at FROM runs r
                           JOIN jobs j ON j.id=r.job_id WHERE j.deleted_at IS NULL ORDER BY r.id DESC""").fetchall()


class PurchaseOrder(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    po: str = Field(min_length=1, max_length=100)


@protected.post("/api/runs/{run}/lookup")
def lookup_order(run: int, body: PurchaseOrder):
    """Tra toàn bộ Line của một PO trong phiên bản đã lưu, kể cả Line chưa ghép."""
    with connect() as db:
        if not db.execute("SELECT 1 FROM active_runs WHERE id=%s", (run,)).fetchone():
            raise HTTPException(404, "Không tìm thấy lần chạy.")
        lines = db.execute(
            """SELECT d.line_no,d.sources,d.conflicts,r.sheet_no,r.row_no
               FROM d365_lines d LEFT JOIN results r
               ON (r.run_id,r.selected_po,r.selected_line)=(d.run_id,d.po,d.line_no)
               WHERE d.run_id=%s AND d.po=%s ORDER BY d.line_no""",
            (run, body.po.upper()),
        ).fetchall()
        return {"lines": lines}


@protected.get("/api/runs/{run}")
def detail(run: int):
    with connect() as db:
        meta = db.execute("SELECT * FROM active_runs WHERE id=%s", (run,)).fetchone()
        if not meta:
            raise HTTPException(404, "Không tìm thấy lần chạy.")
        meta["packing_rows"] = [
            r["source"]
            for r in db.execute(
                "SELECT source FROM document_lines WHERE run_id=%s AND kind='packing' ORDER BY sheet_no,row_no",
                (run,),
            )
        ]
        meta["rows"] = db.execute(
            """SELECT r.*,COALESCE((SELECT jsonb_agg(to_jsonb(v) ORDER BY v.id)
           FROM reviews v WHERE (v.run_id,v.sheet_no,v.row_no)=(r.run_id,r.sheet_no,r.row_no)), '[]') AS history
           FROM results r WHERE r.run_id=%s ORDER BY sheet_no,row_no""",
            (run,),
        ).fetchall()
        suggestions = [
            s for row in meta["rows"] for s in row["evidence"].get("suggestions", [])
        ]
        if suggestions:
            counts = {
                r["part"]: r["n"]
                for r in db.execute(
                    """SELECT part,count(*) AS n FROM ecus_items
                       WHERE run_id=%s AND part=ANY(%s) GROUP BY part""",
                    (run, list({s["item"] for s in suggestions})),
                )
            }
            for s in suggestions:
                s["ecus_count"] = counts.get(s["item"], 0)
        if identifier := meta["manifest"].get("extraction_id"):
            meta["pdf_summary"] = summary(db, identifier)
            if revision := meta["manifest"].get("revision"):
                meta["pdf_summary"]["previous"] = db.execute(
                    "SELECT count(*) AS n FROM results WHERE run_id=%s AND checks->>'line'='MATCH'",
                    (revision["parent"],),
                ).fetchone()["n"]
        return meta


class Audit(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    note: str = Field(min_length=1, max_length=500)


class Review(Audit):
    decision: Literal["CONFIRM", "REOPEN"]


class Edit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["invoice", "packing"]
    sheet: int = Field(gt=0)
    row: int = Field(gt=0)
    values: dict[str, str] = Field(min_length=1, max_length=8)


class Conversion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sheet: int = Field(gt=0)
    row: int = Field(gt=0)
    side: Literal["packing", "d365"]
    unit: str
    target: str
    factor: str | None = Field(max_length=40)
    group: bool = False


class Rerun(Audit):
    edits: list[Edit] = Field(default_factory=list, max_length=500)
    conversion: Conversion | None = None


@protected.post("/api/runs/{run}/rerun", status_code=201)
def rerun(run: int, body: Rerun, request: Request):
    with connect() as db:
        base = db.execute(
            "SELECT job_id,manifest FROM runs WHERE id=%s", (run,)
        ).fetchone()
        if not base:
            raise HTTPException(404, "Không tìm thấy lần chạy.")
        job = base["job_id"]
        if not db.execute(
            "SELECT id FROM jobs WHERE id=%s AND deleted_at IS NULL FOR UPDATE", (job,)
        ).fetchone():
            raise HTTPException(404, "Không tìm thấy bộ chứng từ.")
        latest = db.execute(
            "SELECT max(id) AS id FROM runs WHERE job_id=%s", (job,)
        ).fetchone()
        if latest["id"] != run:
            raise HTTPException(409, "Phiên bản cũ. Hãy mở lần chạy mới nhất của bộ.")
        tables = {"invoice": [], "packing": [], "d365": [], "ecus": []}
        for r in db.execute(
            "SELECT kind,source FROM document_lines WHERE run_id=%s ORDER BY sheet_no,row_no",
            (run,),
        ):
            tables[r["kind"]].append(r["source"])
        for r in db.execute(
            "SELECT sources FROM d365_lines WHERE run_id=%s ORDER BY po,line_no", (run,)
        ):
            tables["d365"].extend(r["sources"])
        for r in db.execute(
            "SELECT source FROM ecus_items WHERE run_id=%s ORDER BY sheet_no,row_no",
            (run,),
        ):
            tables["ecus"].append(r["source"])
        try:
            changes = edit_rows(tables, [e.model_dump() for e in body.edits])
            if body.conversion and any(
                c["field"] in {"po", "item", "unit"} for c in changes
            ):
                raise ValueError("Hãy lưu mã và đơn vị trước, sau đó xác nhận quy đổi.")
            candidates, results, warnings = reconcile(tables)
            if body.conversion:
                changes.extend(
                    apply_factor(tables, results, body.conversion.model_dump())
                )
                candidates, results, warnings = reconcile(tables)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
        manifest = base["manifest"]
        manifest["revision"] = {
            "parent": run,
            "actor": request.state.actor,
            "note": body.note,
            "changes": changes,
        }
        new_id = save(db, job, manifest, tables, candidates, results, warnings)
        return {
            "id": new_id,
            "job_id": job,
            "count": len(results),
            "changes": len(changes),
        }


@protected.post("/api/runs/{run}/rows/{sheet}/{row}/reviews", status_code=201)
def review(run: int, sheet: int, row: int, body: Review, request: Request):
    with connect() as db:
        if not db.execute(
            "SELECT id FROM active_runs WHERE id=%s FOR SHARE", (run,)
        ).fetchone():
            raise HTTPException(404, "Không tìm thấy lần chạy.")
        try:
            return db.execute(
                """INSERT INTO reviews(run_id,sheet_no,row_no,actor,note,decision)
                              VALUES (%s,%s,%s,%s,%s,%s) RETURNING id""",
                (run, sheet, row, request.state.actor, body.note, body.decision),
            ).fetchone()
        except psycopg.errors.ForeignKeyViolation:
            raise HTTPException(404, "Không có dòng này.") from None


protected.include_router(routes(connect, save))
protected.include_router(trash_routes(connect))
app.include_router(protected)
if Path("dist").exists():
    app.mount("/", StaticFiles(directory="dist", html=True), name="web")
