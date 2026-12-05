# Connections to the three databases, same variables as build.py.
# Everything in the API imports them from here, nobody opens its own connection.
import os

import redis
from neo4j import GraphDatabase
from pymongo import MongoClient

mongo_client = MongoClient(
    host=os.environ.get("MONGO_HOST", "localhost"),
    port=int(os.environ.get("MONGO_PORT", "27017")),
    username=os.environ["MONGO_USER"],
    password=os.environ["MONGO_PASSWORD"],
    authSource="admin",
)
mongo_db = mongo_client[os.environ.get("MONGO_DB", "filmsocial")]

neo4j_driver = GraphDatabase.driver(
    f"bolt://{os.environ.get('NEO4J_HOST', 'localhost')}:{os.environ.get('NEO4J_PORT', '7687')}",
    auth=(os.environ.get("NEO4J_USER", "neo4j"), os.environ["NEO4J_PASSWORD"]),
)

redis_client = redis.Redis(
    host=os.environ.get("REDIS_HOST", "localhost"),
    port=int(os.environ.get("REDIS_PORT", "6379")),
    password=os.environ["REDIS_PASSWORD"],
    decode_responses=True,
)
