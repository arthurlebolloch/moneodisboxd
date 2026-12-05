# Films, people and trending (read only).
from typing import Optional

from fastapi import APIRouter

from api.common import todo

router = APIRouter(tags=["films"])


@router.get("/films")
def list_films(search: Optional[str] = None, genre: Optional[str] = None, theme: Optional[str] = None):
    """Search by title, or films of a genre or a theme.
    Databases: MongoDB films."""
    todo()


# /films/trending must stay above /films/{film_id}, otherwise "trending" is read as an id
@router.get("/films/trending")
def trending_films():
    """Trending films of the week.
    Databases: Redis trending:films:{week} (top film ids) and film:{id}:card,
    MongoDB films (only for the cards missing from the cache)."""
    todo()


@router.get("/films/{film_id}")
def get_film(film_id: str):
    """Film details, average rating, number of ratings and likes, and whether the logged user liked it.
    Databases: Redis film:{id} (cache) and film:{id}:stats, MongoDB films (if not cached) and likes."""
    todo()


@router.get("/people/{person_id}")
def get_person(person_id: str):
    """Person details and the films they acted in or worked on.
    Databases: Redis person:{id} (cache), MongoDB people and films (if not cached)."""
    todo()
