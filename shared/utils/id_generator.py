# shared/utils/id_generator.py
import uuid
import random
import string


def generate_id(prefix: str = "") -> str:
    """Generate a short unique ID with an optional prefix."""
    uid = str(uuid.uuid4()).replace("-", "")[:12].upper()
    return f"{prefix}{uid}" if prefix else uid


def generate_pnr() -> str:
    """Generate a 6-character airline PNR (Passenger Name Record)."""
    chars = string.ascii_uppercase + string.digits
    return "".join(random.choices(chars, k=6))
