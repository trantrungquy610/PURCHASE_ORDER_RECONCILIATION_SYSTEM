"""Create a local Compose password once, without printing or replacing secrets."""

import secrets
from pathlib import Path

target = Path(__file__).resolve().parents[1] / ".env"
if not target.exists():
    with target.open("x", encoding="ascii") as out:
        out.write("POSTGRES_PASSWORD=" + secrets.token_hex(24) + "\n")
