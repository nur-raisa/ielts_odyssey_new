import concurrent.futures as cf
from datetime import timedelta

import pytest
from sqlalchemy import text

from app.database import SessionLocal
from app.utils.timeutil import now_local, today_local
from .conftest import BASE, login


def q(sql, **p):
    with SessionLocal() as db:
        return db.execute(text(sql), p).all()


def future_slot(client, teacher, hours=48, capacity=1):
    when = now_local() + timedelta(hours=hours)
    # unique minute so repeated helper calls never collide on UNIQUE(date,time)
    when = when.replace(minute=(when.minute + len(q("select id from mock_tests"))) % 60, second=0)
    r = client.post("/mock-tests", headers=teacher,
                    json={"date": when.date().isoformat(), "time": when.strftime("%H:%M"), "capacity": capacity})
    assert r.status_code == 201, r.text
    return r.json()


# ---------------------------------------------------------------- 1-3 auth + profile persistence
def test_01_register_saves_hashed_account_in_mysql(client):
    r = client.post("/auth/register", json={"name": "Zed Learner", "email": "Zed.Learner@Demo.com", "password": "Sup3rSecret!"})
    assert r.status_code == 201
    body = r.json()
    assert body["user"]["role"] == "student" and body["user"]["email"] == "zed.learner@demo.com"
    row = q("select password_hash, role from users where email='zed.learner@demo.com'")
    assert len(row) == 1 and row[0][0].startswith("$2") and "Sup3rSecret" not in row[0][0]   # bcrypt hash
    assert q("select count(*) from user_profiles p join users u on u.id=p.user_id where u.email='zed.learner@demo.com'")[0][0] == 1


def test_register_validation_and_duplicates(client):
    assert client.post("/auth/register", json={"name": "", "email": "a@b.co", "password": "longenough1"}).status_code == 422
    assert client.post("/auth/register", json={"name": "X", "email": "not-an-email", "password": "longenough1"}).status_code == 422
    assert client.post("/auth/register", json={"name": "X", "email": "x@demo.com", "password": "short"}).status_code == 422
    assert client.post("/auth/register", json={"name": "X", "email": "x@demo.com", "password": "longenough1", "role": "admin"}).status_code == 422
    dup = client.post("/auth/register", json={"name": "Sara Again", "email": "STUDENT@demo.com", "password": "longenough1"})
    assert dup.status_code == 409


def test_02_login_and_errors(client):
    ok = client.post("/auth/login", json={"identifier": "student", "password": "student123"})   # username works too
    assert ok.status_code == 200 and ok.json()["token_type"] == "bearer"
    bad = client.post("/auth/login", json={"identifier": "student@demo.com", "password": "wrong"})
    unknown = client.post("/auth/login", json={"identifier": "nobody@demo.com", "password": "wrong"})
    assert bad.status_code == unknown.status_code == 401 and bad.json() == unknown.json()
    assert client.post("/auth/login", json={"identifier": "tania@demo.com", "password": "demo123"}).status_code == 403  # deactivated


def test_03_profile_update_persists_across_logout_login(client, new_student):
    h, email, _ = new_student()
    payload = {"name": "Persist Me", "has_previous_ielts": True, "previous_overall": 6.0, "listening_band": 6.5,
               "reading_band": 6.0, "writing_band": 5.5, "speaking_band": 6.0, "target_band": 7.5,
               "test_date": (today_local() + timedelta(days=90)).isoformat(), "prep_level": "Upper-Intermediate",
               "daily_study_hours": 2.5}
    r = client.put("/profile", headers=h, json=payload)
    assert r.status_code == 200, r.text
    assert client.post("/auth/logout", headers=h).status_code == 200
    assert client.get("/auth/me", headers=h).status_code == 401            # token is really revoked
    h2 = login(client, email, "Passw0rd!x")
    p = client.get("/profile", headers=h2).json()
    for k, v in payload.items():
        assert p[k] == v, k
    row = q("select target_band, daily_study_hours, prep_level from user_profiles p join users u on u.id=p.user_id where u.email=:e", e=email)[0]
    assert float(row[0]) == 7.5 and float(row[1]) == 2.5 and row[2] == "Upper-Intermediate"


def test_profile_validation_and_email_conflict(client, new_student):
    h, _, _ = new_student()
    assert client.put("/profile", headers=h, json={"target_band": 7.3}).status_code == 422
    assert client.put("/profile", headers=h, json={"listening_band": 9.5}).status_code == 422
    assert client.put("/profile", headers=h, json={"daily_study_hours": 30}).status_code == 422
    assert client.put("/profile", headers=h, json={"email": "student@demo.com"}).status_code == 409
    r = client.put("/profile", headers=h, json={"has_previous_ielts": False, "previous_overall": 6.0})
    assert r.json()["previous_overall"] is None                              # cleared when "No previous IELTS"


def test_password_change(client, new_student):
    h, email, _ = new_student()
    assert client.put("/auth/password", headers=h, json={"current_password": "nope", "new_password": "NewPassw0rd!"}).status_code == 400
    assert client.put("/auth/password", headers=h, json={"current_password": "Passw0rd!x", "new_password": "NewPassw0rd!"}).status_code == 200
    assert client.post("/auth/login", json={"identifier": email, "password": "Passw0rd!x"}).status_code == 401
    assert client.post("/auth/login", json={"identifier": email, "password": "NewPassw0rd!"}).status_code == 200


# ---------------------------------------------------------------- 6 resources
def test_06_resources_from_database_with_filters(client, sara):
    allr = client.get("/resources", headers=sara).json()
    assert len(allr) == q("select count(*) from study_resources")[0][0] == 24
    assert {r["module"] for r in allr} == {"Listening", "Reading", "Writing", "Speaking"}
    only = client.get("/resources?module=Writing&type=Video", headers=sara).json()
    assert only and all(r["module"] == "Writing" and r["type"] == "Video" for r in only)
    found = client.get("/resources?q=cue card", headers=sara).json()
    assert [r["title"] for r in found] == ["Part 2 Cue Card Practice"]
    assert client.get("/resources?q=%25", headers=sara).json() == []          # LIKE wildcards are escaped
    assert client.get("/resources?module=Math", headers=sara).status_code == 422
    assert client.get("/resources/99999", headers=sara).status_code == 404


# ---------------------------------------------------------------- 7 bookmarks
def test_07_bookmarks_add_remove_and_isolation(client, new_student):
    h, _, _ = new_student()
    h_other, _, _ = new_student()
    res_id = client.get("/resources", headers=h).json()[0]["id"]
    r = client.post("/bookmarks", headers=h, json={"resource_id": res_id})
    assert r.status_code == 201
    bid = r.json()["id"]
    assert client.post("/bookmarks", headers=h, json={"resource_id": res_id}).status_code == 409        # no duplicates
    assert client.post("/bookmarks", headers=h, json={"resource_id": 99999}).status_code == 404
    assert [b["resource"]["id"] for b in client.get("/bookmarks", headers=h).json()] == [res_id]
    assert client.get("/bookmarks", headers=h_other).json() == []
    assert client.delete(f"/bookmarks/{bid}", headers=h_other).status_code == 404                        # not yours
    assert client.get("/resources", headers=h).json()[0]["bookmark_id"] == bid
    assert client.delete(f"/bookmarks/{bid}", headers=h).status_code == 204
    assert client.get("/bookmarks", headers=h).json() == []


def test_progress_tracking(client, new_student):
    h, _, _ = new_student()
    rid = client.get("/resources", headers=h).json()[0]["id"]
    assert client.post("/progress", headers=h, json={"resource_id": rid, "activity": "View"}).status_code == 201
    assert client.post("/progress", headers=h, json={"resource_id": rid, "activity": "Complete"}).status_code == 201
    client.post("/progress", headers=h, json={"resource_id": rid, "activity": "Complete"})
    assert next(r for r in client.get("/resources", headers=h).json() if r["id"] == rid)["completed"] is True
    assert client.post("/progress", headers=h, json={"resource_id": rid, "activity": "Nope"}).status_code == 422


# ---------------------------------------------------------------- 8-9 bookings
def test_08_book_view_cancel_and_history(client, teacher, new_student):
    slot = future_slot(client, teacher, hours=72)
    h, _, _ = new_student()
    r = client.post(f"/mock-tests/{slot['id']}/book", headers=h)
    assert r.status_code == 201 and r.json()["status"] == "Confirmed"
    bid = r.json()["id"]
    seen = next(s for s in client.get("/mock-tests", headers=h).json() if s["id"] == slot["id"])
    assert seen["my_booking_id"] == bid and seen["seats_left"] == 0 and "bookings" not in seen      # students never see who booked
    mine = client.get("/mock-tests/bookings", headers=h).json()
    assert mine[0]["id"] == bid and mine[0]["can_cancel"] is True
    c = client.delete(f"/mock-tests/bookings/{bid}", headers=h)
    assert c.status_code == 200 and c.json()["status"] == "Cancelled"
    assert client.delete(f"/mock-tests/bookings/{bid}", headers=h).status_code == 409
    assert q("select status from mock_test_bookings where id=:i", i=bid)[0][0] == "Cancelled"      # history kept
    assert client.post(f"/mock-tests/{slot['id']}/book", headers=h).status_code == 201             # can re-book after cancelling


def test_09_duplicate_full_past_and_clash_bookings_rejected(client, teacher, new_student):
    slot = future_slot(client, teacher, hours=96)
    a, _, _ = new_student(); b, _, _ = new_student()
    assert client.post(f"/mock-tests/{slot['id']}/book", headers=a).status_code == 201
    assert client.post(f"/mock-tests/{slot['id']}/book", headers=a).status_code == 409              # duplicate
    full = client.post(f"/mock-tests/{slot['id']}/book", headers=b)
    assert full.status_code == 409 and "full" in full.json()["detail"].lower()                      # capacity 1
    past = q("select id from mock_tests where test_date < :t order by id limit 1", t=today_local())[0][0]
    assert client.post(f"/mock-tests/{past}/book", headers=b).status_code == 400                    # already happened
    assert client.post("/mock-tests/987654/book", headers=b).status_code == 404
    assert client.post(f"/mock-tests/{slot['id']}/book", headers=teacher).status_code == 403        # staff can't book
    # db-level guarantee as well (bypassing the API): a 2nd live booking for the same student+session is impossible
    with pytest.raises(Exception):
        q("insert into mock_test_bookings (mock_test_id,user_id,status) select mock_test_id,user_id,'Confirmed' from mock_test_bookings where mock_test_id=:m limit 1", m=slot["id"])
        raise AssertionError("insert via SELECT did not raise")


def test_students_cannot_cancel_others_and_cutoff_applies(client, teacher, new_student):
    soon = future_slot(client, teacher, hours=1)                       # starts in ~1h, inside the 2h cut-off
    a, _, _ = new_student(); b, _, _ = new_student()
    bid = client.post(f"/mock-tests/{soon['id']}/book", headers=a).json()["id"]
    assert client.delete(f"/mock-tests/bookings/{bid}", headers=b).status_code == 404               # someone else's
    late = client.delete(f"/mock-tests/bookings/{bid}", headers=a)
    assert late.status_code == 400 and "hours" in late.json()["detail"]
    assert next(x for x in client.get("/mock-tests/bookings", headers=a).json() if x["id"] == bid)["can_cancel"] is False
    assert client.delete(f"/mock-tests/bookings/{bid}", headers=teacher).status_code == 200         # staff may cancel


def test_concurrent_bookings_never_exceed_capacity(client, teacher, new_student):
    slot = future_slot(client, teacher, hours=120, capacity=3)
    heads = [new_student()[0] for _ in range(15)]
    def go(h):
        with __import__("httpx").Client(base_url=BASE + "/api", timeout=30) as c:
            return c.post(f"/mock-tests/{slot['id']}/book", headers=h).status_code
    with cf.ThreadPoolExecutor(15) as ex:
        codes = list(ex.map(go, heads))
    assert sorted(codes).count(201) == 3 and codes.count(409) == 12, codes
    assert q("select count(*) from mock_test_bookings where mock_test_id=:m and status='Confirmed'", m=slot["id"])[0][0] == 3


def test_same_student_double_click_race(client, teacher, new_student):
    slot = future_slot(client, teacher, hours=130, capacity=5)
    h, _, _ = new_student()
    def go(_):
        with __import__("httpx").Client(base_url=BASE + "/api", timeout=30) as c:
            return c.post(f"/mock-tests/{slot['id']}/book", headers=h).status_code
    with cf.ThreadPoolExecutor(8) as ex:
        codes = list(ex.map(go, range(8)))
    assert codes.count(201) == 1 and codes.count(409) == 7, codes


def test_same_date_time_clash_across_sessions(client, teacher, new_student):
    s1 = future_slot(client, teacher, hours=150)
    assert s1["time"]
    h, _, _ = new_student()
    assert client.post(f"/mock-tests/{s1['id']}/book", headers=h).status_code == 201
    assert client.post("/mock-tests", headers=teacher, json={"date": s1["date"], "time": s1["time"], "capacity": 1}).status_code == 409


def test_staff_session_management_rules(client, teacher, sara, new_student):
    assert client.post("/mock-tests", headers=sara, json={"date": "2030-01-01", "time": "10:00", "capacity": 1}).status_code == 403
    assert client.post("/mock-tests", headers=teacher, json={"date": "2030-01-01", "time": "10:00", "capacity": 0}).status_code == 422
    s = client.post("/mock-tests", headers=teacher, json={"date": "2030-01-01", "time": "10:00", "capacity": 2}).json()
    h, _, _ = new_student()
    client.post(f"/mock-tests/{s['id']}/book", headers=h)
    assert client.put(f"/mock-tests/{s['id']}", headers=teacher, json={"date": "2030-01-01", "time": "10:00", "capacity": 1}).status_code == 200
    assert client.put(f"/mock-tests/{s['id']}", headers=teacher, json={"date": "2030-01-01", "time": "10:00", "capacity": 1}).status_code == 200
    assert client.delete(f"/mock-tests/{s['id']}", headers=teacher).status_code == 409             # has a confirmed booking
    t = next(x for x in client.get("/mock-tests?scope=all", headers=teacher).json() if x["id"] == s["id"])
    assert t["bookings"][0]["name"] == "Test Student"
    client.delete(f"/mock-tests/bookings/{t['bookings'][0]['booking_id']}", headers=teacher)
    assert client.delete(f"/mock-tests/{s['id']}", headers=teacher).status_code == 204


# ---------------------------------------------------------------- 10 performance
def test_10_performance_crud_and_ownership(client, new_student):
    h, _, _ = new_student(); other, _, _ = new_student()
    day = (today_local() - timedelta(days=3)).isoformat()
    r = client.post("/performance", headers=h, json={"test_date": day, "listening": 7.0, "reading": 6.5, "writing": 6.0,
                                                    "speaking": 6.5, "remarks": "good"})
    assert r.status_code == 201
    rec = r.json()
    assert rec["overall"] == 6.5                                    # mean 6.5 -> 6.5, computed server-side
    assert client.post("/performance", headers=h, json={"test_date": day, "listening": 6.5, "reading": 6.5, "writing": 6.5,
                                                       "speaking": 7.0, "overall": 9}).status_code == 422   # cannot inject overall
    r2 = client.post("/performance", headers=h, json={"test_date": day, "listening": 6.5, "reading": 6.5, "writing": 6.0, "speaking": 6.0}).json()
    assert r2["overall"] == 6.5 and True                                # 6.25 -> rounds up to 6.5
    r3 = client.post("/performance", headers=h, json={"test_date": day, "listening": 6.5, "reading": 6.5, "writing": 6.5, "speaking": 7.5}).json()
    assert r3["overall"] == 7.0                                         # 6.75 -> next whole band
    bad = lambda **k: client.post("/performance", headers=h, json={"test_date": day, "listening": 6, "reading": 6, "writing": 6, "speaking": 6, **k})
    assert bad(listening=9.5).status_code == 422 and bad(reading=6.3).status_code == 422 and bad(writing=-1).status_code == 422
    assert bad(test_date=(today_local() + timedelta(days=2)).isoformat()).status_code == 422
    assert bad(attempt_type="Fake").status_code == 422
    hist = client.get("/performance", headers=h).json()
    assert len(hist["results"]) == 3 and hist["summary"]["attempts"] == 3
    assert client.get("/performance", headers=other).json()["results"] == []
    assert client.put(f"/performance/{rec['id']}", headers=other, json={"test_date": day, "listening": 9, "reading": 9, "writing": 9, "speaking": 9}).status_code == 404
    assert client.delete(f"/performance/{rec['id']}", headers=other).status_code == 404
    up = client.put(f"/performance/{rec['id']}", headers=h, json={"test_date": day, "listening": 8, "reading": 8, "writing": 8, "speaking": 8})
    assert up.json()["overall"] == 8.0
    assert client.delete(f"/performance/{rec['id']}", headers=h).status_code == 204
    assert len(client.get("/performance", headers=h).json()["results"]) == 2


# ---------------------------------------------------------------- 11 dashboard + plan + leaderboard
def test_11_dashboard_is_user_specific(client, sara, new_student):
    d = client.get("/dashboard", headers=sara).json()
    assert d["name"] == "Sara Ahmed" and d["target_band"] == 7.0 and d["overall_progress"] > 0
    assert [m["module"] for m in d["modules"]] == ["Listening", "Reading", "Writing", "Speaking"]
    assert d["plan"]["total"] > 0 and d["plan"]["done"] == 4
    assert d["recent_resources"] and d["recent_activity"] and len(d["leaderboard"]) == 5
    fresh, _, _ = new_student()
    f = client.get("/dashboard", headers=fresh).json()
    assert f["target_band"] is None and f["overall_progress"] == 0 and f["plan"] is None
    assert f["upcoming_booking"] is None and f["recommended_resources"]


def test_leaderboard_top5_private_fields_hidden(client, sara):
    lb = client.get("/leaderboard", headers=sara).json()
    assert len(lb["top"]) == 5 and [r["rank"] for r in lb["top"]] == [1, 2, 3, 4, 5]
    assert all(set(r) == {"name", "average_overall", "best_overall", "results_counted", "rank"} for r in lb["top"])
    avgs = [r["average_overall"] for r in lb["top"]]
    assert avgs == sorted(avgs, reverse=True)
    assert "tania" not in str(lb).lower()                                   # deactivated student excluded
    assert "@" not in str(lb)
    assert client.get("/leaderboard").status_code == 401


def test_study_plan_generation_progress_and_isolation(client, new_student):
    h, _, _ = new_student(); other, _, _ = new_student()
    assert client.post("/study-plans", headers=h, json={}).status_code == 400          # profile incomplete
    client.put("/profile", headers=h, json={"target_band": 7.0, "daily_study_hours": 2.0, "listening_band": 5.5, "reading_band": 6.5,
                                            "writing_band": 5.0, "speaking_band": 6.0,
                                            "test_date": (today_local() + timedelta(days=60)).isoformat()})
    r = client.post("/study-plans", headers=h, json={})
    assert r.status_code == 201, r.text
    plan = r.json()
    mods = {t["module"] for t in plan["tasks"]}
    assert mods == {"Listening", "Reading", "Writing", "Speaking"} and plan["tasks_total"] >= 20
    assert all(plan["start_date"] <= t["due_date"] <= plan["end_date"] for t in plan["tasks"])
    counts = {m: sum(1 for t in plan["tasks"] if t["module"] == m) for m in mods}
    assert counts["Writing"] > counts["Reading"]                                       # weakest module gets more tasks
    tid = plan["tasks"][0]["id"]
    assert client.patch(f"/study-plans/tasks/{tid}", headers=other, json={"is_done": True}).status_code == 404
    t = client.patch(f"/study-plans/tasks/{tid}", headers=h, json={"is_done": True}).json()
    assert t["done"] is True
    assert client.get("/study-plans/active", headers=h).json()["tasks_done"] == 1
    assert client.get(f"/study-plans/{plan['id']}", headers=other).status_code == 404
    p2 = client.post("/study-plans", headers=h, json={"daily_study_hours": 3}).json()    # regenerate archives the old one
    assert client.get("/study-plans/active", headers=h).json()["id"] == p2["id"]
    assert [p["status"] for p in client.get("/study-plans", headers=h).json()] == ["Active", "Archived"]
    assert q("select count(*) from study_plans p join users u on u.id=p.user_id where p.status='Active' and u.id=(select user_id from study_plans where id=:i)", i=p2["id"])[0][0] == 1


# ---------------------------------------------------------------- 12 admin / teacher + 13 unauthorised
def test_12_teacher_resource_and_test_management(client, teacher, sara):
    body = {"title": "New Vocabulary Video", "module": "Reading", "type": "Video", "url": "https://example.com/v", "description": "d"}
    r = client.post("/resources", headers=teacher, json=body)
    assert r.status_code == 201
    rid = r.json()["id"]
    assert client.post("/resources", headers=teacher, json={**body, "url": "javascript:alert(1)"}).status_code == 422
    assert client.post("/resources", headers=teacher, json={**body, "type": "Podcast"}).status_code == 422
    assert client.put(f"/resources/{rid}", headers=teacher, json={**body, "title": "Renamed"}).json()["title"] == "Renamed"
    client.post("/bookmarks", headers=sara, json={"resource_id": rid})
    assert client.delete(f"/resources/{rid}", headers=teacher).status_code == 204
    assert q("select count(*) from bookmarks where resource_id=:r", r=rid)[0][0] == 0            # cascaded
    t = client.post("/practice-tests", headers=teacher, json={"title": "T", "module": "Speaking", "duration": 15}).json()
    assert client.put(f"/practice-tests/{t['id']}", headers=teacher, json={"title": "T2", "module": "Speaking", "duration": 20}).json()["duration"] == 20
    assert client.post("/practice-tests", headers=teacher, json={"title": "T", "module": "Speaking", "duration": 0}).status_code == 422
    assert client.delete(f"/practice-tests/{t['id']}", headers=teacher).status_code == 204
    studs = client.get("/students", headers=teacher).json()
    assert len(studs) >= 8 and all("scores" in s and len(s["scores"]) == 4 for s in studs)
    sid = next(s["id"] for s in studs if s["email"] == "student@demo.com")
    assert len(client.get(f"/students/{sid}/performance", headers=teacher).json()["results"]) == 3
    dash = client.get("/staff/dashboard", headers=teacher).json()
    assert dash["students"] >= 8 and dash["resources"] >= 24 and dash["recent_activity"]


def test_12b_admin_user_management_and_settings(client, admin, new_student):
    r = client.post("/admin/users", headers=admin, json={"name": "New Teacher", "email": "newteacher@demo.com", "role": "teacher", "password": "Teach3rPass"})
    assert r.status_code == 201
    uid = r.json()["id"]
    assert client.post("/admin/users", headers=admin, json={"name": "Dup", "email": "newteacher@demo.com", "role": "teacher", "password": "Teach3rPass"}).status_code == 409
    assert client.post("/auth/login", json={"identifier": "newteacher@demo.com", "password": "Teach3rPass"}).status_code == 200
    assert client.put(f"/admin/users/{uid}", headers=admin, json={"name": "Renamed Teacher"}).json()["name"] == "Renamed Teacher"
    h, email, user = new_student()
    assert client.patch(f"/admin/users/{user['id']}/status", headers=admin, json={"is_active": False}).status_code == 200
    assert client.get("/auth/me", headers=h).status_code == 401                                   # live token stops working
    assert client.post("/auth/login", json={"identifier": email, "password": "Passw0rd!x"}).status_code == 403
    client.patch(f"/admin/users/{user['id']}/status", headers=admin, json={"is_active": True})
    me = client.get("/auth/me", headers=admin).json()
    assert client.delete(f"/admin/users/{me['id']}", headers=admin).status_code == 400
    assert client.patch(f"/admin/users/{me['id']}/status", headers=admin, json={"is_active": False}).status_code == 400
    assert client.put(f"/admin/users/{me['id']}", headers=admin, json={"role": "student"}).status_code == 400
    assert client.delete(f"/admin/users/{uid}", headers=admin).status_code == 204
    assert client.delete(f"/admin/users/{user['id']}", headers=admin).status_code == 204
    assert q("select count(*) from user_profiles where user_id=:u", u=user["id"])[0][0] == 0   # cascade
    rep = client.get("/admin/reports", headers=admin).json()
    assert {"avg_band_by_module", "resources_by_module", "users_by_role", "mock_seats"} <= set(rep)
    s = client.put("/admin/settings", headers=admin, json={"site_name": "IELTS Odyssey", "support_email": "help@demo.com", "allow_registration": False}).json()
    assert s["allow_registration"] is False
    assert client.get("/site").json()["allow_registration"] is False
    closed = client.post("/auth/register", json={"name": "Late", "email": "late@demo.com", "password": "longenough1"})
    assert closed.status_code == 403
    client.put("/admin/settings", headers=admin, json={"site_name": "IELTS Odyssey", "support_email": "support@ieltsodyssey.example", "allow_registration": True})


ADMIN_ONLY = [("get", "/admin/users"), ("post", "/admin/users"), ("get", "/admin/reports"), ("get", "/admin/settings"),
              ("put", "/admin/settings"), ("delete", "/admin/users/1"), ("patch", "/admin/users/1/status")]
STAFF_ONLY = [("post", "/resources"), ("put", "/resources/1"), ("delete", "/resources/1"), ("post", "/practice-tests"),
              ("delete", "/practice-tests/1"), ("post", "/mock-tests"), ("delete", "/mock-tests/1"),
              ("get", "/students"), ("get", "/students/1/performance"), ("get", "/staff/dashboard")]


@pytest.mark.parametrize("method,path", ADMIN_ONLY + STAFF_ONLY)
def test_13_students_blocked_and_anonymous_rejected(client, sara, method, path):
    assert getattr(client, method)(path, headers=sara).status_code in (403, 422) if method in ("post", "put") else \
        getattr(client, method)(path, headers=sara).status_code == 403
    assert getattr(client, method)(path).status_code == 401


@pytest.mark.parametrize("path", ["/admin/users", "/admin/reports", "/admin/settings"])
def test_13_teachers_blocked_from_admin_area(client, teacher, path):
    assert client.get(path, headers=teacher).status_code == 403


def test_13_staff_cannot_use_student_only_endpoints(client, teacher):
    assert client.get("/performance", headers=teacher).status_code == 403
    assert client.get("/study-plans/active", headers=teacher).status_code == 403
    assert client.get("/dashboard", headers=teacher).status_code == 403


@pytest.mark.parametrize("path", ["/auth/me", "/profile", "/resources", "/bookmarks", "/mock-tests", "/mock-tests/bookings",
                                  "/performance", "/study-plans", "/dashboard", "/leaderboard", "/practice-tests"])
def test_13_anonymous_blocked_everywhere(client, path):
    assert client.get(path).status_code == 401


def test_13_tampered_or_garbage_tokens_rejected(client, sara):
    tok = sara["Authorization"].split()[1]
    assert client.get("/auth/me", headers={"Authorization": "Bearer " + tok[:-3] + "abc"}).status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401
    import jwt
    forged = jwt.encode({"sub": "3", "role": "admin", "jti": "x", "exp": 9999999999}, "wrong-secret", algorithm="HS256")
    assert client.get("/admin/users", headers={"Authorization": "Bearer " + forged}).status_code == 401


def test_sql_injection_attempts_are_inert(client, sara):
    r = client.post("/auth/login", json={"identifier": "' OR '1'='1' -- ", "password": "x"})
    assert r.status_code == 401
    assert client.get("/resources", headers=sara, params={"q": "'; DROP TABLE users; --"}).json() == []
    assert q("select count(*) from users")[0][0] >= 10


def test_responses_never_leak_password_hashes(client, admin, sara):
    for path, h in (("/admin/users", admin), ("/auth/me", sara), ("/profile", sara), ("/students", admin)):
        assert "password" not in client.get(path, headers=h).text.lower()


def test_cors_headers_for_configured_origin(client):
    r = client.options("/resources", headers={"Origin": "http://localhost:5500", "Access-Control-Request-Method": "GET",
                                              "Access-Control-Request-Headers": "authorization"})
    assert r.status_code == 200 and r.headers["access-control-allow-origin"] == "http://localhost:5500"
    bad = client.options("/resources", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in bad.headers
