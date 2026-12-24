import math
from datetime import timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import IeltsPerformance, PlanTask, StudyPlan, User, UserProfile
from ..utils.bands import LEVEL_DEFAULT_BAND, MODULE_IDS, MODULES
from ..utils.timeutil import today_local
from . import activity

TEMPLATES = {
    "Listening": [
        ("Take a timed Listening practice test", "Sit one full 30-minute Listening test and record your raw score."),
        ("Form and note completion drills", "Complete two Section 1-2 completion sets; log every spelling error."),
        ("Review Listening mistakes", "Replay missed audio with the transcript and note the distractor in each."),
        ("Lecture note-taking practice", "Take structured notes on one Section 4 lecture, then check against the script."),
        ("Map and diagram labelling drills", "Do two labelling tasks and practise direction and position vocabulary."),
        ("Shadow a podcast for 15 minutes", "Listen and repeat a short extract to train attention to different accents."),
    ],
    "Reading": [
        ("Take a timed Reading test", "Sit one full 60-minute Reading test under exam conditions."),
        ("True/False/Not Given practice", "Answer 15 TFNG questions and justify each with a line reference."),
        ("Skim and scan three passages", "Find the main idea of three passages in under three minutes each."),
        ("Build an academic word list", "Collect 20 academic words from today's passages with example sentences."),
        ("Matching headings drill", "Complete two matching-headings tasks and review the paragraph signals."),
        ("Review Reading mistakes", "Categorise every wrong answer from your last test by question type."),
    ],
    "Writing": [
        ("Write a Task 1 report", "Write a 160-word report on a chart or graph in 20 minutes."),
        ("Draft a Task 2 essay", "Plan for five minutes, then write a 260-word essay in 40 minutes."),
        ("Revise linking devices", "Rewrite a previous essay using more varied cohesive devices."),
        ("Study a Band 8 model answer", "Annotate a model essay for structure, vocabulary and grammar range."),
        ("Complex sentence practice", "Write ten sentences using relative, conditional and concessive clauses."),
        ("Self-edit a past essay", "Mark and correct grammar and punctuation errors in one earlier essay."),
    ],
    "Speaking": [
        ("Record Part 1 answers", "Record answers to ten familiar-topic questions and listen back for fluency."),
        ("Practise a Part 2 cue card", "Speak for two minutes on a cue card after one minute of notes."),
        ("Part 3 discussion practice", "Answer six abstract questions with reasons and examples."),
        ("Pronunciation and intonation drill", "Practise word and sentence stress using minimal-pair exercises."),
        ("Idioms and collocations review", "Learn eight collocations and use each in a spoken sentence."),
        ("Mock speaking session", "Do a full 11-14 minute mock interview with a partner or recording."),
    ],
}


def current_bands(db: Session, user_id: int, profile: UserProfile | None) -> dict[str, float]:
    """Best estimate of the student's present level per module: latest recorded result, else profile, else a
    default derived from the previous overall band or preparation level."""
    latest = db.execute(select(IeltsPerformance).where(IeltsPerformance.user_id == user_id)
                        .order_by(IeltsPerformance.test_date.desc(), IeltsPerformance.id.desc()).limit(1)
                        ).scalar_one_or_none()
    fallback = 5.5
    if profile:
        if profile.previous_overall is not None:
            fallback = float(profile.previous_overall)
        elif profile.prep_level:
            fallback = LEVEL_DEFAULT_BAND[profile.prep_level]
    out = {}
    for m in MODULES:
        key = m.lower()
        if latest is not None:
            out[m] = float(getattr(latest, key))
        elif profile is not None and getattr(profile, f"{key}_band") is not None:
            out[m] = float(getattr(profile, f"{key}_band"))
        else:
            out[m] = fallback
    return out


def _allocate(per_week: int, weights: dict[str, float]) -> dict[str, int]:
    """Split per_week tasks across modules. Every module starts with 1 (when there is room); each remaining task
    goes to the module with the highest weight / (tasks_so_far + 1), so weaker modules receive more practice."""
    alloc = {m: (1 if per_week >= 4 else 0) for m in MODULES}
    for _ in range(per_week - sum(alloc.values())):
        best = max(MODULES, key=lambda m: weights[m] / (alloc[m] + 1))
        alloc[best] += 1
    return alloc


def generate_plan(db: Session, user: User, target=None, hours=None, test_date=None) -> StudyPlan:
    profile = db.get(UserProfile, user.id)
    target = Decimal(str(target)) if target is not None else (profile.target_band if profile else None)
    hours = Decimal(str(hours)) if hours is not None else (profile.daily_study_hours if profile else None)
    test_date = test_date or (profile.test_date if profile else None)
    if target is None:
        raise HTTPException(400, "Set your target band in My Profile before generating a plan")
    if hours is None:
        raise HTTPException(400, "Set your daily study hours in My Profile before generating a plan")
    today = today_local()
    if test_date is not None and test_date <= today:
        raise HTTPException(400, "Your IELTS test date is in the past. Update it in My Profile first")
    end = (test_date - timedelta(days=1)) if test_date else today + timedelta(days=83)
    end = max(end, today + timedelta(days=6))

    bands = current_bands(db, user.id, profile)
    gaps = {m: max(0.0, float(target) - bands[m]) for m in MODULES}
    weights = {m: gaps[m] + 0.5 for m in MODULES}          # +0.5 so strong modules are still maintained

    days = (end - today).days + 1
    weeks = min(math.ceil(days / 7), 26)                   # tasks are generated for up to 26 weeks
    per_week = max(3, min(10, round(float(hours) * 6 / 1.25)))
    per_week = max(2, min(per_week, 80 // weeks))

    for old in db.scalars(select(StudyPlan).where(StudyPlan.user_id == user.id, StudyPlan.status == "Active")):
        old.status = "Archived"
    db.flush()
    plan = StudyPlan(user_id=user.id, target_band=target, daily_study_hours=hours, start_date=today, end_date=end,
                     status="Active")
    db.add(plan)
    db.flush()

    counters = {m: 0 for m in MODULES}
    for w in range(weeks):
        alloc = _allocate(per_week, weights)
        # interleave modules so one week is varied rather than several same-module days in a row
        order = []
        buckets = {m: [m] * alloc[m] for m in MODULES}
        while any(buckets.values()):
            for m in MODULES:
                if buckets[m]:
                    order.append(buckets[m].pop())
        for k, m in enumerate(order):
            title, desc = TEMPLATES[m][counters[m] % len(TEMPLATES[m])]
            counters[m] += 1
            due = min(end, today + timedelta(days=7 * w + min(6, (k * 7) // max(1, len(order)))))
            gap_txt = (f"Current level about band {bands[m]:g}, target {float(target):g}."
                       if gaps[m] > 0 else f"Maintain your band {bands[m]:g} level.")
            db.add(PlanTask(plan_id=plan.id, module_id=MODULE_IDS[m], title=title,
                            description=f"{desc} {gap_txt}", due_date=due))
    activity.log(db, user.id, "plan_generated",
                 f"{user.name} generated a study plan targeting band {float(target):g}")
    db.flush()
    return plan
