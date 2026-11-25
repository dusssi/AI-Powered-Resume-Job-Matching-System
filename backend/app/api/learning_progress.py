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
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..data.learning_resources import CURATED_RESOURCES
from ..data.course_catalog import BY_KEY, PATHS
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
    resource = BY_KEY.get(body.resource_key) if body.resource_key else CURATED_RESOURCES.get(normalized)
    if resource and body.resource_key and normalized not in resource["skills"]:
        raise HTTPException(422, "The selected skill is not covered by this resource.")
    resource_key = body.resource_key or normalized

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
            LearningItem.resource_key == resource_key,
        )
    )

    if item is None:
        item = LearningItem(
            user_id=user.id,
            skill=body.skill,
            normalized_skill=normalized,
            resource_key=resource_key,
            resource_title=resource["title"],
            resource_provider=resource["provider"],
            resource_url=resource["url"],
            resource_type=resource["type"],
            status=status_value,
        )
        db.add(item)
    elif body.status is not None:
        item.status = status_value

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        item = db.scalar(select(LearningItem).where(
            LearningItem.user_id == user.id,
            LearningItem.normalized_skill == normalized,
            LearningItem.resource_key == resource_key,
        ))
        if item is None:
            raise
        if body.status is not None:
            item.status = body.status
            db.commit()
    db.refresh(item)

    return LearningItemOut.model_validate(item)


@router.post("/paths/{path_key}/save", response_model=LearningItemsOut)
def save_learning_path(path_key: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    path = next((p for p in PATHS if p["key"] == path_key), None)
    if path is None:
        raise HTTPException(404, "Learning path not found.")
    items = []
    for key in path["resource_keys"]:
        resource = BY_KEY[key]
        skill = resource["skills"][0]
        item = db.scalar(select(LearningItem).where(
            LearningItem.user_id == user.id, LearningItem.normalized_skill == skill,
            LearningItem.resource_key == key))
        if item is None:
            # A savepoint handles a concurrent save without discarding earlier steps.
            try:
                with db.begin_nested():
                    item = LearningItem(user_id=user.id, skill=skill, normalized_skill=skill,
                        resource_key=key, resource_title=resource["title"], resource_provider=resource["provider"],
                        resource_url=resource["url"], resource_type=resource["type"], status=LEARNING_SAVED)
                    db.add(item)
                    db.flush()
            except IntegrityError:
                item = db.scalar(select(LearningItem).where(
                    LearningItem.user_id == user.id, LearningItem.normalized_skill == skill,
                    LearningItem.resource_key == key))
                if item is None:
                    raise
        items.append(item)
    db.commit()
    return LearningItemsOut(user_id=user.id, item_count=len(items),
                            items=[LearningItemOut.model_validate(i) for i in items])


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
