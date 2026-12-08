"""Create demo users (and later demo data). Run: python -m scripts.seed"""
from app.core.auth.service import DEMO_PASSWORD, seed_demo_users
from app.db import ensure_indexes

if __name__ == "__main__":
    ensure_indexes()
    n = seed_demo_users()
    print(f"Created {n} demo users (password {DEMO_PASSWORD}).")
    import sys
    if "--demo" in sys.argv:
        from app.config import get_settings
        from app.demo import seed_demo
        from app.features import load_features
        from fastapi import FastAPI
        load_features(FastAPI(), get_settings().feature_list)  # so red flags etc. react to the demo data
        print("Demo needs loaded." if seed_demo() else "Needs already exist; demo data not loaded.")
