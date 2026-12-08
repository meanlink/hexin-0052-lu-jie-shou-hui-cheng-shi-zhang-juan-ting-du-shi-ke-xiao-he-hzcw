from core.errors import DomainError
from domain.exhibit import scroll


def add(conn, code, body):
    roll = scroll(conn,code)
    if body.position_mm > roll["length_mm"]:
        raise DomainError(409,"Rehearsal position is beyond the scroll track")
    return conn.execute(
        "INSERT INTO guide_practice(sample_code,scroll_code,rehearsal_code,position_mm,caption_count,dwell_ms) "
        "VALUES (%(sample_code)s,%(scroll_code)s,%(rehearsal_code)s,%(position_mm)s,%(caption_count)s,%(dwell_ms)s) RETURNING *",
        {**body.model_dump(),"scroll_code":code},
    ).fetchone()


def eligible(conn, code, length):
    rows = conn.execute(
        "SELECT * FROM guide_practice WHERE scroll_code=%s ORDER BY rehearsal_code,position_mm LIMIT 300",(code,),
    ).fetchall()
    if len(rows)<18 or len({r["rehearsal_code"] for r in rows})<3:
        return []
    if min(r["position_mm"] for r in rows)>length/6 or max(r["position_mm"] for r in rows)<length*5/6:
        return []
    return rows
