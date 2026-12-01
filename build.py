"""Build script: loads MongoDB, then builds Neo4j and Redis from it.

    python build.py --mode initial   # load MongoDB, then build Neo4j and Redis
    python build.py --mode rebuild   # keep MongoDB, wipe and rebuild Neo4j and Redis

MongoDB is the source of truth. Neo4j and Redis can always be rebuilt from it.
Each part lives in its own file under builders/ (see README for the contract).
"""
import argparse
import importlib
import os
import sys
import time

import redis
from neo4j import GraphDatabase
from pymongo import MongoClient

PARTS = {
    "mongo": "builders.mongo_builder",
    "neo4j": "builders.neo4j_builder",
    "redis": "builders.redis_builder",
}

# MongoDB is only loaded in initial mode. A rebuild never touches it.
STEPS = {
    "initial": ["mongo", "neo4j", "redis"],
    "rebuild": ["neo4j", "redis"],
}


def env(name, default=None):
    value = os.environ.get(name, default)
    if value is None:
        sys.exit(f"Missing environment variable {name}. Copy .env.example to .env and fill it in.")
    return value


def connect():
    """Opens one connection per database. The parts receive these, they never open their own."""
    try:
        mongo = MongoClient(
            host=env("MONGO_HOST", "localhost"),
            port=int(env("MONGO_PORT", "27017")),
            username=env("MONGO_USER"),
            password=env("MONGO_PASSWORD"),
            authSource="admin",
            serverSelectionTimeoutMS=5000,
        )
        mongo.admin.command("ping")
        mongo_db = mongo[env("MONGO_DB", "filmsocial")]
    except Exception as e:  # noqa: BLE001
        sys.exit(f"Cannot reach MongoDB: {e}")

    try:
        neo4j_driver = GraphDatabase.driver(
            f"bolt://{env('NEO4J_HOST', 'localhost')}:{env('NEO4J_PORT', '7687')}",
            auth=(env("NEO4J_USER", "neo4j"), env("NEO4J_PASSWORD")),
        )
        neo4j_driver.verify_connectivity()
    except Exception as e:  # noqa: BLE001
        sys.exit(f"Cannot reach Neo4j: {e}")

    try:
        redis_client = redis.Redis(
            host=env("REDIS_HOST", "localhost"),
            port=int(env("REDIS_PORT", "6379")),
            password=env("REDIS_PASSWORD"),
            decode_responses=True,
        )
        redis_client.ping()
    except Exception as e:  # noqa: BLE001
        sys.exit(f"Cannot reach Redis: {e}")

    return mongo_db, neo4j_driver, redis_client


def load_part(name):
    """Returns the module of a part, or None if its file is not in the repo yet."""
    module_name = PARTS[name]
    try:
        return importlib.import_module(module_name)
    except ModuleNotFoundError as e:
        if e.name in (module_name, "builders"):
            return None
        raise  # the part exists but one of its own imports is missing


def run_step(name, mongo_db, neo4j_driver, redis_client):
    module = load_part(name)
    if module is None:
        print(f"[{name}] skipped: {PARTS[name]} not found (branch not merged yet?)")
        return
    if not hasattr(module, "build"):
        sys.exit(f"[{name}] {PARTS[name]} has no build() function")

    print(f"[{name}] building...", flush=True)
    started = time.time()
    if name == "mongo":
        module.build(mongo_db)
    elif name == "neo4j":
        module.build(mongo_db, neo4j_driver)
    else:
        module.build(mongo_db, redis_client)
    print(f"[{name}] done in {time.time() - started:.1f}s", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Load MongoDB and build Neo4j and Redis from it.")
    parser.add_argument("--mode", choices=list(STEPS), required=True)
    parser.add_argument("--force", action="store_true",
                        help="initial mode: allow loading even if MongoDB already contains films")
    parser.add_argument("--strict", action="store_true",
                        help="fail if one of the parts is missing instead of skipping it")
    args = parser.parse_args()

    if args.strict:
        missing = [n for n in STEPS[args.mode] if load_part(n) is None]
        if missing:
            sys.exit(f"Missing parts: {', '.join(PARTS[n] for n in missing)}")

    mongo_db, neo4j_driver, redis_client = connect()
    films = mongo_db["films"].estimated_document_count()

    if args.mode == "initial" and films > 0 and not args.force:
        sys.exit(f"MongoDB already contains {films} films. Use --force to load it again, "
                 "or --mode rebuild to rebuild only Neo4j and Redis.")
    if args.mode == "rebuild" and films == 0:
        sys.exit("MongoDB is empty, there is nothing to rebuild from. Run --mode initial first.")

    for name in STEPS[args.mode]:
        try:
            run_step(name, mongo_db, neo4j_driver, redis_client)
        except Exception as e:  # noqa: BLE001
            sys.exit(f"[{name}] failed: {e}")

    neo4j_driver.close()
    print("All done.")


if __name__ == "__main__":
    main()
