from builders.neo4j_builder import as_utc


def _run(neo4j_driver, query, **params):
    with neo4j_driver.session() as session:
        session.run(query, **params).consume()


def create_user(neo4j_driver, user_id, username):
    _run(
        neo4j_driver,
        """
        MERGE (u:User {user_id: $user_id})
        SET u.username = $username
        """,
        user_id=str(user_id),
        username=username,
    )


def follow_user(neo4j_driver, follower_id, followed_id, followed_at):
    _run(
        neo4j_driver,
        """
        MATCH (a:User {user_id: $follower_id})
        MATCH (b:User {user_id: $followed_id})
        WHERE a <> b
        MERGE (a)-[r:FOLLOWS]->(b)
        SET r.followed_at = $followed_at
        """,
        follower_id=str(follower_id),
        followed_id=str(followed_id),
        followed_at=as_utc(followed_at),
    )


def unfollow_user(neo4j_driver, follower_id, followed_id):
    _run(
        neo4j_driver,
        """
        MATCH (a:User {user_id: $follower_id})
              -[r:FOLLOWS]->
              (b:User {user_id: $followed_id})
        DELETE r
        """,
        follower_id=str(follower_id),
        followed_id=str(followed_id),
    )


def like_film(neo4j_driver, user_id, film_id, liked_at):
    _run(
        neo4j_driver,
        """
        MATCH (u:User {user_id: $user_id})
        MATCH (f:Film {film_id: $film_id})
        MERGE (u)-[r:LIKED]->(f)
        SET r.liked_at = $liked_at
        """,
        user_id=str(user_id),
        film_id=film_id,
        liked_at=as_utc(liked_at),
    )


def unlike_film(neo4j_driver, user_id, film_id):
    _run(
        neo4j_driver,
        """
        MATCH (u:User {user_id: $user_id})
              -[r:LIKED]->
              (f:Film {film_id: $film_id})
        DELETE r
        """,
        user_id=str(user_id),
        film_id=film_id,
    )


def sync_rating(mongo_db, neo4j_driver, user_id, film_id):
    from bson import ObjectId

    latest = mongo_db.diary_entries.find_one(
        {
            "user_id": ObjectId(str(user_id)),
            "film_id": film_id,
            "rating": {"$ne": None},
        },
        sort=[("created_at", -1)],
    )

    if latest is None:
        _run(
            neo4j_driver,
            """
            MATCH (u:User {user_id: $user_id})
                  -[r:RATED]->
                  (f:Film {film_id: $film_id})
            DELETE r
            """,
            user_id=str(user_id),
            film_id=film_id,
        )
    else:
        _run(
            neo4j_driver,
            """
            MATCH (u:User {user_id: $user_id})
            MATCH (f:Film {film_id: $film_id})
            MERGE (u)-[r:RATED]->(f)
            SET r.rating = $rating
            """,
            user_id=str(user_id),
            film_id=film_id,
            rating=latest["rating"],
        )


def sync_favorites(mongo_db, neo4j_driver, user_id):
    from bson import ObjectId

    user = mongo_db.users.find_one(
        {"_id": ObjectId(str(user_id))}
    )

    if user is None:
        raise ValueError("User not found in MongoDB.")

    _run(
        neo4j_driver,
        """
        MATCH (u:User {user_id: $user_id})
        OPTIONAL MATCH (u)-[r:FAVORITE]->(:Film)
        DELETE r

        WITH DISTINCT u
        UNWIND $favorites AS film_id

        MATCH (f:Film {film_id: film_id})
        MERGE (u)-[:FAVORITE]->(f)
        """,
        user_id=str(user_id),
        favorites=user["favorites"],
    )