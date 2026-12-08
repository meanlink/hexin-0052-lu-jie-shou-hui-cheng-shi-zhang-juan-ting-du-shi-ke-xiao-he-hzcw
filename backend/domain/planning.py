from psycopg.types.json import Jsonb

from core.errors import DomainError
from domain import calibration, cards, exhibit, practice, timing


def plan(conn, key):
    row = cards.find(conn, key, lock=True)
    if row["state"] != "queued":
        raise DomainError(409, "Walkthrough card no longer awaits its calculation")
    # 同一张卡只留一版：若原时刻表已经落表，重试/重算不得覆盖原表。
    existing = conn.execute(
        "SELECT 1 FROM guide_stops WHERE card_id=%s LIMIT 1", (key,)
    ).fetchone()
    if existing is not None:
        raise DomainError(409, "The card timetable already exists; the original version is preserved")
    code = row["scroll_code"]
    length = exhibit.scroll(conn, code)["length_mm"]
    archive = practice.eligible(conn, code, length)
    marks = exhibit.marks(conn, code)
    if not archive or not any(mark["mandatory"] for mark in marks):
        conn.execute("UPDATE guide_cards SET state='blocked',blocker='incomplete_scroll_coverage' WHERE id=%s",(key,))
        return {"card_id":key,"state":"blocked","reason":"incomplete_scroll_coverage"}
    sessions = calibration.load_sessions(conn, code)
    calibrated = calibration.calibrate(archive, sessions, marks, length)
    scores = calibrated["scores"]
    mae = calibrated["holdout_mae_ms"]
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
    conn.execute(
        "UPDATE guide_cards SET state='ready',total_ms=%s,sources=%s,"
        "check_session_id=%s,check_mae_ms=%s WHERE id=%s",
        (elapsed, Jsonb(calibrated["sources"]), calibrated["check_session_id"],
         calibrated["check_mae_ms"], key),
    )
    return {"card_id":key,"state":"ready","total_ms":elapsed,"archive_rows":len(archive),
            "holdout_mae_ms":mae,
            "check_session_id":calibrated["check_session_id"],
            "check_session_label":calibrated["check_session_label"],
            "check_mae_ms":calibrated["check_mae_ms"],
            "baseline_check_mae_ms":calibrated["baseline_check_mae_ms"],
            "rushed_session_ids":calibrated["rushed_session_ids"],
            "sources":calibrated["sources"],
            "stops":[mark["mark"] for mark,_,_ in parts]}
