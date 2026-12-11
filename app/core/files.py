"""Saving uploaded files. Each file is stored under its SHA-256 so any later change is detectable."""
import hashlib
from pathlib import Path

from app.config import get_settings

ALLOWED = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}
MAX_BYTES = 8 * 1024 * 1024


class FileError(Exception):
    pass


def save_upload(data: bytes, filename: str) -> dict:
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED:
        raise FileError("Upload a JPG, PNG, WEBP or PDF file.")
    if not data:
        raise FileError("The file is empty.")
    if len(data) > MAX_BYTES:
        raise FileError("File is larger than 8 MB.")
    validate_contents(data, ext)
    sha = hashlib.sha256(data).hexdigest()
    name = f"{sha[:32]}{ext}"
    write_file(name, data)
    return {"file": name, "sha256": sha, "original_name": Path(filename).name[:120], "size": len(data),
            "public_file": _public_copy(data, ext, sha)}

def validate_contents(data: bytes, ext: str) -> None:
    """Type and structural checks before storage. PDF checks are not malware scanning."""
    if ext == ".pdf":
        if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-2048:]:
            raise FileError("Invalid PDF structure.")
        return
    import io
    from PIL import Image
    expected = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}
    try:
        with Image.open(io.BytesIO(data)) as img:
            if img.format != expected.get(ext) or img.width * img.height > 16_000_000:
                raise ValueError("Image format or dimensions")
            img.verify()
        with Image.open(io.BytesIO(data)) as img:
            img.load()
    except Exception as exc:
        raise FileError("File content is not a valid image of the stated type.") from exc


# ---- storage: local folder, or MongoDB (free cloud hosts wipe their disk on every restart) ----

def _use_db() -> bool:
    s = get_settings()
    mode = (s.file_store or "auto").lower()
    if mode == "db":
        return True
    if mode == "disk":
        return False
    return not s.mongo_url.startswith("mongomock://")  # auto: real database -> keep files in it


def write_file(name: str, data: bytes) -> None:
    name = Path(name).name
    if _use_db():
        from bson.binary import Binary
        from app.db import get_db
        get_db().file_blobs.update_one({"_id": name}, {"$setOnInsert": {"data": Binary(data), "size": len(data)}},
                                       upsert=True)
        return
    folder = Path(get_settings().upload_dir)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(data)


def read_file(name: str) -> bytes | None:
    """Bytes of a stored upload, or None. Looks in the database first when that is the store,
    and falls back to the local folder (files saved before the switch)."""
    name = Path(name).name
    if _use_db():
        from app.db import get_db
        row = get_db().file_blobs.find_one({"_id": name})
        if row:
            return bytes(row["data"])
    try:
        p = path_of(name)
        return p.read_bytes() if p.exists() else None
    except Exception:
        return None


def _public_copy(data: bytes, ext: str, sha: str) -> str:
    """Copy safe to show publicly: images are re-encoded WITHOUT EXIF (no exact GPS,
    no camera details). Originals stay staff-only. PDFs are copied as they are."""
    import io

    name = f"pub_{sha[:32]}{'.jpg' if ext != '.pdf' else '.pdf'}"
    if ext == ".pdf":
        write_file(name, data)
        return name
    try:
        from PIL import Image, ImageOps

        img = Image.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img).convert("RGB")
        img.thumbnail((1600, 1600))
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=85)  # no exif= argument -> metadata dropped
        write_file(name, buf.getvalue())
        return name
    except Exception as exc:
        raise FileError("Could not read this image.") from exc


def is_public(name: str) -> bool:
    return Path(name).name.startswith("pub_")


def path_of(name: str) -> Path:
    folder = Path(get_settings().upload_dir).resolve()
    p = (folder / Path(name).name).resolve()
    if p.parent != folder:
        raise FileError("bad path")
    return p


def sha256_of(name: str) -> str | None:
    data = read_file(name)
    return hashlib.sha256(data).hexdigest() if data is not None else None
