"""Read GPS position and capture time from a photo's EXIF data (Pillow, free)."""
import io
from datetime import datetime

from PIL import Image


def _to_deg(v) -> float:
    d, m, s = (float(x) for x in v)
    return d + m / 60 + s / 3600


def read_exif(data: bytes) -> dict:
    out = {"lat": None, "lng": None, "taken_at": None}
    try:
        img = Image.open(io.BytesIO(data))
        exif = img.getexif()
        gps = exif.get_ifd(0x8825)
        if gps and 2 in gps and 4 in gps:
            lat, lng = _to_deg(gps[2]), _to_deg(gps[4])
            if gps.get(1) in ("S", b"S"):
                lat = -lat
            if gps.get(3) in ("W", b"W"):
                lng = -lng
            out["lat"], out["lng"] = round(lat, 6), round(lng, 6)
        sub = exif.get_ifd(0x8769)
        raw = sub.get(36867) or exif.get(306)
        if raw:
            out["taken_at"] = datetime.strptime(str(raw).strip("\x00"), "%Y:%m:%d %H:%M:%S").isoformat()
    except Exception:
        pass
    return out
