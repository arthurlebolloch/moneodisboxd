# Docker Compose and build script

Starts MongoDB, Neo4j and Redis and fills them.

## Run

```bash
cp .env.example .env        # then change the passwords
docker compose up -d
docker compose run --rm builder python build.py --mode initial
```

The data is stored in docker volumes, so it is still there after a restart.
`docker compose down -v` deletes everything.

To run the script from your own machine instead:

```bash
pip install -r requirements.txt
export $(grep -v '^#' .env | xargs)
python build.py --mode initial
```

## The two modes

- `initial`: loads MongoDB, then builds Neo4j, then Redis. It stops if MongoDB already has films (add `--force` to load anyway).
- `rebuild`: MongoDB is not touched. Neo4j and Redis are emptied and rebuilt from it. It stops if MongoDB is empty.

After a rebuild the Redis cache keys (`film:{id}`, `film:{id}:card`, `person:{id}`, `review:{id}`, `review:{id}:latest_comments`) are empty. This is normal, the API fills them when the pages are visited. Only the counters and rankings are rebuilt.

## What each part has to provide

One file per part in `builders/`, with a `build` function. The script opens the connections and gives them to the function.

```
builders/mongo_builder.py   build(mongo_db)
builders/neo4j_builder.py   build(mongo_db, neo4j_driver)
builders/redis_builder.py   build(mongo_db, redis_client)
```

- Don't open your own connection and don't write any password in the code, use the ones you receive.
- `build` empties what it owns and rebuilds everything, so it can be run twice without duplicates.
- The Neo4j and Redis parts only read MongoDB.
- Collections, labels and keys must be named exactly like in the project doc.
- Don't name a file or a folder `neo4j.py`, `redis.py` or `pymongo`: Python would import it instead of the library.
- If a part is missing, the script prints a message and skips it.

## Images

Posters and profile pictures are files, not data in the databases (the `file_path` fields).
They go in the `media/` folder at the root of the repo. It is not committed (see `.gitignore`).
The paths stored in MongoDB are relative to this folder, for example `posters/<film_id>.jpg`.
The folder is inside the repo, so the builder container sees it (`.:/app`), and the API container will have to mount it too.

## Rules for a rebuild

After a rebuild, the numbers must be the same as when the API updates them live. So:

- only the latest rating of each user for each film counts (`rating_sum` and `rating_count` in Redis, `RATED` in Neo4j), diary entries without a rating don't count
- `film:{id}:stats` `like_count` = likes of the film, `review:{id}:like_count` = likes of the review
- `recent_reviews` only keeps the N latest, `trending:films:{week}` is built for the current week
- the counters and rankings have no TTL, only the weekly trending keys expire

The meaning of "latest" (`watched_at` or `created_at`) has to be the same everywhere, the API included.

## Ports

The ports of the three databases are only open on your own machine (`127.0.0.1`), nobody else on the network can reach them.
