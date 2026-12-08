from core.errors import DomainError
from core.jobs import enqueue
from domain.exhibit import scroll


def find(conn,key,*,lock=False):
    query="SELECT * FROM guide_cards WHERE id=%s"+(" FOR UPDATE" if lock else "")
    row=conn.execute(query,(key,)).fetchone()
    if row is None:
        raise DomainError(404,"Walkthrough card was not found")
    return row


def _job(conn, job_id):
    if job_id is None:
        return None
    return conn.execute(
        "SELECT id, kind, status, error, created_at, completed_at FROM jobs WHERE id=%s",
        (job_id,),
    ).fetchone()


def create(conn, code, budget, actor, *, session_label=None, scheduled_at=None, idempotency_key=None):
    scroll(conn,code)
    # 同一张卡只留一版：相同幂等键的重复申请直接返回原卡与原任务，绝不另建卡。
    if idempotency_key is not None:
        existing = conn.execute(
            "SELECT * FROM guide_cards WHERE idempotency_key=%s", (idempotency_key,)
        ).fetchone()
        if existing is not None:
            return {"card_id": existing["id"], "job": _job(conn, existing["job_id"]),
                    "idempotent": True, "state": existing["state"]}
    row=conn.execute(
        "INSERT INTO guide_cards(scroll_code,max_run_ms,author,session_label,scheduled_at,idempotency_key) "
        "VALUES (%s,%s,%s,%s,%s,%s) RETURNING id",
        (code,budget,actor,session_label,scheduled_at,idempotency_key),
    ).fetchone()
    job=enqueue(conn,"scroll-walkthrough",{"card_id":row["id"]})
    conn.execute("UPDATE guide_cards SET job_id=%s WHERE id=%s",(job["id"],row["id"]))
    return {"card_id":row["id"],"job":job,"idempotent":False}


def retry(conn, key, actor):
    """Re-run a failed/interrupted calculation for the SAME card.

    Only a card still awaiting its calculation ('queued') can be retried.
    Cards that are ready (见证中) or witnessed (已签发) keep their original
    timetable and are never recalculated.  The card row and its stop table
    identity are preserved; a retry only enqueues a new job attempt.
    """
    card=find(conn,key,lock=True)
    if card["state"]!="queued":
        raise DomainError(409,"Card timetable is finalized; the original times are preserved")
    job=enqueue(conn,"scroll-walkthrough",{"card_id":key,"retry":True})
    conn.execute("UPDATE guide_cards SET job_id=%s WHERE id=%s",(job["id"],key))
    return {"card_id":key,"job":job,"retried":True}


def list_for_scroll(conn,code):
    scroll(conn,code)
    return conn.execute(
        "SELECT c.*, "
        "  (SELECT count(*) FROM guide_stops g WHERE g.card_id=c.id) AS stop_count, "
        "  (SELECT count(*) FROM dwell_witnesses w JOIN guide_stops g "
        "     ON g.card_id=w.card_id AND g.mark=w.mark WHERE w.card_id=c.id) AS witnessed_count "
        "FROM guide_cards c WHERE c.scroll_code=%s ORDER BY c.id",
        (code,),
    ).fetchall()
