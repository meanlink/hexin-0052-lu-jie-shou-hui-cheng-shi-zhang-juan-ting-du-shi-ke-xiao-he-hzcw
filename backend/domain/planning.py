from core.errors import DomainError
from domain import cards, exhibit, practice, spline, timing


def plan(conn,key):
    row=cards.find(conn,key,lock=True)
    if row["state"]!="queued":
        raise DomainError(409,"Walkthrough card no longer awaits its calculation")
    code=row["scroll_code"]
    length=exhibit.scroll(conn,code)["length_mm"]
    archive=practice.eligible(conn,code,length)
    marks=exhibit.marks(conn,code)
    if not archive or not any(mark["mandatory"] for mark in marks):
        conn.execute("UPDATE guide_cards SET state='blocked',blocker='incomplete_scroll_coverage' WHERE id=%s",(key,))
        return {"card_id":key,"state":"blocked","reason":"incomplete_scroll_coverage"}
    scores,mae=spline.fit(archive,marks,length)
    picked=list(zip(marks,scores,strict=True))
    for mark,score in sorted(picked,key=lambda x:x[1],reverse=True):
        _,elapsed=timing.stops(*zip(*picked,strict=True))
        if elapsed<=row["max_run_ms"]:
            break
        if not mark["mandatory"]:
            picked.remove((mark,score))
    parts,elapsed=timing.stops(*zip(*picked,strict=True))
    if elapsed>row["max_run_ms"]:
        conn.execute("UPDATE guide_cards SET state='blocked',blocker='mandatory_stops_exceed_budget',total_ms=%s WHERE id=%s",
                     (elapsed,key))
        return {"card_id":key,"state":"blocked","minimum_ms":elapsed,"reason":"mandatory_stops_exceed_budget"}
    for number,(mark,arrival,dwell) in enumerate(parts,1):
        conn.execute(
            "INSERT INTO guide_stops(card_id,scroll_code,mark,ordinal,dwell_ms,arrival_ms) VALUES (%s,%s,%s,%s,%s,%s)",
            (key,code,mark["mark"],number,dwell,arrival),
        )
    conn.execute("UPDATE guide_cards SET state='ready',total_ms=%s WHERE id=%s",(elapsed,key))
    return {"card_id":key,"state":"ready","total_ms":elapsed,"archive_rows":len(archive),"holdout_mae_ms":mae,
            "stops":[mark["mark"] for mark,_,_ in parts]}
