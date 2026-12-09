"""WhatsApp share buttons: one tap opens WhatsApp (app or web) with a ready message and link,
using the free wa.me/?text= link. Nothing is sent by the server and no API key is needed.
Buttons on: a need page (ask friends to help), a receipt (I gave, follow my rupee), the trail page,
and on a closed need (proof of delivery). Only public, already-masked information is shared."""
from urllib.parse import quote

from markupsafe import Markup, escape

from app.core.cases import service as cases
from app.core.donations import service as donations


def _base(request) -> str:
    from app.config import get_settings
    base = get_settings().base_url.rstrip("/")
    return str(request.base_url).rstrip("/") if "localhost" in base or "127.0.0.1" in base else base


def button(text: str, label: str = "Share on WhatsApp") -> Markup:
    return Markup(
        f'<a class="btn-ghost inline-flex items-center gap-2" target="_blank" rel="noopener" '
        f'href="https://wa.me/?text={quote(text)}">'
        f'<svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2zm0 18.2a8.2 8.2 0 0 1-4.2-1.2l-.3-.2-3 .8.8-2.9-.2-.3A8.2 8.2 0 1 1 12 20.2zm4.5-6.1c-.2-.1-1.5-.7-1.7-.8s-.4-.1-.6.1-.7.8-.8 1-.3.2-.5.1a6.7 6.7 0 0 1-3.3-2.9c-.2-.4.3-.4.8-1.3.1-.2 0-.3 0-.4l-.8-1.8c-.2-.5-.4-.4-.6-.4h-.5a1 1 0 0 0-.7.3 3 3 0 0 0-.9 2.2 5.2 5.2 0 0 0 1.1 2.8 12 12 0 0 0 4.6 4c1.7.7 2.4.8 3.2.7a2.8 2.8 0 0 0 1.8-1.3 2.3 2.3 0 0 0 .2-1.3c-.1-.1-.3-.2-.5-.3z"/></svg>'
        f'{escape(label)}</a>')


def case_slot(request, case=None, **_):
    if not case or case["state"] in (cases.PENDING, cases.REJECTED):
        return ""
    url = f"{_base(request)}/case/{case['code']}"
    if case["state"] == cases.CLOSED:
        text = (f"✅ Delivered and verified: {case['title']} in {case['beneficiary']['village']}. "
                f"See the proof (bill, photo, delivery code) and every rupee: {url}")
        label = "Share the delivery proof"
    else:
        left = donations.remaining(case)
        text = (f"🙏 {case['title']} in {case['beneficiary']['village']} still needs ₹{int(left or 0):,}. "
                f"Every rupee is locked to this need and tracked publicly: {url}")
        label = "Ask friends on WhatsApp"
    return Markup('<div class="mt-3">') + button(text, label) + Markup("</div>")


def receipt_slot(request, don=None, **_):
    if not don:
        return ""
    url = f"{_base(request)}/trail/{don['contribution_id']}"
    where = "the General Fund (where it's needed most)" if don.get("kind") == "general" else don["case_code"]
    text = (f"I just gave ₹{int(don['amount'] or 0):,} to {where} on TrustLedger. "
            f"Follow my rupee from my phone to the village, with proof at each step: {url}")
    return Markup('<div class="mt-3">') + button(text, "Share that I gave") + Markup("</div>")


def trail_slot(request, don=None, case=None, **_):
    if not don or not case:
        return ""
    url = f"{_base(request)}/trail/{don['contribution_id']}"
    status = "delivered and verified ✅" if case["state"] == cases.CLOSED else cases.STATE_LABEL.get(case["state"], "")
    text = f"Where did my ₹{int(don['amount'] or 0):,} go? {case['title']}: {status}. Every step is on a public ledger: {url}"
    return Markup('<div class="mt-4">') + button(text, "Share this trail") + Markup("</div>")


def register(app):
    from app.core.web import register_slot

    register_slot("case_side", case_slot)
    register_slot("receipt", receipt_slot)
    register_slot("trail", trail_slot)
