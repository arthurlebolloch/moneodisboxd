# Likes of films and reviews. MongoDB first, then Neo4j and Redis.
from datetime import datetime, timezone
from typing import Literal

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException
from pymongo.errors import DuplicateKeyError

from api.common import best_effort
from api.db import mongo_db, neo4j_driver, redis_client
from api.schemas import LikeIn
from api.security import current_user
from builders import neo4j_live, redis_live

router = APIRouter(tags=["likes"])


def parse_id(target_type, target_id):
    """Film ids are ints in MongoDB, review ids are ObjectIds. None if the text is not valid."""
    if target_type == "film":
        return int(target_id) if target_id.isdigit() else None
    try:
        return ObjectId(target_id)
    except InvalidId:
        return None


def film_of_review(review_id):
    """The film of a review (a diary entry with a review_text), or None."""
    entry = mongo_db["diary_entries"].find_one(
        {"_id": review_id, "review_text": {"$ne": None}}, {"film_id": 1}
    )
    return None if entry is None else entry["film_id"]


def count_likes(target_type, target):
    return mongo_db["likes"].count_documents({"target_type": target_type, "target_id": target})


@router.post("/likes", status_code=201)
def like(body: LikeIn, user_id: str = Depends(current_user)):
    """Like a film or a review (once only, see the unique index).
    Databases: MongoDB likes; Neo4j LIKED (films only);
    Redis film:{id}:stats and trending (film), or review:{id}:like_count and popular_reviews (review)."""
    target = parse_id(body.target_type, body.target_id)
    if target is None:
        raise HTTPException(status_code=404, detail=f"{body.target_type} not found")

    if body.target_type == "film":
        film_id = target
        if mongo_db["films"].find_one({"_id": film_id}, {"_id": 1}) is None:
            raise HTTPException(status_code=404, detail="film not found")
    else:
        film_id = film_of_review(target)
        if film_id is None:
            raise HTTPException(status_code=404, detail="review not found")

    now = datetime.now(timezone.utc)
    try:
        mongo_db["likes"].insert_one({
            "user_id": ObjectId(user_id),
            "target_type": body.target_type,
            "target_id": target,
            "created_at": now,
        })
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="Already liked")

    if body.target_type == "film":
        best_effort("Neo4j LIKED", neo4j_live.like_film, neo4j_driver, user_id, film_id, now)
        best_effort("Redis film like", redis_live.like_film, redis_client, film_id)
    else:
        best_effort("Redis review like", redis_live.like_review, redis_client, film_id, str(target))

    return {"liked": True, "like_count": count_likes(body.target_type, target)}


@router.delete("/likes/{target_type}/{target_id}")
def unlike(target_type: Literal["film", "review"], target_id: str, user_id: str = Depends(current_user)):
    """Remove a like. Same databases as POST /likes, decremented."""
    target = parse_id(target_type, target_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Like not found")

    deleted = mongo_db["likes"].delete_one(
        {"user_id": ObjectId(user_id), "target_type": target_type, "target_id": target}
    )
    if deleted.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Like not found")

    if target_type == "film":
        best_effort("Neo4j LIKED", neo4j_live.unlike_film, neo4j_driver, user_id, target)
        best_effort("Redis film like", redis_live.unlike_film, redis_client, target)
    else:
        film_id = film_of_review(target)  # None if the review was deleted meanwhile (its cache is gone too)
        if film_id is not None:
            best_effort("Redis review like", redis_live.unlike_review, redis_client, film_id, str(target))

    return {"liked": False, "like_count": count_likes(target_type, target)}
