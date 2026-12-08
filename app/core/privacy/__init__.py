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
