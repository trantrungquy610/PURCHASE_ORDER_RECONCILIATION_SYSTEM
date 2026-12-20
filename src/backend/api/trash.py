"""Move a job or an unconfirmed OCR draft to recoverable storage."""

from fastapi import APIRouter, HTTPException, Query, Request


def lock_parent(db, identifier):
    # All draft writers take the job lock before the extraction lock.
    if not db.execute(
        """SELECT id FROM jobs WHERE deleted_at IS NULL
          AND id=(SELECT job_id FROM extractions WHERE id=%s) FOR UPDATE""",
        (identifier,),
    ).fetchone():
        raise HTTPException(404, "Không tìm thấy bản OCR.")


def entries(db):
    # Hide individually deleted drafts until their parent is restored.
    return db.execute("""
        SELECT 'job' AS kind, id, label, deleted_at, NULL::integer AS revision
        FROM jobs WHERE deleted_at IS NOT NULL
        UNION ALL
        SELECT 'draft', e.id, j.label, e.deleted_at, e.revision
        FROM extractions e JOIN jobs j ON j.id=e.job_id
        WHERE e.deleted_at IS NOT NULL AND j.deleted_at IS NULL
        ORDER BY deleted_at DESC, id DESC
    """).fetchall()


def move(db, actor, *, restore, job=None, draft=None, revision=None):
    if draft is not None:
        parent = db.execute(
            "SELECT job_id FROM extractions WHERE id=%s", (draft,)
        ).fetchone()
        if not parent:
            raise HTTPException(404, "Không tìm thấy bản OCR.")
        job = parent["job_id"]
    row = db.execute(
        "SELECT deleted_at FROM jobs WHERE id=%s FOR UPDATE", (job,)
    ).fetchone()
    if not row:
        raise HTTPException(404, "Không tìm thấy bộ chứng từ.")
    if draft is not None:
        if row["deleted_at"] is not None:
            raise HTTPException(409, "Hãy khôi phục bộ chứng từ trước.")
        row = db.execute(
            "SELECT deleted_at,revision,run_id FROM extractions WHERE id=%s FOR UPDATE",
            (draft,),
        ).fetchone()
        if row["run_id"] is not None:
            raise HTTPException(409, "Không thể xóa riêng bản OCR đã xác nhận.")
        if not restore and revision != row["revision"]:
            raise HTTPException(409, "Bản nháp đã thay đổi. Hãy tải lại trước khi xóa.")
    if (row["deleted_at"] is not None) != restore:
        raise HTTPException(409, "Trạng thái đã thay đổi. Hãy tải lại danh sách.")
    if draft is None:
        db.execute(
            "UPDATE jobs SET deleted_at=CASE WHEN %s THEN NULL ELSE now() END WHERE id=%s",
            (restore, job),
        )
    else:
        db.execute(
            "UPDATE extractions SET deleted_at=CASE WHEN %s THEN NULL ELSE now() END WHERE id=%s",
            (restore, draft),
        )
    db.execute(
        "INSERT INTO trash_events(job_id,extraction_id,action,actor) VALUES (%s,%s,%s,%s)",
        (job, draft, "RESTORE" if restore else "DELETE", actor),
    )
    return {"id": draft if draft is not None else job, "job_id": job}


def routes(connect):
    router = APIRouter(prefix="/api")

    @router.get("/trash")
    def trash():
        with connect() as db:
            return entries(db)

    @router.delete("/jobs/{job_id}")
    def delete_job(job_id: int, request: Request):
        with connect() as db:
            return move(db, request.state.actor, restore=False, job=job_id)

    @router.post("/jobs/{job_id}/restore")
    def restore_job(job_id: int, request: Request):
        with connect() as db:
            return move(db, request.state.actor, restore=True, job=job_id)

    @router.delete("/extractions/{identifier}")
    def delete_draft(identifier: int, request: Request, revision: int = Query(ge=0)):
        with connect() as db:
            return move(
                db,
                request.state.actor,
                restore=False,
                draft=identifier,
                revision=revision,
            )

    @router.post("/extractions/{identifier}/restore")
    def restore_draft(identifier: int, request: Request):
        with connect() as db:
            return move(db, request.state.actor, restore=True, draft=identifier)

    return router
