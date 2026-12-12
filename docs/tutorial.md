# MONEODISBOXD – Practical Tutorial

## Objective

Explore how MongoDB, Redis and Neo4j work together in a Letterboxd-like social application. Through everyday user interactions, you will discover how the application stores data, maintains live statistics and generates personalized recommendations.

## Getting Started

Follow the [setup instructions in the main README](../README.md) to start the databases, initialize the dataset, run the API and open the frontend.

If the application is already running on your machine, you can start directly with the activities below.

## Activity 1 – Create an Account

1. Open the application and select the account creation option on the login page.
2. Choose a unique username and a password.
3. Log in with your new account.
4. Explore the homepage and open your profile.
5. Check the Recommended Films and Recommended Users sections.

**Expected result:** Your account is created successfully. Since you have not interacted with any films or users yet, your personalized recommendations are empty.

**Behind the scenes:** MongoDB stores the user account, while Neo4j creates a corresponding User node for future graph-based recommendations.

## Activity 2 – Discover Film Recommendations

1. Search for *The Hobbit: An Unexpected Journey*.
2. Open the film page and add the film to your diary with a rating of 3/5.
3. Return to the homepage and check Recommended Films.
4. Open your diary and edit the entry, changing the rating to 5/5.
5. Return to the homepage and refresh the page.
6. Explore the recommended films and read the recommendation reasons.

**Expected result:** A rating of 3/5 does not generate film recommendations for this fresh account. After changing it to 5/5, related films appear. With the provided dataset, the other two Hobbit films and the three Lord of the Rings films appeared as the top five recommendations during testing. The exact ranking may vary with the dataset and user interactions.

**Behind the scenes:** MongoDB stores the diary entry, Redis maintains rating statistics, and Neo4j updates the RATED relationship. The recommendation algorithm uses shared cast, crew, genres and themes, as well as social connections. Ratings of 4/5 or higher qualify as high ratings.


## Activity 3 – Personalize Your Profile

1. Open your own profile.
2. Edit your favorite films and select up to four films.
3. Save your selection.
4. Refresh the page and check that your favorites are still displayed.

**Expected result:** Your favorite films persist after refreshing the page.

**Behind the scenes:** MongoDB permanently stores the favorite film IDs in the user profile, while Neo4j synchronizes the corresponding FAVORITE relationships.


## Discussion

- Why does a new account initially have no personalized recommendations?
- Why is a graph database useful for finding related films and users?
- Why is MongoDB the source of truth even though some data is also stored in Neo4j and Redis?
- How can Redis reduce repeated database reads and calculations?

## Conclusion

The application combines three complementary NoSQL solutions: MongoDB for permanent storage, Redis for caching and live statistics, and Neo4j for graph-based recommendations. A single user interaction can involve multiple databases, illustrating the benefits of polyglot persistence.
