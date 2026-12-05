HIGH_RATING = 4.0


def recommend_users(neo4j_driver, user_id, limit=10):
    query = """
        MATCH (u:User {user_id: $user_id})

        CALL (u) {
            MATCH (u)-[:FOLLOWS]->(friend:User)
                     -[:FOLLOWS]->(candidate:User)

            RETURN candidate,
                   count(DISTINCT friend) * 3 AS points

            UNION ALL

            MATCH (u)-[r1:LIKED|RATED]->(f:Film)
                     <-[r2:LIKED|RATED]-(candidate:User)

            WHERE (type(r1) = 'LIKED'
                   OR r1.rating >= $high_rating)
              AND (type(r2) = 'LIKED'
                   OR r2.rating >= $high_rating)

            RETURN candidate,
                   count(DISTINCT f) * 2 AS points
        }

        WITH u, candidate, sum(points) AS score

        WHERE candidate <> u
          AND NOT (u)-[:FOLLOWS]->(candidate)

        RETURN candidate.user_id AS user_id,
               candidate.username AS username,
               score

        ORDER BY score DESC, user_id ASC
        LIMIT $limit
    """

    with neo4j_driver.session() as session:
        result = session.run(
            query,
            user_id=str(user_id),
            high_rating=HIGH_RATING,
            limit=limit,
        )

        return [record.data() for record in result]

def recommend_films(neo4j_driver, user_id, limit=10):
    query = """
        MATCH (u:User {user_id: $user_id})

        CALL (u) {
            MATCH (u)-[:FOLLOWS]->(friend:User)
                     -[r:LIKED|RATED]->(candidate:Film)

            WHERE type(r) = 'LIKED'
               OR r.rating >= $high_rating

            RETURN candidate,
                   count(DISTINCT friend) * 5 AS points,
                   'Liked or highly rated by followed users' AS reason

            UNION ALL

            // Shared cast
            MATCH (u)-[r:RATED|FAVORITE]->(seed:Film)
                     <-[:ACTED_IN]-(p:Person)
                     -[:ACTED_IN]->(candidate:Film)

            WHERE type(r) = 'FAVORITE'
               OR r.rating >= $high_rating

            RETURN candidate,
                   count(DISTINCT p) * 2 AS points,
                   'Shared cast' AS reason

            UNION ALL

            // Shared crew
            MATCH (u)-[r:RATED|FAVORITE]->(seed:Film)
                     <-[:WORKED_ON]-(p:Person)
                     -[:WORKED_ON]->(candidate:Film)

            WHERE type(r) = 'FAVORITE'
               OR r.rating >= $high_rating

            RETURN candidate,
                   count(DISTINCT p) * 3 AS points,
                   'Shared crew' AS reason

            UNION ALL

            // Shared genres
            MATCH (u)-[r:RATED|FAVORITE]->(seed:Film)
                     -[:HAS_GENRE]->(g:Genre)
                     <-[:HAS_GENRE]-(candidate:Film)

            WHERE type(r) = 'FAVORITE'
               OR r.rating >= $high_rating

            RETURN candidate,
                   count(DISTINCT g) AS points,
                   'Shared genres' AS reason

            UNION ALL

            // Shared themes
            MATCH (u)-[r:RATED|FAVORITE]->(seed:Film)
                     -[:HAS_THEME]->(t:Theme)
                     <-[:HAS_THEME]-(candidate:Film)

            WHERE type(r) = 'FAVORITE'
               OR r.rating >= $high_rating

            RETURN candidate,
                   count(DISTINCT t) * 2 AS points,
                   'Shared themes' AS reason
        }

        WITH u, candidate,
             sum(points) AS score,
             collect(DISTINCT reason) AS reasons

        WHERE NOT (u)-[:RATED|LIKED|FAVORITE]->(candidate)

        RETURN candidate.film_id AS film_id,
               candidate.title AS title,
               candidate.year AS year,
               score,
               reasons

        ORDER BY score DESC, film_id ASC
        LIMIT $limit
    """

    with neo4j_driver.session() as session:
        result = session.run(
            query,
            user_id=str(user_id),
            high_rating=HIGH_RATING,
            limit=limit,
        )

        return [record.data() for record in result]