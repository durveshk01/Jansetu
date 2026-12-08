from fastapi import APIRouter, Query

router = APIRouter()


@router.get("/api/schemes")
def schemes(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    state: str | None = None,
    category: str | None = None,
):
    from ..settings import settings

    if not settings().demo_enabled:
        return []
    data = [
        {
            "id": "demo-edu",
            "name": "Demonstration Education Support",
            "category": "Education",
            "description": "Fictional sample record for demonstrating scheme discovery. Not a government benefit.",
            "eligibility": "Demo eligibility: student status selected.",
            "benefits": "Example information only",
            "documents": ["Identity proof (example only)"],
            "url": "",
            "source": "JanSetu fictional demonstration dataset",
            "verified": False,
            "last_verified": "2026-11-02",
        },
        {
            "id": "demo-farm",
            "name": "Demonstration Farmer Support",
            "category": "Agriculture",
            "description": "Fictional sample record; does not represent a real scheme.",
            "eligibility": "Demo eligibility: occupation farmer selected.",
            "benefits": "Example information only",
            "documents": ["Land record (example only)"],
            "url": "",
            "source": "JanSetu fictional demonstration dataset",
            "verified": False,
            "last_verified": "2026-11-02",
        },
    ]
    return [
        x
        for x in data
        if not category or str(x["category"]).lower() == category.lower()
    ][offset : offset + limit]


@router.post("/api/schemes/check-eligibility")
def eligibility(data: dict):
    from ..settings import settings

    if not settings().demo_enabled:
        return {
            "possible_match": False,
            "matches": [],
            "disclaimer": "No verified scheme eligibility rules are configured.",
        }
    return {
        "possible_match": bool(data.get("occupation") or data.get("student")),
        "disclaimer": "Demonstration rule only. This does not establish entitlement; verify directly with the responsible authority.",
        "matches": ["demo-edu"]
        if data.get("student")
        else ["demo-farm"]
        if data.get("occupation")
        else [],
    }
