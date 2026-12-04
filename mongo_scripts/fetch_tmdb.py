"""Download films and people from TMDB into data/raw/ (run once, from the repo root).

    python mongo_scripts/fetch_tmdb.py

Needs TMDB_TOKEN (the "API Read Access Token") in .env.
Already downloaded files are skipped, so the script can be stopped and run again.

Mostly generated with Claude (AI) to save time.
"""
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from dotenv import load_dotenv

# ---------------------------------------------------------------- settings
N_FILMS = 200          # how many films (the most voted on TMDB)
MAX_CAST = 15          # first N actors of each film, in billing order
MAIN_JOBS = {          # crew jobs we keep (everything else is dropped)
    "Director", "Screenplay", "Writer", "Story", "Novel",
    "Producer", "Director of Photography", "Editor",
    "Original Music Composer", "Casting",
}
LANGUAGE = "en-US"
WORKERS = 8            # parallel requests (TMDB allows about 40 per second)

ROOT = Path(__file__).resolve().parent.parent   # the repo folder
RAW = ROOT / "data" / "raw"
API = "https://api.themoviedb.org/3"

_local = threading.local()                       # one HTTP session per thread


def _session():
    if not hasattr(_local, "s"):
        load_dotenv(ROOT / ".env")
        token = os.getenv("TMDB_TOKEN")
        if not token:
            raise SystemExit("TMDB_TOKEN missing in .env")
        _local.s = requests.Session()
        _local.s.headers["Authorization"] = f"Bearer {token}"
    return _local.s


def get(path, **params):
    """Call a TMDB endpoint and return its JSON, or None if it does not exist (404).
    Waits and retries when TMDB says 'too many requests' or has a temporary error."""
    params.setdefault("language", LANGUAGE)
    for attempt in range(6):
        try:
            r = _session().get(f"{API}{path}", params=params, timeout=20)
        except requests.RequestException:
            time.sleep(2 ** attempt)
            continue
        if r.status_code == 404:
            return None
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(int(r.headers.get("Retry-After", 2 ** attempt)))
            continue
        r.raise_for_status()                     # 401 = bad token: stop here
        return r.json()
    raise RuntimeError(f"TMDB keeps failing on {path}")


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1))


def load(path):
    return json.loads(path.read_text())


# ---------------------------------------------------------------- 1. film list
def fetch_film_ids():
    """IDs of the N_FILMS most voted films, saved in data/raw/film_ids.json."""
    out = RAW / "film_ids.json"
    if out.exists():
        return load(out)
    ids = []
    page = 1
    while len(ids) < N_FILMS:
        data = get("/discover/movie", sort_by="vote_count.desc",
                   include_adult="false", page=page)
        ids += [f["id"] for f in data["results"] if f["id"] not in ids]
        page += 1
    ids = ids[:N_FILMS]
    save(out, ids)
    return ids


# ---------------------------------------------------------------- 2. films
def fetch_film(film_id):
    """Details + credits + keywords + release dates in one request."""
    out = RAW / "films" / f"{film_id}.json"
    if out.exists():
        return
    film = get(f"/movie/{film_id}", append_to_response="credits,keywords,release_dates")
    if film:
        save(out, film)


# ---------------------------------------------------------------- 3. people
def kept_people(film):
    """IDs of the people we keep for a film: first MAX_CAST actors + main crew."""
    cast = sorted(film["credits"]["cast"], key=lambda c: c["order"])[:MAX_CAST]
    crew = [c for c in film["credits"]["crew"] if c["job"] in MAIN_JOBS]
    return {p["id"] for p in cast + crew}


def fetch_person(person_id):
    out = RAW / "people" / f"{person_id}.json"
    if out.exists():
        return
    person = get(f"/person/{person_id}")
    if person:
        save(out, person)


# ---------------------------------------------------------------- run
def run_all(label, func, ids):
    """Run func on every id with WORKERS threads, printing the progress."""
    ids = list(ids)
    done = 0
    with ThreadPoolExecutor(WORKERS) as pool:
        for _ in pool.map(func, ids):
            done += 1
            if done % 50 == 0 or done == len(ids):
                print(f"  {label} {done}/{len(ids)}")


def main():
    start = time.time()

    print("1. Film list")
    film_ids = fetch_film_ids()
    print(f"  {len(film_ids)} films")

    print("2. Films")
    run_all("films", fetch_film, film_ids)

    print("3. People")
    person_ids = set()
    for film_id in film_ids:
        path = RAW / "films" / f"{film_id}.json"
        if path.exists():
            person_ids |= kept_people(load(path))
    run_all("people", fetch_person, sorted(person_ids))

    n_films = len(list((RAW / "films").glob("*.json")))
    n_people = len(list((RAW / "people").glob("*.json")))
    print(f"Done in {time.time() - start:.0f}s: {n_films} films, {n_people} people in {RAW}")


if __name__ == "__main__":
    main()
