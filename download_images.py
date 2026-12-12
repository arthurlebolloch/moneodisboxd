import os
import requests
from pymongo import MongoClient

TMDB_API_KEY = "769bdbff60f50c21f485217d268181f5" 
MONGO_URI = "mongodb://admin:moneodisboxd@localhost:27017/"
DB_NAME = "filmsocial"

os.makedirs("media/posters", exist_ok=True)
os.makedirs("media/avatars", exist_ok=True)
os.makedirs("media/people", exist_ok=True)

def download_image(url, filepath):
    if os.path.exists(filepath):
        return
    try:
        response = requests.get(url, stream=True)
        if response.status_code == 200:
            with open(filepath, 'wb') as f:
                for chunk in response.iter_content(1024):
                    f.write(chunk)
            print(f"Téléchargé : {filepath}")
    except Exception as e:
        print(f"Erreur : {filepath}")

client = MongoClient(MONGO_URI)
db = client[DB_NAME]

print("Téléchargement des affiches (films)...")
for film in db.films.find():
    film_id = film.get("_id") 
    poster_path = film.get("poster")
    
    if film_id and poster_path:
        url = f"https://api.themoviedb.org/3/movie/{film_id}?api_key={TMDB_API_KEY}&language=en-US"
        res = requests.get(url).json()
        if res.get("poster_path"):
            img_url = f"https://image.tmdb.org/t/p/w500{res['poster_path']}"
            download_image(img_url, f"media/{poster_path}")

print("\nTéléchargement des photos d'acteurs...")
for person in db.people.find():
    person_id = person.get("person_id") or person.get("_id")
    photo_path = person.get("photo")
    
    if person_id and photo_path:
        url = f"https://api.themoviedb.org/3/person/{person_id}?api_key={TMDB_API_KEY}&language=en-US"
        res = requests.get(url).json()
        if res.get("profile_path"):
            img_url = f"https://image.tmdb.org/t/p/w500{res['profile_path']}"
            download_image(img_url, f"media/{photo_path}")

print("\nTéléchargement terminé !")