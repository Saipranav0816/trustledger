"""Red flags add-on (S2 + T3). Listens to core events and calls raise_flag().

Rules: INVOICE_OVER_ESTIMATE, INVOICE_REUSED, PHOTO_FAR_FROM_SITE, PHOTO_REUSED,
PHOTO_TOO_OLD, DUPLICATE_BENEFICIARY, SELF_APPROVAL.
Own collection: redflags_photo_hashes. Writes core data only through raise_flag().
"""
from pathlib import Path


def register(app):
    from app.core.web import add_template_dir, register_nav, register_slot
    from app.features.redflags import listeners, router

    listeners.subscribe()
    app.include_router(router.router)
    add_template_dir(str(Path(__file__).parent / "templates"))
    register_nav("Red flags", "/admin/flags", ("admin",))
    register_slot("admin_top", router.admin_banner)
