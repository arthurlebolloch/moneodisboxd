import os
from pymongo import MongoClient
from dotenv import load_dotenv


load_dotenv()

MONGO_USER = os.getenv("MONGO_USER", "admin")
MONGO_PASSWORD = os.getenv("MONGO_PASSWORD")
DB_NAME = "filmsocial"


MONGO_URI = f"mongodb://{MONGO_USER}:{MONGO_PASSWORD}@localhost:27017/"

client = MongoClient(MONGO_URI)
db = client[DB_NAME]

count = db.films.count_documents({})
print(f"Il y a {count} films dans la base de données.")

if count > 0:
    premier_film = db.films.find_one()
    print("\nVoici à quoi ressemble un film dans la base :")
    print(premier_film)