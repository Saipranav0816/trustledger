"""Plain-language view of ledger entries, for people who are not engineers.
Each entry becomes: an icon, a short title, one sentence, an optional amount, and who did it
(by role, never an email)."""
import re

from app.core.web import flag_label, rupees

HOW = {"beneficiary": "by the family, with a one-time code sent to their own phone",
       "witness": "by a trusted village witness, with a one-time code", "paper": "on a signed paper slip"}
ROLE = {"admin": "An admin", "coordinator": "A field coordinator", "donor": "A donor"}


def who(actor: str) -> str:
    if not actor or actor.startswith("system"):
        return "TrustLedger (automatic)"
    if actor == "public":
        return "A member of the public"
    m = re.search(r"\((\w+)\)\s*$", actor)
    return ROLE.get(m.group(1), "Staff") if m else "Staff"


def _amt(e, key="amount"):
    v = (e.get("facts") or {}).get(key, (e.get("extra") or {}).get(key))
    return rupees(v) if isinstance(v, (int, float)) else ""


def describe(e: dict) -> dict:
    f, x, code = e.get("facts") or {}, e.get("extra") or {}, e.get("case_code") or ""
    need = f"need {code}" if code else "the NGO"
    ev = e.get("event", "")
    T = {
        "case.created": ("📝", "Need posted", f"A field coordinator asked for help: {need}, estimated at {_amt(e, 'estimate') or 'its listed cost'}.", "step"),
        "case.approved": ("✅", "Need approved", f"An admin checked {need} and capped it at {_amt(e, 'cap')}. Nobody can give more than that.", "step"),
        "case.rejected": ("✖️", "Need rejected", f"An admin turned down {need}. Reason: {x.get('reason', 'not given')}.", "step"),
        "case.auto_approval_undone": ("↩️", "Auto-approval undone", f"An admin reversed the automatic approval of {need}.", "step"),
        "case.self_approval_blocked": ("🛑", "Blocked: approving own need", f"Someone tried to approve or close {need}, which they posted themselves. The system refused.", "alert"),
        "donation.paid": ("💛", "Donation received" if not x.get("from_fund") else "General Fund money locked to a need",
                          (f"{_amt(e)} was given and locked to {need}. It can only be spent on it." if not x.get("from_fund")
                           else f"An admin moved {_amt(e)} from a donor's General Fund gift to {need}."), "money"),
        "donation.signature_rejected": ("🛑", "Fake payment refused", f"A payment for {need} had a wrong signature, so it was NOT counted.", "alert"),
        "fund.donation_paid": ("💛", "Gift to the General Fund", f"{_amt(e)} was given \"where it's needed most\". An admin will lock it to approved needs.", "money"),
        "fund.allocated": ("🔗", "General Fund updated", f"The record of how much of a General Fund gift has been shared out was updated ({_amt(e, 'amount')} to {need}).", "money"),
        "fund.leftover_moved": ("♻️", "Leftover moved to the General Fund", f"{need[:1].upper() + need[1:]} closed under budget, so the unspent {_amt(e)} moved to the General Fund for the next family.", "money"),
        "fund.self_allocation_blocked": ("🛑", "Blocked: sharing to own need", f"An admin tried to share General Fund money to {need}, which they posted. Refused.", "alert"),
        "purchase.recorded": ("🧾", "Items bought", f"{_amt(e)} spent at {f.get('vendor', 'a shop')} for {need} (bill {f.get('invoice_no', '')}). The bill photo's fingerprint is saved.", "money"),
        "stock.moved": ("📦", "Stock moved", f"{f.get('qty', f.get('qty_in', ''))} × {f.get('item', 'items')} {'left the store for' if x.get('direction') == 'out' else 'came into the store for'} {need}.", "step"),
        "proof.photo_uploaded": ("📷", "Delivery photo", f"The field coordinator uploaded a delivery photo for {need}. Its location and time were checked.", "proof"),
        "proof.otp_sent": ("💬", "Delivery code sent", f"A one-time code was sent by SMS for {need}.", "proof"),
        "proof.otp_verified": ("🤝", "Family confirmed delivery", f"The delivery of {need} was confirmed {HOW.get(f.get('method'), 'with a one-time code')}.", "proof"),
        "proof.paper_ack_uploaded": ("✍️", "Paper slip uploaded", f"A signed or thumb-printed slip was uploaded for {need}. An admin will call or visit to check.", "proof"),
        "case.proof_submitted": ("📬", "Proof ready for checking", f"All proof for {need} is in and waits for an admin.", "proof"),
        "case.sent_back": ("🔁", "Proof sent back", f"An admin asked for the proof of {need} to be corrected.", "proof"),
        "case.closed": ("🎉", "Verified and closed", f"An admin checked the bill, photo and family's confirmation and closed {need}.", "step"),
        "spot_check.done": ("📞", "Random spot check done", f"Someone called or visited for {need} to double-check the delivery.", "proof"),
        "flag.raised": ("🚩", "Warning raised", f"The system spotted a problem on {need}: {x.get('detail', f.get('rule', ''))}", "alert"),
        "flag.resolved": ("🏳️", "Warning resolved", f"An admin looked into the \"{flag_label(x.get('rule', ''))}\" warning on {need}. Note: {x.get('note', '')}", "alert"),
        "concern.raised": ("❓", "Public question", f"Someone asked about {need}: \"{x.get('text', '')}\"", "public"),
        "concern.answered": ("💬", "Question answered", f"The NGO publicly answered a question about {need}.", "public"),
        "witness.added": ("🧑‍🤝‍🧑", "Village witness added", "A trusted village witness was registered to confirm deliveries for families without phones.", "step"),
        "witness.removed": ("🧑‍🤝‍🧑", "Village witness removed", "A village witness was removed from the list.", "step"),
        "catalog.proposed": ("🧺", "New item suggested", f"A coordinator suggested a new item for the shared list: {x.get('item', '')}.", "step"),
        "catalog.approved": ("🧺", "New item approved", f"An admin added an item to the shared list: {x.get('item', '')}.", "step"),
        "tax.statement_exported": ("🧾", "Yearly tax statement made", "The NGO exported the yearly donation statement for the tax department.", "step"),
    }
    icon, title, text, kind = T.get(ev, ("•", ev.replace(".", " ").replace("_", " ").capitalize(), "Recorded on the ledger.", "step"))
    return {"icon": icon, "title": title, "text": text, "kind": kind, "who": who(e.get("actor", ""))}
