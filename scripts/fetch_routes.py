"""Save the rupee-tracker road routes into the app, so the map follows roads even with no internet.

Run once on a computer WITH internet, after the app has its needs (demo data or real):
    python -m scripts.fetch_routes
It asks the free OSRM service for every NGO -> vendor -> village leg (1 request per second),
writes app/features/tracker/data/routes.json, and prints how many legs were saved.
Commit that file to carry the routes to the venue/deployment.
"""
import json

from app.config import get_settings
from app.core.cases import service as cases
from app.features.tracker import points
from app.features.tracker import routes


def main():
    if get_settings().demo_data:
        from app.main import create_app
        create_app()  # loads demo needs into the in-memory DB if needed
    out = dict(routes._bundle())
    pairs = []
    for c in cases.list_cases({"state": {"$nin": [cases.PENDING, cases.REJECTED]}}):
        ngo, vendor, vil = points(c)
        pairs += [(ngo, vendor), (vendor, vil)]
    for a, b in pairs:
        k = routes.key(a, b)
        if k in out:
            continue
        try:
            pts = routes._fetch(a, b)
        except Exception as e:
            print("failed", k, e)
            continue
        if pts:
            out[k] = pts
            print("saved", k, len(pts), "points")
    routes.FILE.write_text(json.dumps(out), encoding="utf-8")
    print(f"{len(out)} legs in {routes.FILE}")


if __name__ == "__main__":
    main()
