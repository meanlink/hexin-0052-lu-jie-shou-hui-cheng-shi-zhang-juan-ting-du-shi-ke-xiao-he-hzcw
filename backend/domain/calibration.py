"""Session-aware timing calibration.

The base model (domain.spline) fits the synthetic rehearsal cohorts with a
quadratic B-spline on normalized position plus caption count and ridge
regression.  Real walkthrough sessions carry supervisor-witnessed dwell
readings; those readings absorb the actual-walk deviation into the new card.

A rushed session (several points明显停得短, i.e. systematically below the
rehearsal-only prediction) is kept as a documented source but its samples
receive a low weight so its short readings cannot compress the whole scroll.

The verification error is computed against an INDEPENDENT real session that is
held out of the error-check fit (the most recent normal session with at least
three witnessed points, e.g. the previous session missing only its tail
signature).  The final card model is then refit on every source, including
that independent session, mirroring the two-stage holdout/refit design of
domain.spline.
"""

from statistics import mean, median

import numpy as np

from domain import spline

# A real session is treated as rushed when its witnessed readings sit clearly
# under the rehearsal-only baseline at multiple points and its median ratio is
# also low.  Witness validation already rejects readings below 0.80 of the
# card plan; rushed-but-valid walks cluster just above that floor.
RUSH_POINT_RATIO = 0.90
RUSH_MEDIAN_RATIO = 0.93
RUSH_MIN_SHORT_POINTS = 2
RUSH_MIN_POINTS = 3
RUSH_WEIGHT = 0.2
NORMAL_REAL_WEIGHT = 1.0
CHECK_MIN_POINTS = 3


def _rows_from_points(points):
    return [
        {
            "position_mm": int(p["position_mm"]),
            "caption_count": int(p["caption_count"]),
            "dwell_ms": int(p["actual_ms"]),
        }
        for p in points
        if p.get("actual_ms") is not None
    ]


def _fit(rows, length, weights=None):
    model = spline.build_model()
    x = spline.design(rows, length)
    y = [r["dwell_ms"] for r in rows]
    if weights is None:
        model.fit(x, y)
    else:
        model.fit(x, y, ridge__sample_weight=np.asarray(weights, dtype=float))
    return model


def _predict(model, points, length):
    design = spline.design(points, length)
    return [float(v) for v in model.predict(design)]


def classify_session(session, baseline_model, length):
    """Return (rushed, ratios) for one real walkthrough session."""
    points = [p for p in session["points"] if p.get("actual_ms") is not None]
    if not points:
        return False, []
    preds = _predict(baseline_model, points, length)
    ratios = [int(p["actual_ms"]) / pred for p, pred in zip(points, preds, strict=True)]
    short = sum(1 for r in ratios if r < RUSH_POINT_RATIO)
    med = median(ratios)
    rushed = (
        len(points) >= RUSH_MIN_POINTS
        and short >= RUSH_MIN_SHORT_POINTS
        and med < RUSH_MEDIAN_RATIO
    )
    return rushed, [round(r, 4) for r in ratios]


def load_sessions(conn, code):
    """Load real walkthrough sessions (cards) with their witnessed readings."""
    rows = conn.execute(
        """
        SELECT c.id AS card_id, c.session_label, c.state AS card_state,
               c.max_run_ms, c.signed_by,
               s.mark, s.position_mm, s.caption_count, s.mandatory,
               gs.ordinal, gs.dwell_ms AS planned_ms,
               w.actual_ms, w.witness
        FROM guide_cards c
        JOIN guide_stops gs ON gs.card_id = c.id
        JOIN stopping_marks s ON s.scroll_code = gs.scroll_code AND s.mark = gs.mark
        LEFT JOIN dwell_witnesses w ON w.card_id = c.id AND w.mark = gs.mark
        WHERE c.scroll_code = %s AND c.state IN ('ready', 'witnessed')
        ORDER BY c.id, gs.ordinal
        """,
        (code,),
    ).fetchall()
    sessions = {}
    order = []
    for row in rows:
        cid = row["card_id"]
        if cid not in sessions:
            sessions[cid] = {
                "card_id": cid,
                "session_label": row["session_label"],
                "state": row["card_state"],
                "max_run_ms": row["max_run_ms"],
                "signed_by": row["signed_by"],
                "points": [],
            }
            order.append(cid)
        sessions[cid]["points"].append(
            {
                "mark": row["mark"],
                "position_mm": row["position_mm"],
                "caption_count": row["caption_count"],
                "mandatory": row["mandatory"],
                "ordinal": row["ordinal"],
                "planned_ms": row["planned_ms"],
                "actual_ms": row["actual_ms"],
                "witness": row["witness"],
            }
        )
    return [sessions[cid] for cid in order]


def _practice_source(archive):
    cohorts = sorted({r["rehearsal_code"] for r in archive})
    return {
        "kind": "practice_cohorts",
        "rehearsal_codes": cohorts,
        "rows": len(archive),
        "role": "synthetic_rehearsal",
        "weight": 1.0,
    }


def calibrate(archive, sessions, marks, length):
    """Compute final mark dwells plus provenance and the independent check MAE.

    Returns a dict with keys: scores, holdout_mae_ms, sources,
    check_session_id, check_session_label, check_mae_ms,
    baseline_check_mae_ms, rushed_session_ids.
    """
    # Legacy two-stage rehearsal fit: its full-refit output is the baseline
    # card timing when no real session exists, and its last-cohort holdout
    # MAE is kept as the rehearsal verification error.
    base_scores, holdout_mae = spline.fit(archive, marks, length)
    sources = [_practice_source(archive)]
    result = {
        "scores": base_scores,
        "holdout_mae_ms": holdout_mae,
        "sources": sources,
        "check_session_id": None,
        "check_session_label": None,
        "check_mae_ms": None,
        "baseline_check_mae_ms": None,
        "rushed_session_ids": [],
    }

    witnessed_sessions = [
        s for s in sessions if any(p.get("actual_ms") is not None for p in s["points"])
    ]
    if not witnessed_sessions:
        return result

    base_model = _fit(list(archive), length)

    classified = []
    for session in witnessed_sessions:
        rushed, ratios = classify_session(session, base_model, length)
        classified.append((session, rushed, ratios))
        if rushed:
            result["rushed_session_ids"].append(session["card_id"])
        sources.append(
            {
                "kind": "walkthrough",
                "card_id": session["card_id"],
                "session_label": session["session_label"],
                "state": session["state"],
                "points": sum(1 for p in session["points"] if p.get("actual_ms") is not None),
                "ratios_vs_rehearsal": ratios,
                "rushed": rushed,
                "role": "rushed_downweighted" if rushed else "real_walk",
                "weight": RUSH_WEIGHT if rushed else NORMAL_REAL_WEIGHT,
            }
        )

    # Independent verification session: most recent normal session with at
    # least three witnessed readings.  It is excluded from the check fit.
    check = None
    for session, rushed, _ratios in reversed(classified):
        witnessed_points = [p for p in session["points"] if p.get("actual_ms") is not None]
        if not rushed and len(witnessed_points) >= CHECK_MIN_POINTS:
            check = session
            break

    if check is None:
        # No independent normal session: robustly absorb every real reading
        # anyway, with rushed sessions down-weighted.
        train_rows = list(archive)
        weights = [1.0] * len(archive)
        for session, rushed, _ in classified:
            rows = _rows_from_points(session["points"])
            w = RUSH_WEIGHT if rushed else NORMAL_REAL_WEIGHT
            train_rows.extend(rows)
            weights.extend([w] * len(rows))
        final_model = _fit(train_rows, length, weights)
        result["scores"] = [
            max(1000, min(90000, round(y)))
            for y in _predict(final_model, marks, length)
        ]
        return result

    check_points = [p for p in check["points"] if p.get("actual_ms") is not None]
    check_rows = _rows_from_points(check_points)

    # Fit used for the independent error: rehearsal archive + all real sessions
    # except the check session (rushed ones down-weighted).
    check_train_rows = list(archive)
    check_weights = [1.0] * len(archive)
    for session, rushed, _ in classified:
        if session["card_id"] == check["card_id"]:
            continue
        rows = _rows_from_points(session["points"])
        w = RUSH_WEIGHT if rushed else NORMAL_REAL_WEIGHT
        check_train_rows.extend(rows)
        check_weights.extend([w] * len(rows))
    check_model = _fit(check_train_rows, length, check_weights)
    check_pred = _predict(check_model, check_points, length)
    result["check_mae_ms"] = round(
        mean(abs(pred - row["dwell_ms"]) for pred, row in zip(check_pred, check_rows, strict=True)),
        3,
    )
    base_check_pred = _predict(base_model, check_points, length)
    result["baseline_check_mae_ms"] = round(
        mean(abs(pred - row["dwell_ms"]) for pred, row in zip(base_check_pred, check_rows, strict=True)),
        3,
    )
    result["check_session_id"] = check["card_id"]
    result["check_session_label"] = check["session_label"]
    for source in sources:
        if source.get("kind") == "walkthrough" and source["card_id"] == check["card_id"]:
            source["role"] = "independent_check_held_out"
            source["weight"] = NORMAL_REAL_WEIGHT

    # Final card model: all sources, with the independent session now absorbed
    # at full weight (the MAE above is the honest held-out estimate).
    final_rows = list(check_train_rows)
    final_weights = list(check_weights)
    final_rows.extend(check_rows)
    final_weights.extend([NORMAL_REAL_WEIGHT] * len(check_rows))
    final_model = _fit(final_rows, length, final_weights)
    result["scores"] = [
        max(1000, min(90000, round(y)))
        for y in _predict(final_model, marks, length)
    ]
    return result
