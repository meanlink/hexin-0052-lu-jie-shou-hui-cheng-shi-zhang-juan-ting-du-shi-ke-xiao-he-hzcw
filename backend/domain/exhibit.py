from core.errors import DomainError


def scroll(conn, code):
    row = conn.execute("SELECT * FROM display_scrolls WHERE code=%s",(code,)).fetchone()
    if row is None:
        raise DomainError(404,"Display scroll was not found")
    return row


def marks(conn, code):
    return conn.execute(
        "SELECT * FROM stopping_marks WHERE scroll_code=%s ORDER BY position_mm",(code,)
    ).fetchall()
