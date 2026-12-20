"""Job metadata and latest-run reporting."""

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator


class Job(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    label: str = Field(min_length=1, max_length=80)
    vendor: str = Field(max_length=200, default="")
    declared_pos: list[str] = Field(default_factory=list, max_length=250)

    @field_validator("declared_pos")
    @classmethod
    def clean_pos(cls, values):
        if any(not v.strip() or len(v) > 100 for v in values):
            raise ValueError("Invalid PO")
        return list(dict.fromkeys(v.strip().upper() for v in values))


def write_job(db, body: Job, job_id: int | None = None):
    # Serialize labels even on older volumes where legacy duplicate labels may exist.
    db.execute("SELECT pg_advisory_xact_lock(hashtext(lower(%s)))", (body.label,))
    if db.execute(
        "SELECT 1 FROM jobs WHERE lower(label)=lower(%s) AND id<>%s",
        (body.label, job_id or 0),
    ).fetchone():
        raise HTTPException(
            409, "Mã bộ đã tồn tại. Kiểm tra danh sách bộ và thùng rác."
        )
    values = (body.label, body.vendor, body.declared_pos)
    if job_id is None:
        return db.execute(
            "INSERT INTO jobs(label,vendor,declared_pos) VALUES(%s,%s,%s) RETURNING id",
            values,
        ).fetchone()
    saved = db.execute(
        "UPDATE jobs SET label=%s,vendor=%s,declared_pos=%s WHERE id=%s AND deleted_at IS NULL RETURNING id",
        (*values, job_id),
    ).fetchone()
    if not saved:
        raise HTTPException(404, "Không tìm thấy bộ chứng từ.")
    return saved


def dashboard(rows):
    return {
        "total": len(rows),
        "processed": sum(r["run_id"] is not None for r in rows),
        "review": sum(r["status"] == "REVIEW" for r in rows),
        **{
            name: sum(r[name] for r in rows)
            for name in ("matched", "mismatched", "missing", "uncertain", "lines")
        },
    }
