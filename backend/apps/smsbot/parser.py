"""SMS command parser (MASTER_PROMPT section 9). Pure: text in, Command or ParseError out."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
CODE_RE = re.compile(r"^[A-Z0-9]{4}$")
PAUSE_REASONS = {"CUT": "power_cut", "FAULT": "pump_fault", "FARMER": "farmer_request", "OTHER": "other"}

FARMER_COMMANDS = {"SLOT", "BOOK", "CANCEL", "STATUS", "OK", "NO", "DUE"}
OWNER_COMMANDS = {"LIST", "START", "PAUSE", "RESUME", "STOP"}
ALL_COMMANDS = FARMER_COMMANDS | OWNER_COMMANDS | {"HELP"}


@dataclass(frozen=True)
class Command:
    name: str
    args: dict = field(default_factory=dict)


@dataclass(frozen=True)
class ParseError:
    code: str  # missing_keyword | unknown_command | malformed


def normalize(text: str) -> list[str]:
    """Trim, collapse spaces, uppercase, Bangla digits -> ASCII; split into tokens."""
    return str(text or "").translate(_BANGLA_DIGITS).upper().split()


def _int(token: str, lo: int, hi: int) -> int | None:
    if not token.isdigit():
        return None
    n = int(token)
    return n if lo <= n <= hi else None


def _code(token: str) -> str | None:
    return token if CODE_RE.match(token) else None


def parse(text: str, keyword: str = "PANI", keyword_required: bool = True) -> Command | ParseError:
    tokens = normalize(text)
    if tokens and tokens[0] == keyword.upper():
        tokens = tokens[1:]
    elif keyword_required:
        return ParseError("missing_keyword")
    if not tokens:
        return Command("HELP")
    name, args = tokens[0], tokens[1:]
    if name not in ALL_COMMANDS:
        return ParseError("unknown_command")

    malformed = ParseError("malformed")
    if name in ("HELP", "STATUS", "DUE", "LIST", "RESUME", "STOP"):
        return Command(name) if not args else malformed
    if name == "SLOT":
        day = _int(args[0], 1, 31) if len(args) == 1 else None
        return Command(name, {"day": day}) if day else malformed
    if name == "BOOK":
        if len(args) not in (2, 3):
            return malformed
        day, slot = _int(args[0], 1, 31), _int(args[1], 1, 99)
        plot = _int(args[2], 1, 999) if len(args) == 3 else None
        if not day or not slot or (len(args) == 3 and not plot):
            return malformed
        return Command(name, {"day": day, "slot": slot, "plot": plot})
    if name in ("CANCEL", "OK", "START"):
        code = _code(args[0]) if len(args) == 1 else None
        return Command(name, {"code": code}) if code else malformed
    if name == "NO":
        if len(args) != 2:
            return malformed
        code, minutes = _code(args[0]), _int(args[1], 0, 100_000)
        return Command(name, {"code": code, "minutes": minutes}) if code and minutes is not None else malformed
    if name == "PAUSE":
        if not args:
            return Command(name, {"reason": "power_cut"})
        if len(args) == 1 and args[0] in PAUSE_REASONS:
            return Command(name, {"reason": PAUSE_REASONS[args[0]]})
        return malformed
    return malformed  # pragma: no cover
