from core.errors import DomainError
from domain import cards


def observations(conn,key):
    return conn.execute(
        "SELECT g.*,s.caption_count,s.mandatory,w.actual_ms,w.witness FROM guide_stops g "
        "JOIN stopping_marks s USING(scroll_code,mark) LEFT JOIN dwell_witnesses w USING(card_id,mark) "
        "WHERE g.card_id=%s ORDER BY g.ordinal",(key,),
    ).fetchall()


def mark(conn,key,body,actor):
    card=cards.find(conn,key,lock=True)
    if card["state"]!="ready" or actor==card["author"]:
        raise DomainError(409,"Ready stops need a floor witness independent from the author")
    stops=observations(conn,key)
    next_stop=next((stop for stop in stops if stop["actual_ms"] is None),None)
    if next_stop is None or next_stop["mark"]!=body.mark:
        raise DomainError(409,"Walkthrough witness must record the next selected mark in order")
    if body.actual_ms < next_stop["dwell_ms"]*0.8:
        raise DomainError(409,"The rehearsal stopped for too little time at this mark")
    return conn.execute(
        "INSERT INTO dwell_witnesses(card_id,mark,actual_ms,witness) VALUES (%s,%s,%s,%s) RETURNING *",
        (key,body.mark,body.actual_ms,actor),
    ).fetchone()


def close(conn,key,actor):
    card=cards.find(conn,key,lock=True)
    if card["state"]!="ready" or actor==card["author"]:
        raise DomainError(409,"Only an independent supervisor may close a ready walkthrough")
    rows=observations(conn,key)
    if any(row["actual_ms"] is None for row in rows):
        raise DomainError(409,"Every selected stopping mark requires a witnessed read")
    total=card["total_ms"]+sum(row["actual_ms"]-row["dwell_ms"] for row in rows)
    if total>card["max_run_ms"]:
        raise DomainError(409,"The witnessed guide was longer than its reserved visitor window")
    return conn.execute("UPDATE guide_cards SET state='witnessed',signed_by=%s WHERE id=%s RETURNING *",(actor,key)).fetchone()
