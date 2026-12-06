import logging

from fastapi import HTTPException

log = logging.getLogger("uvicorn.error")


def todo():
    raise HTTPException(status_code=501, detail="Not implemented yet")


def best_effort(label, func, *args):
    """Call a Neo4j or Redis update AFTER the MongoDB write.
    MongoDB is the source of truth: if the update fails we log it and go on,
    `build.py --mode rebuild` repairs Neo4j and Redis. Returns True if it worked."""
    try:
        func(*args)
        return True
    except Exception:
        log.exception("%s update failed (run build.py --mode rebuild to repair)", label)
        return False
