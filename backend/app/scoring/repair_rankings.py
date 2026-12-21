"""Run python -m app.scoring.repair_rankings [--apply] to repair existing scores."""
import argparse
from decimal import Decimal, ROUND_HALF_EVEN
from sqlalchemy import select

from app.database import SessionLocal
from app.models import Score, VideoSnapshot
from app.scoring.calculator import validate_rules
from app.scoring.configuration import load_configs
from app.scoring.ranking import ranking_field, ranking_points


def repair(session, apply=False):
    config = load_configs(session)
    validate_rules(config)
    bonuses = config["ranking_bonuses"]
    query = select(Score, VideoSnapshot.raw_payload).join(
        VideoSnapshot, Score.video_snapshot_id == VideoSnapshot.id
    )
    if apply:
        query = query.with_for_update()
    scanned = changed = 0
    for score, payload in session.execute(query):
        scanned += 1
        detail = score.score_detail
        adjustments = detail["bonus_and_penalty"]
        old = adjustments["ranking_bonus"]
        meta = detail["calculation"]
        tags = ranking_field(payload.get("fields", payload), config["metric_fields"]["tags"])
        bonus = ranking_points(tags, bonuses)
        if old == bonus:
            continue
        # Keep historical dimensions, weights and traffic deductions intact.
        total = (Decimal(str(detail["final_score"])) - Decimal(str(old)) +
                 Decimal(str(bonus))).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)
        print(f"video={score.video_snapshot_id} bonus={old}->{bonus} score={score.score}->{total}")
        changed += 1
        if apply:
            score.score = total
            score.score_detail = {
                **detail, "final_score": float(total),
                "bonus_and_penalty": {**adjustments, "ranking_bonus": bonus},
                "calculation": {
                    **meta, "metrics": {**meta["metrics"], "tags": tags},
                    "rules": {**meta["rules"], "ranking_bonuses": bonuses},
                },
            }
    return {"scanned": scanned, "changed": changed}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    with SessionLocal() as session, session.begin():
        summary = repair(session, args.apply)
    print("Applied" if args.apply else "Preview", summary)
