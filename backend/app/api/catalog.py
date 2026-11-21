from fastapi import APIRouter

from app.services.profiles import catalog

router = APIRouter()


@router.get("/profiles")
def profiles() -> list[dict]:
    return catalog()
