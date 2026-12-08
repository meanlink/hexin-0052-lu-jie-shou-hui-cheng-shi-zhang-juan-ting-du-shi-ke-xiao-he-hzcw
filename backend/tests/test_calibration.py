"""Unit checks for session-aware calibration and its version-independent math."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from domain import spline
from domain.calibration import RUSH_WEIGHT, calibrate, classify_session


LENGTH = 1200
MARKS = [
    {"mark": "GATE", "position_mm": 40, "caption_count": 1, "mandatory": True},
    {"mark": "CLOCK", "position_mm": 335, "caption_count": 2, "mandatory": False},
    {"mark": "CART", "position_mm": 770, "caption_count": 3, "mandatory": False},
    {"mark": "TAIL", "position_mm": 1165, "caption_count": 2, "mandatory": True},
]


def _seed_archive():
    rows = []
    for cohort in range(4):
        for index, pos in enumerate((40, 180, 335, 540, 770, 940, 1165)):
            count = (cohort + index) % 4
            ms = 5200 + count * 980 + round((pos - 430) ** 2 / 520) + cohort * 55
            rows.append({
                "sample_code": f"P-{cohort}-{index}",
                "rehearsal_code": f"CO-{cohort}",
                "position_mm": pos,
                "caption_count": count,
                "dwell_ms": ms,
            })
    return rows


def _session(card_id, label, state, actual):
    by_mark = {m["mark"]: m for m in MARKS}
    points = []
    for ordinal, (mark, actual_ms) in enumerate(actual.items(), 1):
        m = by_mark[mark]
        points.append({
            "mark": mark, "position_mm": m["position_mm"], "caption_count": m["caption_count"],
            "mandatory": m["mandatory"], "ordinal": ordinal,
            "planned_ms": None, "actual_ms": actual_ms, "witness": 2,
        })
    return {"card_id": card_id, "session_label": label, "state": state,
            "max_run_ms": 42000, "signed_by": 2, "points": points}


def test_no_real_sessions_matches_legacy_baseline():
    archive = _seed_archive()
    baseline, mae = spline.fit(archive, MARKS, LENGTH)
    out = calibrate(archive, [], MARKS, LENGTH)
    assert out["scores"] == baseline
    assert out["holdout_mae_ms"] == mae
    assert out["check_session_id"] is None
    assert out["check_mae_ms"] is None
    assert out["sources"][0]["kind"] == "practice_cohorts"


def test_rushed_session_flagged_and_check_session_is_independent_normal():
    archive = _seed_archive()
    baseline, _ = spline.fit(archive, MARKS, LENGTH)
    planned = {m["mark"]: s for m, s in zip(MARKS, baseline)}
    early = _session(
        1, "更早一场·赶场", "witnessed",
        {k: round(planned[k] * f) for k, f in
         {"GATE": 0.84, "CLOCK": 0.82, "CART": 0.83, "TAIL": 0.85}.items()},
    )
    prev = _session(
        2, "上一场·尾章待签", "ready",
        {k: round(planned[k] * f) for k, f in
         {"GATE": 1.03, "CLOCK": 0.98, "CART": 1.05}.items()},
    )
    base_model = spline.build_model()
    base_model.fit(spline.design(archive, LENGTH), [r["dwell_ms"] for r in archive])
    rushed_e, ratios_e = classify_session(early, base_model, LENGTH)
    rushed_p, ratios_p = classify_session(prev, base_model, LENGTH)
    assert rushed_e is True
    assert rushed_p is False
    assert all(r < 0.9 for r in ratios_e)
    assert all(r > 0.9 for r in ratios_p)

    out = calibrate(archive, [early, prev], MARKS, LENGTH)
    assert out["check_session_id"] == 2  # latest normal session, held out
    assert out["check_mae_ms"] is not None and out["check_mae_ms"] > 0
    assert out["rushed_session_ids"] == [1]

    sources = {s["card_id"]: s for s in out["sources"] if s["kind"] == "walkthrough"}
    assert sources[1]["rushed"] is True and sources[1]["weight"] == RUSH_WEIGHT
    assert sources[2]["role"] == "independent_check_held_out"

    scores = {m["mark"]: s for m, s in zip(MARKS, out["scores"])}
    # The rushed readings (~0.82-0.85 of plan) must not compress the card:
    # every final dwell stays within 350ms of the rehearsal-only baseline.
    for mark, base in planned.items():
        assert abs(scores[mark] - base) <= 350, (mark, scores[mark], base)
    # And the new card stays materially above the rushed session's short reads.
    for point in early["points"]:
        assert scores[point["mark"]] > point["actual_ms"] * 1.1
