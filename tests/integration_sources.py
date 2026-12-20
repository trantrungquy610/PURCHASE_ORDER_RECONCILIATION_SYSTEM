"""Check read-only document inputs inside one disposable database transaction."""

from contextlib import nullcontext
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import integration_pdf
from fastapi import UploadFile

from src.backend.api import main
from src.backend.api.extractions import routes
from src.backend.api.jobs import Job


def upload(name):
    return UploadFile(file=BytesIO((Path("/inputs") / name).read_bytes()))


def run():
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    with (
        main.connect() as db,
        db.transaction(force_rollback=True),
        patch.object(main, "connect", lambda: nullcontext(db)),
    ):
        label = "QA-" + uuid4().hex
        job = main.create_job(Job(label=label))["id"]
        saved = main.create_run(
            documents=upload("documents.xlsx"),
            packing=None,
            d365=upload("d365.xlsx"),
            ecus=upload("ecus.xlsx"),
            label=label,
            job_id=job,
        )
        result = main.detail(saved["id"])
        rows = result["rows"]
        assert rows and len(rows) == saved["count"]
        assert len({(r["sheet_no"], r["row_no"]) for r in rows}) == len(rows)
        assert len({r["evidence"]["invoice"]["data"]["po"] for r in rows} - {""}) > 1
        for row in rows:
            evidence = row["evidence"]
            data = evidence["invoice"]["data"]
            if row["selected_line"] is not None:
                assert row["selected_po"] == data["po"]
                (candidate,) = evidence["d365"]
                assert not candidate["conflicts"]
                assert candidate["line"] == row["selected_line"]
                assert all(
                    s["data"]["po"] == data["po"] and s["data"]["item"] == data["item"]
                    for s in candidate["sources"]
                )
        assert any(r["checks"]["unit"] == "REVIEW" for r in rows if r["selected_line"])
        assert any(r["checks"].get("independent_pl") == "REVIEW" for r in rows)
        assert any(
            r["checks"]["line"] == "NOT_FOUND"
            and r["checks"]["ecus"] == "MATCH"
            and r["selected_line"] is None
            for r in rows
        )
        print("PASS: Excel source, multiple orders, reference and unit exceptions")
        api = {r.name: r.endpoint for r in routes(main.connect, main.save).routes}
        pdf_job = main.create_job(Job(label="QA-" + uuid4().hex))["id"]
        request = SimpleNamespace(state=SimpleNamespace(actor="integration"))
        identifier = api["scan"](
            pdf_job, upload("first.pdf"), upload("second.pdf"), request
        )["id"]
        draft = api["detail"](identifier)
        assert {p["kind"] for p in draft["original"]} == {"invoice", "packing"}
        for n, page in enumerate(draft["original"], 1):
            assert page["rows"] and page["signals"]
            assert api["image"](identifier, n).body.startswith(b"\xff\xd8")
        print("PASS: OCR, classification and page images")
        # The nested test rolls back to a savepoint, including any confirmation.
        integration_pdf.run(identifier)
    with main.connect() as db:
        assert not db.execute(
            "SELECT 1 FROM jobs WHERE id IN (%s, %s)", (job, pdf_job)
        ).fetchone()
    print("PASS: temporary jobs rolled back")


if __name__ == "__main__":
    run()
