"""T5 privacy masking (India DPDP Act 2023): public pages never show full names/phones."""


def mask_name(name: str | None) -> str:
    if not name:
        return ""
    return " ".join((w[0] + "***") if w else "" for w in str(name).split())


def mask_phone(phone: str | None) -> str:
    digits = "".join(c for c in str(phone or "") if c.isdigit())
    if len(digits) < 4:
        return "*" * len(digits)
    return digits[:2] + "*" * (len(digits) - 4) + digits[-2:]


def coarse(coord: float | None, places: int = 2) -> float | None:
    """Round a GPS coordinate for public display (2 places is about 1 km)."""
    return None if coord is None else round(float(coord), places)
