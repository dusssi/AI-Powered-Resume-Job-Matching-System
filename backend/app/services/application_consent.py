"""Small state transition helper for application profile sharing consent."""

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from ..models.application import Application, ApplicationProfileConsentEvent


def set_profile_sharing_consent(
    db: Session,
    application: Application,
    *,
    candidate_user_id: int,
    enabled: bool,
) -> None:
    """Persist only real consent changes and retain their audit events."""
    if application.profile_sharing_enabled == enabled:
        return

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    application.profile_sharing_enabled = enabled
    application.profile_sharing_updated_at = now
    db.add(
        ApplicationProfileConsentEvent(
            application_id=application.id,
            candidate_user_id=candidate_user_id,
            job_posting_id=application.job_posting_id,
            enabled=enabled,
            created_at=now,
        )
    )
