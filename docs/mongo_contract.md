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
{ _id: ObjectId, username: "cinephile42", password: "$2b$12$...", profile_picture: "avatars/3.png" | null,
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

### Conversion, users and activity

`mongo_scripts/make_dataset.py` (offline, reads `data/raw/`): converts the TMDB answers to the collections above and generates the users and their activity (users, diary entries, reviews, comments, likes, follows). Details added with the script.

### Images

`mongo_scripts/download_images.py`: downloads posters and photos from `https://image.tmdb.org` into `media/` (no key needed, anyone can run it).

## Data files and loading

```
data/films.json, people.json, users.json,
     diary_entries.json, likes.json, follows.json   (committed, MongoDB Extended JSON)
data/raw/                                           (TMDB raw responses, git-ignored)
media/posters, media/people, media/avatars          (images, git-ignored)
```

Load everything (from the repo root):
```bash
docker compose run --rm builder python build.py --mode initial
```
