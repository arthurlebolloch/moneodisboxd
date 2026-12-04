"""MongoDB part of build.py: loads the initial data (data/*.json) into MongoDB.

build.py calls build(mongo_db) with an open connection to the database.
build() drops the 6 collections and reloads them, so running it twice gives no duplicates.
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from bson import json_util
from bson.json_util import JSONOptions
from pymongo import ASCENDING, TEXT

DATA = Path(__file__).resolve().parent.parent / "data"
JSON_OPTIONS = JSONOptions(tz_aware=True, tzinfo=timezone.utc)

COLLECTIONS = ["films", "people", "users", "diary_entries", "likes", "follows"]

# activity dates moved forward at load time (see "Dates are shifted" in docs/mongo_contract.md)
SHIFTED_DATES = {
    "users": ["created_at"],
    "diary_entries": ["watched_at", "created_at"],
    "likes": ["created_at"],
    "follows": ["created_at"],
}


def load(name):
    return json_util.loads((DATA / f"{name}.json").read_text(), json_options=JSON_OPTIONS)


def date_shift():
    """Whole number of days between the generation date and today, so that the latest
    activity is 'today' (whole days keep watched_at at midnight)."""
    as_of = datetime.fromisoformat(json.loads((DATA / "meta.json").read_text())["as_of"])
    return timedelta(days=max(0, (datetime.now(timezone.utc) - as_of).days))


def shift(name, docs, delta):
    for doc in docs:
        for field in SHIFTED_DATES.get(name, []):
            doc[field] += delta
        for comment in doc.get("comments", []):     # diary_entries only
            comment["date"] += delta


def create_indexes(db):
    db.users.create_index("username", unique=True)
    db.likes.create_index([("user_id", ASCENDING), ("target_type", ASCENDING),
                           ("target_id", ASCENDING)], unique=True)
    db.likes.create_index([("target_type", ASCENDING), ("target_id", ASCENDING)])
    db.follows.create_index([("follower_id", ASCENDING), ("followed_id", ASCENDING)], unique=True)
    db.follows.create_index("followed_id")
    db.films.create_index("cast.person_id")
    db.films.create_index("crew.person_id")
    db.films.create_index([("title", TEXT)])
    db.films.create_index("genres")
    db.films.create_index("themes")
    db.diary_entries.create_index([("film_id", ASCENDING), ("created_at", ASCENDING)])
    db.diary_entries.create_index("user_id")


def build(mongo_db):
    delta = date_shift()
    print(f"[mongo] activity dates moved by {delta.days} days")
    for name in COLLECTIONS:
        docs = load(name)
        shift(name, docs, delta)
        mongo_db.drop_collection(name)
        if docs:
            mongo_db[name].insert_many(docs)
        print(f"[mongo] {name}: {len(docs)} documents")
    create_indexes(mongo_db)
    print("[mongo] indexes created")
