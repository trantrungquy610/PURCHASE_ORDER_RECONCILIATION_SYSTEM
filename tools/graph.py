"""Run Graphify from src and export a canvas relative to the docs vault."""
import argparse
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / ".venv-graphify/Scripts/graphify.exe"
OUTPUT = ROOT / "docs/Graphify"


def run(*args):
    subprocess.run(
        [CLI, *args], cwd=ROOT / "src", check=True,
        env={**os.environ, "PYTHONUTF8": "1", "GRAPHIFY_NO_AUTO_REFRESH": "1"},
    )


def refresh():
    run("update", ".")
    run("export", "obsidian", "--dir", "../docs/Graphify")
    canvas = OUTPUT / "graph.canvas"
    graph = json.loads(canvas.read_text(encoding="utf-8"))
    # Graphify assumes the export directory is itself a vault.
    for node in graph["nodes"]:
        if node["type"] == "file":
            file = Path(node["file"])
            if file.is_absolute() or ".." in file.parts or not (OUTPUT / file).is_file():
                raise ValueError(f"Invalid canvas link: {file}")
            node["file"] = "Graphify/" + file.as_posix()
    canvas.write_text(json.dumps(graph, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="?", help="Symbol to look up instead of refreshing")
    args = parser.parse_args()
    if not CLI.exists():
        parser.error("Install Graphify first (see README.md)")
    if args.query:
        run("query", args.query)
    else:
        refresh()
