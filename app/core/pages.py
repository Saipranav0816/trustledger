"""Simple pages shared by all roles (home, role homes until later stages fill them)."""
from fastapi import APIRouter, Depends, Request

from app.core.auth.security import require_role
from app.core.web import render

router = APIRouter()


@router.get("/")
def home(request: Request):
    return render(request, "home.html")


@router.get("/health")
def health():
    return {"ok": True}


@router.get("/admin")
def admin_home(request: Request, user=Depends(require_role("admin"))):
    return render(request, "role_home.html", {"title": "Admin desk"})


@router.get("/coordinator")
def coordinator_home(request: Request, user=Depends(require_role("coordinator"))):
    return render(request, "role_home.html", {"title": "Coordinator desk"})


@router.get("/needs")
def needs(request: Request):
    return render(request, "role_home.html", {"title": "Approved needs"})
