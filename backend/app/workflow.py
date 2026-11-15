from datetime import datetime

from sqlalchemy.orm import Session

from app.models import Approval, Edition, utcnow
from app.templates_catalog import REQUIRED_CHANNELS


class WorkflowError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


DECISIONS = {
    "submit": "submitted",
    "approve": "approved",
    "request_changes": "changes_requested",
    "distribute": "distributed",
}


def transition(status: str, action: str, role: str, channels: set[str], comment: str) -> str:
    if action == "submit":
        if role not in {"editor", "art_director"}:
            raise WorkflowError("Editors submit an issue for review.", 403)
        if status not in {"draft", "changes_requested"}:
            raise WorkflowError("Only a draft, or an issue with requested changes, can be submitted.", 400)
        return "in_review"
    if action == "approve":
        if role != "publisher":
            raise WorkflowError("Only a publisher can sign off.", 403)
        if status != "in_review":
            raise WorkflowError("The issue needs to be in review before sign-off.", 400)
        return "approved"
    if action == "request_changes":
        if role not in {"publisher", "art_director"}:
            raise WorkflowError("Art direction or publishing can request changes.", 403)
        if status != "in_review":
            raise WorkflowError("Changes can be requested while the issue is in review.", 400)
        if not comment.strip():
            raise WorkflowError("Add a note describing the changes.", 400)
        return "changes_requested"
    if action == "distribute":
        if role != "publisher":
            raise WorkflowError("Only a publisher can mark an issue distributed.", 403)
        if status != "approved":
            raise WorkflowError("Sign-off is required before distribution.", 400)
        missing = sorted(REQUIRED_CHANNELS - channels)
        if missing:
            raise WorkflowError(
                "Generate these channels before distribution: " + ", ".join(missing) + ".",
                400,
            )
        return "distributed"
    raise WorkflowError("Unknown workflow action.", 400)


def apply_workflow(
    db: Session,
    edition: Edition,
    channels: set[str],
    action: str,
    role: str,
    reviewer: str,
    comment: str,
    when: datetime | None = None,
) -> None:
    reviewer = reviewer.strip()
    if not reviewer:
        raise WorkflowError("Reviewer name is required.", 400)
    if len(reviewer) > 120:
        raise WorkflowError("Reviewer name is too long.", 400)
    if len(comment) > 2000:
        raise WorkflowError("That note is too long.", 400)
    edition.status = transition(edition.status, action, role, channels, comment)
    db.add(
        Approval(
            edition_id=edition.id,
            reviewer=reviewer,
            role=role,
            decision=DECISIONS[action],
            comment=comment.strip(),
            created_at=when or utcnow(),
        )
    )
    db.flush()
