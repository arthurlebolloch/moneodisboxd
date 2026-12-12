import os
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

TMDB_API_KEY = os.getenv("TMDB_API_KEY")
MONGO_USER = os.getenv("MONGO_USER", "admin")
MONGO_PASSWORD = os.getenv("MONGO_PASSWORD")
DB_NAME = "filmsocial"

MONGO_URI = f"mongodb://{MONGO_USER}:{MONGO_PASSWORD}@localhost:27017/"

os.makedirs("media/posters", exist_ok=True)
os.makedirs("media/avatars", exist_ok=True)
os.makedirs("media/people", exist_ok=True)

def download_image(url, filepath):
    if os.path.exists(filepath):
        return
    try:
        response = requests.get(url, stream=True, timeout=5)
        if response.status_code == 200:
            with open(filepath, 'wb') as f:
                for chunk in response.iter_content(1024):
                    f.write(chunk)
            print(f"Téléchargé : {filepath}")
    except Exception:
        pass

client = MongoClient(MONGO_URI)
db = client[DB_NAME]

if not TMDB_API_KEY:
    print("ERREUR : La clé TMDB_API_KEY n'est pas définie dans le fichier .env")
    exit(1)

print("Téléchargement des affiches (films)...")
for film in list(db.films.find().limit(50)):
    film_id = film.get("_id")
    poster_path = film.get("poster")
    
    if film_id and poster_path:
        url = f"https://api.themoviedb.org/3/movie/{film_id}?api_key={TMDB_API_KEY}&language=en-US"
        try:
            res = requests.get(url, timeout=5).json()
            if res.get("poster_path"):
                img_url = f"https://image.tmdb.org/t/p/w500{res['poster_path']}"
                download_image(img_url, f"media/{poster_path}")
        except Exception:
            pass

print("\nTéléchargement des photos d'acteurs...")
for person in list(db.people.find().limit(50)):
    person_id = person.get("person_id") or person.get("_id")
    photo_path = person.get("photo")
    
    if person_id and photo_path:
        url = f"https://api.themoviedb.org/3/person/{person_id}?api_key={TMDB_API_KEY}&language=en-US"
        try:
            res = requests.get(url, timeout=5).json()
            if res.get("profile_path"):
                img_url = f"https://image.tmdb.org/t/p/w500{res['profile_path']}"
                download_image(img_url, f"media/{photo_path}")
        except Exception:
            pass

print("\nTéléchargement terminé")