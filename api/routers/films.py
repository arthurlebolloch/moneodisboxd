# Films, people and trending (read only).
import re
from typing import Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query

from api.db import mongo_db, redis_client
from api.security import current_user
from builders import redis_live

router = APIRouter(tags=["films"], dependencies=[Depends(current_user)])

CARD_FIELDS = {"title": 1, "year": 1, "poster": 1}


def parse_int_id(value, what):
    """Film and person ids are ints in MongoDB and Redis, strings in the API."""
    if not value.isdigit():
        raise HTTPException(status_code=404, detail=f"{what} not found")
    return int(value)


def card_from_mongo(doc):
    return {"film_id": str(doc["_id"]), "title": doc.get("title"),
            "year": doc.get("year"), "poster": doc.get("poster")}


def card_from_redis(card):
    """Redis hashes only hold strings ("" for missing values): give back the API types."""
    year = card.get("year") or ""
    return {"film_id": card["film_id"], "title": card.get("title") or None,
            "year": int(year) if year.isdigit() else None, "poster": card.get("poster") or None}


def by_year_desc(films):
    return sorted(films, key=lambda f: f.get("year") or 0, reverse=True)


@router.get("/films")
def list_films(search: Optional[str] = None, genre: Optional[str] = None, theme: Optional[str] = None,
               limit: int = Query(50, ge=1, le=200)):
    """Search by title, or films of a genre or a theme (the filters can be combined).
    Databases: MongoDB films."""
    query = {}
    if genre:
        query["genres"] = {"$regex": f"^{re.escape(genre)}$", "$options": "i"}
    if theme:
        query["themes"] = {"$regex": f"^{re.escape(theme)}$", "$options": "i"}

    if search and search.strip():
        # text index first (whole words, ranked by relevance)
        text_query = {**query, "$text": {"$search": search}}
        cursor = (mongo_db["films"]
                  .find(text_query, {**CARD_FIELDS, "score": {"$meta": "textScore"}})
                  .sort([("score", {"$meta": "textScore"})])
                  .limit(limit))
        films = [card_from_mongo(f) for f in cursor]
        if films:
            return films
        # nothing found: part of a word ("matr" -> "The Matrix")
        query["title"] = {"$regex": re.escape(search.strip()), "$options": "i"}

    cursor = mongo_db["films"].find(query, CARD_FIELDS).sort("title", 1).limit(limit)
    return [card_from_mongo(f) for f in cursor]


# /films/trending must stay above /films/{film_id}, otherwise "trending" is read as an id
@router.get("/films/trending")
def trending_films(limit: int = Query(10, ge=1, le=50)):
    """Trending films of the week.
    Databases: Redis trending:films:{week} (top film ids) and film:{id}:card,
    MongoDB films (only for the cards missing from the cache)."""
    cards = redis_live.get_trending_cards(redis_client, mongo_db, limit)
    return [{**card_from_redis(c), "score": int(c["score"])} for c in cards]


@router.get("/films/{film_id}")
def get_film(film_id: str, user_id: str = Depends(current_user)):
    """Film details, average rating, number of ratings and likes, and whether the logged user liked it.
    Databases: Redis film:{id} (cache) and film:{id}:stats, MongoDB films (if not cached) and likes."""
    fid = parse_int_id(film_id, "film")
    film = redis_live.get_film(redis_client, mongo_db, fid)
    if film is None:
        raise HTTPException(status_code=404, detail="film not found")

    stats = redis_live.get_stats(redis_client, fid)
    liked = mongo_db["likes"].find_one(
        {"user_id": ObjectId(user_id), "target_type": "film", "target_id": fid}, {"_id": 1}
    ) is not None

    film["film_id"] = str(film.pop("_id"))
    for person in film.get("cast", []) + film.get("crew", []):
        person["person_id"] = str(person["person_id"])

    return {
        **film,
        "average_rating": stats["average_rating"],
        "rating_count": stats["rating_count"],
        "like_count": stats["like_count"],
        "liked_by_me": liked,
    }


@router.get("/people/{person_id}")
def get_person(person_id: str):
    """Person details and the films they acted in or worked on.
    Databases: Redis person:{id} (cache), MongoDB people and films (if not cached)."""
    pid = parse_int_id(person_id, "person")
    person = redis_live.get_person(redis_client, mongo_db, pid)
    if person is None:
        raise HTTPException(status_code=404, detail="person not found")

    person["person_id"] = str(person.pop("_id"))
    person["acted_in"] = by_year_desc(person.get("acted_in", []))
    person["worked_on"] = by_year_desc(person.get("worked_on", []))
    return person
