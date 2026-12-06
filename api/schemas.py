# Request bodies of the write endpoints.
from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


def check_rating(value):
    if value is None:
        return value
    if value < 0.5 or value > 5 or (value * 2) % 1 != 0:
        raise ValueError("rating must be between 0.5 and 5, in 0.5 steps")
    return value


class LoginIn(BaseModel):
    username: str
    password: str = Field(max_length=72)  # bcrypt limit


class UserCreate(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_.-]{3,30}$")
    password: str = Field(min_length=6, max_length=72)
    # one of the avatars of media/avatars for now, a real upload can come later
    profile_picture: Optional[str] = Field(default=None, pattern=r"^avatars/[\w.-]+\.(png|jpg|jpeg)$")


class DiaryEntryIn(BaseModel):
    film_id: str
    watched_at: Optional[date] = None
    rating: Optional[float] = None
    review_text: Optional[str] = Field(default=None, max_length=5000)

    _check_rating = field_validator("rating")(check_rating)


class DiaryEntryUpdate(BaseModel):
    rating: Optional[float] = None
    review_text: Optional[str] = Field(default=None, max_length=5000)

    _check_rating = field_validator("rating")(check_rating)


class CommentIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class LikeIn(BaseModel):
    target_type: Literal["film", "review"]
    target_id: str


class FollowIn(BaseModel):
    followed_id: str


class FavoritesIn(BaseModel):
    film_ids: list[str] = Field(max_length=4)
