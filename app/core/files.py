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
    sha = hashlib.sha256(data).hexdigest()
    name = f"{sha[:32]}{ext}"
    folder = Path(get_settings().upload_dir)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(data)
    return {"file": name, "sha256": sha, "original_name": Path(filename).name[:120], "size": len(data)}


def path_of(name: str) -> Path:
    folder = Path(get_settings().upload_dir).resolve()
    p = (folder / Path(name).name).resolve()
    if p.parent != folder:
        raise FileError("bad path")
    return p


def sha256_of(name: str) -> str | None:
    try:
        return hashlib.sha256(path_of(name).read_bytes()).hexdigest()
    except Exception:
        return None
