"""Rebuilds the Redis live data (counters, rankings, trending) from MongoDB.
Called by build.py in both modes (initial and rebuild): build(mongo_db, redis_client).
Cache keys (film:{id}, person:{id}, review:{id}, ...) are only emptied here:
they are filled by the API on the first visit (see redis_live.py).
Ids follow docs/mongo_contract.md: film ids stay int, ObjectIds become str.
"""
from collections import Counter
from datetime import datetime, timedelta, timezone

from . import redis_keys as K


def clear(r):
    """Delete every key this part owns (live data AND cache)."""
    n = 0
    for pattern in K.ALL_PATTERNS:
        batch = list(r.scan_iter(pattern, count=1000))
        if batch:
            n += r.delete(*batch)
    return n


def build(db, r):
    """Called by build.py: build(mongo_db, redis_client)."""
    print("Clearing old Redis keys...", clear(r), "deleted")
    since = datetime.now(timezone.utc) - timedelta(days=7)
    week = K.week_key()

    # 1) film:{id}:stats -> rating_sum / rating_count (latest rating per user and film only)
    latest = db.diary_entries.aggregate([
        {"$match": {"rating": {"$ne": None}}},
        {"$sort": {"created_at": 1}},
        {"$group": {"_id": {"u": "$user_id", "f": "$film_id"}, "rating": {"$last": "$rating"}}},
    ])
    sums, counts = Counter(), Counter()
    for g in latest:
        sums[str(g["_id"]["f"])] += g["rating"]
        counts[str(g["_id"]["f"])] += 1

    # 2) like counts
    film_likes, review_likes = Counter(), Counter()
    trend = Counter()
    for l in db.likes.find({}, {"target_type": 1, "target_id": 1, "created_at": 1}):
        tid = str(l["target_id"])
        if l["target_type"] == "film":
            film_likes[tid] += 1
            if K.as_utc(l.get("created_at")) >= since:
                trend[tid] += 1
        else:
            review_likes[tid] += 1

    # 3) reviews: popular + recent + trending (ratings / reviews of the last 7 days)
    reviews_by_film = {}
    for e in db.diary_entries.find({}, {"film_id": 1, "rating": 1, "review_text": 1, "created_at": 1}):
        fid, rid = str(e["film_id"]), str(e["_id"])
        recent = K.as_utc(e.get("created_at")) >= since
        if e.get("rating") is not None and recent:
            trend[fid] += 1
        if e.get("review_text"):
            reviews_by_film.setdefault(fid, []).append((rid, e.get("created_at")))
            if recent:
                trend[fid] += 1

    # likes on something that is no longer a review (deleted entry, removed text) are ignored
    valid = {rid for revs in reviews_by_film.values() for rid, _ in revs}
    review_likes = Counter({k: v for k, v in review_likes.items() if k in valid})

    p = r.pipeline()
    for fid in set(sums) | set(film_likes):
        p.hset(K.film_stats(fid), mapping={"rating_sum": sums[fid], "rating_count": counts[fid],
                                            "like_count": film_likes[fid]})
    for rid, n in review_likes.items():
        p.set(K.review_likes(rid), n)
    for fid, revs in reviews_by_film.items():
        revs.sort(key=lambda x: K.timestamp(x[1]))
        p.zadd(K.film_recent(fid), {rid: K.timestamp(d) for rid, d in revs[-K.RECENT_MAX:]})
        p.zadd(K.film_popular(fid), {rid: K.popular_score(review_likes[rid], d) for rid, d in revs})
    if trend:
        p.zadd(K.trending(week), {fid: n for fid, n in trend.items() if n > 0})
        p.expire(K.trending(week), K.TTL_TRENDING)
    p.execute()

    print(f"Done: {len(set(sums) | set(film_likes))} film stats, {sum(len(v) for v in reviews_by_film.values())} reviews, "
          f"{len(trend)} films in {K.trending(week)}")
