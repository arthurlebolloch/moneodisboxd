from bson import ObjectId
from fastapi import APIRouter, HTTPException, Query

from api.db import mongo_db, neo4j_driver, redis_client
from builders.neo4j_recommendations import (
    recommend_films,
    recommend_users,
)
from builders.redis_live import get_film_card

router = APIRouter(tags=["recommendations"])


def validate_user(user_id):
    if not ObjectId.is_valid(user_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid user ID",
        )

    if mongo_db.users.find_one(
        {"_id": ObjectId(user_id)}, {"_id": 1}
    ) is None:
        raise HTTPException(
            status_code=404,
            detail="User not found",
        )


@router.get("/users/{user_id}/recommended-films")
def recommended_films(
    user_id: str,
    limit: int = Query(default=10, ge=1, le=100),
):
    """Recommended films with film cards and recommendation reasons."""
    validate_user(user_id)

    recommendations = recommend_films(
        neo4j_driver, user_id, limit
    )

    results = []

    for recommendation in recommendations:
        card = get_film_card(
            redis_client,
            mongo_db,
            recommendation["film_id"],
        )

        if card is not None:
            results.append({
                **card,
                "score": recommendation["score"],
                "reasons": recommendation["reasons"],
            })

    return results


@router.get("/users/{user_id}/recommended-users")
def recommended_users(
    user_id: str,
    limit: int = Query(default=10, ge=1, le=100),
):
    """Recommended users to follow."""
    validate_user(user_id)

    recommendations = recommend_users(
        neo4j_driver, user_id, limit
    )

    results = []

    for recommendation in recommendations:
        user = mongo_db.users.find_one(
            {"_id": ObjectId(recommendation["user_id"])},
            {"username": 1, "profile_picture": 1},
        )

        if user is not None:
            results.append({
                "user_id": str(user["_id"]),
                "username": user["username"],
                "profile_picture": user.get("profile_picture"),
                "score": recommendation["score"],
            })

    return results