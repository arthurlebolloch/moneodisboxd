# Likes of films and reviews.
from typing import Literal

from fastapi import APIRouter, Depends

from api.common import todo
from api.schemas import LikeIn
from api.security import current_user

router = APIRouter(tags=["likes"])


@router.post("/likes")
def like(body: LikeIn, user_id: str = Depends(current_user)):
    """Like a film or a review (once only, see the unique index).
    Databases: MongoDB likes; Neo4j LIKED (films only);
    Redis film:{id}:stats and trending:films:{week} (film), or review:{id}:like_count and film:{id}:popular_reviews (review)."""
    todo()


@router.delete("/likes/{target_type}/{target_id}")
def unlike(target_type: Literal["film", "review"], target_id: str, user_id: str = Depends(current_user)):
    """Remove a like. Same keys as POST /likes, decremented."""
    todo()
