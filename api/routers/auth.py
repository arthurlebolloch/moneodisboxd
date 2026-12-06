# Login and account creation. The only routes that don't need a token.
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from pymongo.errors import DuplicateKeyError

from api.common import best_effort
from api.db import mongo_db, neo4j_driver
from api.schemas import LoginIn, UserCreate
from api.security import create_token, hash_password, verify_password
from builders import neo4j_live

router = APIRouter(tags=["auth"])


@router.post("/auth/login")
def login(body: LoginIn):
    """Databases: MongoDB users (read only)."""
    user = mongo_db["users"].find_one({"username": body.username})
    if user is None or not verify_password(body.password, user["password"]):
        raise HTTPException(status_code=401, detail="Wrong username or password")
    user_id = str(user["_id"])
    return {"token": create_token(user_id), "user_id": user_id, "username": user["username"]}


@router.post("/users", status_code=201)
def create_user(body: UserCreate):
    """Create an account and log the user in.
    Databases: MongoDB users (source of truth), then the User node in Neo4j."""
    user = {
        "username": body.username,
        "password": hash_password(body.password),
        "profile_picture": body.profile_picture,
        "favorites": [],
        "created_at": datetime.now(timezone.utc),
    }
    try:
        result = mongo_db["users"].insert_one(user)  # unique index on username
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="Username already taken")

    user_id = str(result.inserted_id)
    best_effort("Neo4j User node", neo4j_live.create_user, neo4j_driver, user_id, body.username)
    return {"token": create_token(user_id), "user_id": user_id, "username": body.username}
