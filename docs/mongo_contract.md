# MongoDB — data contract

MongoDB is the **source of truth**. The Redis and Neo4j build scripts read from it, so the names, types and IDs below are fixed. If you need a change, ask on Discord before coding around it.

## Where the code is

`builders/mongo_builder.py` provides `build(mongo_db)`. `build.py` opens the connection and passes the database to it (no connection or password in our code). `build` **drops the 6 collections and reloads them** from the JSON files in `data/`, then creates the indexes, so it can run twice without duplicates.

## IDs (most important part)

| Entity | `_id` type | Example |
|---|---|---|
| films | **int** (TMDB id) | `603` |
| people | **int** (TMDB id) | `6384` |
| users | ObjectId | `ObjectId("665f1c...")` |
| diary_entries (= reviews) | ObjectId | `ObjectId("665f1d...")` |
| likes, follows | ObjectId | |

**In Neo4j and Redis:**
- film and person ids stay **integers** → `film:603:stats`, `(:Film {film_id: 603})`
- ObjectIds become their **24-char hex string** (`str(oid)`) → `review:665f1d...:like_count`, `(:User {user_id: "665f1c..."})`

`review_id` = the `_id` of a diary entry that has a `review_text`.

## Conventions

- Dates are BSON `Date` in UTC (Python `datetime` with tz UTC).
- **Always sort by `created_at`, never by `_id`**: the dates are shifted at load time but the timestamps inside ObjectIds are not.
- Optional fields are **always present and set to `null`** when empty (never missing), so `doc["rating"]` never raises a KeyError.
- Images are files in the `media/` folder (not committed). The fields store paths relative to it: `posters/<film_id>.jpg`, `people/<person_id>.jpg`, `avatars/<n>.png`, or `null` when there is no image.
- **"Latest" means highest `created_at`** everywhere (Neo4j RATED, Redis rating_sum/count, API).
- Passwords are **bcrypt hashes**. Every generated user has the password `password123`.

## Collections

### films
```js
{
  _id: 603,
  title: "The Matrix",
  year: 1999,
  poster: "posters/603.jpg",   // or null
  synopsis: "...",
  cast: [ { person_id: 6384, name: "Keanu Reeves", character: "Neo" } ],   // billing order, max 15
  crew: [ { person_id: 9339, name: "Lilly Wachowski", role: "Director" } ], // main roles only, free text
  genres: ["Action", "Science Fiction"],
  themes: ["artificial intelligence", "dystopia"],   // TMDB keywords
  studios: ["Warner Bros. Pictures"],
  countries: ["United States of America"],
  languages: { primary: "English", spoken: ["English"] },
  releases: [
    { type: "theatrical", country: "FR", date: ISODate("1999-06-23"), classification: "Tous publics" }
  ]   // type ∈ premiere | theatrical | theatrical_limited | digital | physical
}
```

### people
```js
{ _id: 6384, name: "Keanu Reeves", photo: "people/6384.jpg" | null, biography: "..." | null, birth_date: ISODate | null }
```

### users
```js
{ _id: ObjectId, username: "cinephile42", password: "$2b$10$...", profile_picture: "avatars/3.png" | null,
  favorites: [603, 27205],   // film _ids, max 4
  created_at: ISODate }
```

### diary_entries
```js
{ _id: ObjectId, user_id: ObjectId, film_id: 603,
  watched_at: ISODate, created_at: ISODate,
  rating: 4.5 | null,          // 0.5 to 5, step 0.5
  review_text: "..." | null,   // not null => this entry is a review
  comments: [ { user_id: ObjectId, text: "...", date: ISODate } ] }
```
A user can log the same film several times. For RATED in Neo4j and the rating sum in Redis, use **the user's latest rated entry** of the film (highest `created_at`).

### likes
```js
{ _id: ObjectId, user_id: ObjectId, target_type: "film" | "review",
  target_id: 603 /* int if film */ | ObjectId /* if review */, created_at: ISODate }
```

### follows
```js
{ _id: ObjectId, follower_id: ObjectId, followed_id: ObjectId, created_at: ISODate }
```

## Indexes

| Collection | Index | Why |
|---|---|---|
| users | `username` **unique** | no duplicate accounts |
| likes | `(user_id, target_type, target_id)` **unique** | like once |
| follows | `(follower_id, followed_id)` **unique** | follow once |
| follows | `followed_id` | followers list |
| films | `cast.person_id`, `crew.person_id` | person page |
| films | text index on `title` | search |
| films | `genres`, `themes` | films of a genre / theme |
| diary_entries | `(film_id, created_at)`, `user_id` | reviews of a film, user diary |
| likes | `(target_type, target_id)` | counting likes during rebuilds |

## How the data is produced

The scripts in `mongo_scripts/` were mostly generated with Claude (AI) to save time.

### Films and people: TMDB API

Source: [TMDB API v3](https://developer.themoviedb.org) (`https://api.themoviedb.org/3`), texts in English (`language=en-US`).
*This product uses the TMDB API but is not endorsed or certified by TMDB.*

`mongo_scripts/fetch_tmdb.py` (run once, needs `TMDB_TOKEN` in `.env`):

| Step | TMDB request | Kept |
|---|---|---|
| 1. Film list | `GET /discover/movie?sort_by=vote_count.desc&include_adult=false` (20 films per page) | the first 200 = the 200 films with the most votes on TMDB |
| 2. Each film | `GET /movie/{id}?append_to_response=credits,keywords,release_dates` (1 request per film) | everything, saved raw |
| 3. Each person | `GET /person/{id}` (1 request per person) | only the people kept below |

People kept for each film:
- **cast**: the first 15 actors in credits order (`order` field = billing order)
- **crew**: only the jobs Director, Screenplay, Writer, Story, Novel, Producer, Director of Photography, Editor, Original Music Composer, Casting

Raw answers are saved in `data/raw/film_ids.json`, `data/raw/films/{id}.json` and `data/raw/people/{id}.json` (git-ignored). Files already downloaded are skipped, so the script can be run again after a crash.

### Conversion: `make_dataset.py` (offline, reads `data/raw/`)

| Field | Taken from TMDB |
|---|---|
| `_id`, `title`, `synopsis` | `id`, `title`, `overview` |
| `year` | year of `release_date` |
| `poster` / `photo` | `posters/{id}.jpg` / `people/{id}.jpg` if TMDB has an image, else `null` |
| `cast` | `credits.cast`, first 15 by `order` (an actor playing 2 characters appears once: `"A / B"`) |
| `crew` | `credits.crew` with the jobs above, `role` = TMDB `job` |
| `genres` | `genres[].name` |
| `themes` | `keywords`, only those shared by 3 to 40 of our films (generic ones like "sequel" removed), max 8 per film |
| `studios`, `countries` | `production_companies[].name`, `production_countries[].name` |
| `languages` | `primary` = name of `original_language`, `spoken` = `spoken_languages[].english_name` |
| `releases` | `release_dates`, countries **US, FR, GB** only. TMDB types 1-5 = premiere, theatrical_limited, theatrical, digital, physical (type 6, TV, dropped). `classification` = `certification` or `null` |
| people | `/person/{id}`: `name`, `profile_path`, `biography`, `birthday`. Only people in a cast or crew are kept |

### Generated data: users and activity

Generated with a fixed random seed (42): running the script again gives exactly the same data. The data is generated **once** and committed, the builder only loads it.

| Collection | Rules |
|---|---|
| users | 70 users, Faker usernames, password `password123` (bcrypt hash), 85% have an avatar. Each user has 1 or 2 favorite genres (taste) |
| diary_entries | 20 to 40 films per user over the last ~2 years, 70% in their favorite genres, famous films more often. 85% rated (higher for their genres and for well rated films), 40% with a review (short texts from templates). ~8% rewatches (same film twice, tests the "latest rating" rule) |
| this week | 0 to 3 diary entries per user and 80 film likes in the last 7 days, on 15 "hot" films, so trending has clear leaders |
| comments | 30% of reviews get 1 to 4 comments |
| favorites | the 4 best rated films of the user (rating >= 3.5) |
| follows | up to 10 per user: 60% same taste, 25% one of the 8 "influencers" (followed by many), 15% random. Never yourself, never twice |
| likes | films the user rated >= 4 (1 in 2), and up to 35 reviews per user, some reviews much more liked than others (popular reviews) |

Before saving, the script checks the rules of the doc (max 4 favorites, ratings 0.5 to 5 in 0.5 steps, unique likes and follows, no unknown ids, no like or comment before the account or review exists) and stops if one is broken.

### Dates are shifted at load time

The data is generated "as of" the date in `data/meta.json` (`as_of`). When `mongo_builder.py` loads it, **every activity date** (`users.created_at`, `watched_at`, `created_at`, `comments[].date`, `likes.created_at`, `follows.created_at`) is moved forward by the number of whole days between `as_of` and now (never backwards), so the latest activity is always within the last day and the trending of the week is never empty, whatever day we load. Release dates and birth dates are not moved.

**For the Redis rebuild:** "this week" activity is the last 7 days before now, which may start in the previous calendar week. Counting the last 7 days into the current week's `trending:films:{week}` key keeps trending full on a Monday.

### Running the scripts

On your own computer (not in the Docker builder, which does not have these libraries), from the repo root:
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r mongo_scripts/requirements.txt
python mongo_scripts/download_images.py
```

### Images: `download_images.py`

Reads `data/images.json` (list of `{path, url}`, committed) and downloads posters (`w342`) and photos (`w185`) from `https://image.tmdb.org` into `media/`, then draws the user avatars (coloured circle + initials). No key needed, anyone can run it.

## Initial data only

`data/` is the **initial state** of the app. It is generated once and does not change afterwards.

- Only the prepared collections (`data/*.json`) are committed. The raw TMDB answers (`data/raw/`) stay on Arthur's computer.
- Nobody else needs a TMDB key or account. The images come from TMDB's public image server (`image.tmdb.org`), no key needed.
- `build.py --mode initial` loads `data/` into MongoDB once. From then on **MongoDB is the source of truth**: what the API adds (reviews, likes, follows...) is written to MongoDB only, never back into the JSON files.
- `build.py --mode rebuild` does not touch MongoDB, it rebuilds Neo4j and Redis from it.
- `build.py --mode initial --force` puts MongoDB back to the initial data: everything added through the API is lost (useful to reset before the demo).

## Data files and loading

```
data/films.json, people.json, users.json,
     diary_entries.json, likes.json, follows.json   (committed, MongoDB Extended JSON)
data/images.json, data/meta.json                    (committed: image list, generation date)
data/raw/                                           (TMDB raw responses, git-ignored)
media/posters, media/people, media/avatars          (images, git-ignored)
```

Load everything (from the repo root):
```bash
docker compose run --rm builder python build.py --mode initial
```
