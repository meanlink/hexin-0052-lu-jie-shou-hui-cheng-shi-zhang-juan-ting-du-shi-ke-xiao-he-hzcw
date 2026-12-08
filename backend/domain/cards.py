from core.errors import DomainError
from core.jobs import enqueue
from domain.exhibit import scroll


def find(conn,key,*,lock=False):
    query="SELECT * FROM guide_cards WHERE id=%s"+(" FOR UPDATE" if lock else "")
    row=conn.execute(query,(key,)).fetchone()
    if row is None:
        raise DomainError(404,"Walkthrough card was not found")
    return row


def create(conn, code, budget, actor):
    scroll(conn,code)
    row=conn.execute(
        "INSERT INTO guide_cards(scroll_code,max_run_ms,author) VALUES (%s,%s,%s) RETURNING id",
        (code,budget,actor),
    ).fetchone()
    job=enqueue(conn,"scroll-walkthrough",{"card_id":row["id"]})
    conn.execute("UPDATE guide_cards SET job_id=%s WHERE id=%s",(job["id"],row["id"]))
    return {"card_id":row["id"],"job":job}
