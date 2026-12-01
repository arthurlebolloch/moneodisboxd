# Loads MongoDB, then builds Neo4j and Redis from it.
#
#   python build.py --mode initial   load MongoDB, then build Neo4j and Redis
#   python build.py --mode rebuild   keep MongoDB, empty and rebuild Neo4j and Redis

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

# a rebuild never touches MongoDB, it is the source of truth
STEPS = {
    "initial": ["mongo", "neo4j", "redis"],
    "rebuild": ["neo4j", "redis"],
}


def get_env(name, default=None):
    value = os.environ.get(name, default)
    if value is None:
        sys.exit(f"Missing variable {name} (copy .env.example to .env)")
    return value


def connect():
    
    try:
        client = MongoClient(
            host=get_env("MONGO_HOST", "localhost"),
            port=int(get_env("MONGO_PORT", "27017")),
            username=get_env("MONGO_USER"),
            password=get_env("MONGO_PASSWORD"),
            authSource="admin",
            serverSelectionTimeoutMS=5000,
        )
        client.admin.command("ping")
    except Exception as e:
        sys.exit(f"Cannot connect to MongoDB: {e}")
    mongo_db = client[get_env("MONGO_DB", "filmsocial")]

    try:
        neo4j_driver = GraphDatabase.driver(
            f"bolt://{get_env('NEO4J_HOST', 'localhost')}:{get_env('NEO4J_PORT', '7687')}",
            auth=(get_env("NEO4J_USER", "neo4j"), get_env("NEO4J_PASSWORD")),
        )
        neo4j_driver.verify_connectivity()
    except Exception as e:
        sys.exit(f"Cannot connect to Neo4j: {e}")

    try:
        redis_client = redis.Redis(
            host=get_env("REDIS_HOST", "localhost"),
            port=int(get_env("REDIS_PORT", "6379")),
            password=get_env("REDIS_PASSWORD"),
            decode_responses=True,
        )
        redis_client.ping()
    except Exception as e:
        sys.exit(f"Cannot connect to Redis: {e}")

    return mongo_db, neo4j_driver, redis_client


def load_part(name):
    
    try:
        return importlib.import_module(PARTS[name])
    except ModuleNotFoundError as e:
        if e.name in (PARTS[name], "builders"):
            return None
        raise


def run_part(name, mongo_db, neo4j_driver, redis_client):
    module = load_part(name)
    if module is None:
        print(f"[{name}] {PARTS[name]} not found, skipped")
        return

    print(f"[{name}] building...")
    start = time.time()
    if name == "mongo":
        module.build(mongo_db)
    elif name == "neo4j":
        module.build(mongo_db, neo4j_driver)
    else:
        module.build(mongo_db, redis_client)
    print(f"[{name}] done ({time.time() - start:.1f}s)")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=list(STEPS), required=True)
    parser.add_argument("--force", action="store_true",
                        help="initial mode: load even if MongoDB already has films")
    args = parser.parse_args()

    mongo_db, neo4j_driver, redis_client = connect()
    nb_films = mongo_db["films"].estimated_document_count()

    if args.mode == "initial" and nb_films > 0 and not args.force:
        sys.exit(f"MongoDB already has {nb_films} films. "
                 "Use --force to load it again, or --mode rebuild to only rebuild Neo4j and Redis.")
    if args.mode == "rebuild" and nb_films == 0:
        sys.exit("MongoDB is empty, nothing to rebuild from. Run --mode initial first.")

    for name in STEPS[args.mode]:
        try:
            run_part(name, mongo_db, neo4j_driver, redis_client)
        except Exception as e:
            sys.exit(f"[{name}] failed: {e}")

    neo4j_driver.close()
    print("Done.")


if __name__ == "__main__":
    main()
