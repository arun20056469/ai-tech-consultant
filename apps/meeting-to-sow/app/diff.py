"""Compare a follow-up meeting against an approved baseline."""

from __future__ import annotations

from typing import Any

from .extraction import has_change_cue, is_out_of_scope, is_removal
from .transcript import jaccard, overlap_coefficient

MATCH_THRESHOLD = 0.4
CHANGE_THRESHOLD = 0.8


def _estimate_map(estimate: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    if not estimate:
        return {}
    return {line["requirement_id"]: line for line in estimate.get("lines", [])}


def diff_requirements(
    baseline: list[dict[str, Any]],
    followup: list[dict[str, Any]],
    baseline_estimate: dict[str, Any] | None = None,
    followup_estimate: dict[str, Any] | None = None,
) -> dict[str, Any]:
    base_est = _estimate_map(baseline_estimate)
    new_est = _estimate_map(followup_estimate)
    used_baseline: set[int] = set()
    used_followup: set[int] = set()
    items: list[dict[str, Any]] = []

    # Pass 1: explicit removal language should retire the closest baseline item.
    for new_index, new_item in enumerate(followup):
        if not is_removal(new_item["text"]):
            continue
        best_index, best_score = -1, 0.0
        for base_index, base_item in enumerate(baseline):
            if base_index in used_baseline:
                continue
            score = max(
                jaccard(base_item["text"], new_item["text"]),
                overlap_coefficient(base_item["text"], new_item["text"]),
            )
            if score > best_score:
                best_index, best_score = base_index, score
        if best_index >= 0 and best_score >= 0.3:
            base_item = baseline[best_index]
            used_baseline.add(best_index)
            used_followup.add(new_index)
            impact = -(base_est.get(base_item["id"], {}).get("hours_mid", 0))
            items.append(
                {
                    "change_type": "removed",
                    "baseline": base_item,
                    "followup": new_item,
                    "impact_hours": impact,
                    "note": "Removed in the follow-up meeting.",
                }
            )

    # Pass 2: normal matching for everything else.
    for base_index, base_item in enumerate(baseline):
        if base_index in used_baseline:
            continue
        best_index, best_score = -1, 0.0
        for new_index, new_item in enumerate(followup):
            if new_index in used_followup:
                continue
            score = jaccard(base_item["text"], new_item["text"])
            if score > best_score:
                best_index, best_score = new_index, score

        if best_index >= 0 and best_score >= MATCH_THRESHOLD:
            new_item = followup[best_index]
            used_baseline.add(base_index)
            used_followup.add(best_index)
            changed = (best_score < CHANGE_THRESHOLD) or has_change_cue(new_item["text"])
            if is_out_of_scope(new_item["text"]):
                change_type = "out_of_scope"
                note = "Deferred or excluded in the follow-up."
            elif changed:
                change_type = "changed"
                note = "Requirement wording or detail changed."
            else:
                change_type = "unchanged"
                note = "Present in both meetings."
            base_mid = base_est.get(base_item["id"], {}).get("hours_mid", 0)
            new_mid = new_est.get(new_item["id"], {}).get("hours_mid", 0)
            items.append(
                {
                    "change_type": change_type,
                    "baseline": base_item,
                    "followup": new_item,
                    "impact_hours": (new_mid - base_mid) if change_type == "changed" else 0,
                    "note": note,
                }
            )
        else:
            used_baseline.add(base_index)
            items.append(
                {
                    "change_type": "unchanged",
                    "baseline": base_item,
                    "followup": None,
                    "impact_hours": 0,
                    "note": "Not mentioned in the follow-up; retained pending confirmation.",
                }
            )

    for new_index, new_item in enumerate(followup):
        if new_index in used_followup:
            continue
        if is_out_of_scope(new_item["text"]):
            change_type = "out_of_scope"
            note = "Explicitly deferred or excluded."
        else:
            change_type = "added"
            note = "New in the follow-up meeting."
        items.append(
            {
                "change_type": change_type,
                "baseline": None,
                "followup": new_item,
                "impact_hours": new_est.get(new_item["id"], {}).get("hours_mid", 0),
                "note": note,
            }
        )

    counts = {"added": 0, "changed": 0, "removed": 0, "unchanged": 0, "out_of_scope": 0}
    for item in items:
        counts[item["change_type"]] = counts.get(item["change_type"], 0) + 1

    return {
        "summary": {
            **counts,
            "total_changes": counts["added"] + counts["changed"] + counts["removed"] + counts["out_of_scope"],
            "estimate_impact_hours": sum(item["impact_hours"] for item in items),
            "baseline_requirements": len(baseline),
            "followup_requirements": len(followup),
        },
        "items": items,
        "constraint_changes": diff_constraints(
            (baseline_estimate or {}).get("constraint_items", []),
            (followup_estimate or {}).get("constraint_items", []),
        ),
    }


def diff_constraints(
    baseline: list[dict[str, Any]], followup: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Pair constraints that refer to the same topic (budget, deadline, etc.)."""
    used_baseline: set[int] = set()
    used_followup: set[int] = set()
    changes: list[dict[str, Any]] = []

    for base_index, base_item in enumerate(baseline):
        best_index, best_score = -1, 0.0
        for new_index, new_item in enumerate(followup):
            if new_index in used_followup:
                continue
            score = max(
                jaccard(base_item["text"], new_item["text"]),
                overlap_coefficient(base_item["text"], new_item["text"]),
            )
            if score > best_score:
                best_index, best_score = new_index, score
        if best_index >= 0 and best_score >= 0.4:
            used_baseline.add(base_index)
            used_followup.add(best_index)
            new_item = followup[best_index]
            same = jaccard(base_item["text"], new_item["text"]) >= 0.8
            changes.append(
                {
                    "change_type": "unchanged" if same else "changed",
                    "baseline": base_item["text"],
                    "followup": new_item["text"],
                    "note": "Constraint carried forward." if same else "Constraint updated in the follow-up.",
                }
            )
        else:
            used_baseline.add(base_index)
            changes.append(
                {
                    "change_type": "unchanged",
                    "baseline": base_item["text"],
                    "followup": None,
                    "note": "Not restated in the follow-up; retained pending confirmation.",
                }
            )

    for new_index, new_item in enumerate(followup):
        if new_index in used_followup:
            continue
        changes.append(
            {
                "change_type": "added",
                "baseline": None,
                "followup": new_item["text"],
                "note": "New constraint in the follow-up.",
            }
        )
    return changes
