"""Run inside the web container via stdin. No persistent test jobs."""

from contextlib import nullcontext
from datetime import timedelta
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from openpyxl import Workbook

from src.backend.api import main
from src.backend.api.extractions import routes as extraction_routes
from src.backend.api.jobs import Job
from src.backend.api.trash import PurgeConfirmation
from src.backend.api.trash import routes as trash_routes

INVOICE = [
    [
        "PO No",
        "Item Code",
        "Description",
        "Unit",
        "Qty",
        "Unit Price (USD)",
        "Amount (USD)",
    ],
    ["A", "X", "Fixture", "EA", 2, 4, 8],
]
PACKING = [
    [
        "PO No",
        "Item Code",
        "Description",
        "Unit",
        "Qty",
        "Net Weight",
        "Gross Weight",
        "Package No",
    ],
    ["A", "X", "Fixture", "EA", 3, 1, 2, 1],
]
D365 = [
    [
        "Purchase Order",
        "Line Number",
        "Item Number",
        "Quantity",
        "Unit",
        "Unit Price",
        "Net Amount",
        "Currency",
    ],
    ["A", "01", "X", 2, "EA", 4, 8, "USD"],
    ["A", "02", "Y", 1, "EA", 2, 2, "USD"],
    ["B", "01", "X", 2, "EA", 4, 8, "USD"],
]
ECUS = [
    ["Part Number", "HS Code", "Mã HQ", "AX UOM", "DVT HQ"],
    ["X", "H", "C", "EA", "EA"],
]


def upload(*sheets):
    workbook = Workbook()
    for i, rows in enumerate(sheets):
        target = workbook.create_sheet() if i else workbook.active
        for row in rows:
            target.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return UploadFile(file=buffer, filename="fixture.xlsx")


def expect_error(code, fn, *args):
    try:
        fn(*args)
    except HTTPException as exc:
        assert exc.status_code == code
    else:
        raise AssertionError("Unexpected success")


def check_trash(db, job, label, run_id, initial):
    trash = {r.name: r.endpoint for r in trash_routes(main.connect).routes}
    pdf = {
        r.name: r.endpoint for r in extraction_routes(main.connect, main.save).routes
    }
    request = SimpleNamespace(state=SimpleNamespace(actor="test"))

    def draft(link=None):
        return db.execute(
            """INSERT INTO extractions(job_id,actor,original,working,revision,run_id)
            VALUES(%s,'test','[]','[]',2,%s) RETURNING id""",
            (job, link),
        ).fetchone()["id"]

    confirmed = draft(run_id)
    pending = draft()
    db.execute("INSERT INTO extraction_pages VALUES(%s,1,%s)", (pending, b"preview"))
    db.execute(
        "INSERT INTO extraction_edits VALUES(%s,2,'test',now(),'test','[]')", (pending,)
    )
    db.execute(
        "INSERT INTO item_labels(extraction_id,page_no,row_no,version,item,actor) VALUES(%s,1,1,1,'TEST','test')",
        (pending,),
    )
    before = pdf["detail"](pending)
    saved = main.detail(run_id)
    expect_error(409, trash["delete_draft"], confirmed, request, 2)
    expect_error(409, trash["delete_draft"], pending, request, 1)
    trash["delete_draft"](pending, request, 2)
    expect_error(404, pdf["image"], pending, 1)
    expect_error(404, pdf["detail"], pending)
    assert [x["id"] for x in pdf["versions"](job)] == [confirmed]
    trash["delete_job"](job, request)
    assert main.list_jobs()["dashboard"] == initial
    assert not any(r["job_id"] == job for r in main.list_runs())
    assert not pdf["versions"](job)
    assert [t["kind"] for t in trash["trash"]() if t["label"] == label] == ["job"]
    expect_error(404, main.detail, run_id)
    expect_error(404, main.lookup_order, run_id, main.PurchaseOrder(po="A"))
    expect_error(404, main.rerun, run_id, main.Rerun(note="test"), request)
    expect_error(
        404,
        main.review,
        run_id,
        1,
        2,
        main.Review(note="test", decision="CONFIRM"),
        request,
    )
    expect_error(409, main.create_job, Job(label=label.lower()))
    expect_error(409, trash["restore_draft"], pending, request)
    trash["restore_job"](job, request)
    assert main.detail(run_id) == saved
    assert [t["kind"] for t in trash["trash"]() if t["label"] == label] == ["draft"]
    trash["restore_draft"](pending, request)
    expect_error(409, trash["restore_draft"], pending, request)
    assert pdf["detail"](pending) == before
    assert pdf["image"](pending, 1).body == b"preview"
    assert (
        db.execute(
            "SELECT item FROM item_labels WHERE extraction_id=%s", (pending,)
        ).fetchone()["item"]
        == "TEST"
    )
    assert (
        db.execute(
            "SELECT count(*) AS n FROM trash_events WHERE job_id=%s", (job,)
        ).fetchone()["n"]
        == 4
    )


def check_purge(db, job, label):
    trash = {r.name: r.endpoint for r in trash_routes(main.connect).routes}
    request = SimpleNamespace(state=SimpleNamespace(actor="test"))
    other = main.create_job(Job(label="TEST-" + uuid4().hex))["id"]
    trash["delete_job"](other, request)
    trash["delete_job"](job, request)
    item = next(t for t in trash["trash"]() if t["kind"] == "job" and t["id"] == job)
    confirmation = PurgeConfirmation(label=label, deleted_at=item["deleted_at"])
    purge = trash["purge_job"]
    expect_error(409, purge, job, confirmation.model_copy(update={"label": "wrong"}))
    stale = item["deleted_at"] - timedelta(seconds=1)
    expect_error(409, purge, job, confirmation.model_copy(update={"deleted_at": stale}))
    trash["restore_job"](job, request)
    expect_error(409, purge, job, confirmation)
    trash["delete_job"](job, request)
    # now() is constant inside this rollback-only transaction.
    assert purge(job, confirmation)["job_id"] == job
    expect_error(404, purge, job, confirmation)
    expect_error(404, trash["restore_job"], job, request)
    assert not db.execute("SELECT 1 FROM jobs WHERE id=%s", (job,)).fetchone()
    assert not db.execute("SELECT 1 FROM runs WHERE job_id=%s", (job,)).fetchone()
    assert not db.execute(
        "SELECT 1 FROM extractions WHERE job_id=%s", (job,)
    ).fetchone()
    assert not db.execute(
        "SELECT 1 FROM trash_events WHERE job_id=%s", (job,)
    ).fetchone()
    assert trash["restore_job"](other, request)["job_id"] == other
    assert main.create_job(Job(label=label))["id"] != job


def run():
    with (
        main.connect() as db,
        db.transaction(force_rollback=True),
        patch.object(main, "connect", lambda: nullcontext(db)),
    ):
        initial = main.list_jobs()["dashboard"]
        label = "TEST-" + uuid4().hex
        job_id = main.create_job(Job(label=label))["id"]

        def summary():
            return next(r for r in main.list_jobs()["jobs"] if r["id"] == job_id)

        assert summary()["status"] == "DRAFT"
        try:
            main.create_job(Job(label=label.lower()))
        except HTTPException as exc:
            assert exc.status_code == 409
        else:
            raise AssertionError("Duplicate label allowed")
        main.update_job(
            job_id, Job(label=label, vendor="Fixture", declared_pos=["a", "B"])
        )
        assert summary()["declared_pos"] == ["A", "B"]
        for separate in [False, True]:
            saved = main.create_run(
                documents=upload(INVOICE) if separate else upload(INVOICE, PACKING),
                packing=upload(PACKING) if separate else None,
                d365=upload(D365),
                ecus=upload(ECUS),
                label=label,
                job_id=job_id,
            )
            assert summary()["status"] == "REVIEW"
            assert summary()["detected_pos"] == ["A"]
            assert main.list_jobs()["dashboard"]["lines"] == initial["lines"] + 1
            row = main.detail(saved["id"])["rows"][0]
            lines = main.lookup_order(saved["id"], main.PurchaseOrder(po=" a "))[
                "lines"
            ]
            assert [v["line_no"] for v in lines] == ["01", "02"]
            assert lines[0]["row_no"] == row["row_no"] and lines[1]["row_no"] is None
            assert not main.lookup_order(saved["id"], main.PurchaseOrder(po="absent"))[
                "lines"
            ]
            assert row["status"] == "MISMATCH"
            assert row["evidence"]["packing"][0]["sheet"] == 2
            for decision, status in [("CONFIRM", "DONE"), ("REOPEN", "REVIEW")]:
                main.review(
                    saved["id"],
                    row["sheet_no"],
                    row["row_no"],
                    main.Review(note="Fixture", decision=decision),
                    SimpleNamespace(state=SimpleNamespace(actor="test")),
                )
                assert summary()["status"] == status
        check_trash(db, job_id, label, saved["id"], initial)
        assert summary()["status"] == "REVIEW"
        check_purge(db, job_id, label)
    assert main.list_jobs()["dashboard"] == initial
    print("PASS: jobs, uploads, review, trash, access guards, restore, purge, rollback")


if __name__ == "__main__":
    run()
