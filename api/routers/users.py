# User profiles (read only).
from datetime import timezone

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException, Query

from api.db import mongo_db
from api.routers.films import CARD_FIELDS, card_from_mongo
from api.security import current_user

router = APIRouter(tags=["users"], dependencies=[Depends(current_user)])

USER_FIELDS = {"username": 1, "profile_picture": 1}


def parse_user_id(user_id):
    """User ids are ObjectIds in MongoDB: 404 if the text is not one."""
    try:
        oid = ObjectId(user_id)
    except InvalidId:
        raise HTTPException(status_code=404, detail="user not found")
    return oid


def find_user(oid, fields=USER_FIELDS):
    user = mongo_db["users"].find_one({"_id": oid}, fields)
    if user is None:
        raise HTTPException(status_code=404, detail="user not found")
    return user


def utc(dt):
    """MongoDB gives back naive datetimes that are in UTC."""
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def user_summary(user):
    return {"user_id": str(user["_id"]), "username": user["username"],
            "profile_picture": user.get("profile_picture")}


def film_cards(film_ids):
    """Film cards in the order of film_ids, unknown films skipped."""
    films = {f["_id"]: f for f in mongo_db["films"].find({"_id": {"$in": list(film_ids)}}, CARD_FIELDS)}
    return [card_from_mongo(films[f]) for f in film_ids if f in films]


@router.get("/users/{user_id}")
def get_user(user_id: str, me: str = Depends(current_user)):
    """Username, picture, 4 favorite films, number of followers and followed, and whether the logged user follows them.
    Databases: MongoDB users, films, follows."""
    oid = parse_user_id(user_id)
    user = find_user(oid, {**USER_FIELDS, "favorites": 1, "created_at": 1})  # never the password
    follows = mongo_db["follows"]
    return {
        **user_summary(user),
        "created_at": utc(user.get("created_at")),
        "favorites": film_cards(user.get("favorites") or []),
        "followers_count": follows.count_documents({"followed_id": oid}),
        "following_count": follows.count_documents({"follower_id": oid}),
        "is_me": user_id == me,
        "followed_by_me": follows.find_one({"follower_id": ObjectId(me), "followed_id": oid}, {"_id": 1}) is not None,
    }


@router.get("/users/{user_id}/diary")
def get_diary(user_id: str, limit: int = Query(50, ge=1, le=200), skip: int = Query(0, ge=0)):
    """Diary entries with date of watching, rating and review, latest watched first.
    Databases: MongoDB diary_entries, films."""
    oid = parse_user_id(user_id)
    find_user(oid)
    entries = list(
        mongo_db["diary_entries"]
        .find({"user_id": oid})
        .sort([("watched_at", -1), ("created_at", -1)])
        .skip(skip)
        .limit(limit)
    )
    films = {f["film_id"]: f for f in film_cards({e["film_id"] for e in entries})}
    return [{
        "entry_id": str(e["_id"]),
        "film": films.get(str(e["film_id"])),
        "watched_at": utc(e.get("watched_at")),
        "created_at": utc(e.get("created_at")),
        "rating": e.get("rating"),
        "review_text": e.get("review_text"),
        "comment_count": len(e.get("comments") or []),
    } for e in entries]


def follow_list(user_id, match_field, other_field, limit, skip):
    """The users at the other end of the follows of user_id, latest follow first."""
    oid = parse_user_id(user_id)
    find_user(oid)
    follows = list(
        mongo_db["follows"]
        .find({match_field: oid}, {other_field: 1, "created_at": 1})
        .sort("created_at", -1)
        .skip(skip)
        .limit(limit)
    )
    users = {u["_id"]: u for u in mongo_db["users"].find(
        {"_id": {"$in": [f[other_field] for f in follows]}}, USER_FIELDS)}
    return [{**user_summary(users[f[other_field]]), "since": utc(f.get("created_at"))}
            for f in follows if f[other_field] in users]


@router.get("/users/{user_id}/followers")
def get_followers(user_id: str, limit: int = Query(50, ge=1, le=200), skip: int = Query(0, ge=0)):
    """Users who follow user_id.
    Databases: MongoDB follows, users."""
    return follow_list(user_id, "followed_id", "follower_id", limit, skip)


@router.get("/users/{user_id}/following")
def get_following(user_id: str, limit: int = Query(50, ge=1, le=200), skip: int = Query(0, ge=0)):
    """Users followed by user_id.
    Databases: MongoDB follows, users."""
    return follow_list(user_id, "follower_id", "followed_id", limit, skip)
