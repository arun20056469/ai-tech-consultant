"""Deterministic, range-based estimation.

Hours are planning aids, not commitments. Every line keeps its rationale,
dependency list and confidence so a reviewer can challenge it.
"""

from __future__ import annotations

from typing import Any

from .extraction import complexity_for

ROLE_BY_TYPE = {
    "integration": "Backend engineer",
    "design": "Product designer",
    "reporting": "Full-stack engineer",
    "nonfunctional": "Platform engineer",
    "content": "Content specialist",
    "functional": "Full-stack engineer",
    "removal": "Full-stack engineer",
    "scope": "Project manager",
}

DEPENDENCIES = {
    "integration": ["Third-party API access and credentials", "Sandbox environment"],
    "migration": ["Source data export", "Data mapping sign-off"],
    "payment": ["Payment processor account", "Finance approval on pricing"],
    "mobile": ["App store accounts", "Design sign-off"],
    "map": ["Map provider key", "Usage/billing limits"],
    "email": ["Verified sender domain"],
}


def estimate_requirement(requirement: dict[str, Any]) -> dict[str, Any]:
    text = requirement["text"]
    complexity, hits = complexity_for(text)
    words = len(text.split())
    base = 5.0 + complexity + max(0, words - 12) * 0.3
    hours = min(base, 80.0)
    low = max(2, round(hours * 0.7))
    high = max(low + 2, round(hours * 1.5))
    mid = round((low + high) / 2)

    lowered = text.lower()
    dependencies: list[str] = []
    for key, values in DEPENDENCIES.items():
        if key in lowered:
            dependencies.extend(values)
    if not dependencies:
        dependencies.append("Written acceptance criteria from the client")

    confidence = "medium"
    if requirement.get("confidence", 0.8) < 0.7 or words > 45:
        confidence = "low"
    elif not hits and requirement.get("type") in {"content", "functional"} and words <= 22:
        confidence = "high"
    if requirement.get("type") in {"integration", "nonfunctional"}:
        confidence = "low" if confidence == "high" else confidence

    rationale = f"{requirement.get('type', 'functional')} work"
    if hits:
        rationale += f" touching {', '.join(hits[:4])}"
    rationale += f"; {words} words of stated scope"
    if requirement.get("priority") == "must":
        rationale += "; client marked it as mandatory"

    return {
        "requirement_id": requirement.get("id"),
        "role": ROLE_BY_TYPE.get(requirement.get("type", "functional"), "Full-stack engineer"),
        "hours_low": low,
        "hours_mid": mid,
        "hours_high": high,
        "confidence": confidence,
        "rationale": rationale,
        "dependencies": dependencies,
        "assumptions": [
            "Requirements are complete and stable",
            "Client provides test accounts and content",
        ],
    }


def estimate_project(requirements: list[dict[str, Any]], constraints: list[dict[str, Any]]) -> dict[str, Any]:
    billable = [
        requirement
        for requirement in requirements
        if requirement.get("type") != "scope" and not requirement.get("removal")
    ]
    lines = [estimate_requirement(requirement) for requirement in billable]
    low = sum(line["hours_low"] for line in lines)
    mid = sum(line["hours_mid"] for line in lines)
    high = sum(line["hours_high"] for line in lines)
    uncertain = sum(1 for line in lines if line["confidence"] == "low")
    confidence = "low" if uncertain >= max(2, len(lines) // 3) else "medium" if uncertain else "high"
    dependencies = sorted({item for line in lines for item in line["dependencies"]})
    return {
        "lines": lines,
        "total_hours_low": low,
        "total_hours_mid": mid,
        "total_hours_high": high,
        "confidence": confidence,
        "dependencies": dependencies,
        "constraints": [item["text"] for item in constraints],
        "constraint_items": constraints,
        "disclaimer": "Planning ranges only. Not a fixed-price quote until a human reviews scope.",
    }
