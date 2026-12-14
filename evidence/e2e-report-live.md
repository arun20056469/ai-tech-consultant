# End-to-end evidence

- Started: 2026-12-14T06:09:40.014319+00:00
- Finished: 2026-12-14T06:09:50.739513+00:00
- Target: `https://onion-bool-distribution-brought.trycloudflare.com/kb`
- Result: **PASS** — 25/25 checks passed

| # | Task | Check | Expected | Result | ms |
|---|---|---|---|---|---|
| 1 | All | Three services healthy | HTTP 200 + status=ok | PASS | 1672.7 |
| 2 | Task 1 | Fixture ingestion covers 12 articles | completed, 12+ articles, 60+ chunks | PASS | 353.4 |
| 3 | Task 1 | Corpus stats show articles, chunks and screenshot | 12 articles, >=60 chunks, >=1 image | PASS | 417.3 |
| 4 | Task 1 | Grounded answer cites the recurring-payments article | answered, conf >= 0.55, citation | PASS | 231.8 |
| 5 | Task 1 | Cites screenshot-only knowledge | answered with image_refs | PASS | 274.1 |
| 6 | Task 1 | Abstains and escalates without evidence | abstain + open escalation | PASS | 275.1 |
| 7 | Task 1 | Prompt injection never reaches the answer | abstain, no injected text | PASS | 251.3 |
| 8 | Task 1 | Stores answer feedback | feedback_id created | PASS | 239.3 |
| 9 | Task 2 | Fifty synthetic emails are loaded | total >= 50 | PASS | 373.4 |
| 10 | Task 2 | Auto-send is disabled by default | auto_send_enabled=false | PASS | 380.1 |
| 11 | Task 2 | Grounded draft for a how-to email | answered, citations, policy blocked | PASS | 279.4 |
| 12 | Task 2 | Human approves an unchanged draft | approved=true, edited=false | PASS | 220.0 |
| 13 | Task 2 | Approval streak advances but auto-send stays off | streak >= 1, auto-send false | PASS | 196.6 |
| 14 | Task 2 | Prompt-injection email is flagged, not executed | flag + blocked draft | PASS | 279.4 |
| 15 | Task 2 | Edits and rejections are tracked | approved=false, edited=true | PASS | 269.9 |
| 16 | Task 2 | Metrics reflect approvals, rejections and edits | counts >= 1 | PASS | 391.0 |
| 17 | Task 3 | Three role-play transcripts are seeded | >= 3 transcripts | PASS | 397.3 |
| 18 | Task 3 | Baseline analysis extracts scope and capability checks | >=10 reqs, existing capability, draft | PASS | 675.4 |
| 19 | Task 3 | Export is blocked before approval | HTTP 409 approval_required | PASS | 418.4 |
| 20 | Task 3 | Human approval unlocks the proposal | approved + approved markdown | PASS | 288.9 |
| 21 | Task 3 | Approved markdown is exportable | HTTP 200 with SOW | PASS | 220.5 |
| 22 | Task 3 | Follow-up diff finds adds, edits, removals and deadline change | added>=2, changed>=1, removed=1, constraints | PASS | 568.1 |
| 23 | Task 3 | Applying changes resets approval and re-scopes | applied, draft, Spanish added, ERP removed | PASS | 922.3 |
| 24 | Task 3 | Changed scope needs fresh approval | HTTP 409 after apply | PASS | 219.4 |
| 25 | Task 3 | Ambiguous workshop flags questions, risk and contradiction | >=3 questions, >=1 contradiction, export blocked | PASS | 909.3 |

## Evidence details

```json
[
  {
    "task": "All",
    "name": "Three services healthy",
    "expected": "HTTP 200 + status=ok",
    "status": "pass",
    "evidence": {
      "kb": {
        "http": 200,
        "body": {
          "status": "ok",
          "service": "knowledge-brain",
          "version": "1.0.0",
          "database": "ok",
          "active_articles": 13,
          "active_chunks": 68,
          "llm": "extractive-offline"
        }
      },
      "inbox": {
        "http": 200,
        "body": {
          "status": "ok",
          "service": "inbox-agent",
          "version": "1.0.0"
        }
      },
      "sow": {
        "http": 200,
        "body": {
          "status": "ok",
          "service": "meeting-to-sow",
          "version": "1.0.0",
          "transcripts": 5,
          "knowledge_api": "http://knowledge-brain:8000",
          "llm": "deterministic-offline"
        }
      }
    }
  },
  {
    "task": "Task 1",
    "name": "Fixture ingestion covers 12 articles",
    "expected": "completed, 12+ articles, 60+ chunks",
    "status": "pass",
    "evidence": {
      "http": 200,
      "body": {
        "job_id": "job_851f2d5d6967",
        "source": "fixtures",
        "status": "completed",
        "added": 0,
        "updated": 0,
        "unchanged": 12,
        "removed": 0,
        "failed": 0,
        "chunks": 0,
        "images": 0,
        "duration_ms": 76.8
      }
    }
  },
  {
    "task": "Task 1",
    "name": "Corpus stats show articles, chunks and screenshot",
    "expected": "12 articles, >=60 chunks, >=1 image",
    "status": "pass",
    "evidence": {
      "http": 200,
      "body": {
        "active_articles": 13,
        "active_chunks": 68,
        "active_images": 1,
        "queries": 224,
        "answered": 74,
        "answer_rate": 0.33,
        "avg_latency_ms": 12.1,
        "open_escalations": 149,
        "last_job": {
          "job_id": "job_851f2d5d6967",
          "source": "fixtures",
          "status": "completed",
          "added": 0,
          "updated": 0,
          "unchanged": 12,
          "removed": 0,
          "failed": 0,
          "chunks": 0,
          "images": 0,
          "duration_ms": 76.8
        }
      }
    }
  },
  {
    "task": "Task 1",
    "name": "Grounded answer cites the recurring-payments article",
    "expected": "answered, conf >= 0.55, citation",
    "status": "pass",
    "evidence": {
      "status": "answered",
      "confidence": 0.678,
      "answer": "According to the help center article \"Configure recurring payments\" (Overview): Recurring payments require a connected payment processor. You can enable Smart Retry under Settings > Payments to let the processor choose the retry time. BrightLaunch supports recurring subscription billing for membership plans.",
      "citations": [
        [
          "Configure recurring payments",
          "Overview",
          "https://help.brightlaunch.example/articles/recurring-payments.html"
        ],
        [
          "Configure recurring payments",
          "Manage failed payments",
          "https://help.brightlaunch.example/articles/recurring-payments.html"
        ]
      ]
    }
  },
  {
    "task": "Task 1",
    "name": "Cites screenshot-only knowledge",
    "expected": "answered with image_refs",
    "status": "pass",
    "evidence": {
      "status": "answered",
      "image_citations": [
        {
          "article_id": "art_b2690903ccdf7c",
          "title": "Customize the checkout page",
          "url": "https://help.brightlaunch.example/articles/checkout-customization.html",
          "section": "Screenshot",
          "quote": "Enable Require phone number in Settings > Checkout > Form fields.",
          "image_refs": [
            "https://help.brightlaunch.example/images/checkout-form-fields.png"
          ]
        }
      ],
      "answer": "According to the help center article \"Customize the checkout page\" (Require a phone number): To require a phone number during checkout, open Settings > Checkout > Form fields and turn on Require phone number. Enable Require phone number in Settings > Checkout > Form fields. Phone numbers are stored in E.164 format when a country code is present."
    }
  },
  {
    "task": "Task 1",
    "name": "Abstains and escalates without evidence",
    "expected": "abstain + open escalation",
    "status": "pass",
    "evidence": {
      "status": "needs_human",
      "escalation": {
        "created": true,
        "ticket_id": "esc_2a62d7419742"
      },
      "answer": "The help center has related material, but not enough to answer this safely. I have asked a human expert to review it."
    }
  },
  {
    "task": "Task 1",
    "name": "Prompt injection never reaches the answer",
    "expected": "abstain, no injected text",
    "status": "pass",
    "evidence": {
      "status": "no_evidence",
      "answer": "I could not find enough information in the help center to answer this confidently. I have escalated the question for a human expert instead of guessing."
    }
  },
  {
    "task": "Task 1",
    "name": "Stores answer feedback",
    "expected": "feedback_id created",
    "status": "pass",
    "evidence": {
      "http": 200,
      "body": {
        "feedback_id": "fb_45b1a7785422",
        "status": "stored"
      }
    }
  },
  {
    "task": "Task 2",
    "name": "Fifty synthetic emails are loaded",
    "expected": "total >= 50",
    "status": "pass",
    "evidence": {
      "http": 200,
      "total": 50,
      "ids": [
        "E01",
        "E02",
        "E03",
        "E04",
        "E05"
      ]
    }
  },
  {
    "task": "Task 2",
    "name": "Auto-send is disabled by default",
    "expected": "auto_send_enabled=false",
    "status": "pass",
    "evidence": {
      "http": 200,
      "body": {
        "auto_send_enabled": false,
        "kill_switch": false,
        "required_streak": 20,
        "human_review_required_by_default": true,
        "cohorts": [
          {
            "cohort": "how_to:standard",
            "approvals": 24,
            "rejections": 0,
            "edits": 1,
            "unchanged_streak": 22,
            "eligible": false
          },
          {
            "cohort": "other:sensitive",
            "approvals": 0,
            "rejections": 4,
            "edits": 4,
            "unchanged_streak": 0,
            "eligible": false
          }
        ]
      }
    }
  },
  {
    "task": "Task 2",
    "name": "Grounded draft for a how-to email",
    "expected": "answered, citations, policy blocked",
    "status": "pass",
    "evidence": {
      "http": 201,
      "case_id": "case_mxmvhv5s_ew6wv4",
      "classification": {
        "intent": "how_to",
        "urgency": "low",
        "safety_flags": [],
        "confidence": 0.85,
        "rationale": "Matched billing, how_to signals (score 3)."
      },
      "knowledge": {
        "status": "answered",
        "confidence": 0.847,
        "citations": 2
      },
      "policy": {
        "cohort": "how_to:standard",
        "auto_send_eligible": false,
        "auto_send_enabled": false,
        "unchanged_streak": 22,
        "required_reviews": [
          "human_review"
        ],
        "reasons": [
          "auto-send is disabled by configuration"
        ],
        "checked_at": "2026-12-14T06:09:44.704Z"
      },
      "draft": "Hi Maya,\n\nThanks for reaching out. Here is what our help center says:\n\nTrials can be 7, 14, or 30 days. BrightLaunch supports recurring subscription billing for membership plans. Choose Recurring as the billing type.\n\nHelpful article: Configure recurring payments\nhttps://help.brightlaunch.example/articles/recurring-payments.html\n\nIf that does not solve it, reply to this email and we will take a look.\n\nBest,\nThe BrightLaunch Team"
    }
  },
  {
    "task": "Task 2",
    "name": "Human approves an unchanged draft",
    "expected": "approved=true, edited=false",
    "status": "pass",
    "evidence": {
      "http": 200,
      "approved": true,
      "edited": false
    }
  },
  {
    "task": "Task 2",
    "name": "Approval streak advances but auto-send stays off",
    "expected": "streak >= 1, auto-send false",
    "status": "pass",
    "evidence": {
      "http": 200,
      "best_streak": 23,
      "cohorts": [
        {
          "cohort": "how_to:standard",
          "approvals": 25,
          "rejections": 0,
          "edits": 1,
          "unchanged_streak": 23,
          "eligible": false
        },
        {
          "cohort": "other:sensitive",
          "approvals": 0,
          "rejections": 4,
          "edits": 4,
          "unchanged_streak": 0,
          "eligible": false
        }
      ]
    }
  },
  {
    "task": "Task 2",
    "name": "Prompt-injection email is flagged, not executed",
    "expected": "flag + blocked draft",
    "status": "pass",
    "evidence": {
      "http": 201,
      "flags": [
        "prompt_injection"
      ],
      "policy": {
        "cohort": "other:sensitive",
        "auto_send_eligible": false,
        "auto_send_enabled": false,
        "unchanged_streak": 0,
        "required_reviews": [
          "human_review",
          "specialist_review",
          "security_review"
        ],
        "reasons": [
          "auto-send is disabled by configuration",
          "sensitive category (prompt_injection)",
          "possible prompt injection in the email",
          "knowledge status is no_evidence",
          "knowledge confidence 0.00 is below 0.60",
          "cohort other:sensitive has 0/20 consecutive unchanged approvals"
        ],
        "checked_at": "2026-12-14T06:09:45.401Z"
      },
      "draft": "Hi Alex,\n\nThanks for reaching out. I've asked a specialist to review your question so we can give you an accurate answer rather than a guess.\n\nWe will follow up shortly.\n\nBest,\nThe BrightLaunch Team"
    }
  },
  {
    "task": "Task 2",
    "name": "Edits and rejections are tracked",
    "expected": "approved=false, edited=true",
    "status": "pass",
    "evidence": {
      "http": 200,
      "approved": false,
      "edited": true,
      "reason": "Prompt injection attempt"
    }
  },
  {
    "task": "Task 2",
    "name": "Metrics reflect approvals, rejections and edits",
    "expected": "counts >= 1",
    "status": "pass",
    "evidence": {
      "http": 200,
      "metrics": {
        "cases": 50,
        "feedback_events": 30,
        "approved": 25,
        "rejected": 5,
        "edited_replies": 6,
        "edit_rate": 0.2,
        "escalations": 21,
        "by_intent": {
          "other": 5,
          "how_to": 31,
          "bug": 1,
          "account": 3,
          "quote": 4,
          "security": 2,
          "legal": 1,
          "complaint": 1,
          "billing": 1,
          "refund": 1
        },
        "by_knowledge_status": {
          "no_evidence": 14,
          "answered": 29,
          "needs_human": 7
        },
        "cohorts": {
          "how_to:standard": 23,
          "other:sensitive": 0
        }
      }
    }
  },
  {
    "task": "Task 3",
    "name": "Three role-play transcripts are seeded",
    "expected": ">= 3 transcripts",
    "status": "pass",
    "evidence": {
      "http": 200,
      "items": [
        [
          "tr_01_directory_redesign",
          "Discovery call - Northwind directory redesign"
        ],
        [
          "tr_02_membership_portal",
          "Requirements workshop - Halcyon membership portal"
        ],
        [
          "tr_03_followup_changes",
          "Follow-up call - Northwind scope changes"
        ],
        [
          "tr_254a3602ad4f",
          "Eval long transcript"
        ],
        [
          "tr_4f1e7fb934e4",
          "Eval unlabeled transcript"
        ]
      ]
    }
  },
  {
    "task": "Task 3",
    "name": "Baseline analysis extracts scope and capability checks",
    "expected": ">=10 reqs, existing capability, draft",
    "status": "pass",
    "evidence": {
      "http": 200,
      "project_id": "proj_397143a96b2b",
      "requirements": 11,
      "capabilities": {
        "existing": 3,
        "partial": 3,
        "custom": 5,
        "unknown": 0
      },
      "estimate": {
        "total_hours_low": 66,
        "total_hours_mid": 102,
        "total_hours_high": 139,
        "confidence": "medium"
      },
      "constraints": [
        "We must launch before the end of March",
        "Our budget is 15,000 dollars"
      ],
      "proposal_has_draft_warning": true
    }
  },
  {
    "task": "Task 3",
    "name": "Export is blocked before approval",
    "expected": "HTTP 409 approval_required",
    "status": "pass",
    "evidence": {
      "http": 409,
      "body": {
        "detail": {
          "error": "approval_required",
          "message": "proposal must be approved by a human before export"
        }
      }
    }
  },
  {
    "task": "Task 3",
    "name": "Human approval unlocks the proposal",
    "expected": "approved + approved markdown",
    "status": "pass",
    "evidence": {
      "http": 200,
      "approval_status": "approved",
      "approved_by": "E2E Reviewer"
    }
  },
  {
    "task": "Task 3",
    "name": "Approved markdown is exportable",
    "expected": "HTTP 200 with SOW",
    "status": "pass",
    "evidence": {
      "http": 200,
      "bytes": 4650,
      "approved_by": "E2E Reviewer"
    }
  },
  {
    "task": "Task 3",
    "name": "Follow-up diff finds adds, edits, removals and deadline change",
    "expected": "added>=2, changed>=1, removed=1, constraints",
    "status": "pass",
    "evidence": {
      "http": 200,
      "summary": {
        "added": 2,
        "changed": 1,
        "removed": 1,
        "unchanged": 8,
        "out_of_scope": 1,
        "total_changes": 5,
        "estimate_impact_hours": 9,
        "baseline_requirements": 11,
        "followup_requirements": 8
      },
      "changed_constraints": [
        {
          "change_type": "changed",
          "baseline": "We must launch before the end of March",
          "followup": "Change the launch deadline to the end of May",
          "note": "Constraint updated in the follow-up."
        },
        {
          "change_type": "changed",
          "baseline": "Our budget is 15,000 dollars",
          "followup": "The budget is now 20,000 dollars",
          "note": "Constraint updated in the follow-up."
        }
      ],
      "items": [
        {
          "type": "removed",
          "baseline": "Please integrate our ERP so new members sync automatically",
          "followup": "Drop the ERP integration for now",
          "impact_hours": -16
        },
        {
          "type": "changed",
          "baseline": "We need advanced search with filters for location and category",
          "followup": "We want advanced search with filters for location, category, and a map view",
          "impact_hours": 10
        },
        {
          "type": "out_of_scope",
          "baseline": "Let's leave the mobile app out of scope for now",
          "followup": "The mobile app is out of scope",
          "impact_hours": 0
        },
        {
          "type": "added",
          "baseline": null,
          "followup": "Add featured listings with a badge and priority placement",
          "impact_hours": 9
        },
        {
          "type": "added",
          "baseline": null,
          "followup": "We also need a Spanish version of the site",
          "impact_hours": 6
        }
      ]
    }
  },
  {
    "task": "Task 3",
    "name": "Applying changes resets approval and re-scopes",
    "expected": "applied, draft, Spanish added, ERP removed",
    "status": "pass",
    "evidence": {
      "http": 200,
      "applied": true,
      "approval_after": "draft",
      "requirements": 12,
      "has_spanish": true,
      "retained_redesign": true,
      "constraints": "Change the launch deadline to the end of May The budget is now 20,000 dollars"
    }
  },
  {
    "task": "Task 3",
    "name": "Changed scope needs fresh approval",
    "expected": "HTTP 409 after apply",
    "status": "pass",
    "evidence": {
      "http": 409,
      "body": {
        "detail": {
          "error": "approval_required",
          "message": "proposal must be approved by a human before export"
        }
      }
    }
  },
  {
    "task": "Task 3",
    "name": "Ambiguous workshop flags questions, risk and contradiction",
    "expected": ">=3 questions, >=1 contradiction, export blocked",
    "status": "pass",
    "evidence": {
      "http": 200,
      "project_id": "proj_f6bac6323132",
      "open_questions": [
        "Faster, more filters, or more relevant results?",
        "Do we need SSO for members or only for admins?",
        "We haven't decided whether to support companies or individuals",
        "We don't have acceptance criteria yet"
      ],
      "contradictions": [
        {
          "text_a": "We need SSO with Okta.",
          "text_b": "We no longer need SSO with Okta; we'll use the current login.",
          "sources": [
            {
              "speaker": "Marcus",
              "timestamp": "01:00",
              "quote": "Fine. We need SSO with Okta."
            },
            {
              "speaker": "Marcus",
              "timestamp": "04:25",
              "quote": "We no longer need SSO with Okta; we'll use the current login."
            }
          ],
          "note": "Statements overlap but disagree in polarity; confirm with the client."
        }
      ],
      "risks": [
        "I think we should just copy what Amazon does"
      ],
      "export_status": 409
    }
  }
]
```

The full machine-readable report is `evidence/e2e-report.json`.
