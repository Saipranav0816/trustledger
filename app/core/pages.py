"""Simple pages shared by all roles (home, role homes until later stages fill them)."""
from fastapi import APIRouter, Request

from app.core.web import render

router = APIRouter()


@router.get("/")
def home(request: Request):
    from app.core.cases import service as cases
    open_ = cases.list_cases({"state": {"$in": list(cases.OPEN_FOR_DONATIONS)}})
    open_.sort(key=lambda c: (c.get("cap") or 0) - c.get("raised", 0), reverse=True)
    return render(request, "home.html", {"featured": open_[:3], "labels": cases.STATE_LABEL})


@router.get("/health")
def health():
    import os
    # Render sets RENDER_GIT_COMMIT / RENDER_GIT_BRANCH: lets the team check which code is live
    return {"ok": True, "commit": (os.getenv("RENDER_GIT_COMMIT") or "local")[:7],
            "branch": os.getenv("RENDER_GIT_BRANCH") or "local"}

