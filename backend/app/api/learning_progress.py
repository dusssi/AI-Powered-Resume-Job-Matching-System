"""Candidate learning-progress API (FR-11).

A candidate can save a curated learning resource against a
skill gap and track an honest lifecycle status
(``saved`` -> ``planned`` -> ``started`` -> ``completed``).

Integrity rules
---------------
* Only resources that exist in the project's curated,
  first-party catalogue (``data.learning_resources``) can be
  saved. The catalogue is the single source of truth for a
  resource's title, provider, URL and type, so a client can
  never persist an invented course, price or link.
* Status transitions are explicit; nothing is ever marked
  completed automatically, so no progress is fabricated.
"""

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..data.learning_resources import CURATED_RESOURCES
from ..database.connection import get_db
from ..models.learning import (
    LEARNING_SAVED,
    LearningItem,
)
from ..models.user import User
from ..schemas.learning import (
    LearningItemIn,
    LearningItemOut,
    LearningItemsOut,
    LearningStatusUpdate,
)
from ..services.auth import (
    get_current_user,
    require_candidate,
)
from ..utils.text import normalize_skill_name


router = APIRouter(
    prefix="/learning",
    tags=["Learning Progress"],
    dependencies=[Depends(require_candidate)],
)


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


def _owned_item_or_404(
    db: Session, user_id: int, item_id: int
) -> LearningItem:
    item = db.scalar(
        select(LearningItem).where(
            LearningItem.id == item_id,
            LearningItem.user_id == user_id,
        )
    )

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Saved resource not found.",
        )

    return item


@router.get("/items", response_model=LearningItemsOut)
def list_learning_items(
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _no_store(response)

    items = db.scalars(
        select(LearningItem)
        .where(LearningItem.user_id == user.id)
        .order_by(LearningItem.updated_at.desc())
    ).all()

    return LearningItemsOut(
        user_id=user.id,
        item_count=len(items),
        items=[
            LearningItemOut.model_validate(item)
            for item in items
        ],
    )


@router.post(
    "/items",
    response_model=LearningItemOut,
    status_code=status.HTTP_201_CREATED,
)
def save_learning_item(
    body: LearningItemIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    normalized = normalize_skill_name(body.skill)
    resource = CURATED_RESOURCES.get(normalized)

    if resource is None:
        raise HTTPException(
            status_code=404,
            detail=(
                "No curated learning resource is available "
                "for this skill, so it cannot be saved."
            ),
        )

    status_value = body.status or LEARNING_SAVED

    item = db.scalar(
        select(LearningItem).where(
            LearningItem.user_id == user.id,
            LearningItem.normalized_skill == normalized,
        )
    )

    if item is None:
        item = LearningItem(
            user_id=user.id,
            skill=body.skill,
            normalized_skill=normalized,
            resource_key=normalized,
            resource_title=resource["title"],
            resource_provider=resource["provider"],
            resource_url=resource["url"],
            resource_type=resource["type"],
            status=status_value,
        )
        db.add(item)
    else:
        item.status = status_value

    db.commit()
    db.refresh(item)

    return LearningItemOut.model_validate(item)


@router.patch(
    "/items/{item_id}", response_model=LearningItemOut
)
def update_learning_item(
    item_id: int,
    body: LearningStatusUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = _owned_item_or_404(db, user.id, item_id)

    item.status = body.status

    db.commit()
    db.refresh(item)

    return LearningItemOut.model_validate(item)


@router.delete(
    "/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_learning_item(
    item_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = _owned_item_or_404(db, user.id, item_id)

    db.delete(item)
    db.commit()

    return None
