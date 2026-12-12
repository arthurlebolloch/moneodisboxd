# MONEODISBOXD - NoSQL Social Platform for Films

A mini-project combining three different NoSQL databases to build a Letterboxd-like social application. This project demonstrates polyglot persistence using MongoDB, Redis, and Neo4j orchestrated with Docker.

## Team

* Sara KLARIC (Neo4j, Recommendations, Social)
* Arthur LE BOLLOCH (MongoDB, Films, Users, Frontend Design)
* Sofiane BOUNEDJAR (Redis, Diary, Reviews)
* Nassir CHAABANI (Auth, Likes, Docker, Integration,Frontend Design(JS))
* Université de Tours - M1 Intelligent Systems and Applications

---

## Architecture & Tech Stack

* **Backend API**: Python / FastAPI (JWT Authentication)
* **MongoDB**: Permanent storage and source of truth (User profiles, Film catalog, Reviews, Likes).
* **Redis**: Live data and cache (Like counters, Rating sums, Trending films, Cached film pages).
* **Neo4j**: Graph-oriented database for the recommendation system (User follows, Rated, Liked, Acted in).
* **Frontend**: Static HTML/CSS with Vanilla JavaScript (Fetch API).
* **Infrastructure**: Docker & Docker Compose.

---

## How to Run the Project

### 1. Prerequisites
* Docker and Docker Compose installed on your machine.
* To open the frontend: VS Code with the "Live Server" extension (Ritwick Dey), or one of the alternatives given in [Running the Frontend Demo](#running-the-frontend-demo).

### 2. Setup Environment Variables
Copy the example environment file to create your local `.env`. Note: The `.env` file is securely ignored by Git. You can keep the default values for a local demo.
```bash
cp .env.example .env
```

### 3. Start the Databases and API
Build and start all the services (MongoDB, Redis, Neo4j, and the FastAPI app):
```bash
docker compose up -d --build
```
Wait a few seconds for all healthchecks to pass. You can verify with `docker compose ps`.

### 4. Initialize the Data (Build Script)
To populate MongoDB, fill Redis with live counters, and build the Neo4j graph, run the builder script:
```bash
docker compose run --rm builder python build.py --mode initial
```
Note on build modes:
* initial: Loads MongoDB, then builds Neo4j, then Redis. It stops if MongoDB already has films (add `--force` to load anyway).
* rebuild: MongoDB is not touched. Neo4j and Redis are emptied and rebuilt from it. It stops if MongoDB is empty.

### Download Images (Optional)

The actual image files are not included in the GitHub
repository. To download posters, photos and avatars,
run the following commands from the repository root
after initializing the dataset:

    python -m pip install requests pymongo pillow
    python mongo_scripts/download_images.py

On Windows, if the `python` command is unavailable,
use:

    py -m pip install requests pymongo pillow
    py mongo_scripts/download_images.py

This step is optional. The application remains
functional without images, using fallback placeholders.

### 5. Access the API (Swagger UI)
Once the containers are running, the interactive API documentation is available at:
http://localhost:8000/docs

---

## Running the Frontend Demo

The frontend (`frontend/`) is a static HTML/CSS/JavaScript demo. All its data comes from the API, so **the API must be running** (steps 3 and 4 above) before you open it: otherwise the pages stay empty and show an error message.

1. Open the project folder (the repository root, which contains `frontend/`) in VS Code.
2. In the Explorer, right-click `frontend/index.html` and select **Open with Live Server**. Your browser opens the page.
3. You are redirected to the login page: log in with the test account below, or create an account.

The frontend calls the API at `http://localhost:8000` (the `API_URL` constant in `frontend/js/api.js`). Posters, photos and avatars are loaded from the API too (`/media/...`), so the folder opened by Live Server does not matter for images.

### Without VS Code

Live Server is only a small local web server: any other one works the same way, the API accepts requests from any address.

* **Python** (installed on most Linux and macOS machines): from the repository root, run `python3 -m http.server 5500` (`python` on Windows), then open `http://localhost:5500/frontend/index.html`. Keep the terminal open while you use the site, `Ctrl+C` stops it.
* **Node.js**: from the repository root, run `npx serve -l 5500 .`, then open the same address.
* **No server at all**: open `frontend/index.html` directly in the browser (double-click it). This works in Chrome; a web server is still the recommended way, as some browsers restrict pages opened from files.

Pages: `login.html` (log in / create an account), `index.html` (home: trending films, recommendations, search), `film.html?id=...`, `person.html?id=...` and `profile.html?id=...` (your own profile when there is no id).

---

## Practical Tutorial

Follow our [Practical Tutorial](docs/tutorial.md) to explore the application through hands-on activities and discover how MongoDB, Redis and Neo4j work together.

---

## Testing Credentials

To test the application (both on Swagger and the Frontend), use the following test account generated by the build script:
* Username: `johnsonjoshua`
* Password: `password123`

---

## Technical Notes for the Evaluation

* Authentication: All routes (except Login and Account Creation) require a valid JWT Token. In Swagger, use the `POST /auth/login` route, copy the token, and paste it into the "Authorize" button at the top.
* Images / Posters: The database correctly stores the relative paths for movie posters (e.g., `posters/603.jpg`). However, to keep the GitHub repository lightweight and avoid copyright issues, the actual image files are not versioned. A fallback placeholder is displayed on the frontend if an image is missing.
* Data contracts: The API strictly uses strings for IDs. Film and person IDs are ints in MongoDB (converted), while User/Diary/Like IDs are ObjectIds (`str(oid)` in Neo4j and Redis). All writes go to MongoDB first, then to Neo4j and Redis using best-effort logic (see `api/README.md` for more details).
* Live Databases: You can visualize the data directly:
  * Neo4j Browser: `http://localhost:7474` (User: `neo4j`, Password: from your `.env`)
  * MongoDB: Accessible via MongoDB Compass at `mongodb://admin:password@localhost:27017/`

---

## Deep Dive: Docker Compose and Build Script

The data is stored in Docker volumes, so it persists after a restart. `docker compose down -v` deletes everything.

### The two build modes:
* initial: loads MongoDB, then builds Neo4j, then Redis. It stops if MongoDB already has films (add `--force` to load anyway).
* rebuild: MongoDB is not touched. Neo4j and Redis are emptied and rebuilt from it. It stops if MongoDB is empty.

Note: After a rebuild, the Redis cache keys (`film:{id}`, `film:{id}:card`, `person:{id}`, `review:{id}`, `review:{id}:latest_comments`) are empty. This is normal; the API fills them when the pages are visited. Only the counters and rankings are rebuilt.

### What each part provides:
One file per part in `builders/`, with a `build` function. The script opens the connections and gives them to the function.

```text
builders/mongo_builder.py   build(mongo_db)
builders/neo4j_builder.py   build(mongo_db, neo4j_driver)
builders/redis_builder.py   build(mongo_db, redis_client)
```

### Rules for a rebuild:
* Only the latest rating of each user for each film counts (`rating_sum` and `rating_count` in Redis, `RATED` in Neo4j), diary entries without a rating don't count.
* `film:{id}:stats` `like_count` = likes of the film, `review:{id}:like_count` = likes of the review.
* `recent_reviews` only keeps the N latest, `trending:films:{week}` is built for the current week.
* The counters and rankings have no TTL, only the weekly trending keys expire.
* The meaning of "latest" (`watched_at` or `created_at`) has to be the same everywhere, the API included.

### Ports and Images:
* The ports of the three databases are only open on your own machine (`127.0.0.1`), nobody else on the network can reach them.
* Posters and profile pictures are files, not data in the databases (the `file_path` fields). They go in the `media/` folder at the root of the repo. It is not committed (see `.gitignore`). The paths stored in MongoDB are relative to this folder, for example `posters/<film_id>.jpg`.

---

## Deep Dive: The API

FastAPI. One file per page/topic in `api/routers/`, each endpoint of the project doc is already there (23 endpoints).

### Who does what:
| File | Endpoints | Author |
|---|---|---|
| `routers/auth.py`, `routers/likes.py`, shared files | login, create account, likes | Nassir |
| `routers/films.py`, `routers/users.py` | films, people, trending, profiles, diary, followers | Arthur |
| `routers/recommendations.py`, `routers/social.py` | recommendations, follows, favorites | Sara |
| `routers/diary.py` | diary entries, comments, popular and recent reviews | Sofiane |

### API Rules:
* Work only in your own router files. `main.py`, `db.py`, `security.py` and `schemas.py` are shared: tell the others before changing them.
* Use the `neo4j_*` and `redis_live` functions of `builders/` instead of rewriting the queries, and keep the key names of the doc.
* Open connections only from `api/db.py`.
* IDs: Ids are strings in the API. Film and person ids are ints in MongoDB: convert them. User, diary entry, like and follow ids are ObjectIds: `ObjectId(...)`. In Neo4j and Redis the ObjectIds are `str(oid)`.
* Write Order: Write MongoDB first, then call the Neo4j and Redis functions with `best_effort(...)` (`api/common.py`). If one fails it is logged and the route still answers, and `build.py --mode rebuild` repairs the databases.
* Every route needs a logged user except login and account creation. The id of the logged user is `user_id = Depends(current_user)`.
* Errors: `raise HTTPException(status_code=..., detail="...")`.
* Passwords are hashed with bcrypt (`security.py`), never stored or logged in clear text.