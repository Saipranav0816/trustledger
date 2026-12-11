from datetime import datetime, timezone

from app import events
from app.core.files import read_file
from app.db import get_db
from app.features.redflags import rules
from app.flags import raise_flag

ACTOR = "system:redflags"


def subscribe():
    events.on("purchase.recorded")(on_purchase)
    events.on("proof.photo_uploaded")(on_photo)
    events.on("case.created")(on_case_created)
    events.on("ledger.appended")(on_ledger)


def on_purchase(d):
    db = get_db()
    total = sum(p["amount"] for p in db.purchases.find({"case_id": d["case_id"]}))
    if rules.over_estimate(total, d["estimate"]):
        pct = round(100 * (total - d["estimate"]) / d["estimate"])
        raise_flag(d["case_id"], "INVOICE_OVER_ESTIMATE",
                   f"Invoices total ₹{int(total or 0):,}, {pct}% above the approved estimate of ₹{int(d['estimate'] or 0):,}.", ACTOR)
    other = db.purchases.find_one({"invoice_no": d["invoice_no"], "vendor": {"$regex": f"^{_esc(d['vendor'])}$", "$options": "i"},
                                   "case_id": {"$ne": d["case_id"]}}) or \
        db.purchases.find_one({"invoice_no": d["invoice_no"], "case_id": {"$ne": d["case_id"]}})
    if other:
        raise_flag(d["case_id"], "INVOICE_REUSED",
                   f"Invoice {d['invoice_no']} was already used on {other['case_code']}.", ACTOR)
    # identical invoice file used for another case
    pur = db.purchases.find_one({"invoice_no": d["invoice_no"], "case_id": d["case_id"]})
    if pur:
        same_file = db.purchases.find_one({"invoice_sha256": pur["invoice_sha256"], "case_id": {"$ne": d["case_id"]}})
        if same_file:
            raise_flag(d["case_id"], "INVOICE_REUSED",
                       f"The same invoice file was already uploaded for {same_file['case_code']}.", ACTOR)


def _esc(s):
    import re
    return re.escape(s)


def on_photo(d):
    km = rules.haversine_km(d["lat"], d["lng"], d["case_lat"], d["case_lng"])
    if km > rules.FAR_KM:
        raise_flag(d["case_id"], "PHOTO_FAR_FROM_SITE",
                   f"Delivery photo was taken {km:.1f} km from the need's location (limit {rules.FAR_KM:.0f} km, GPS from {d['gps_source']}).", ACTOR)
    if d.get("taken_at") and photo_predates_case(d["taken_at"], d["case_created_at"]):
        raise_flag(d["case_id"], "PHOTO_TOO_OLD",
                   f"Photo was taken on {d['taken_at'][:10]}, before this need was posted ({d['case_created_at'][:10]}).", ACTOR)
    _photo_reuse(d)


def photo_predates_case(taken_at: str, created_at: str) -> bool:
    # EXIF timestamps have second precision. Do not flag the same second.
    return _exif_to_utc(taken_at) < datetime.fromisoformat(created_at).replace(microsecond=0)


def _exif_to_utc(taken_at: str) -> datetime:
    """EXIF time has no zone; phones here are set to IST (UTC+5:30)."""
    from datetime import timedelta
    ist = timezone(timedelta(hours=5, minutes=30))
    return datetime.fromisoformat(taken_at).replace(tzinfo=ist).astimezone(timezone.utc)


def _photo_reuse(d):
    try:
        import imagehash
        from PIL import Image
    except ImportError:
        return
    db = get_db()
    try:
        import io
        h = imagehash.phash(Image.open(io.BytesIO(read_file(d["file"]))))
    except Exception:
        return  # PDF or unreadable: nothing to compare
    rnd = d.get("round", 1)
    for row in db.redflags_photo_hashes.find():
        same_case = row["case_id"] == d["case_id"]
        if same_case and row.get("round", 1) >= rnd:
            continue  # re-upload within the same round is fine
        dist = h - imagehash.hex_to_hash(row["phash"])
        if dist <= rules.PHASH_MAX_DISTANCE:
            where = ("the photo that was sent back earlier" if same_case else f"one used for {row['case_code']}")
            raise_flag(d["case_id"], "PHOTO_REUSED",
                       f"Delivery photo looks the same as {where} (difference {dist}/64).", ACTOR)
            break
    db.redflags_photo_hashes.insert_one({"case_id": d["case_id"], "case_code": d["code"], "phash": str(h),
                                         "round": rnd, "sha256": d["sha256"],
                                         "at": datetime.now(timezone.utc).isoformat()})


def on_case_created(d):
    db = get_db()
    case = db.cases.find_one({"code": d["code"]})
    ben = case["beneficiary"]
    for other in db.cases.find({"code": {"$ne": d["code"]}, "state": {"$ne": "REJECTED"}}):
        ob = other["beneficiary"]
        if ob["phone"] == ben["phone"]:
            raise_flag(d["case_id"], "DUPLICATE_BENEFICIARY",
                       f"Same beneficiary phone as {other['code']}.", ACTOR)
            return
        if ob["village"].strip().lower() == ben["village"].strip().lower() and \
                rules.similar_names(ob["name"], ben["name"]) >= rules.NAME_SIMILARITY:
            raise_flag(d["case_id"], "DUPLICATE_BENEFICIARY",
                       f"Very similar beneficiary name in the same village as {other['code']}.", ACTOR)
            return


def on_ledger(entry):
    if entry["event"] == "case.self_approval_blocked" and entry.get("case_code"):
        case = get_db().cases.find_one({"code": entry["case_code"]})
        if case:
            raise_flag(str(case["_id"]), "SELF_APPROVAL",
                       f"{entry['actor']} tried to approve a need they posted themselves (blocked).", ACTOR)
