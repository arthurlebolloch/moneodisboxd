"""Build the 6 collections of the MongoDB dataset (run once, from the repo root).

    python mongo_scripts/make_dataset.py

Reads the TMDB answers saved by fetch_tmdb.py in data/raw/ (no internet needed) and writes
in data/: films.json, people.json, users.json, diary_entries.json, likes.json, follows.json
(MongoDB Extended JSON), images.json (image list for download_images.py) and meta.json.

Films and people come from TMDB. Users and their activity are generated.
The random seed is fixed, so running the script again gives exactly the same data.

Mostly generated with Claude (AI) to save time.
"""
import json
import random
import struct
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from bson import ObjectId, json_util
from bson.json_util import JSONOptions, JSONMode
from faker import Faker

from fetch_tmdb import MAIN_JOBS, MAX_CAST, RAW, ROOT

OUT = ROOT / "data"

# ---------------------------------------------------------------- settings
SEED = 42
AS_OF = datetime(2026, 12, 4, 18, 0, tzinfo=timezone.utc)   # "now" of the dataset (see meta.json)
N_USERS = 70
N_INFLUENCERS = 8               # users followed by many others
N_HOT_FILMS = 15                # films with most of this week's activity (trending)
COUNTRIES = ["US", "FR", "GB"]  # release countries kept
RELEASE_TYPES = {1: "premiere", 2: "theatrical_limited", 3: "theatrical",
                 4: "digital", 5: "physical"}          # TMDB type 6 (TV) is dropped
THEME_MIN_FILMS = 3             # a keyword becomes a theme if at least 3 films have it
THEME_MAX_FILMS = 40            # ... and at most 40 (too common = useless link)
THEMES_PER_FILM = 8
THEME_STOPLIST = {"duringcreditsstinger", "aftercreditsstinger", "based on novel or book",
                  "based on comic", "sequel", "woman director", "remake", "3d"}
# bcrypt hash of "password123" (same for every generated user, computed once so that
# the output does not change between runs)
PASSWORD_HASH = "$2b$10$JgXfCwLyajMNWgoltpQnJusce9i937im8qTSsXxd1Xr2qFsaNet0e"
IMG = "https://image.tmdb.org/t/p"

LANGUAGE_NAMES = {"en": "English", "fr": "French", "es": "Spanish", "de": "German",
                  "it": "Italian", "ja": "Japanese", "ko": "Korean", "zh": "Mandarin",
                  "cn": "Cantonese", "hi": "Hindi", "pt": "Portuguese", "ru": "Russian",
                  "sv": "Swedish", "da": "Danish", "no": "Norwegian", "nl": "Dutch",
                  "pl": "Polish", "tr": "Turkish", "fa": "Persian", "ar": "Arabic"}

REVIEWS = {
    "high": ["An absolute masterpiece.", "{title} gets better every time I watch it.",
             "This is cinema.", "I was not ready for this one.", "Perfect from start to finish.",
             "The score alone deserves five stars.", "{director} at the top of their game.",
             "Still thinking about that ending.", "Every frame is a painting.",
             "Instantly one of my favorites.", "I cried. No regrets.",
             "The cast is incredible, especially {actor}."],
    "mid": ["Good, but a bit too long.", "Solid entertainment, nothing more.",
            "Fun the first time, not sure I'd rewatch it.", "{actor} carries the whole film.",
            "Great first half, the ending lost me.", "Better than I expected.",
            "Not {director}'s best work, still enjoyable.", "Nice to look at, story is thin.",
            "Some great scenes, some boring ones.", "Decent. Watched it with friends."],
    "low": ["Fell asleep halfway through.", "I really don't get the hype.",
            "Way too long for what it says.", "{title} did not age well.",
            "Sorry, this one was not for me.", "The trailer was better than the film.",
            "Even {actor} could not save it.", "Two hours I'll never get back."],
}
COMMENTS = ["Totally agree!", "Hard disagree, I loved it.", "So true.", "This review is perfect.",
            "Watching it tonight because of you.", "The ending though...",
            "You're being too harsh haha", "Underrated opinion.", "Finally someone said it.",
            "Have you seen the director's other films?", "Same feeling here.",
            "Rewatch it, it gets better.", "Best review on this page."]

rng = random.Random(SEED)
fake = Faker("en_US")
fake.seed_instance(SEED)
_oid_counter = 0


def oid(when):
    """Deterministic ObjectId: its timestamp part is `when`, then a counter.
    (ObjectId() would be random, so the data would change at each run.)"""
    global _oid_counter
    _oid_counter += 1
    return ObjectId(struct.pack(">I", int(when.timestamp())) + _oid_counter.to_bytes(8, "big"))


def parse_date(text):
    """'1999-03-31' or '1999-03-31T00:00:00.000Z' -> datetime UTC, '' or None -> None."""
    if not text:
        return None
    return datetime.strptime(text[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)


def between(start, end):
    """Random datetime between start and end."""
    if end <= start:
        return end
    return start + timedelta(seconds=rng.uniform(0, (end - start).total_seconds()))


def load(path):
    return json.loads(path.read_text())


# ================================================================ 1. TMDB -> films, people
def convert_tmdb():
    film_ids = load(RAW / "film_ids.json")
    raw_films = [load(RAW / "films" / f"{i}.json") for i in film_ids
                 if (RAW / "films" / f"{i}.json").exists()]

    # themes: keywords shared by THEME_MIN_FILMS..THEME_MAX_FILMS films
    kw_count = Counter(k["name"] for f in raw_films for k in f["keywords"]["keywords"])
    good_kw = {k for k, n in kw_count.items()
               if THEME_MIN_FILMS <= n <= THEME_MAX_FILMS and k not in THEME_STOPLIST}

    films, images, credit_people, extra = [], [], {}, {}
    for f in raw_films:
        fid = f["id"]
        cast = []
        for c in sorted(f["credits"]["cast"], key=lambda c: c["order"])[:MAX_CAST]:
            same = next((x for x in cast if x["person_id"] == c["id"]), None)
            if same:   # same actor, two characters: "A / B"
                same["character"] = " / ".join(filter(None, [same["character"], c.get("character")]))
                continue
            cast.append({"person_id": c["id"], "name": c["name"],
                         "character": c.get("character") or None})
            credit_people[c["id"]] = c
        crew, seen = [], set()
        for c in f["credits"]["crew"]:
            if c["job"] in MAIN_JOBS and (c["id"], c["job"]) not in seen:
                seen.add((c["id"], c["job"]))
                crew.append({"person_id": c["id"], "name": c["name"], "role": c["job"]})
                credit_people[c["id"]] = c

        spoken = {l["iso_639_1"]: (l.get("english_name") or l.get("name") or l["iso_639_1"])
                  for l in f.get("spoken_languages", [])}
        orig = f.get("original_language")
        primary = spoken.get(orig) or LANGUAGE_NAMES.get(orig, orig)

        releases, seen = [], set()
        for country in f["release_dates"]["results"]:
            if country["iso_3166_1"] not in COUNTRIES:
                continue
            for r in country["release_dates"]:
                key = (r["type"], country["iso_3166_1"])
                if r["type"] in RELEASE_TYPES and key not in seen:
                    seen.add(key)
                    releases.append({"type": RELEASE_TYPES[r["type"]],
                                     "country": country["iso_3166_1"],
                                     "date": parse_date(r["release_date"]),
                                     "classification": r.get("certification") or None})
        releases.sort(key=lambda r: (r["date"] or AS_OF, r["country"]))

        poster = f"posters/{fid}.jpg" if f.get("poster_path") else None
        if poster:
            images.append({"path": poster, "url": f"{IMG}/w342{f['poster_path']}"})
        release = parse_date(f.get("release_date"))
        films.append({
            "_id": fid,
            "title": f["title"],
            "year": release.year if release else None,
            "poster": poster,
            "synopsis": f.get("overview") or None,
            "cast": cast,
            "crew": crew,
            "genres": [g["name"] for g in f.get("genres", [])],
            "themes": [k["name"] for k in f["keywords"]["keywords"] if k["name"] in good_kw][:THEMES_PER_FILM],
            "studios": [c["name"] for c in f.get("production_companies", [])],
            "countries": [c["name"] for c in f.get("production_countries", [])],
            "languages": {"primary": primary, "spoken": list(spoken.values()) or [primary]},
            "releases": releases,
        })
        # kept only to generate the activity, removed before saving
        extra[fid] = {"votes": f.get("vote_count", 0), "score": f.get("vote_average", 6.5)}

    people = []
    for pid in sorted(credit_people):
        path = RAW / "people" / f"{pid}.json"
        p = load(path) if path.exists() else credit_people[pid]   # fallback: name from credits
        profile = p.get("profile_path")
        photo = f"people/{pid}.jpg" if profile else None
        if photo:
            images.append({"path": photo, "url": f"{IMG}/w185{profile}"})
        people.append({"_id": pid, "name": p["name"], "photo": photo,
                       "biography": p.get("biography") or None,
                       "birth_date": parse_date(p.get("birthday"))})
    return films, people, images, extra


# ================================================================ 2. generated activity
def review_text(film, rating):
    level = "high" if rating >= 4 else "low" if rating <= 2 else "mid"
    director = next((c["name"] for c in film["crew"] if c["role"] == "Director"), "the director")
    actor = film["cast"][0]["name"] if film["cast"] else "the lead"
    text = rng.choice(REVIEWS[level]).format(title=film["title"], director=director, actor=actor)
    if rng.random() < 0.35:   # sometimes two sentences
        text += " " + rng.choice(REVIEWS[level]).format(title=film["title"], director=director, actor=actor)
    return text


def make_rating(film, extra, likes_genre):
    base = 3.9 if likes_genre else 3.0
    value = base + (extra[film["_id"]]["score"] - 7.5) * 0.6 + rng.gauss(0, 0.7)
    return min(5.0, max(0.5, round(value * 2) / 2))


def generate(films, extra):
    by_id = {f["_id"]: f for f in films}
    genres = Counter(g for f in films for g in f["genres"])
    weight = {f["_id"]: extra[f["_id"]]["votes"] ** 0.5 + 1 for f in films}   # famous films are watched more
    hot = rng.sample([f["_id"] for f in films], N_HOT_FILMS)
    week_start = AS_OF - timedelta(days=7)

    # ---- users
    users, taste = [], {}
    genre_list, genre_w = list(genres), list(genres.values())
    for i in range(N_USERS):
        created = AS_OF - timedelta(days=rng.uniform(400, 750))
        uid = oid(created)
        users.append({"_id": uid, "username": fake.unique.user_name(), "password": PASSWORD_HASH,
                      "profile_picture": f"avatars/{i + 1}.png" if rng.random() < 0.85 else None,
                      "favorites": [], "created_at": created})
        taste[uid] = set(rng.choices(genre_list, genre_w, k=rng.choice([1, 2])))
    influencers = [u["_id"] for u in users[:N_INFLUENCERS]]
    created_of = {u["_id"]: u["created_at"] for u in users}

    # ---- diary entries
    entries = []
    for u in users:
        uid = u["_id"]
        liked_pool = [f["_id"] for f in films if taste[uid] & set(f["genres"])]
        n = rng.randint(20, 40)
        watched = set()
        while len(watched) < n:
            pool = liked_pool if liked_pool and rng.random() < 0.7 else list(by_id)
            watched.add(rng.choices(pool, [weight[x] for x in pool])[0])
        plan = [(fid, between(u["created_at"] + timedelta(days=1), week_start)) for fid in sorted(watched)]
        plan += [(fid, between(when, week_start)) for fid, when in rng.sample(plan, max(1, n // 12))]  # rewatches
        plan += [(rng.choice(hot), between(week_start, AS_OF)) for _ in range(rng.randint(0, 3))]   # this week
        for fid, watched_at in plan:
            film = by_id[fid]
            created = min(AS_OF, watched_at + timedelta(hours=rng.uniform(0, 48)))
            rating = make_rating(film, extra, bool(taste[uid] & set(film["genres"]))) if rng.random() < 0.85 else None
            review = review_text(film, rating or 3) if rng.random() < 0.4 else None
            entries.append({"_id": oid(created), "user_id": uid, "film_id": fid,
                            "watched_at": watched_at.replace(hour=0, minute=0, second=0, microsecond=0),
                            "created_at": created, "rating": rating, "review_text": review,
                            "comments": []})
    entries.sort(key=lambda e: e["created_at"])

    # ---- favorites: 4 best rated films of each user
    best = defaultdict(dict)
    for e in entries:                       # sorted by date: the latest rating wins
        if e["rating"] is not None:
            best[e["user_id"]][e["film_id"]] = e["rating"]
    for u in users:
        ranked = sorted(best[u["_id"]].items(), key=lambda kv: (-kv[1], rng.random()))
        u["favorites"] = [fid for fid, r in ranked if r >= 3.5][:4]

    # ---- follows
    follows, pairs = [], set()
    for u in users:
        uid = u["_id"]
        same_taste = [v["_id"] for v in users if v["_id"] != uid and taste[uid] & taste[v["_id"]]]
        others = [v["_id"] for v in users if v["_id"] != uid]
        for _ in range(rng.randint(3, 10)):
            r = rng.random()
            pool = same_taste if r < 0.6 and same_taste else influencers if r < 0.85 else others
            target = rng.choice(pool)
            if target == uid or (uid, target) in pairs:
                continue
            pairs.add((uid, target))
            start = max(created_of[uid], created_of[target])
            when = between(start, AS_OF)
            follows.append({"_id": oid(when), "follower_id": uid, "followed_id": target, "created_at": when})
    follows.sort(key=lambda f: f["created_at"])
    following = defaultdict(set)
    for f in follows:
        following[f["follower_id"]].add(f["followed_id"])

    # ---- comments
    reviews = [e for e in entries if e["review_text"]]
    for e in reviews:
        if rng.random() < 0.3:
            for _ in range(rng.randint(1, 4)):
                author = rng.choice([u["_id"] for u in users if u["_id"] != e["user_id"]])
                e["comments"].append({"user_id": author, "text": rng.choice(COMMENTS),
                                      "date": between(max(e["created_at"], created_of[author]), AS_OF)})
            e["comments"].sort(key=lambda c: c["date"])

    # ---- likes
    likes, liked = [], set()

    def add_like(uid, target_type, target_id, after):
        key = (uid, target_type, target_id)
        if key in liked:
            return
        liked.add(key)
        when = between(max(after, created_of[uid]), AS_OF)
        likes.append({"_id": oid(when), "user_id": uid, "target_type": target_type,
                      "target_id": target_id, "created_at": when})

    for e in entries:                                   # films the user loved
        if e["rating"] is not None and e["rating"] >= 4 and rng.random() < 0.5:
            add_like(e["user_id"], "film", e["film_id"], e["created_at"])
    for _ in range(80):                                 # extra likes this week on hot films
        add_like(rng.choice(users)["_id"], "film", rng.choice(hot), week_start)

    quality = {e["_id"]: rng.paretovariate(1.5) * (3 if e["user_id"] in influencers else 1) for e in reviews}
    seen_by = defaultdict(set)
    for e in entries:
        seen_by[e["user_id"]].add(e["film_id"])
    for u in users:
        uid = u["_id"]
        candidates = [e for e in reviews if e["user_id"] != uid]
        w = [quality[e["_id"]] * (3 if e["user_id"] in following[uid] else 1)
             * (2 if e["film_id"] in seen_by[uid] else 1) for e in candidates]
        for e in rng.choices(candidates, w, k=rng.randint(10, 35)):
            add_like(uid, "review", e["_id"], e["created_at"])
    likes.sort(key=lambda l: l["created_at"])
    return users, entries, likes, follows


# ================================================================ 3. checks and save
def check(films, people, users, entries, likes, follows):
    """Stops with an error if the data breaks a rule of the project doc."""
    film_ids, person_ids, user_ids = {f["_id"] for f in films}, {p["_id"] for p in people}, {u["_id"] for u in users}
    review_ids = {e["_id"] for e in entries if e["review_text"]}
    assert len({u["username"] for u in users}) == len(users), "duplicate username"
    for f in films:
        assert all(c["person_id"] in person_ids for c in f["cast"] + f["crew"]), f"unknown person in {f['_id']}"
        assert all(r["type"] in RELEASE_TYPES.values() for r in f["releases"])
    for u in users:
        assert len(u["favorites"]) <= 4 and set(u["favorites"]) <= film_ids
    created = {u["_id"]: u["created_at"] for u in users}
    for e in entries:
        assert e["user_id"] in user_ids and e["film_id"] in film_ids
        assert e["rating"] is None or (0.5 <= e["rating"] <= 5 and e["rating"] * 2 == int(e["rating"] * 2))
        assert e["watched_at"] <= e["created_at"] <= AS_OF
        for c in e["comments"]:
            assert c["user_id"] in user_ids and e["created_at"] <= c["date"] and c["date"] >= created[c["user_id"]]
    keys = [(l["user_id"], l["target_type"], l["target_id"]) for l in likes]
    assert len(keys) == len(set(keys)), "a user likes the same thing twice"
    for l in likes:
        assert l["user_id"] in user_ids and l["created_at"] >= created[l["user_id"]]
        assert l["target_id"] in (film_ids if l["target_type"] == "film" else review_ids)
    pairs = [(f["follower_id"], f["followed_id"]) for f in follows]
    assert len(pairs) == len(set(pairs)) and all(a != b for a, b in pairs)
    assert all(a in user_ids and b in user_ids for a, b in pairs)


def save(name, docs):
    text = json_util.dumps(docs, json_options=JSONOptions(json_mode=JSONMode.RELAXED, tz_aware=True),
                           indent=1, ensure_ascii=False)
    (OUT / f"{name}.json").write_text(text)


def main():
    films, people, images, extra = convert_tmdb()
    users, entries, likes, follows = generate(films, extra)
    check(films, people, users, entries, likes, follows)

    OUT.mkdir(parents=True, exist_ok=True)
    for name, docs in [("films", films), ("people", people), ("users", users),
                       ("diary_entries", entries), ("likes", likes), ("follows", follows)]:
        save(name, docs)
        print(f"  {name:14} {len(docs):5} documents")
    (OUT / "images.json").write_text(json.dumps(images, indent=1))
    (OUT / "meta.json").write_text(json.dumps({"as_of": AS_OF.isoformat(), "seed": SEED}, indent=1))

    week = [e for e in entries if e["created_at"] > AS_OF - timedelta(days=7)]
    reviews = sum(1 for e in entries if e["review_text"])
    print(f"  {reviews} reviews, {len(images)} images to download, {len(week)} diary entries this week")


if __name__ == "__main__":
    main()
