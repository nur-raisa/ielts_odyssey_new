from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies.auth import get_current_user, require_staff
from ..models import Bookmark, StudyResource, User, UserProgress
from ..schemas.content import ModuleName, ResType, ResourceIn
from ..services import activity
from ..services.serializers import resource_out
from ..utils.bands import MODULE_IDS

router = APIRouter(prefix="/resources", tags=["Study Resources"])


def _user_maps(db: Session, user_id: int):
    bms = dict(db.execute(select(Bookmark.resource_id, Bookmark.id).where(Bookmark.user_id == user_id)).all())
    done = set(db.scalars(select(UserProgress.resource_id).where(UserProgress.user_id == user_id,
                                                                 UserProgress.activity == "Complete")))
    return bms, done


@router.get("")
def list_resources(module: Optional[ModuleName] = None, type: Optional[ResType] = None, q: Optional[str] = None,
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(StudyResource).order_by(StudyResource.module_id, StudyResource.title)
    if module:
        stmt = stmt.where(StudyResource.module_id == MODULE_IDS[module])
    if type:
        stmt = stmt.where(StudyResource.res_type == type)
    if q and q.strip():
        term = q.strip()
        stmt = stmt.where(StudyResource.title.contains(term, autoescape=True)
                          | StudyResource.description.contains(term, autoescape=True))
    bms, done = _user_maps(db, user.id)
    return [resource_out(r, bms.get(r.id), r.id in done) for r in db.scalars(stmt).unique()]


@router.get("/{resource_id}")
def get_resource(resource_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = db.get(StudyResource, resource_id)
    if r is None:
        raise HTTPException(404, "Resource not found")
    bms, done = _user_maps(db, user.id)
    return resource_out(r, bms.get(r.id), r.id in done)


@router.post("", status_code=201)
def create_resource(body: ResourceIn, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    r = StudyResource(module_id=MODULE_IDS[body.module], title=body.title, res_type=body.type, url=body.url,
                      description=body.description, created_by=user.id)
    db.add(r)
    activity.log(db, user.id, "resource_created", f"{user.name} added resource '{body.title}' ({body.module})")
    db.commit()
    db.refresh(r)
    return resource_out(r)


@router.put("/{resource_id}")
def update_resource(resource_id: int, body: ResourceIn, user: User = Depends(require_staff),
                    db: Session = Depends(get_db)):
    r = db.get(StudyResource, resource_id)
    if r is None:
        raise HTTPException(404, "Resource not found")
    r.module_id, r.title, r.res_type, r.url, r.description = (MODULE_IDS[body.module], body.title, body.type,
                                                              body.url, body.description)
    activity.log(db, user.id, "resource_updated", f"{user.name} updated resource '{body.title}'")
    db.commit()
    db.refresh(r)
    return resource_out(r)


@router.delete("/{resource_id}", status_code=204)
def delete_resource(resource_id: int, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    r = db.get(StudyResource, resource_id)
    if r is None:
        raise HTTPException(404, "Resource not found")
    activity.log(db, user.id, "resource_deleted", f"{user.name} deleted resource '{r.title}'")
    db.delete(r)                  # bookmarks and progress rows are removed by ON DELETE CASCADE
    db.commit()
