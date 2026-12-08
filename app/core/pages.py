"""Simple pages shared by all roles (home, role homes until later stages fill them)."""
from fastapi import APIRouter, Request

from app.core.web import render

router = APIRouter()


@router.get("/")
def home(request: Request):
    return render(request, "home.html")


@router.get("/health")
def health():
    return {"ok": True}

