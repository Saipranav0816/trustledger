"""QR add-on (S3): a QR code on the receipt and trail pages that opens /trail/{contribution_id}."""
import base64
import io

from fastapi import APIRouter, Request
from fastapi.responses import Response
from markupsafe import Markup, escape

router = APIRouter()


def qr_png(url: str) -> bytes:
    import qrcode

    img = qrcode.make(url, border=2, box_size=8)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def trail_url(request: Request, cid: str) -> str:
    return str(request.base_url).rstrip("/") + f"/trail/{cid}"


@router.get("/qr/{cid}.png")
def qr_image(request: Request, cid: str):
    return Response(qr_png(trail_url(request, cid)), media_type="image/png")


def receipt_slot(request, don=None, **_):
    if not don:
        return ""
    url = trail_url(request, don["contribution_id"])
    b64 = base64.b64encode(qr_png(url)).decode()
    return Markup(
        f'<div class="mt-4 flex items-center gap-4 border-t border-black pt-4">'
        f'<img alt="QR" class="w-36 h-36 border border-black" src="data:image/png;base64,{b64}">'
        f'<div><div class="label">Scan to follow this rupee</div><div class="hash text-xs">{escape(url)}</div>'
        f'<p class="text-sm mt-1">Anyone can scan this on a phone to see where this donation went, step by step.</p></div></div>')


def register(app):
    from app.core.web import register_slot

    app.include_router(router)
    register_slot("receipt", receipt_slot)
