"""Load demo data (matches the demo accounts shown on the login page).

    python -m app.scripts.seed
Safe to run once on an empty database; it refuses to run if users already exist.
"""
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import select, func

from ..database import SessionLocal
from ..models import (Bookmark, IeltsPerformance, MockTest, MockTestBooking, PracticeTest, StudyResource,
                      User, UserProfile, UserProgress, ActivityLog)
from ..services.plan import generate_plan
from ..utils.bands import MODULE_IDS, ielts_overall
from ..utils.security import hash_password
from ..utils.timeutil import today_local, now_local

D = Decimal
BASE = "https://example.com/ielts-odyssey"   # fictional placeholder links - replace with real material in Admin > Resources

USERS = [  # name, email, username, password, role, active
    ("Sara Ahmed", "student@demo.com", "student", "student123", "student", True),
    ("Mr. Rahman", "teacher@demo.com", "teacher", "teacher123", "teacher", True),
    ("Site Admin", "admin@demo.com", "admin", "admin123", "admin", True),
    ("Nabil Hasan", "nabil@demo.com", "nabil", "demo123", "student", True),
    ("Tania Islam", "tania@demo.com", "tania", "demo123", "student", False),
    ("Farhan Kabir", "farhan@demo.com", "farhan", "demo12345", "student", True),
    ("Mim Chowdhury", "mim@demo.com", "mim", "demo12345", "student", True),
    ("Rafi Sarker", "rafi@demo.com", "rafi", "demo12345", "student", True),
    ("Lamia Khan", "lamia@demo.com", "lamia", "demo12345", "student", True),
    ("Imran Hossain", "imran@demo.com", "imran", "demo12345", "student", True),
]
# email -> (previous?, prev overall, L,R,W,S, target, days to test, level, hours)
PROFILES = {
    "student@demo.com": (True, "6.0", "6.5", "6.0", "5.5", "5.5", "7.0", 75, "Intermediate", "2.0"),
    "nabil@demo.com": (False, None, None, None, None, None, "6.5", 50, "Intermediate", "1.5"),
    "tania@demo.com": (True, "6.5", "7.0", "6.5", "6.0", "6.0", "7.5", 90, "Upper-Intermediate", "2.5"),
    "farhan@demo.com": (False, None, None, None, None, None, "7.5", 110, "Advanced", "3.0"),
    "mim@demo.com": (True, "5.5", "5.5", "6.0", "5.0", "5.5", "6.5", 60, "Intermediate", "2.0"),
    "rafi@demo.com": (False, None, None, None, None, None, "6.0", 45, "Beginner", "1.0"),
    "lamia@demo.com": (True, "7.0", "7.5", "7.0", "6.5", "7.0", "8.0", 120, "Advanced", "2.5"),
    "imran@demo.com": (False, None, None, None, None, None, "6.5", 80, "Upper-Intermediate", "2.0"),
}
RESOURCES = [  # module, type, title, description
    ("Listening", "Video", "Listening Section Strategies", "Overview of the four Listening sections and how to approach each."),
    ("Reading", "Notes", "Skimming and Scanning Notes", "Concise notes on skimming for gist and scanning for detail."),
    ("Writing", "Study material", "Task 2 Essay Structure", "Paragraph-by-paragraph essay structure with sample outlines."),
    ("Speaking", "Practice", "Part 2 Cue Card Practice", "Twenty cue cards with prompts for one-minute preparation."),
    ("Listening", "Practice", "Map Labelling Drills", "Graded map and diagram labelling exercises with answers."),
    ("Listening", "Notes", "Spelling and Number Traps", "Common spelling, number and date mistakes in Listening."),
    ("Listening", "Video", "Section 4 Lecture Note-Taking", "How to follow an academic lecture and capture key points."),
    ("Listening", "Study material", "Form Completion Workbook", "Sections 1 and 2 form and note completion with answer key."),
    ("Listening", "Practice", "Multiple Choice Distractors", "Practice spotting distractors in multiple-choice questions."),
    ("Reading", "Video", "True/False/Not Given Masterclass", "Step-by-step method for TFNG questions."),
    ("Reading", "Practice", "Matching Headings Drills", "Ten passages of matching-headings practice with explanations."),
    ("Reading", "Study material", "Academic Vocabulary List", "Five hundred high-frequency academic words with examples."),
    ("Reading", "Notes", "Summary Completion Tips", "Rules for word limits and grammar fit in summary completion."),
    ("Reading", "Practice", "Full Reading Passage Set A", "Three timed academic passages in exam format."),
    ("Writing", "Video", "Task 1 Line Graph Walkthrough", "How to describe trends and make comparisons in Task 1."),
    ("Writing", "Notes", "Linking Devices Cheat Sheet", "Cohesive devices grouped by function with example sentences."),
    ("Writing", "Practice", "Task 1 Process Diagrams", "Process and map descriptions with model answers."),
    ("Writing", "Study material", "Band 8 Essay Collection", "Twelve annotated band 8 Task 2 essays."),
    ("Writing", "Video", "Opinion Essay Planning", "Planning a balanced opinion essay in five minutes."),
    ("Speaking", "Video", "Fluency and Coherence Basics", "Strategies to speak at length without long pauses."),
    ("Speaking", "Notes", "Idioms and Collocations", "Natural collocations for common IELTS speaking topics."),
    ("Speaking", "Study material", "Part 3 Question Bank", "One hundred abstract discussion questions with sample answers."),
    ("Speaking", "Practice", "Pronunciation Minimal Pairs", "Drills on commonly confused sounds."),
    ("Speaking", "Video", "Mock Interview Example", "A full 14-minute mock speaking test with commentary."),
]
TESTS = [("Listening", "Listening Practice Test 1", 30), ("Reading", "Academic Reading Test 1", 60),
         ("Writing", "Writing Task 1 and 2 Set A", 60), ("Speaking", "Speaking Mock Questions", 15),
         ("Listening", "Listening Practice Test 2", 30), ("Reading", "Academic Reading Test 2", 60),
         ("Writing", "Writing Task 2 Essay Set B", 40), ("Speaking", "Speaking Part 2 and 3 Set", 15)]
# email -> list of (days ago, L, R, W, S, remarks)
RESULTS = {
    "student@demo.com": [(70, "6.0", "5.5", "5.0", "5.0", "First mock - writing needs work"), (35, "6.5", "6.0", "5.5", "5.5", "Better timing"), (7, "7.0", "6.5", "6.0", "6.0", "Strong listening")],
    "nabil@demo.com": [(40, "5.5", "6.5", "5.0", "5.0", None), (10, "6.0", "7.0", "5.5", "5.5", "Reading is a strength")],
    "tania@demo.com": [(30, "7.5", "7.0", "6.5", "6.5", None)],
    "farhan@demo.com": [(55, "7.0", "7.5", "6.5", "7.0", None), (20, "7.5", "7.5", "7.0", "7.0", "Close to target")],
    "mim@demo.com": [(25, "5.5", "6.0", "5.0", "5.5", None), (5, "6.0", "6.0", "5.5", "6.0", "Speaking improving")],
    "rafi@demo.com": [(15, "5.0", "5.5", "4.5", "5.0", "Needs more vocabulary")],
    "lamia@demo.com": [(60, "7.5", "8.0", "7.0", "7.0", None), (30, "8.0", "8.0", "7.0", "7.5", None), (8, "8.0", "8.5", "7.5", "7.5", "Excellent")],
    "imran@demo.com": [(12, "6.5", "6.0", "6.0", "6.5", None)],
}


def main():
    db = SessionLocal()
    try:
        if db.scalar(select(func.count()).select_from(User)):
            print("Users already exist - seeding skipped. Run `python -m app.scripts.init_db` first to start fresh.")
            return
        today, now = today_local(), now_local()
        users = {}
        for name, email, uname, pw, role, active in USERS:
            u = User(name=name, email=email, username=uname, password_hash=hash_password(pw), role=role, is_active=active)
            if role == "student":
                p = PROFILES.get(email)
                u.profile = UserProfile() if not p else UserProfile(
                    has_previous_ielts=p[0], previous_overall=D(p[1]) if p[1] else None,
                    listening_band=D(p[2]) if p[2] else None, reading_band=D(p[3]) if p[3] else None,
                    writing_band=D(p[4]) if p[4] else None, speaking_band=D(p[5]) if p[5] else None,
                    target_band=D(p[6]), test_date=today + timedelta(days=p[7]), prep_level=p[8], daily_study_hours=D(p[9]))
            db.add(u)
            users[email] = u
        db.flush()
        teacher = users["teacher@demo.com"]

        res = []
        for i, (m, t, title, desc) in enumerate(RESOURCES, 1):
            r = StudyResource(module_id=MODULE_IDS[m], res_type=t, title=title, description=desc,
                              url=f"{BASE}/{m.lower()}/{i}", created_by=teacher.id)
            db.add(r)
            res.append(r)
        for m, title, dur in TESTS:
            db.add(PracticeTest(module_id=MODULE_IDS[m], title=title, duration_minutes=dur,
                                url=f"{BASE}/tests/{title.lower().replace(' ', '-')}", created_by=teacher.id))
        db.flush()

        for email, rows in RESULTS.items():
            for ago, l, r_, w, s, remark in rows:
                db.add(IeltsPerformance(user_id=users[email].id, test_date=today - timedelta(days=ago), attempt_type="Mock",
                                        listening=D(l), reading=D(r_), writing=D(w), speaking=D(s),
                                        overall=ielts_overall(l, r_, w, s), remarks=remark))

        # mock test sessions: one past, the rest upcoming (relative to today so the demo always has bookable slots)
        slots = [(-6, time(10, 0), 1), (1, time(10, 0), 1), (1, time(14, 0), 1), (3, time(11, 0), 3),
                 (5, time(9, 30), 2), (8, time(10, 0), 5), (10, time(15, 0), 2), (14, time(11, 0), 4)]
        mocks = []
        for days, t, cap in slots:
            m = MockTest(test_date=today + timedelta(days=days), start_time=t, capacity=cap, created_by=teacher.id)
            db.add(m)
            mocks.append(m)
        db.flush()
        sara, nabil = users["student@demo.com"], users["nabil@demo.com"]
        db.add(MockTestBooking(mock_test_id=mocks[0].id, user_id=sara.id, status="Confirmed",
                               booked_at=now - timedelta(days=12)))
        db.add(MockTestBooking(mock_test_id=mocks[2].id, user_id=nabil.id, status="Confirmed"))
        db.add(MockTestBooking(mock_test_id=mocks[3].id, user_id=nabil.id, status="Cancelled",
                               cancelled_at=now - timedelta(days=1)))

        for r in (res[0], res[2]):
            db.add(Bookmark(user_id=sara.id, resource_id=r.id))
        for r, act in ((res[0], "View"), (res[1], "View"), (res[4], "Complete"), (res[2], "View")):
            db.add(UserProgress(user_id=sara.id, resource_id=r.id, activity=act))
        db.flush()

        for email in ("student@demo.com", "nabil@demo.com", "farhan@demo.com"):
            generate_plan(db, users[email])
        db.flush()
        # Sara has already completed the first few tasks of her plan
        from ..models import StudyPlan
        plan = db.scalar(select(StudyPlan).where(StudyPlan.user_id == sara.id, StudyPlan.status == "Active"))
        for t in plan.tasks[:4]:
            t.is_done, t.completed_at = True, now - timedelta(days=1)
        db.add(ActivityLog(user_id=sara.id, action="performance_added",
                           message="Sara Ahmed recorded a mock result (overall 6.5)", created_at=now - timedelta(days=7)))
        db.commit()
        print(f"Seeded {len(USERS)} users, {len(RESOURCES)} resources, {len(TESTS)} practice tests, {len(slots)} mock sessions.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
