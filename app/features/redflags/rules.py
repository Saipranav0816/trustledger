"""Pure functions for the fraud rules (easy to unit test)."""
import difflib
import math

FAR_KM = 5.0
OVER_ESTIMATE = 0.05  # core cap already hard-blocks spending above estimate + 10%
PHASH_MAX_DISTANCE = 5
NAME_SIMILARITY = 0.9


def haversine_km(lat1, lng1, lat2, lng2) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def over_estimate(amount: int, estimate: int) -> bool:
    return amount > estimate * (1 + OVER_ESTIMATE)


def similar_names(a: str, b: str) -> float:
    norm = lambda s: " ".join(sorted(s.lower().split()))
    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()
