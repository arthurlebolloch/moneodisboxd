# Redis part

Built by `builders/redis_builder.py` (`build(mongo_db, redis_client)`), used by the API through `builders/redis_live.py`. Key names and TTLs are in `builders/redis_keys.py` (always use these functions, never type a key by hand).

## What the build does
`build.py` (initial and rebuild modes) deletes every key `film:*`, `review:*`, `person:*`, `trending:films:*`, then recomputes from MongoDB:

| Key | Computed from |
|---|---|
| `film:{id}:stats` | rating_sum / rating_count: **latest rated entry** (highest `created_at`) of each user and film. like_count: `likes` with target_type film |
| `review:{id}:like_count` | `likes` with target_type review |
| `film:{id}:popular_reviews` | diary entries with a review_text, score = likes + tiny time tie-break |
| `film:{id}:recent_reviews` | same entries, score = timestamp, the 50 latest kept |
| `trending:films:{week}` | film likes + ratings + reviews of the **last 7 days**, put in the current ISO week key (e.g. `2026-W49`), TTL 14 days |

Cache keys (`film:{id}`, `film:{id}:card`, `person:{id}`, `review:{id}`, `review:{id}:latest_comments`) are left empty: they are filled on the first read.

IDs: films and people stay int, ObjectIds are `str(oid)` (see `mongo_contract.md`).

## Functions for the API (`redis_live`)
| API action | Call |
|---|---|
| POST /likes (film / review) | `like_film(r, film_id)` / `like_review(r, film_id, review_id)` |
| DELETE /likes | `unlike_film` / `unlike_review` |
| POST /diary-entries | `rating_changed(r, film_id, None, rating, new_entry=True)` if rated, `add_review(r, film_id, review_id, created_at)` if reviewed |
| PUT /diary-entries/{id} | `rating_changed(r, film_id, old, new)`, `invalidate_review(r, review_id)`, `delete_review_likes(...)` if the text was removed |
| DELETE /diary-entries/{id} | `rating_changed(r, film_id, old, None)`, `delete_review_likes(r, db, film_id, review_id)` (deletes the review's likes in MongoDB + cleans Redis) |
| POST .../comments | `push_comment(r, db, review_id, comment)` (after the MongoDB write) |
| GET /films/trending | `get_trending_cards(r, db, n)` |
| GET /films/{id} | `get_film`, `get_stats` (average = sum / count, computed on read) |
| GET /films/{id}/reviews/popular, /recent | `popular_review_ids` / `recent_review_ids`, then `get_review`, `get_latest_comments`, `review_like_count` |
| GET /people/{id} | `get_person` |

Rule: write MongoDB first, then Redis. Cache = Redis first, on a miss read MongoDB and save with a TTL.

## Test
```bash
docker compose run --rm builder python build.py --mode rebuild
docker compose run --rm builder python test_redis.py
```
Manual look:
```bash
docker compose exec redis redis-cli -a <REDIS_PASSWORD>
KEYS trending:*
ZREVRANGE trending:films:<week> 0 9 WITHSCORES
HGETALL film:<id>:stats
```
