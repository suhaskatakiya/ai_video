# FrameTest AI — Approval Workflow

## 1. Purpose

The `approvals` module provides a database-backed human review gate between AI variation generation (Phase 4) and MP4 rendering/export (Phase 6).

## 2. Subscription Queue Limits

Enforced on the backend via PostgreSQL row-level locking (`SELECT ... FROM workspaces WHERE id = :id FOR UPDATE`) reading limits from `BillingService.get_plan_catalog()`:

| Workspace Plan | Maximum Queues | Excess Behavior |
| --- | --- | --- |
| `starter` | 1 approval queue | HTTP `402 quota_exceeded` |
| `agency` | 5 separate approval queues | HTTP `402 quota_exceeded` |

## 3. State Machine

```mermaid
stateDiagram-v2
    [*] --> pending_review: submit variation
    pending_review --> approved: OWNER/ADMIN + 6-point checklist (+ override if blocked)
    pending_review --> changes_requested: OWNER/ADMIN + mandatory feedback
    pending_review --> rejected: OWNER/ADMIN + mandatory reason
    changes_requested --> pending_review: OWNER/ADMIN/EDITOR resubmit
    changes_requested --> rejected: OWNER/ADMIN + mandatory reason
    approved --> [*]
    rejected --> [*]
```

Invalid or duplicate transitions return `409 Conflict` (`invalid_state_transition`). Every transition locks only the `approval_items` row via `with_for_update()` to avoid conflicting concurrent reviews.

## 4. Audit Trail & Non-Destructive Feedback

- Every comment is appended immutably to `review_comments` with `author_user_id`, optional `timestamp_seconds`, `comment_type` (`comment`, `change_request`, `rejection`, `override`, `submission`), and UTC `created_at`.
- Resubmitting an item after `changes_requested` increments `submission_count` and preserves **all** previous comments and state transitions in `approval_history_events`.
