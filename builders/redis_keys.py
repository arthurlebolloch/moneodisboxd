"""Redis key names, TTLs and helpers (see the Redis table of the architecture doc).
Always build keys through these functions to avoid typos."""
from datetime import datetime, timezone

# ---- TTLs (seconds) ----
TTL_TRENDING = 14 * 24 * 3600      # weekly trending keys: about two weeks
TTL_FILM = 24 * 3600               # film:{id}, film:{id}:card, person:{id}
TTL_REVIEW = 3 * 3600              # review:{id}, review:{id}:latest_comments ("a few hours")

RECENT_MAX = 50                    # N latest reviews kept per film
LATEST_COMMENTS = 5                # comments kept in review:{id}:latest_comments


# ---- live data (no TTL, except trending) ----
def film_stats(film_id):            return f"film:{film_id}:stats"            # hash
def film_popular(film_id):          return f"film:{film_id}:popular_reviews"  # zset
def film_recent(film_id):           return f"film:{film_id}:recent_reviews"   # zset
def review_likes(review_id):        return f"review:{review_id}:like_count"   # string
def trending(week=None):            return f"trending:films:{week or week_key()}"  # zset

# ---- cache (with TTL) ----
def film_card(film_id):             return f"film:{film_id}:card"             # hash
def film_doc(film_id):              return f"film:{film_id}"                  # string (JSON)
def person_doc(person_id):          return f"person:{person_id}"              # string (JSON)
def review_doc(review_id):          return f"review:{review_id}"              # hash
def review_comments(review_id):     return f"review:{review_id}:latest_comments"  # list

# patterns removed by `rebuild` (everything this module owns)
ALL_PATTERNS = ["film:*", "review:*", "person:*", "trending:films:*"]


# ---- helpers ----
def as_utc(dt):
    """Mongo returns naive datetimes (UTC). Make them timezone-aware."""
    if dt is None:
        return datetime.now(timezone.utc)
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def timestamp(dt):
    return as_utc(dt).timestamp()


def week_key(dt=None):
    """ISO week, e.g. '2026-W49'."""
    iso = as_utc(dt or datetime.now(timezone.utc)).isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


def popular_score(likes, created_at):
    """Score of popular_reviews: like count + tiny time tie-break (newer first on ties).
    timestamp/1e11 is always < 1, so it never changes the like ranking."""
    return likes + timestamp(created_at) / 1e11
