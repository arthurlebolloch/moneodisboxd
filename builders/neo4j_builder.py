from datetime import timezone


def create_constraints(session):
    constraints = [
        ("user_id_unique", "User", "user_id"),
        ("film_id_unique", "Film", "film_id"),
        ("person_id_unique", "Person", "person_id"),
        ("genre_name_unique", "Genre", "name"),
        ("theme_name_unique", "Theme", "name"),
    ]

    for name, label, prop in constraints:
        session.run(
            f"""
            CREATE CONSTRAINT {name} IF NOT EXISTS
            FOR (n:{label})
            REQUIRE n.{prop} IS UNIQUE
            """
        ).consume()

    print("[neo4j] Constraints created")


def write_batch(session, query, rows, batch_size=1000):
    for start in range(0, len(rows), batch_size):
        batch = rows[start:start + batch_size]
        session.run(query, rows=batch).consume()


def as_utc(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)

def create_nodes(db, session):
    users = [
        {
            "user_id": str(u["_id"]),
            "username": u["username"],
        }
        for u in db.users.find()
    ]

    write_batch(session, """
        UNWIND $rows AS row
        MERGE (u:User {user_id: row.user_id})
        SET u.username = row.username
    """, users)

    films = [
        {
            "film_id": f["_id"],
            "title": f["title"],
            "year": f["year"],
        }
        for f in db.films.find()
    ]

    write_batch(session, """
        UNWIND $rows AS row
        MERGE (f:Film {film_id: row.film_id})
        SET f.title = row.title,
            f.year = row.year
    """, films)

    people = [
        {
            "person_id": p["_id"],
            "name": p["name"],
        }
        for p in db.people.find()
    ]

    write_batch(session, """
        UNWIND $rows AS row
        MERGE (p:Person {person_id: row.person_id})
        SET p.name = row.name
    """, people)


    genres = [
        {"name": name}
        for name in db.films.distinct("genres")
        if name is not None
    ]

    write_batch(session, """
        UNWIND $rows AS row
        MERGE (g:Genre {name: row.name})
    """, genres)

    themes = [
        {"name": name}
        for name in db.films.distinct("themes")
        if name is not None
    ]

    write_batch(session, """
        UNWIND $rows AS row
        MERGE (t:Theme {name: row.name})
    """, themes)

    print(
        f"[neo4j] Nodes: {len(users)} users, "
        f"{len(films)} films, {len(people)} people, "
        f"{len(genres)} genres, {len(themes)} themes"
    )

def create_relationships(db, session):
    follows = [
        {
            "follower_id": str(f["follower_id"]),
            "followed_id": str(f["followed_id"]),
            "followed_at": as_utc(f["created_at"]),
        }
        for f in db.follows.find()
    ]

    write_batch(session, """
        UNWIND $rows AS row
        MATCH (a:User {user_id: row.follower_id})
        MATCH (b:User {user_id: row.followed_id})
        MERGE (a)-[r:FOLLOWS]->(b)
        SET r.followed_at = row.followed_at
    """, follows)

    latest = db.diary_entries.aggregate([
        {"$match": {"rating": {"$ne": None}}},
        {"$sort": {"created_at": 1}},
        {"$group": {
            "_id": {
                "u": "$user_id",
                "f": "$film_id"
            },
            "rating": {"$last": "$rating"}
        }},
    ])

    ratings = [
        {
            "user_id": str(r["_id"]["u"]),
            "film_id": r["_id"]["f"],
            "rating": r["rating"],
        }
        for r in latest
    ]

    write_batch(session, """
        UNWIND $rows AS row
        MATCH (u:User {user_id: row.user_id})
        MATCH (f:Film {film_id: row.film_id})
        MERGE (u)-[r:RATED]->(f)
        SET r.rating = row.rating
    """, ratings)

    likes = [
        {
            "user_id": str(l["user_id"]),
            "film_id": l["target_id"],
            "liked_at": as_utc(l["created_at"]),
        }
        for l in db.likes.find({"target_type": "film"})
    ]

    write_batch(session, """
        UNWIND $rows AS row
        MATCH (u:User {user_id: row.user_id})
        MATCH (f:Film {film_id: row.film_id})
        MERGE (u)-[r:LIKED]->(f)
        SET r.liked_at = row.liked_at
    """, likes)

    favorites = [
        {
            "user_id": str(u["_id"]),
            "film_id": film_id,
        }
        for u in db.users.find()
        for film_id in u["favorites"]
    ]

    write_batch(session, """
        UNWIND $rows AS row
        MATCH (u:User {user_id: row.user_id})
        MATCH (f:Film {film_id: row.film_id})
        MERGE (u)-[:FAVORITE]->(f)
    """, favorites)

    cast = []
    crew = []
    genres = []
    themes = []

    for film in db.films.find():
        film_id = film["_id"]

        for actor in film["cast"]:
            cast.append({
                "person_id": actor["person_id"],
                "film_id": film_id,
                "character": actor["character"],
            })

        for member in film["crew"]:
            crew.append({
                "person_id": member["person_id"],
                "film_id": film_id,
                "role": member["role"],
            })

        for genre in (film.get("genres") or []):
            if genre is not None:
                genres.append({
                    "film_id": film_id,
                    "name": genre,
                })

        for theme in (film.get("themes") or []):
            if theme is not None:
                themes.append({
                    "film_id": film_id,
                    "name": theme,
                })
                
    write_batch(session, """
        UNWIND $rows AS row
        MATCH (p:Person {person_id: row.person_id})
        MATCH (f:Film {film_id: row.film_id})
        MERGE (p)-[r:ACTED_IN]->(f)
        SET r.character = row.character
    """, cast)

    write_batch(session, """
        UNWIND $rows AS row
        MATCH (p:Person {person_id: row.person_id})
        MATCH (f:Film {film_id: row.film_id})
        MERGE (p)-[:WORKED_ON {role: row.role}]->(f)
    """, crew)

    write_batch(session, """
        UNWIND $rows AS row
        MATCH (f:Film {film_id: row.film_id})
        MATCH (g:Genre {name: row.name})
        MERGE (f)-[:HAS_GENRE]->(g)
    """, genres)

    write_batch(session, """
        UNWIND $rows AS row
        MATCH (f:Film {film_id: row.film_id})
        MATCH (t:Theme {name: row.name})
        MERGE (f)-[:HAS_THEME]->(t)
    """, themes)

    print("[neo4j] Relationships created")

def build(mongo_db, neo4j_driver):
    """Rebuild the Neo4j graph from MongoDB."""

    if mongo_db.films.count_documents({}) == 0:
        raise ValueError("MongoDB is empty. Load the dataset first.")

    with neo4j_driver.session() as session:

        print("[neo4j] Clearing old graph...")
        session.run("""
            MATCH (n)
            DETACH DELETE n
        """).consume()

        create_constraints(session)

        create_nodes(mongo_db, session)

        create_relationships(mongo_db, session)

        nodes = session.run("""
            MATCH (n)
            RETURN count(n) AS total
        """).single()["total"]

        relationships = session.run("""
            MATCH ()-[r]->()
            RETURN count(r) AS total
        """).single()["total"]

        print(
            f"[neo4j] Done: {nodes} nodes, "
            f"{relationships} relationships"
        )