"""Application service for transcript analysis, proposals and change tracking."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from .config import Settings, get_settings
from .db import dumps, init_db, loads, new_id, session, utcnow
from .diff import diff_requirements
from .estimator import estimate_project
from .extraction import extract
from .knowledge_client import KnowledgeClient, check_capabilities, capability_summary
from .proposal import build_proposal
from .transcript import chunk_segments, parse_transcript


class NotFoundError(Exception):
    pass


class ApprovalRequiredError(Exception):
    pass


def _slug(text: str) -> str:
    return "".join(character if character.isalnum() else "_" for character in text.lower()).strip("_")


class SowService:
    def __init__(self, knowledge: KnowledgeClient, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.knowledge = knowledge

    def init(self) -> None:
        init_db(self.settings.db_path)
        self._seed_fixtures()

    def _seed_fixtures(self) -> None:
        directory = Path(self.settings.transcripts_dir)
        if not directory.exists():
            return
        with session(self.settings.db_path) as conn:
            existing = {row["transcript_id"] for row in conn.execute("SELECT transcript_id FROM transcripts")}
            for path in sorted(directory.glob("*.txt")):
                transcript_id = f"tr_{_slug(path.stem)}"
                if transcript_id in existing:
                    continue
                content = path.read_text(encoding="utf-8")
                first_line = next((line.strip("# ").strip() for line in content.splitlines() if line.strip()), path.stem)
                conn.execute(
                    "INSERT INTO transcripts(transcript_id, name, content, source, created_at) VALUES(?,?,?,?,?)",
                    (transcript_id, first_line[:120], content, f"fixture:{path.name}", utcnow()),
                )

    # ---- transcripts -------------------------------------------------
    def list_transcripts(self) -> list[dict[str, Any]]:
        with session(self.settings.db_path) as conn:
            rows = conn.execute(
                "SELECT transcript_id, name, source, created_at, length(content) AS chars FROM transcripts ORDER BY created_at, transcript_id"
            ).fetchall()
        return [dict(row) for row in rows]

    def get_transcript(self, transcript_id: str) -> dict[str, Any]:
        with session(self.settings.db_path) as conn:
            row = conn.execute("SELECT * FROM transcripts WHERE transcript_id=?", (transcript_id,)).fetchone()
        if not row:
            raise NotFoundError(f"transcript {transcript_id} not found")
        return dict(row)

    def create_transcript(self, name: str, content: str, source: str = "upload") -> dict[str, Any]:
        if len(content) > self.settings.max_transcript_chars:
            raise ValueError("transcript is too large")
        transcript_id = new_id("tr")
        with session(self.settings.db_path) as conn:
            conn.execute(
                "INSERT INTO transcripts(transcript_id, name, content, source, created_at) VALUES(?,?,?,?,?)",
                (transcript_id, name, content, source, utcnow()),
            )
        return {"transcript_id": transcript_id, "name": name, "source": source, "chars": len(content)}

    # ---- analysis ----------------------------------------------------
    def analyze(self, transcript_id: str, project_name: str | None = None) -> dict[str, Any]:
        started = time.monotonic()
        transcript = self.get_transcript(transcript_id)
        segments = parse_transcript(transcript["content"])
        if not segments:
            raise ValueError("transcript has no readable segments")
        chunks = chunk_segments(segments)
        extraction = extract(segments)
        check_capabilities(extraction.requirements, self.knowledge)

        name = project_name or transcript["name"]
        estimate = estimate_project(extraction.requirements, extraction.constraints)
        state = extraction.as_dict()
        state["chunks"] = len(chunks)
        state["capability_summary"] = capability_summary(extraction.requirements)
        state["transcript_name"] = transcript["name"]
        proposal = build_proposal(name, state, estimate, "draft")

        project_id = new_id("proj")
        now = utcnow()
        with session(self.settings.db_path) as conn:
            conn.execute(
                "INSERT INTO projects(project_id, name, baseline_transcript_id, state, estimate, proposal_md, approval_status, created_at, updated_at) "
                "VALUES(?,?,?,?,?,?,?,?,?)",
                (project_id, name, transcript_id, dumps(state), dumps(estimate), proposal, "draft", now, now),
            )
            conn.execute(
                "INSERT INTO analysis_log(project_id, action, detail, latency_ms, created_at) VALUES(?,?,?,?,?)",
                (project_id, "analyze", dumps({"transcript_id": transcript_id}), (time.monotonic() - started) * 1000, utcnow()),
            )
        return self.get_project(project_id)

    def get_project(self, project_id: str) -> dict[str, Any]:
        with session(self.settings.db_path) as conn:
            row = conn.execute("SELECT * FROM projects WHERE project_id=?", (project_id,)).fetchone()
        if not row:
            raise NotFoundError(f"project {project_id} not found")
        return self._project_payload(row)

    def list_projects(self) -> list[dict[str, Any]]:
        with session(self.settings.db_path) as conn:
            rows = conn.execute(
                "SELECT project_id, name, baseline_transcript_id, approval_status, approved_by, approved_at, created_at, updated_at "
                "FROM projects ORDER BY created_at DESC"
            ).fetchall()
            results = []
            for row in rows:
                item = dict(row)
                state = loads(
                    conn.execute("SELECT state FROM projects WHERE project_id=?", (row["project_id"],)).fetchone()["state"],
                    {},
                )
                item["requirements"] = len(state.get("requirements", []))
                item["capability_summary"] = state.get("capability_summary", {})
                results.append(item)
        return results

    def _project_payload(self, row: Any) -> dict[str, Any]:
        payload = dict(row)
        payload["state"] = loads(payload.get("state"), {})
        payload["estimate"] = loads(payload.get("estimate"), {})
        return payload

    # ---- change tracking --------------------------------------------
    def compare(self, project_id: str, followup_transcript_id: str, apply: bool = False) -> dict[str, Any]:
        project = self.get_project(project_id)
        transcript = self.get_transcript(followup_transcript_id)
        segments = parse_transcript(transcript["content"])
        extraction = extract(segments)
        check_capabilities(extraction.requirements, self.knowledge)
        followup_estimate = estimate_project(extraction.requirements, extraction.constraints)
        diff = diff_requirements(
            project["state"].get("requirements", []),
            extraction.requirements,
            project["estimate"],
            followup_estimate,
        )
        diff["baseline_project_id"] = project_id
        diff["followup_transcript"] = {"transcript_id": followup_transcript_id, "name": transcript["name"]}

        change_id = new_id("chg")
        with session(self.settings.db_path) as conn:
            conn.execute(
                "INSERT INTO change_logs(change_id, project_id, followup_transcript_id, diff, created_at) VALUES(?,?,?,?,?)",
                (change_id, project_id, followup_transcript_id, dumps(diff), utcnow()),
            )
            if apply:
                state, merged_estimate = self._merge_followup(project, extraction, transcript, diff, segments)
                proposal = build_proposal(project["name"], state, merged_estimate, "draft")
                conn.execute(
                    "UPDATE projects SET state=?, estimate=?, proposal_md=?, approval_status='draft', approved_by=NULL, approved_at=NULL, updated_at=? "
                    "WHERE project_id=?",
                    (dumps(state), dumps(merged_estimate), proposal, utcnow(), project_id),
                )
        diff["change_id"] = change_id
        diff["applied"] = apply
        return diff

    def _merge_followup(
        self,
        project: dict[str, Any],
        extraction: Any,
        transcript: dict[str, Any],
        diff: dict[str, Any],
        segments: list[Any],
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Merge a follow-up into the baseline instead of replacing it.

        Requirements that the follow-up did not mention stay in scope. Only
        explicit removals, changed wording and genuinely new items alter the
        baseline. This is the same semantics the diff preview reports.
        """
        baseline_state = project.get("state") or {}
        baseline_estimate = project.get("estimate") or {}
        merged_requirements: list[dict[str, Any]] = []
        for item in diff.get("items", []):
            change_type = item.get("change_type")
            if change_type == "removed":
                continue
            if change_type == "changed":
                merged_requirements.append(dict(item["followup"]))
            elif change_type == "added":
                merged_requirements.append(dict(item["followup"]))
            elif change_type == "out_of_scope":
                chosen = item.get("baseline") or item.get("followup")
                if chosen:
                    merged_requirements.append(dict(chosen))
            else:  # unchanged, including items not restated in the follow-up
                chosen = item.get("baseline") or item.get("followup")
                if chosen:
                    merged_requirements.append(dict(chosen))

        for index, requirement in enumerate(merged_requirements, start=1):
            requirement["id"] = f"R{index:02d}"

        baseline_constraints = {
            item.get("text"): item for item in (baseline_estimate.get("constraint_items") or []) if item.get("text")
        }
        followup_constraints = {item.get("text"): item for item in extraction.constraints if item.get("text")}
        merged_constraints: list[dict[str, Any]] = []
        for change in diff.get("constraint_changes", []):
            change_type = change.get("change_type")
            text = change.get("followup") if change_type in {"added", "changed"} else change.get("baseline")
            source = followup_constraints.get(text) or baseline_constraints.get(text)
            if source:
                merged_constraints.append(dict(source))
            elif text:
                merged_constraints.append({"text": text})

        def merge_text(key: str) -> list[dict[str, Any]]:
            seen: set[str] = set()
            merged: list[dict[str, Any]] = []
            for item in list(baseline_state.get(key) or []) + list(getattr(extraction, key, []) or []):
                text = (item.get("text") or "").strip().lower()
                if not text or text in seen:
                    continue
                seen.add(text)
                merged.append(dict(item))
            return merged

        state = extraction.as_dict()
        state["requirements"] = merged_requirements
        state["constraints"] = merged_constraints
        state["decisions"] = merge_text("decisions")
        state["open_questions"] = merge_text("open_questions")
        state["risks"] = merge_text("risks")
        state["contradictions"] = list(baseline_state.get("contradictions") or []) + list(extraction.contradictions)
        state["chunks"] = int(baseline_state.get("chunks") or 0) + len(chunk_segments(segments))
        state["capability_summary"] = capability_summary(merged_requirements)
        state["transcript_name"] = f"{baseline_state.get('transcript_name') or project.get('name')} + {transcript['name']}"
        state["stats"] = {
            **baseline_state.get("stats", {}),
            "followup_requirements": len(extraction.requirements),
            "merged_requirements": len(merged_requirements),
        }
        merged_estimate = estimate_project(merged_requirements, merged_constraints)
        return state, merged_estimate

    def list_changes(self, project_id: str) -> list[dict[str, Any]]:
        self.get_project(project_id)
        with session(self.settings.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM change_logs WHERE project_id=? ORDER BY created_at DESC", (project_id,)
            ).fetchall()
        results = []
        for row in rows:
            item = dict(row)
            item["diff"] = loads(item["diff"], {})
            results.append(item)
        return results

    # ---- approval and export ----------------------------------------
    def approve(self, project_id: str, approved_by: str) -> dict[str, Any]:
        project = self.get_project(project_id)
        proposal = build_proposal(project["name"], project["state"], project["estimate"], approved_by)
        with session(self.settings.db_path) as conn:
            conn.execute(
                "UPDATE projects SET approval_status='approved', approved_by=?, approved_at=?, proposal_md=?, updated_at=? WHERE project_id=?",
                (approved_by, utcnow(), proposal, utcnow(), project_id),
            )
        return self.get_project(project_id)

    def export_proposal(self, project_id: str, require_approval: bool = True) -> dict[str, Any]:
        project = self.get_project(project_id)
        if require_approval and project["approval_status"] != "approved":
            raise ApprovalRequiredError("proposal must be approved by a human before export")
        return {
            "project_id": project_id,
            "name": project["name"],
            "approval_status": project["approval_status"],
            "approved_by": project["approved_by"],
            "markdown": project["proposal_md"],
        }

    # ---- metrics -----------------------------------------------------
    def stats(self) -> dict[str, Any]:
        with session(self.settings.db_path) as conn:
            transcripts = conn.execute("SELECT COUNT(*) AS n FROM transcripts").fetchone()["n"]
            projects = conn.execute("SELECT COUNT(*) AS n FROM projects").fetchone()["n"]
            approved = conn.execute("SELECT COUNT(*) AS n FROM projects WHERE approval_status='approved'").fetchone()["n"]
            changes = conn.execute("SELECT COUNT(*) AS n FROM change_logs").fetchone()["n"]
            avg_latency = conn.execute("SELECT COALESCE(AVG(latency_ms),0) AS v FROM analysis_log").fetchone()["v"]
        return {
            "transcripts": transcripts,
            "projects": projects,
            "approved_projects": approved,
            "change_logs": changes,
            "avg_analysis_ms": round(avg_latency, 1),
        }
