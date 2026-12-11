"""MongoDB access. MONGO_URL=mongomock://... gives an in-memory DB (tests, offline demo)."""
import pymongo

from app.config import get_settings

_client = None


def get_db():
    global _client
    s = get_settings()
    if _client is None:
        if s.mongo_url.startswith("mongomock://"):
            import mongomock

            _client = mongomock.MongoClient()
        else:
            _client = pymongo.MongoClient(s.mongo_url, serverSelectionTimeoutMS=5000)
    return _client[s.mongo_db]


def reset_db():
    """Used by tests: drop everything and start clean."""
    global _client
    _client = None


def ensure_indexes():
    db = get_db()
    db.login_limits.create_index("expires", expireAfterSeconds=0)
    db.users.create_index("email", unique=True)
    db.ledger.create_index("seq", unique=True)
    db.cases.create_index("code", unique=True)
    db.donations.create_index("contribution_id", unique=True)
