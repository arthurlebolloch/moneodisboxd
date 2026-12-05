# User profiles (read only).
from fastapi import APIRouter

from api.common import todo

router = APIRouter(tags=["users"])


@router.get("/users/{user_id}")
def get_user(user_id: str):
    """Username, picture, 4 favorite films, number of followers and followed, and whether the logged user follows them.
    Databases: MongoDB users, films, follows."""
    todo()


@router.get("/users/{user_id}/diary")
def get_diary(user_id: str):
    """Diary entries with date of watching, rating and review.
    Databases: MongoDB diary_entries, films."""
    todo()


@router.get("/users/{user_id}/followers")
def get_followers(user_id: str):
    """Databases: MongoDB follows, users."""
    todo()


@router.get("/users/{user_id}/following")
def get_following(user_id: str):
    """Databases: MongoDB follows, users."""
    todo()
