# Build kit: Docker Compose + build script

## Quick start

bash
cp .env.example .env          
docker compose up -d          # starts MongoDB, Neo4j and Redis
docker compose run --rm builder python build.py --mode initial


Data is kept in named volumes, so it survives `docker compose down` and restarts.
`docker compose down -v` erases it.

You can also run the script from your own machine (the databases are published on the usual ports):

bash
pip install -r requirements.txt
set -a; source .env; set +a   # load the passwords
python build.py --mode initial


## The two modes


| `--mode initial` | Loads MongoDB, then builds Neo4j, then builds Redis. Refuses to run if MongoDB already has films (add `--force` to override). |
| `--mode rebuild` | Leaves MongoDB untouched. Wipes and rebuilds Neo4j and Redis from it. Refuses to run if MongoDB is empty. |

After a rebuild the Redis **cache** keys (`film:{id}`, `film:{id}:card`, `person:{id}`, `review:{id}`, `review:{id}:latest_comments`) are empty on purpose: the API refills them on the first visit. Only the live data is rebuilt.

Useful options: `--strict` fails if a part is missing (default: it is skipped with a warning).

## Contract for the three parts

One file per part, **exactly these paths** (so the branches never touch the same file):


| `builders/mongo_builder.py` | Arthur | `build(mongo_db)` |
| `builders/neo4j_builder.py` | Sara | `build(mongo_db, neo4j_driver)` |
| `builders/redis_builder.py` | Sofiane | `build(mongo_db, redis_client)` |

- `mongo_db` is a `pymongo` database, `neo4j_driver` a `neo4j` driver, `redis_client` a `redis.Redis` created with `decode_responses=True`.
- **Never open your own connection and never hardcode a host or a password.** Use the objects you receive.
- `build` must **wipe what it owns, then rebuild**, so it can be run twice without duplicates.
  - Mongo: drop and reload the collections of the doc, then create the indexes.
  - Neo4j: delete all nodes and relationships, create the constraints (`IF NOT EXISTS`), then rebuild everything from MongoDB.
  - Redis: delete all the keys of the doc, then rebuild the live data from MongoDB.
- The Neo4j and Redis parts only **read** MongoDB.
- Collection names, field names, labels and key patterns must be exactly the ones in the project doc.
- If something goes wrong, raise an exception. The script prints which part failed.
- Put helper code in other files or folders with other names. **Never name a file or folder `neo4j`, `redis` or `pymongo`**: it would hide the real libraries.
- No `__init__.py` is needed in `builders/`.
