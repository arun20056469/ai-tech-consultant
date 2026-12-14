"""Markdown scope-of-work / proposal rendering."""

from __future__ import annotations

from datetime import date
from typing import Any


def _table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(cell.replace("|", "/") for cell in row) + " |")
    return "\n".join(lines)


def build_proposal(
    project_name: str,
    extraction: dict[str, Any],
    estimate: dict[str, Any],
    approval_status: str = "draft",
) -> str:
    requirements = extraction.get("requirements", [])
    estimate_lines = {line["requirement_id"]: line for line in estimate.get("lines", [])}
    constraints = extraction.get("constraints", [])
    decisions = extraction.get("decisions", [])
    questions = extraction.get("open_questions", [])
    risks = extraction.get("risks", [])

    scope_rows = []
    for requirement in requirements:
        line = estimate_lines.get(requirement["id"], {})
        capability = requirement.get("capability") or {}
        scope_rows.append(
            [
                requirement["id"],
                requirement["text"],
                requirement.get("priority", "should"),
                capability.get("status", "unknown"),
                f"{line.get('hours_low', 0)}-{line.get('hours_high', 0)} h",
            ]
        )

    estimate_rows = [
        [
            line["requirement_id"],
            line["role"],
            f"{line['hours_low']}-{line['hours_high']} h",
            line["confidence"],
            line["rationale"],
        ]
        for line in estimate.get("lines", [])
    ]

    def bullets(items: list[dict[str, Any]], empty: str) -> str:
        if not items:
            return f"- {empty}"
        return "\n".join(f"- {item['text']}" for item in items)

    existing = [requirement for requirement in requirements if (requirement.get("capability") or {}).get("status") == "existing"]
    existing_block = (
        "\n".join(
            f"- **{requirement['id']}** already supported by the product: {requirement['text']}"
            + (
                f" ([{requirement['capability']['citations'][0]['title']}]({requirement['capability']['citations'][0]['url']}))"
                if requirement["capability"].get("citations")
                else ""
            )
            for requirement in existing
        )
        if existing
        else "- None identified. Confirm during discovery."
    )

    status_line = (
        f"**Status: APPROVED by {approval_status}**" if approval_status not in {"draft", ""} else "**Status: DRAFT — requires human approval before client delivery**"
    )

    return f"""# Scope of Work — {project_name}

{status_line}

Prepared: {date.today().isoformat()}  
This document is generated from a meeting transcript and reviewed by a human. Estimates are planning ranges, not fixed-price commitments.

## 1. Summary

- Extracted requirements: **{len(requirements)}**
- Constraints recorded: **{len(constraints)}**
- Open questions: **{len(questions)}**
- Estimated effort: **{estimate.get('total_hours_low', 0)}–{estimate.get('total_hours_high', 0)} hours** (midpoint {estimate.get('total_hours_mid', 0)} h), confidence **{estimate.get('confidence', 'medium')}**

## 2. Scope and deliverables

{_table(["ID", "Requirement", "Priority", "Existing capability", "Estimate"], scope_rows) if scope_rows else "No requirements were extracted. Review the transcript before proposing scope."}

## 3. Existing product capabilities to use first

{existing_block}

## 4. Estimate detail

{_table(["ID", "Role", "Range", "Confidence", "Rationale"], estimate_rows) if estimate_rows else "No estimates yet."}

Dependencies:
{chr(10).join(f"- {dependency}" for dependency in estimate.get('dependencies', [])) or "- None recorded"}

## 5. Constraints

{bullets(constraints, "No explicit constraints captured; confirm budget and deadline.")}

## 6. Decisions already made

{bullets(decisions, "No confirmed decisions captured.")}

## 7. Open questions and assumptions

{bullets(questions, "No open questions captured; confirm acceptance criteria.")}

Assumptions:
- The client will provide content, credentials, and test accounts.
- Scope changes after approval require a written change order.
- Work is delivered in the order shown unless the client reprioritises.

## 8. Exclusions

- Work not listed in Section 2.
- Third-party licence fees and payment processor fees.
- Content creation unless explicitly listed.
- Ongoing support and hosting unless quoted separately.
- Anything marked out of scope in a follow-up meeting.

## 9. Risks

{bullets(risks, "No specific risks captured; review integration and data dependencies.")}

## 10. Commercials

Pricing is intentionally left as a placeholder. Finance or the account owner must set the rate and confirm the commercial terms.

- Rate basis: `TBD by account owner`
- Payment schedule: `TBD`
- Validity: 14 days from approval

## 11. Approval

This proposal must be approved by a human before it is sent to the client. Approval is recorded in the service audit log.
"""
