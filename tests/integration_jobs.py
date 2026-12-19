"""Run inside the web container via stdin. No persistent test jobs."""

from contextlib import nullcontext
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from openpyxl import Workbook

from src.backend.api import main
from src.backend.api.jobs import Job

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
    assert main.list_jobs()["dashboard"] == initial
    print(
        "PASS: draft, duplicate, edit, combined/separate upload, review, latest totals, rollback"
    )


if __name__ == "__main__":
    run()
