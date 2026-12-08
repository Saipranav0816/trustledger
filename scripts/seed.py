"""Create demo users (and later demo data). Run: python -m scripts.seed"""
from app.core.auth.service import DEMO_PASSWORD, seed_demo_users
from app.db import ensure_indexes

if __name__ == "__main__":
    ensure_indexes()
    n = seed_demo_users()
    print(f"Created {n} demo users (password {DEMO_PASSWORD}).")
