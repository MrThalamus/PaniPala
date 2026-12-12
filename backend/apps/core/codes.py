"""Short human codes for bookings and bills (MASTER_PROMPT 4.10)."""

import secrets

ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O/1/I/L
CODE_LENGTH = 4
MAX_TRIES = 100


def random_code(length: int = CODE_LENGTH) -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


def unique_code(model, field: str = "code") -> str:
    """A random code not yet used in `model.<field>`. Codes are unique per table."""
    for _ in range(MAX_TRIES):
        code = random_code()
        if not model._default_manager.filter(**{field: code}).exists():
            return code
    raise RuntimeError(f"Could not generate a unique code for {model.__name__}")
