from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException
from pymongo.errors import DuplicateKeyError

from api.db import mongo_db, neo4j_driver
from api.schemas import FavoritesIn, FollowIn
from api.security import current_user
from builders.neo4j_live import (
    follow_user,
    unfollow_user,
    sync_favorites,
)

router = APIRouter(tags=["social"])


def validate_user(user_id):
    if not ObjectId.is_valid(user_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid user ID",
        )

    oid = ObjectId(user_id)

    if mongo_db.users.find_one({"_id": oid}) is None:
        raise HTTPException(
            status_code=404,
            detail="User not found",
        )

    return oid


@router.post("/follows")
def follow(body: FollowIn, user_id: str = Depends(current_user)):
    """Follow another user."""
    follower_id = validate_user(user_id)
    followed_id = validate_user(body.followed_id)

    if follower_id == followed_id:
        raise HTTPException(
            status_code=400,
            detail="You cannot follow yourself",
        )

    created_at = datetime.now(timezone.utc)

    try:
        mongo_db.follows.insert_one({
            "follower_id": follower_id,
            "followed_id": followed_id,
            "created_at": created_at,
        })
    except DuplicateKeyError:
        raise HTTPException(
            status_code=409,
            detail="User already followed",
        )

    follow_user(
        neo4j_driver,
        follower_id,
        followed_id,
        created_at,
    )

    return {
        "message": "User followed successfully",
        "followed_id": str(followed_id),
    }


@router.delete("/follows/{followed_id}")
def unfollow(
    followed_id: str,
    user_id: str = Depends(current_user),
):
    """Unfollow another user."""
    follower_oid = validate_user(user_id)
    followed_oid = validate_user(followed_id)

    result = mongo_db.follows.delete_one({
        "follower_id": follower_oid,
        "followed_id": followed_oid,
    })

    if result.deleted_count == 0:
        raise HTTPException(
            status_code=404,
            detail="Follow relationship not found",
        )

    unfollow_user(
        neo4j_driver,
        follower_oid,
        followed_oid,
    )

    return {
        "message": "User unfollowed successfully",
        "followed_id": str(followed_oid),
    }


@router.put("/users/{user_id}/favorites")
def set_favorites(
    user_id: str,
    body: FavoritesIn,
    me: str = Depends(current_user),
):
    """Update the authenticated user's favorite films."""
    user_oid = validate_user(user_id)

    if str(user_oid) != me:
        raise HTTPException(
            status_code=403,
            detail="You can only update your own favorites",
        )

    try:
        film_ids = [int(film_id) for film_id in body.film_ids]
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid film ID",
        )

    if len(film_ids) > 4:
        raise HTTPException(
            status_code=400,
            detail="Maximum four favorite films allowed",
        )

    if len(film_ids) != len(set(film_ids)):
        raise HTTPException(
            status_code=400,
            detail="Duplicate favorite films are not allowed",
        )

    for film_id in film_ids:
        if mongo_db.films.find_one(
            {"_id": film_id}, {"_id": 1}
        ) is None:
            raise HTTPException(
                status_code=404,
                detail=f"Film {film_id} not found",
            )

    mongo_db.users.update_one(
        {"_id": user_oid},
        {"$set": {"favorites": film_ids}},
    )

    sync_favorites(mongo_db, neo4j_driver, user_oid)

    return {
        "message": "Favorites updated successfully",
        "film_ids": [str(film_id) for film_id in film_ids],
    }