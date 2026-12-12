from fastapi import Depends, FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from api.db import mongo_client, neo4j_driver, redis_client
from api.routers import auth, diary, films, likes, recommendations, social, users
from api.security import current_user

app = FastAPI(title="Film Social API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Autorise toutes les adresses (Live Server, etc.)
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# everything needs a logged user, except login and account creation (routers/auth.py)
logged = [Depends(current_user)]
app.include_router(auth.router)
app.include_router(films.router, dependencies=logged)
app.include_router(diary.router, dependencies=logged)
app.include_router(likes.router, dependencies=logged)
app.include_router(users.router, dependencies=logged)
app.include_router(social.router, dependencies=logged)
app.include_router(recommendations.router, dependencies=logged)

# posters and profile pictures (see the media/ folder), public
app.mount("/media", StaticFiles(directory="media"), name="media")


@app.get("/health")
def health():
    status = {}
    checks = {
        "mongodb": lambda: mongo_client.admin.command("ping"),
        "neo4j": lambda: neo4j_driver.verify_connectivity(),
        "redis": lambda: redis_client.ping(),
    }
    for name, check in checks.items():
        try:
            check()
            status[name] = "ok"
        except Exception as e:
            status[name] = f"error: {e}"
    return status
