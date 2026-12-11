"""TrustLedger app. Core routers first, then the add-ons listed in FEATURES."""
import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import get_settings
from app.core.auth.router import router as auth_router
from app.core.auth.security import LoginRequired, user_from_request
from app.core.pages import router as pages_router
from app.core.support import router as support_router
from app import events
from app.core.web import register_nav, render, reset_plugins
from app.db import ensure_indexes

logging.basicConfig(level=logging.INFO)


def create_app() -> FastAPI:
    s = get_settings()
    s.validate_deployment()
    app = FastAPI(title="TrustLedger", docs_url="/api/docs")
    Path(s.upload_dir).mkdir(parents=True, exist_ok=True)

    @app.middleware("http")
    async def attach_user(request: Request, call_next):
        request.state.user = user_from_request(request)
        if (s.production_mode or s.enforce_origin) and request.method in ("POST", "PUT", "PATCH", "DELETE"):
            from app.core.auth.hardening import same_origin
            from fastapi.responses import JSONResponse
            if not same_origin(request.headers, s.base_url):
                return JSONResponse({"detail": "Origin check failed"}, status_code=403)
        return await call_next(request)

    @app.exception_handler(LoginRequired)
    async def login_required(request: Request, exc: LoginRequired):
        return RedirectResponse(f"/login?next={request.url.path}", status_code=303)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        if request.url.path.startswith("/api/"):
            from fastapi.responses import JSONResponse
            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
        return render(request, "error.html", {"code": exc.status_code, "detail": exc.detail},
                      exc.status_code)

    # start clean (tests build the app many times), then core nav; add-ons append theirs
    events.clear()
    reset_plugins()
    from app.core.auth.security import post_login_hooks
    post_login_hooks.clear()
    _core_nav()
    if s.demo_tools:
        register_nav("Tamper demo", "/admin/demo-tools", ("admin",))

    from fastapi.staticfiles import StaticFiles
    app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")

    app.include_router(auth_router)
    app.include_router(pages_router)
    app.include_router(support_router)
    for r in _core_routers():
        app.include_router(r)

    ensure_indexes()
    if s.auto_seed:
        from app.core.auth.service import seed_demo_users
        seed_demo_users()

    from app.features import load_features
    load_features(app, s.feature_list)
    if s.demo_data:
        try:
            from app.demo import seed_demo
            seed_demo()
        except Exception:
            logging.getLogger("trustledger").exception("Demo data could not be loaded")
    return app


def _core_nav():
    register_nav("Needs", "/needs", ("public",))
    register_nav("How it works", "/how-it-works", ("public",))
    register_nav("About", "/about", ("public",))
    register_nav("FAQ", "/faq", ("public",))
    register_nav("Contact", "/contact", ("public",))
    register_nav("Support inbox", "/admin/support", ("admin",))
    register_nav("Post a need", "/coordinator", ("coordinator", "admin"))
    register_nav("Today", "/admin", ("admin",))
    register_nav("General Fund", "/admin/fund", ("admin",))
    register_nav("Give anywhere", "/give", ("donor",))
    register_nav("Witnesses", "/admin/witnesses", ("admin",))
    register_nav("Stock", "/admin/stock", ("admin",))
    register_nav("SMS inbox (simulated)", "/sms-inbox", ("coordinator", "admin"))
    register_nav("My donations", "/my-donations", ("donor",))
    register_nav("Ledger", "/ledger", ("public",))
    register_nav("Verify anchors", "/anchors", ("public",))


def _core_routers():
    """Routers added stage by stage."""
    from app.core.cases.router import router as cases_router
    from app.core.donations.router import router as donations_router
    from app.core.inventory.router import router as inventory_router
    from app.core.ledger.router import router as ledger_router
    from app.core.ledger.anchors import router as anchors_router
    from app.core.proofs.router import router as proofs_router
    from app.core.trail.router import router as trail_router
    from app.core.demo_tools import router as demo_router
    from app.core.witnesses.router import router as witnesses_router
    from app.core.fund.router import router as fund_router

    return [cases_router, ledger_router, anchors_router, donations_router, inventory_router, proofs_router, trail_router,
            witnesses_router, demo_router, fund_router]


app = create_app()
