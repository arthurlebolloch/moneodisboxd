from pymongo import MongoClient

# METS TON MOT DE PASSE ICI
MONGO_URI = "mongodb://admin:moneodisboxd@localhost:27017/"
DB_NAME = "filmsocial"

client = MongoClient(MONGO_URI)
db = client[DB_NAME]

# On compte combien de films il y a dans la base
count = db.films.count_documents({})
print(f"Il y a {count} films dans la base de données.")

if count > 0:
    # On affiche le premier film pour voir comment il est construit
    premier_film = db.films.find_one()
    print("\nVoici à quoi ressemble un film dans la base :")
    print(premier_film)