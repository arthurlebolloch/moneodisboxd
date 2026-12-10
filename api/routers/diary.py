# Diary entries, reviews and comments. A review is a diary entry with a review_text.
# Same rule everywhere: MongoDB first, then Redis (best_effort: a failure is logged,
# `build.py --mode rebuild` repairs it).
from datetime import datetime, time, timezone

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException

from api.common import best_effort
from api.db import mongo_db, neo4j_driver, redis_client
from api.schemas import CommentIn, DiaryEntryIn, DiaryEntryUpdate
from api.security import current_user
from builders import neo4j_live, redis_live

router = APIRouter(tags=["diary"])


# ------------------------------------------------------------------ helpers
def clean_text(text):
    """Empty or blank review text means "no review"."""
    text = (text or "").strip()
    return text or None


def parse_film_id(value):
    if not value.isdigit():
        raise HTTPException(status_code=404, detail="film not found")
    return int(value)


def parse_entry_id(value):
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        raise HTTPException(status_code=404, detail="diary entry not found")


def latest_rating(owner, film_id):
    """The rating that counts for a user and a film: the latest rated entry (highest created_at)."""
    entry = mongo_db["diary_entries"].find_one(
        {"user_id": owner, "film_id": film_id, "rating": {"$ne": None}},
        {"rating": 1},
        sort=[("created_at", -1)],
    )
    return None if entry is None else entry["rating"]


def get_own_entry(entry_id, user_id):
    entry = mongo_db["diary_entries"].find_one({"_id": parse_entry_id(entry_id)})
    if entry is None:
        raise HTTPException(status_code=404, detail="diary entry not found")
    if entry["user_id"] != ObjectId(user_id):
        raise HTTPException(status_code=403, detail="Only the owner can do this")
    return entry


def delete_review_likes_in_mongo(review_id):
    mongo_db["likes"].delete_many({"target_type": "review", "target_id": review_id})


def review_list(film_id, review_ids, user_id):
    """Reviews with author, like count, latest comments and whether the logged user liked each one."""
    liked = set()
    if review_ids:
        liked = {str(like["target_id"]) for like in mongo_db["likes"].find({
            "user_id": ObjectId(user_id),
            "target_type": "review",
            "target_id": {"$in": [ObjectId(rid) for rid in review_ids]},
        }, {"target_id": 1})}

    reviews = []
    for rid in review_ids:
        review = redis_live.get_review(redis_client, mongo_db, rid)
        if review is None:      # entry deleted meanwhile
            continue
        review["rating"] = float(review["rating"]) if review["rating"] != "" else None
        review["like_count"] = redis_live.review_like_count(redis_client, rid)
        review["comments"] = redis_live.get_latest_comments(redis_client, mongo_db, rid)
        review["liked_by_me"] = rid in liked
        reviews.append(review)
    return reviews


# -------------------------------------------------------------------- reads
@router.get("/films/{film_id}/reviews/popular")
def popular_reviews(film_id: str, limit: int = 10, user_id: str = Depends(current_user)):
    """Most liked reviews, with their comments and whether the logged user liked each one.
    Databases: Redis film:{id}:popular_reviews, review:{id}:like_count, review:{id},
    review:{id}:latest_comments; MongoDB likes, diary_entries, users (for what is missing from the cache)."""
    fid = parse_film_id(film_id)
    ids = redis_live.popular_review_ids(redis_client, fid, limit)
    return review_list(fid, ids, user_id)


@router.get("/films/{film_id}/reviews/recent")
def recent_reviews(film_id: str, limit: int = 10, user_id: str = Depends(current_user)):
    """Latest reviews, same content as popular.
    Databases: Redis film:{id}:recent_reviews, review:{id}, review:{id}:like_count,
    review:{id}:latest_comments; MongoDB likes, diary_entries, users."""
    fid = parse_film_id(film_id)
    ids = redis_live.recent_review_ids(redis_client, fid, limit)
    return review_list(fid, ids, user_id)


# ------------------------------------------------------------------- writes
@router.post("/diary-entries", status_code=201)
def add_diary_entry(body: DiaryEntryIn, user_id: str = Depends(current_user)):
    """Add a film to the diary, with an optional rating and an optional review.
    Databases: MongoDB diary_entries; Neo4j RATED (if rated);
    Redis film:{id}:stats (if rated), film:{id}:recent_reviews (if reviewed), trending:films:{week}."""
    film_id = parse_film_id(body.film_id)
    if mongo_db["films"].find_one({"_id": film_id}, {"_id": 1}) is None:
        raise HTTPException(status_code=404, detail="film not found")

    owner = ObjectId(user_id)
    now = datetime.now(timezone.utc)
    watched_at = datetime.combine(body.watched_at, time.min, tzinfo=timezone.utc) if body.watched_at else now
    text = clean_text(body.review_text)

    old_rating = latest_rating(owner, film_id)
    entry = {
        "user_id": owner,
        "film_id": film_id,
        "watched_at": watched_at,
        "created_at": now,
        "rating": body.rating,
        "review_text": text,
        "comments": [],
    }
    mongo_db["diary_entries"].insert_one(entry)
    review_id = str(entry["_id"])

    if body.rating is not None:     # this new entry is now the latest rated one
        best_effort("Redis rating", redis_live.rating_changed, redis_client, film_id, old_rating, body.rating, True)
        best_effort("Neo4j RATED", neo4j_live.sync_rating, mongo_db, neo4j_driver, user_id, film_id)
    if text is not None:
        best_effort("Redis review", redis_live.add_review, redis_client, film_id, review_id, now)

    return {"id": review_id, "film_id": film_id, "rating": body.rating, "is_review": text is not None}


@router.put("/diary-entries/{entry_id}")
def update_diary_entry(entry_id: str, body: DiaryEntryUpdate, user_id: str = Depends(current_user)):
    """Edit the rating or the review. Only the owner can do it.
    Databases: MongoDB diary_entries; Neo4j RATED; Redis film:{id}:stats (adjusted by the difference),
    film:{id}:recent_reviews, film:{id}:popular_reviews (if the text is removed), review:{id} (delete the copy)."""
    entry = get_own_entry(entry_id, user_id)
    owner, film_id, review_id = entry["user_id"], entry["film_id"], str(entry["_id"])

    changes = {}
    if "rating" in body.model_fields_set:
        changes["rating"] = body.rating
    if "review_text" in body.model_fields_set:
        changes["review_text"] = clean_text(body.review_text)
    if not changes:
        return {"id": review_id, "updated": False}

    old_rating = latest_rating(owner, film_id)
    had_review = entry.get("review_text") is not None
    mongo_db["diary_entries"].update_one({"_id": entry["_id"]}, {"$set": changes})
    new_rating = latest_rating(owner, film_id)
    has_review = changes.get("review_text", entry.get("review_text")) is not None

    if old_rating != new_rating:
        best_effort("Redis rating", redis_live.rating_changed, redis_client, film_id, old_rating, new_rating)
        best_effort("Neo4j RATED", neo4j_live.sync_rating, mongo_db, neo4j_driver, user_id, film_id)

    if had_review and not has_review:        # text removed: the entry is no longer a review
        delete_review_likes_in_mongo(entry["_id"])
        best_effort("Redis remove review", redis_live.remove_review, redis_client, film_id, review_id)
    elif has_review and not had_review:      # text added
        best_effort("Redis add review", redis_live.add_review, redis_client, film_id, review_id, entry["created_at"])
    elif has_review:                         # text or rating edited: drop the cached copy
        best_effort("Redis review cache", redis_live.invalidate_review, redis_client, review_id)

    return {"id": review_id, "updated": True}


@router.delete("/diary-entries/{entry_id}")
def delete_diary_entry(entry_id: str, user_id: str = Depends(current_user)):
    """Delete a diary entry. Only the owner can do it.
    Databases: MongoDB diary_entries and the likes of the review; Neo4j RATED;
    Redis film:{id}:stats, popular_reviews, recent_reviews, review:{id}:like_count, review:{id}, review:{id}:latest_comments."""
    entry = get_own_entry(entry_id, user_id)
    owner, film_id, review_id = entry["user_id"], entry["film_id"], str(entry["_id"])

    old_rating = latest_rating(owner, film_id)
    mongo_db["diary_entries"].delete_one({"_id": entry["_id"]})
    delete_review_likes_in_mongo(entry["_id"])     # the likes of the deleted review
    new_rating = latest_rating(owner, film_id)

    best_effort("Redis remove review", redis_live.remove_review, redis_client, film_id, review_id)
    if old_rating != new_rating:
        best_effort("Redis rating", redis_live.rating_changed, redis_client, film_id, old_rating, new_rating)
        best_effort("Neo4j RATED", neo4j_live.sync_rating, mongo_db, neo4j_driver, user_id, film_id)

    return {"deleted": True}


@router.post("/diary-entries/{entry_id}/comments", status_code=201)
def add_comment(entry_id: str, body: CommentIn, user_id: str = Depends(current_user)):
    """Comment on a review.
    Databases: MongoDB diary_entries (comments[]); Redis review:{id}:latest_comments (LPUSHX + LTRIM, only if cached)."""
    oid = parse_entry_id(entry_id)
    entry = mongo_db["diary_entries"].find_one({"_id": oid, "review_text": {"$ne": None}}, {"_id": 1})
    if entry is None:
        raise HTTPException(status_code=404, detail="review not found")

    comment = {"user_id": ObjectId(user_id), "text": body.text, "date": datetime.now(timezone.utc)}
    mongo_db["diary_entries"].update_one({"_id": oid}, {"$push": {"comments": comment}})
    best_effort("Redis comment", redis_live.push_comment, redis_client, mongo_db, str(oid), comment)

    return {"id": str(oid), "commented": True}
