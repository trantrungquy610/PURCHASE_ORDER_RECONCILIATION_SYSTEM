"""Import a single local delivery into the loopback demo, reporting counts only."""

import argparse
from collections import Counter
from getpass import getpass
from pathlib import Path

import httpx


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "directory", type=Path, help="Directory with one Invoice/PL workbook"
    )
    args = parser.parse_args()
    root = args.directory.parent
    paths = {
        "documents": args.directory.glob("*.xlsx"),
        "d365": root.glob("POD*.xlsx"),
        "ecus": root.glob("Ecus*.xlsx"),
    }
    files = {}
    for role, paths_for_role in paths.items():
        matches = list(paths_for_role)
        if len(matches) != 1:
            parser.error(f"Expected one workbook for {role}")
        files[role] = (role + ".xlsx", matches[0].read_bytes())
    with httpx.Client(
        base_url="http://127.0.0.1:8135", trust_env=False, timeout=180
    ) as client:
        client.post(
            "/api/session",
            json={"username": "admin", "password": getpass("SPOX password: ")},
        ).raise_for_status()
        response = client.post(
            "/api/runs", files=files, data={"label": args.directory.name}
        )
        response.raise_for_status()
        run = response.json()["id"]
        report = client.get(f"/api/runs/{run}").raise_for_status().json()
        print(
            "Run", run, Counter(r["status"] for r in report["rows"]), report["warnings"]
        )


if __name__ == "__main__":
    main()
