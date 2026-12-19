"""Create a local Compose password once, without printing or replacing secrets."""

import secrets
from pathlib import Path

target = Path(__file__).resolve().parents[1] / ".env"
existing = target.read_text(encoding="utf-8") if target.exists() else ""
keys = {line.partition("=")[0].strip() for line in existing.splitlines()}
with target.open("a", encoding="utf-8") as out:
    if existing and not existing.endswith("\n"):
        out.write("\n")
    if "POSTGRES_PASSWORD" not in keys:
        out.write("POSTGRES_PASSWORD=" + secrets.token_hex(24) + "\n")
    if "APP_PASSWORD" not in keys:
        out.write("APP_PASSWORD=" + secrets.token_urlsafe(18) + "\n")
