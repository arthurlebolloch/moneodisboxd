# Login and account creation. The only routes that don't need a token.
from fastapi import APIRouter, HTTPException

from api.common import todo
from api.db import mongo_db
from api.schemas import LoginIn, UserCreate
from api.security import create_token, verify_password

router = APIRouter(tags=["auth"])


@router.post("/auth/login")
def login(body: LoginIn):
    """Databases: MongoDB users (read only)."""
    user = mongo_db["users"].find_one({"username": body.username})
    if user is None or not verify_password(body.password, user["password"]):
        raise HTTPException(status_code=401, detail="Wrong username or password")
    user_id = str(user["_id"])  # check the type of _id in data/users.json
    return {"token": create_token(user_id), "user_id": user_id, "username": user["username"]}


@router.post("/users")
def create_user(body: UserCreate):
    """Databases: MongoDB users, Neo4j User node.
    TODO: check the username is free, hash the password (security.hash_password),
    insert the user in MongoDB, create the User node in Neo4j, return a token like login."""
    todo()
