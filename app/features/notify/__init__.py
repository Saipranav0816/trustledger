"""Impact Journey alerts (I1): donors hear about every step of the need they funded.

In-app bell (collection `notifications`) + optional email through free Gmail SMTP
(SMTP_USER + SMTP_APP_PASSWORD in .env). Email runs in a background thread so a
slow or failing mail server never slows the core request.
"""
from pathlib import Path


def register(app):
    from app.core.web import add_template_dir, register_slot
    from app.features.notify import listeners, router

    listeners.subscribe()
    app.include_router(router.router)
    add_template_dir(str(Path(__file__).parent / "templates"))
    register_slot("nav_right", router.bell)
