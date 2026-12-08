from fastapi import APIRouter,Depends

from core.access import allow
from core.db import transaction
from domain import cards, exhibit, floor_checks, practice
from domain.contracts import Budget, Code, MarkCheck, Sample

router=APIRouter()


@router.get("/scrolls/{code}")
def outline(code:Code,_user=Depends(allow())):
    with transaction() as conn:
        return {"scroll":exhibit.scroll(conn,code),"marks":exhibit.marks(conn,code)}


@router.post("/scrolls/{code}/practice",status_code=201)
def record(code:Code,body:Sample,_user=Depends(allow("operator","admin"))):
    with transaction() as conn:
        return practice.add(conn,code,body)


@router.post("/scrolls/{code}/walkthroughs",status_code=202)
def plan(code:Code,body:Budget,user=Depends(allow("operator","admin"))):
    with transaction() as conn:
        return cards.create(conn,code,body.max_run_ms,user["id"])


@router.get("/walkthroughs/{key}")
def read(key:int,_user=Depends(allow())):
    with transaction() as conn:
        return {"card":cards.find(conn,key),"stops":floor_checks.observations(conn,key)}


@router.post("/walkthroughs/{key}/witness",status_code=201)
def mark(key:int,body:MarkCheck,user=Depends(allow("admin"))):
    with transaction() as conn:
        return floor_checks.mark(conn,key,body,user["id"])


@router.post("/walkthroughs/{key}/close")
def close(key:int,user=Depends(allow("admin"))):
    with transaction() as conn:
        return floor_checks.close(conn,key,user["id"])
