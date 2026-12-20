"""Exercise a saved, unconfirmed draft with local reference files. Always roll back."""

from collections import Counter
from contextlib import nullcontext
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException, UploadFile

from src.backend.api import main
from src.backend.api.extractions import ReviewDraft, routes
from src.backend.api.labels import Label


def run(identifier=None):
    with (
        main.connect() as db,
        db.transaction(force_rollback=True),
        patch.object(main, "connect", lambda: nullcontext(db)),
    ):
        api = {r.name: r.endpoint for r in routes(main.connect, main.save).routes}
        if identifier is None:
            draft = db.execute(
                "SELECT id FROM active_extractions WHERE run_id IS NULL ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if not draft:
                raise RuntimeError("Upload a PDF draft first")
            identifier = draft["id"]
        initial = api["detail"](identifier)
        pages = deepcopy(initial["working"])
        pages[0]["rows"][0][3] += " TEST"
        request = SimpleNamespace(state=SimpleNamespace(actor="integration"))
        empty = next(
            (e for e in initial["assessment"]["entries"] if not e["verified"]), None
        )
        print("Label branch:", "RUN" if empty else "NOT RUN")
        if empty:
            # Exercise independent storage and withdrawal inside the rollback.
            payload = Label(
                page=empty["sheet"],
                row=empty["row"],
                version=empty["version"],
                item="TEST",
            )
            scored = api["label"](identifier, payload, request)
            assert (
                scored["scores"][empty["kind"]]["verified"]
                == initial["assessment"]["scores"][empty["kind"]]["verified"] + 1
            )
            assert api["detail"](identifier)["working"] == initial["working"]
            try:
                api["label"](identifier, payload, request)
            except HTTPException as exc:
                assert exc.status_code == 409
            else:
                raise AssertionError("Stale label accepted")
            payload.item = None
            payload.version += 1
            assert (
                api["label"](identifier, payload, request)["scores"]
                == initial["assessment"]["scores"]
            )
        edit = ReviewDraft(revision=initial["revision"], note="rollback", pages=pages)
        revision = api["edit"](identifier, edit, request)["revision"]
        updated = api["detail"](identifier)
        assert updated["original"] == initial["original"]
        assert updated["revision"] == initial["revision"] + 1
        try:
            api["edit"](identifier, edit, request)
        except HTTPException as exc:
            assert exc.status_code == 409
        else:
            raise AssertionError("Stale revision accepted")

        def upload(path):
            return UploadFile(file=BytesIO(Path(path).read_bytes()))

        preview = api["preview"](
            identifier,
            upload("/inputs/d365.xlsx"),
            upload("/inputs/ecus.xlsx"),
            revision,
        )
        assert api["detail"](identifier)["run_id"] is None
        assert preview["summary"]["revision"] == revision
        saved = api["confirm"](
            identifier,
            request,
            upload("/inputs/d365.xlsx"),
            upload("/inputs/ecus.xlsx"),
            revision,
            True,
        )
        result = main.detail(saved["id"])
        assert preview["summary"] == result["pdf_summary"]
        assert [r["checks"] for r in preview["rows"]] == [
            r["checks"] for r in result["rows"]
        ]
        assert result["rules_version"] == "pdf-v1"
        assert len(result["rows"]) == sum(
            len(p["rows"]) for p in pages if p["kind"] == "invoice"
        )
        assert api["detail"](identifier)["run_id"] == saved["id"]
        print("Results", len(result["rows"]), len(result["packing_rows"]))
        for key in ["po", "line", "packing", "ecus", "arithmetic"]:
            print(key, Counter(r["checks"][key] for r in result["rows"]))
        # Simulate reviewing a single candidate. No confirmation survives rollback.
        for row in result["rows"]:
            evidence = row["evidence"]
            options = evidence["suggestions"]
            if (
                row["checks"]["line"] != "NOT_FOUND"
                or row["checks"]["packing"] != "MATCH"
                or len(options) != 1
            ):
                continue
            trial = options[0]["item"]
            edits = [
                main.Edit(
                    kind=kind, sheet=s["sheet"], row=s["row"], values={"item": trial}
                )
                for kind, s in [
                    ("invoice", evidence["invoice"]),
                    ("packing", evidence["packing"][0]),
                ]
            ]
            body = main.Rerun(note="rollback", edits=edits)
            child = main.rerun(saved["id"], body, request)
            updated = main.detail(child["id"])
            assert updated["pdf_summary"]["previous"] == sum(
                r["checks"]["line"] == "MATCH" for r in result["rows"]
            )
            assert updated["manifest"]["revision"]["parent"] == saved["id"]
            assert updated["manifest"]["extraction_id"] == identifier
            assert main.detail(saved["id"])["rows"] == result["rows"]
            assert api["detail"](identifier)["original"] == initial["original"]
            for key in ["line", "packing", "ecus"]:
                print("Trial", key, Counter(r["checks"][key] for r in updated["rows"]))
            try:
                main.rerun(saved["id"], body, request)
            except HTTPException as exc:
                assert exc.status_code == 409
            else:
                raise AssertionError("Stale run accepted")
            print("PASS: rerun and stale run guard")
            break
        else:
            print("NOT RUN: no eligible suggestion for rerun")
    with main.connect() as db:
        assert db.execute(
            "SELECT run_id,revision FROM extractions WHERE id=%s", (identifier,)
        ).fetchone() == {"run_id": None, "revision": initial["revision"]}
    print("PASS: saved edits, immutable evidence, stale version, confirm, rollback")


if __name__ == "__main__":
    run()
