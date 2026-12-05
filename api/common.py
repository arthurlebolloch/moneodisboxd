from fastapi import HTTPException


def todo():
    raise HTTPException(status_code=501, detail="Not implemented yet")
