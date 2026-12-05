# Follows and favorite films.
from fastapi import APIRouter, Depends

from api.common import todo
from api.schemas import FavoritesIn, FollowIn
from api.security import current_user

router = APIRouter(tags=["social"])


@router.post("/follows")
def follow(body: FollowIn, user_id: str = Depends(current_user)):
    """Databases: MongoDB follows (unique index); Neo4j FOLLOWS."""
    todo()


@router.delete("/follows/{followed_id}")
def unfollow(followed_id: str, user_id: str = Depends(current_user)):
    """Databases: MongoDB follows; Neo4j FOLLOWS."""
    todo()


@router.put("/users/{user_id}/favorites")
def set_favorites(user_id: str, body: FavoritesIn, me: str = Depends(current_user)):
    """Choose the 4 favorite films (only on your own profile).
    Databases: MongoDB users (favorites[]); Neo4j FAVORITE (rebuilt)."""
    todo()
