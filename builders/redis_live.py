"""Redis functions used by the API: live counters/rankings + read-through cache.
`r` = redis.Redis(decode_responses=True), `db` = pymongo Database."""
import json
from bson import ObjectId
from bson.errors import InvalidId

from . import redis_keys as K


# ---------------------------------------------------------------- helpers
def _ids(x):
    """An id can be stored as str, int or ObjectId in Mongo: try the plausible forms."""
    out = [x]
    if isinstance(x, str):
        try:
            out.append(ObjectId(x))
        except (InvalidId, TypeError):
            pass
        if x.isdigit():
            out.append(int(x))
    return out


def find_by_id(coll, x):
    return coll.find_one({"_id": {"$in": _ids(x)}})


def _clean(doc):
    """Mongo document -> JSON-friendly dict (ObjectId/datetime -> str)."""
    return json.loads(json.dumps(doc, default=str))


# ------------------------------------------------------------ LIVE: films
def get_stats(r, film_id):
    h = r.hgetall(K.film_stats(film_id))
    s, c = float(h.get("rating_sum", 0)), int(h.get("rating_count", 0))
    return {
        "rating_sum": s,
        "rating_count": c,
        "like_count": int(h.get("like_count", 0)),
        "average_rating": round(s / c, 2) if c else None,   # never stored, computed on read
    }


def rating_changed(r, film_id, old, new, new_entry=False):
    """Call on every add / edit / delete of a diary entry.
    old/new = rating before/after (None if no rating).
    - add:    old=None, new=x
    - edit:   old=x,    new=y   -> sum += y-x, count unchanged
    - delete: old=x,    new=None
    Adds +1 to trending only when a rating is newly added (new_entry=True)."""
    key = K.film_stats(film_id)
    if old is None and new is not None:
        r.hincrbyfloat(key, "rating_sum", new)
        r.hincrby(key, "rating_count", 1)
        if new_entry:
            _trend(r, film_id, 1)
    elif old is not None and new is not None:
        r.hincrbyfloat(key, "rating_sum", new - old)
    elif old is not None and new is None:
        r.hincrbyfloat(key, "rating_sum", -old)
        r.hincrby(key, "rating_count", -1)


def _trend(r, film_id, n):
    key = K.trending()
    p = r.pipeline()
    p.zincrby(key, n, str(film_id))
    p.expire(key, K.TTL_TRENDING)
    p.execute()


def like_film(r, film_id):
    r.hincrby(K.film_stats(film_id), "like_count", 1)
    _trend(r, film_id, 1)


def unlike_film(r, film_id):
    r.hincrby(K.film_stats(film_id), "like_count", -1)
    _trend(r, film_id, -1)


# ---------------------------------------------------------- LIVE: reviews
def add_review(r, film_id, review_id, created_at):
    """New review (diary entry with a review_text)."""
    p = r.pipeline()
    p.zadd(K.film_recent(film_id), {str(review_id): K.timestamp(created_at)})
    p.zremrangebyrank(K.film_recent(film_id), 0, -(K.RECENT_MAX + 1))
    p.zadd(K.film_popular(film_id), {str(review_id): K.popular_score(0, created_at)}, nx=True)
    p.execute()
    _trend(r, film_id, 1)


def remove_review(r, film_id, review_id, delete_cache=True):
    """Review deleted, or its text removed (entry stays as a simple diary entry)."""
    p = r.pipeline()
    p.zrem(K.film_recent(film_id), str(review_id))
    p.zrem(K.film_popular(film_id), str(review_id))
    p.delete(K.review_likes(review_id))
    if delete_cache:
        p.delete(K.review_doc(review_id), K.review_comments(review_id))
    p.execute()


def delete_review_likes(r, db, film_id, review_id):
    """A review is deleted (or its text removed): delete its likes in MongoDB first,
    then clean Redis (counter, rankings, cached copies). Returns the number of likes deleted.
    The API calls this single function from DELETE /diary-entries/{id} and from
    PUT /diary-entries/{id} when the review text is removed."""
    res = db.likes.delete_many({"target_type": "review", "target_id": {"$in": _ids(review_id)}})
    remove_review(r, film_id, review_id)
    return res.deleted_count


def invalidate_review(r, review_id):
    """After an edit: MongoDB updated first, then drop the cached copy."""
    r.delete(K.review_doc(review_id))


def like_review(r, film_id, review_id):
    p = r.pipeline()
    p.incr(K.review_likes(review_id))
    p.zincrby(K.film_popular(film_id), 1, str(review_id))
    p.execute()


def unlike_review(r, film_id, review_id):
    p = r.pipeline()
    p.decr(K.review_likes(review_id))
    p.zincrby(K.film_popular(film_id), -1, str(review_id))
    p.execute()


def review_like_count(r, review_id):
    return int(r.get(K.review_likes(review_id)) or 0)


def popular_review_ids(r, film_id, n=10):
    return r.zrevrange(K.film_popular(film_id), 0, n - 1)


def recent_review_ids(r, film_id, n=10):
    return r.zrevrange(K.film_recent(film_id), 0, n - 1)


# ------------------------------------------------------------ LIVE: trending
def trending_ids(r, n=10, week=None):
    return r.zrevrange(K.trending(week), 0, n - 1, withscores=True)


# ----------------------------------------------------------- CACHE: films
def get_film(r, db, film_id):
    """Cache-aside: Redis first, else MongoDB then save with TTL."""
    raw = r.get(K.film_doc(film_id))
    if raw:
        return json.loads(raw)
    doc = find_by_id(db.films, film_id)
    if not doc:
        return None
    doc = _clean(doc)
    r.set(K.film_doc(film_id), json.dumps(doc), ex=K.TTL_FILM)
    return doc


def get_film_card(r, db, film_id):
    h = r.hgetall(K.film_card(film_id))
    if h:
        return h
    doc = find_by_id(db.films, film_id)
    if not doc:
        return None
    card = {"film_id": str(doc["_id"]), "title": doc.get("title") or "",
            "year": str(doc.get("year") or ""), "poster": doc.get("poster") or ""}
    r.hset(K.film_card(film_id), mapping=card)
    r.expire(K.film_card(film_id), K.TTL_FILM)
    return card


def get_film_cards(r, db, film_ids):
    """For trending / recommended lists. Keeps order, skips unknown films."""
    cards = [get_film_card(r, db, f) for f in film_ids]
    return [c for c in cards if c]


def get_trending_cards(r, db, n=10):
    top = trending_ids(r, n)
    cards = []
    for fid, score in top:
        c = get_film_card(r, db, fid)
        if c:
            cards.append({**c, "score": score})
    return cards


# ---------------------------------------------------------- CACHE: people
def get_person(r, db, person_id):
    raw = r.get(K.person_doc(person_id))
    if raw:
        return json.loads(raw)
    person = find_by_id(db.people, person_id)
    if not person:
        return None
    ids = _ids(person_id)
    acted, worked = [], []
    q = {"$or": [{"cast.person_id": {"$in": ids}}, {"crew.person_id": {"$in": ids}}]}
    for f in db.films.find(q, {"title": 1, "year": 1, "poster": 1, "cast": 1, "crew": 1}):
        base = {"film_id": str(f["_id"]), "title": f.get("title"), "year": f.get("year")}
        for c in f.get("cast", []):
            if c.get("person_id") in ids:
                acted.append({**base, "character": c.get("character")})
        for c in f.get("crew", []):
            if c.get("person_id") in ids:
                worked.append({**base, "role": c.get("role")})
    page = _clean({**person, "acted_in": acted, "worked_on": worked})
    r.set(K.person_doc(person_id), json.dumps(page), ex=K.TTL_FILM)
    return page


# --------------------------------------------------------- CACHE: reviews
def get_review(r, db, review_id):
    h = r.hgetall(K.review_doc(review_id))
    if h:
        return h
    e = find_by_id(db.diary_entries, review_id)
    if not e:
        return None
    u = find_by_id(db.users, e["user_id"]) or {}
    h = {"review_id": str(e["_id"]), "user_id": str(e["user_id"]),
         "username": u.get("username") or "", "profile_picture": u.get("profile_picture") or "",
         "film_id": str(e["film_id"]),
         "rating": "" if e.get("rating") is None else str(e["rating"]),
         "review_text": e.get("review_text") or "",
         "created_at": K.as_utc(e.get("created_at")).isoformat()}
    r.hset(K.review_doc(review_id), mapping=h)
    r.expire(K.review_doc(review_id), K.TTL_REVIEW)
    return h


def get_latest_comments(r, db, review_id):
    key = K.review_comments(review_id)
    if r.exists(key):
        return [json.loads(x) for x in r.lrange(key, 0, K.LATEST_COMMENTS - 1)]
    e = find_by_id(db.diary_entries, review_id)
    if not e:
        return []
    latest = list(reversed(e.get("comments", [])))[:K.LATEST_COMMENTS]   # newest first
    out = [_comment_json(db, c) for c in latest]
    if out:
        p = r.pipeline()
        p.rpush(key, *[json.dumps(c) for c in out])
        p.expire(key, K.TTL_REVIEW)
        p.execute()
    return out


def _comment_json(db, c):
    u = find_by_id(db.users, c["user_id"]) or {}
    return _clean({"user_id": str(c["user_id"]), "username": u.get("username") or "",
                   "text": c.get("text"), "date": c.get("date")})


def push_comment(r, db, review_id, comment):
    """After the comment was saved in MongoDB. Only touches the list if already cached."""
    key = K.review_comments(review_id)
    p = r.pipeline()
    p.lpushx(key, json.dumps(_comment_json(db, comment)))
    p.ltrim(key, 0, K.LATEST_COMMENTS - 1)
    p.execute()
