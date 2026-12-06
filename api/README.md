# API

FastAPI. One file per page/topic in `routers/`, each endpoint of the project doc is already there
(23 endpoints) with the databases it uses in its docstring. For now they answer `501 Not implemented yet`,
except `POST /auth/login`, `POST /users` and the two `/likes` routes which work.

## Run

Add the `api` service to `docker-compose.yml` (see below) and the `JWT_SECRET` line to `.env`, then:

```bash
docker compose up -d --build api
```

- Documentation and tests in the browser: http://localhost:8000/docs
- Databases check: http://localhost:8000/health
- To try a protected route in /docs: `POST /auth/login`, copy the token, click "Authorize" and paste it.
- The generated users all have the password `password123`.

The repo is mounted in the container (`.:/app`), so a change in a file is taken into account by
`--reload`. If it does not reload (it can happen on Windows), run `docker compose restart api`.

```yaml
  api:
    build:
      context: .
      dockerfile: api/Dockerfile
    command: uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
    env_file: .env
    environment:
      MONGO_HOST: mongo
      NEO4J_HOST: neo4j
      REDIS_HOST: redis
    ports:
      - "8000:8000"
    volumes:
      - .:/app
    depends_on:
      mongo:
        condition: service_healthy
      neo4j:
        condition: service_healthy
      redis:
        condition: service_healthy
```

## Who does what (to confirm in the group)

| File | Endpoints | Suggested |
|---|---|---|
| `routers/auth.py`, `routers/likes.py`, shared files | login, create account, likes | Kazeyami4 |
| `routers/films.py`, `routers/users.py` | films, people, trending, profiles, diary, followers | Arthur |
| `routers/recommendations.py`, `routers/social.py` | recommendations, follows, favorites | saric7 |
| `routers/diary.py` | diary entries, comments, popular and recent reviews | soso._ |

## Rules

- Work only in your own router files. `main.py`, `db.py`, `security.py` and `schemas.py` are shared: tell the others before changing them.
- Use the `neo4j_*` and `redis_live` functions of `builders/` instead of rewriting the queries, and keep the key names of the doc.
- Open connections only from `api/db.py`.
- Ids are strings in the API (see `docs/mongo_contract.md`). Film and person ids are ints in MongoDB: convert them. User, diary entry, like and follow ids are ObjectIds: `ObjectId(...)`. In Neo4j and Redis the ObjectIds are `str(oid)`.
- Order: write MongoDB first, then call the Neo4j and Redis functions with `best_effort(...)` (`api/common.py`). If one fails it is logged and the route still answers, and `build.py --mode rebuild` repairs the databases. See `routers/likes.py` for an example.
- Every route needs a logged user except login and account creation. The id of the logged user is `user_id = Depends(current_user)`.
- Errors: `raise HTTPException(status_code=..., detail="...")`.
- Passwords are hashed with bcrypt (`security.py`), never stored or logged in clear text.
