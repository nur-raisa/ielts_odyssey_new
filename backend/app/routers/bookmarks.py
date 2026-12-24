from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies.auth import get_current_user
from ..models import Bookmark, StudyResource, User, UserProgress
from ..schemas.content import BookmarkIn, ProgressIn
from ..services import activity
from ..services.serializers import resource_out

router = APIRouter(tags=["Bookmarks & Progress"])


@router.get("/bookmarks")
def list_bookmarks(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Bookmark).where(Bookmark.user_id == user.id).order_by(Bookmark.created_at.desc(),
                                                                                  Bookmark.id.desc())).unique()
    return [{"id": b.id, "created_at": b.created_at.isoformat(), "resource": resource_out(b.resource, b.id)}
            for b in rows]


@router.post("/bookmarks", status_code=201)
def add_bookmark(body: BookmarkIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    res = db.get(StudyResource, body.resource_id)
    if res is None:
        raise HTTPException(404, "Resource not found")
    existing = db.scalar(select(Bookmark).where(Bookmark.user_id == user.id, Bookmark.resource_id == res.id))
    if existing:
        raise HTTPException(409, "Already bookmarked")
    b = Bookmark(user_id=user.id, resource_id=res.id)
    db.add(b)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Already bookmarked")
    return {"id": b.id, "resource_id": res.id}


@router.delete("/bookmarks/{bookmark_id}", status_code=204)
def remove_bookmark(bookmark_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    b = db.get(Bookmark, bookmark_id)
    if b is None or b.user_id != user.id:       # other people's bookmarks look like they do not exist
        raise HTTPException(404, "Bookmark not found")
    db.delete(b)
    db.commit()


@router.post("/progress", status_code=201)
def record_progress(body: ProgressIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    res = db.get(StudyResource, body.resource_id)
    if res is None:
        raise HTTPException(404, "Resource not found")
    if body.activity == "Complete" and db.scalar(select(UserProgress.id).where(
            UserProgress.user_id == user.id, UserProgress.resource_id == res.id, UserProgress.activity == "Complete")):
        return {"message": "Already marked complete"}
    db.add(UserProgress(user_id=user.id, resource_id=res.id, activity=body.activity))
    verb = {"View": "Opened", "Download": "Downloaded", "Complete": "Completed"}[body.activity]
    activity.log(db, user.id, "resource_" + body.activity.lower(), f"{verb} resource '{res.title}'")
    db.commit()
    return {"message": "Recorded"}
