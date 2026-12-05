# Recommendations (Neo4j traversals).
from fastapi import APIRouter

from api.common import todo

router = APIRouter(tags=["recommendations"])


@router.get("/users/{user_id}/recommended-films")
def recommended_films(user_id: str):
    """Recommended films, each with the reason of the recommendation.
    Databases: Neo4j FOLLOWS, RATED, LIKED, FAVORITE, ACTED_IN, WORKED_ON, HAS_GENRE, HAS_THEME;
    Redis film:{id}:card; MongoDB films (only for the cards missing from the cache).
    See builders/neo4j_recommendations.py."""
    todo()


@router.get("/users/{user_id}/recommended-users")
def recommended_users(user_id: str):
    """Recommended users to follow.
    Databases: Neo4j FOLLOWS, RATED, LIKED; MongoDB users (usernames, pictures)."""
    todo()
