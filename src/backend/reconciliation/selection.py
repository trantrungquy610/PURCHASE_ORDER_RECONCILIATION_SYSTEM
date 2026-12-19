"""Select a unique D365 candidate without merging PO lines."""
from dataclasses import dataclass


@dataclass(frozen=True)
class PurchaseLine:
    po: str
    line: str
    item: str


def select_candidate(po: str, item: str, lines: list[PurchaseLine]) -> tuple[str, PurchaseLine | None]:
    """Input IDs must already be normalized. A candidate still needs field checks."""
    if not po or not item:
        return "MISSING", None
    matches = [row for row in lines if row.po == po and row.item == item]
    if not matches:
        return "NOT_FOUND", None
    if len(matches) > 1:
        return "REVIEW", None
    if not matches[0].line:
        return "MISSING", None
    return "CANDIDATE", matches[0]
