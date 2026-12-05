# Diary entries, reviews and comments. A review is a diary entry with a review_text.
from fastapi import APIRouter, Depends

from api.common import todo
from api.schemas import CommentIn, DiaryEntryIn, DiaryEntryUpdate
from api.security import current_user

router = APIRouter(tags=["diary"])


@router.get("/films/{film_id}/reviews/popular")
def popular_reviews(film_id: str, user_id: str = Depends(current_user)):
    """Most liked reviews, with their comments and whether the logged user liked each one.
    Databases: Redis film:{id}:popular_reviews, review:{id}:like_count, review:{id},
    review:{id}:latest_comments; MongoDB likes, diary_entries, users (for what is missing from the cache)."""
    todo()


@router.get("/films/{film_id}/reviews/recent")
def recent_reviews(film_id: str, user_id: str = Depends(current_user)):
    """Latest reviews, same content as popular.
    Databases: Redis film:{id}:recent_reviews, review:{id}, review:{id}:like_count,
    review:{id}:latest_comments; MongoDB likes, diary_entries, users."""
    todo()


@router.post("/diary-entries")
def add_diary_entry(body: DiaryEntryIn, user_id: str = Depends(current_user)):
    """Add a film to the diary, with an optional rating and an optional review.
    Databases: MongoDB diary_entries; Neo4j RATED (if rated);
    Redis film:{id}:stats (if rated), film:{id}:recent_reviews (if reviewed), trending:films:{week}."""
    todo()


@router.put("/diary-entries/{entry_id}")
def update_diary_entry(entry_id: str, body: DiaryEntryUpdate, user_id: str = Depends(current_user)):
    """Edit the rating or the review. Only the owner can do it.
    Databases: MongoDB diary_entries; Neo4j RATED; Redis film:{id}:stats (adjusted by the difference),
    film:{id}:recent_reviews, film:{id}:popular_reviews (if the text is removed), review:{id} (delete the copy)."""
    todo()


@router.delete("/diary-entries/{entry_id}")
def delete_diary_entry(entry_id: str, user_id: str = Depends(current_user)):
    """Delete a diary entry. Only the owner can do it.
    Databases: MongoDB diary_entries and the likes of the review; Neo4j RATED;
    Redis film:{id}:stats, popular_reviews, recent_reviews, review:{id}:like_count, review:{id}, review:{id}:latest_comments."""
    todo()


@router.post("/diary-entries/{entry_id}/comments")
def add_comment(entry_id: str, body: CommentIn, user_id: str = Depends(current_user)):
    """Comment on a review.
    Databases: MongoDB diary_entries (comments[]); Redis review:{id}:latest_comments (LPUSHX + LTRIM, only if cached)."""
    todo()
