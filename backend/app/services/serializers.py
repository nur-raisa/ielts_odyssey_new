from ..models import (Bookmark, MockTest, PlanTask, PracticeTest, StudyPlan, StudyResource, User, UserProfile,
                      IeltsPerformance)
from ..utils.bands import MODULE_NAMES, f
from ..utils.timeutil import hhmm


def user_out(u: User) -> dict:
    return {"id": u.id, "name": u.name, "email": u.email, "username": u.username, "role": u.role,
            "is_active": bool(u.is_active)}


def resource_out(r: StudyResource, bookmark_id=None, completed=False) -> dict:
    return {"id": r.id, "title": r.title, "module": r.module.name, "type": r.res_type, "url": r.url,
            "description": r.description, "bookmark_id": bookmark_id, "completed": completed}


def test_out(t: PracticeTest) -> dict:
    return {"id": t.id, "title": t.title, "module": t.module.name, "duration": t.duration_minutes, "url": t.url}


def profile_out(u: User, p: UserProfile | None) -> dict:
    out = {"id": u.id, "name": u.name, "email": u.email, "role": u.role, "username": u.username}
    if u.role == "student":
        p = p or UserProfile(user_id=u.id)
        out.update({
            "has_previous_ielts": bool(p.has_previous_ielts), "previous_overall": f(p.previous_overall),
            "listening_band": f(p.listening_band), "reading_band": f(p.reading_band),
            "writing_band": f(p.writing_band), "speaking_band": f(p.speaking_band),
            "target_band": f(p.target_band), "test_date": p.test_date.isoformat() if p.test_date else None,
            "prep_level": p.prep_level, "daily_study_hours": f(p.daily_study_hours)})
    return out


def perf_out(p: IeltsPerformance) -> dict:
    return {"id": p.id, "test_date": p.test_date.isoformat(), "attempt_type": p.attempt_type,
            "listening": f(p.listening), "reading": f(p.reading), "writing": f(p.writing),
            "speaking": f(p.speaking), "overall": f(p.overall), "remarks": p.remarks}


def task_out(t: PlanTask, plan_start) -> dict:
    return {"id": t.id, "title": t.title, "description": t.description, "module": MODULE_NAMES[t.module_id],
            "due_date": t.due_date.isoformat(), "done": bool(t.is_done),
            "week": max(0, (t.due_date - plan_start).days // 7) + 1}


def plan_out(p: StudyPlan, with_tasks=True) -> dict:
    done = sum(1 for t in p.tasks if t.is_done)
    out = {"id": p.id, "status": p.status, "target_band": f(p.target_band), "daily_study_hours": f(p.daily_study_hours),
           "start_date": p.start_date.isoformat(), "end_date": p.end_date.isoformat(),
           "tasks_total": len(p.tasks), "tasks_done": done}
    if with_tasks:
        out["tasks"] = [task_out(t, p.start_date) for t in p.tasks]
    return out


def mock_out(m: MockTest, booked: int, my_booking_id=None, bookings=None) -> dict:
    out = {"id": m.id, "date": m.test_date.isoformat(), "time": hhmm(m.start_time), "capacity": m.capacity,
           "booked": booked, "seats_left": max(0, m.capacity - booked), "my_booking_id": my_booking_id}
    if bookings is not None:
        out["bookings"] = bookings
    return out
