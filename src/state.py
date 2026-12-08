"""Run history in Firestore: one document per day (collection `horoscope_runs`, id = YYYY-MM-DD in Istanbul time)."""
from datetime import datetime

from google.cloud import firestore

from . import config

_db = None


def db() -> firestore.Client:
    global _db
    if _db is None:
        _db = firestore.Client(project=config.PROJECT_ID)
    return _db


def today() -> str:
    return datetime.now(config.TZ).strftime("%Y-%m-%d")


def get_run(day: str) -> dict:
    snap = db().collection(config.RUNS).document(day).get()
    return (snap.to_dict() or {}) if snap.exists else {}


def save_run(day: str, **fields) -> None:
    fields["updated_at"] = firestore.SERVER_TIMESTAMP
    db().collection(config.RUNS).document(day).set(fields, merge=True)


def recent_runs(limit: int = 30) -> list[dict]:
    # One doc per day, so the collection stays small: sort client-side (a descending __name__ query needs an index).
    docs = sorted(db().collection(config.RUNS).stream(), key=lambda d: d.id, reverse=True)[:limit]
    return [d.to_dict() for d in docs]


def get_meta(key: str) -> dict:
    snap = db().collection(config.META).document(key).get()
    return (snap.to_dict() or {}) if snap.exists else {}


def set_meta(key: str, **fields) -> None:
    db().collection(config.META).document(key).set(fields, merge=True)
