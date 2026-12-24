# IELTS Odyssey – Full-Stack Application

Your existing React frontend, now backed by a **FastAPI** REST API and a **MySQL** database (SQLAlchemy, JWT, bcrypt).

```
IELTS-Odyssey/
├── frontend/                 your UI (index.html + css/styles.css + js/{config,api,app.jsx})
├── backend/
│   ├── app/
│   │   ├── main.py           FastAPI app, CORS, error format, serves ../frontend
│   │   ├── config.py         settings read from .env
│   │   ├── database.py       SQLAlchemy engine/session
│   │   ├── models/           ORM tables        schemas/   Pydantic request/response validation
│   │   ├── routers/          REST endpoints    services/  booking, study-plan, leaderboard logic
│   │   ├── dependencies/     JWT auth + role checks      utils/  hashing, tokens, band maths
│   │   └── scripts/          init_db.py, seed.py
│   ├── tests/                58 API integration tests (pytest, real MySQL)
│   ├── requirements.txt
│   └── .env.example
├── database/schema.sql       full MySQL schema
├── tests-ui/                 headless UI tests of the real frontend (node + jsdom)
└── README.md
```

## 1. Prerequisites (Windows)
* **Python 3.11+** (tick "Add Python to PATH" in the installer)
* **MySQL 8.0.16 or newer** (MySQL Installer → "MySQL Server"). 8.0.16+ is required: the schema uses CHECK constraints and generated columns.
* Internet access when you open the site (React, Tailwind and Babel load from CDNs, exactly as in your original file).

## 2. Create the database and a database user
Open **Command Prompt**, then (enter your MySQL root password when asked):
```bat
mysql -u root -p
```
In the `mysql>` prompt (change the password!):
```sql
CREATE DATABASE ielts_odyssey CHARACTER SET utf8mb4;
CREATE USER 'ielts_user'@'localhost' IDENTIFIED BY 'ChangeThisPassword123';
GRANT ALL PRIVILEGES ON ielts_odyssey.* TO 'ielts_user'@'localhost';
EXIT;
```
If `mysql` is "not recognized", use MySQL Workbench or add `C:\Program Files\MySQL\MySQL Server 8.0\bin` to PATH.

## 3. Set up the backend
```bat
cd IELTS-Odyssey\backend
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
notepad .env
```
In `.env` set `DB_USER`, `DB_PASSWORD` (the ones from step 2) and a random `SECRET_KEY`:
```bat
python -c "import secrets; print(secrets.token_urlsafe(48))"
```
Create the tables and load demo data:
```bat
python -m app.scripts.init_db
python -m app.scripts.seed
```
(`init_db` drops and recreates all tables – only run it when you want a clean database.)

## 4. Run it
```bat
uvicorn app.main:app --reload --port 8000
```
* **Website:** http://localhost:8000/ (FastAPI serves the frontend, so no CORS setup is needed)
* **Interactive API docs (Swagger UI):** http://localhost:8000/docs → log in with `POST /api/auth/login`, copy the `access_token`, press **Authorize**, paste it.

**Optional – run the frontend separately** (second Command Prompt):
```bat
cd IELTS-Odyssey\frontend
py -m http.server 5500
```
Open http://localhost:5500/. `frontend/js/config.js` points to `http://localhost:8000` automatically; change `API_BASE_URL` there for a deployed API. Add your frontend's address to `CORS_ORIGINS` in `.env`. (Open the site through http://, not by double-clicking the file – the JSX is loaded over HTTP.)

## 5. Demo accounts (created by the seed script)
| Role | Login | Password |
|---|---|---|
| Student | `student@demo.com` (or `student`) | `student123` |
| Teacher | `teacher@demo.com` | `teacher123` |
| Admin | `admin@demo.com` | `admin123` |
| More students | `nabil@demo.com`, `farhan@demo.com`, `mim@demo.com`, `rafi@demo.com`, `lamia@demo.com`, `imran@demo.com` | `demo123` / `demo12345` |
| Deactivated | `tania@demo.com` | `demo123` (login is refused) |

New students can also sign up on the login page ("Create an account"), unless an admin switches registration off in Settings. **Change or delete the demo accounts before any real deployment.**

## 6. What each role can do
| | Student | Teacher | Admin |
|---|---|---|---|
| Dashboard (own data) / profile / password | ✔ | ✔ (profile) | ✔ (profile) |
| Browse, search, bookmark resources; mark complete | ✔ | | |
| Practice tests (list, Start link) | ✔ | manage | |
| Book / cancel mock tests, history | ✔ | | |
| Study plan generation + task tracking | ✔ | | |
| Record / edit / delete own results, leaderboard | ✔ | | |
| Manage resources, practice tests, mock sessions & seats | | ✔ | ✔ |
| See who booked, cancel bookings, student list, review performance | | ✔ | ✔ |
| Users/teachers/students CRUD, activate/deactivate, reports, settings | | | ✔ |

Permissions are enforced **in the API** on every protected endpoint (not just hidden in the UI). Students get `403` on staff/admin endpoints, anonymous requests get `401`.

## 7. API summary (all under `/api`; full detail in Swagger)
* **Auth:** `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`, `PUT /auth/password`
* **Profile:** `GET/PUT /profile`
* **Resources:** `GET /resources?module=&type=&q=`, `GET /resources/{id}`, `POST/PUT/DELETE /resources` *(staff)*
* **Bookmarks/progress:** `GET/POST /bookmarks`, `DELETE /bookmarks/{id}`, `POST /progress`
* **Practice tests:** `GET /practice-tests`, `POST/PUT/DELETE` *(staff)*
* **Mock tests:** `GET /mock-tests?scope=upcoming|past|all`, `GET /mock-tests/{id}`, `POST /mock-tests/{id}/book`, `GET /mock-tests/bookings`, `DELETE /mock-tests/bookings/{id}`, `POST/PUT/DELETE /mock-tests` *(staff)*
* **Performance:** `GET/POST /performance`, `PUT/DELETE /performance/{id}`
* **Study plans:** `GET /study-plans`, `GET /study-plans/active`, `POST /study-plans` (generate), `PUT /study-plans/{id}`, `PATCH /study-plans/tasks/{task_id}`
* **Dashboard/leaderboard:** `GET /dashboard`, `GET /leaderboard`, `GET /staff/dashboard`
* **Staff:** `GET /students`, `GET /students/{id}/performance`
* **Admin:** `GET/POST /admin/users`, `PUT/DELETE /admin/users/{id}`, `PATCH /admin/users/{id}/status`, `GET /admin/reports`, `GET/PUT /admin/settings`
* **Public:** `GET /site`, `GET /health`

## 8. Database (see `database/schema.sql`)
`users` 1—1 `user_profiles` · `ielts_modules` · `study_resources` · `practice_tests` · `mock_tests` 1—N `mock_test_bookings` N—1 `users` · `ielts_performance` · `bookmarks` · `user_progress` · `study_plans` 1—N `plan_tasks` · `activity_log` · `site_settings` · `revoked_tokens`.

This covers your 9 suggested tables (`Study_Resources`, `Mock_Tests`, `Mock_Test_Bookings`, `IELTS_Performance`, `Bookmarks`, `User_Progress`, `Study_Plans`, `User_Profiles`, `Users`) plus extras the frontend needed (`plan_tasks`, `practice_tests`, `ielts_modules`, `activity_log`, `site_settings`, `revoked_tokens`). Integrity is enforced by the database itself: foreign keys, `UNIQUE (user_id, resource_id)` on bookmarks, band CHECKs (0–9 in 0.5 steps), and generated-column unique keys so a student cannot hold two live bookings for one session and has at most one active study plan. Cancelled bookings stay as history.

## 9. Design decisions worth knowing
* **Booking safety:** booking runs in one transaction that locks the session row (`SELECT … FOR UPDATE`), then checks capacity, duplicates and same-time clashes. The DB runs at `READ COMMITTED` – with MySQL's default isolation the seat count could be read from a stale snapshot (my concurrency test caught exactly this and it is fixed). Test: 15 simultaneous requests for 3 seats → exactly 3 succeed.
* **Cancellation:** students can cancel until `CANCEL_CUTOFF_HOURS` (default 2) before the start; staff can cancel any future booking. Sessions with confirmed bookings can't be deleted.
* **Seats:** your slots held one person; each session now has a `capacity` (default 1, so the UI behaves as before).
* **Overall band** is always calculated by the server using official IELTS rounding, so it can't be inconsistent with the four section scores.
* **Progress %** (dashboard bars) = latest band in that module ÷ target band, capped at 100. Latest band comes from your newest recorded result, else profile bands, else a default from your previous overall/preparation level.
* **Leaderboard** = average overall band of each active student's latest 3 results (ties: more results, then name). It exposes only rank, name and scores – never email or id.
* **Study plan** is generated from target band, test date (or 12 weeks if none), daily hours and per-module gaps; weaker modules get more tasks. Up to 26 weeks of tasks (≤80). Regenerating archives the old plan.
* **Logout** revokes the token in the DB (`revoked_tokens`), so a copied token stops working immediately; deactivating a user also invalidates their live tokens.
* **Passwords:** bcrypt; min 8 characters. Login errors are identical for unknown user / wrong password.

## 10. Changes made to your frontend
Kept: all pages, nav, layout, colours, components (`Crud`, `Stat`, `ModuleCards`, …) and the dark/light theme CSS (unchanged, now in `css/styles.css`). Replaced: the in-memory `seed`/`db` state with API calls (loading, error and success messages included).
Added, because your spec needed them and the original had no UI: registration form on the login page; full profile fields + password change; **My Performance** page (record/edit/delete results, trend chart); "Generate plan" button and week grouping on the study plan; resource search/type filter, Open and Mark-complete buttons; seats and "My bookings" (upcoming/previous) on booking; leaderboard + recent activity on the dashboard; student-history viewer for teachers; seat count field when creating sessions; link fields for resources/tests; confirm prompts before deletes. Small wording changes: resource cards show the type instead of "… placeholder", and the admin chart "Average score by module (%)" is now "Average band by module".

## 11. Tests
```bat
:: backend (server running on :8000; RESETS the dev database)
cd backend && venv\Scripts\activate && python -m pytest tests -q
:: UI (needs Node 18+; also resets nothing but expects freshly seeded data)
cd tests-ui && npm install && npm test
```
Verified results at hand-over: **58 backend tests** and **30 UI interaction tests** passing against MySQL 8.0 (details in the hand-over message).

## 12. Known limitations / next steps
* **Practice tests:** the original "Start" was a demo alert; there is no in-browser test player. "Start" now opens the link a teacher attaches to the test (seeded links are `example.com` placeholders – replace them in Manage Practice Tests / Resources).
* **Resources** link to external material; seeded URLs are fictional placeholders.
* **Profile picture** is not implemented (your frontend had no avatar UI).
* Not included: email verification, password reset by email, login rate-limiting, file uploads. Add HTTPS, a strong `SECRET_KEY`, restricted `CORS_ORIGINS` and a hardened DB user before deploying.
* The JWT is kept in `sessionStorage` (cleared when the tab closes), as your original kept the login there.
* Times use `APP_TIMEZONE` (default `Asia/Dhaka`).

## Troubleshooting
* `Access denied for user` → check `DB_USER`/`DB_PASSWORD` in `.env` and the GRANT in step 2.
* `Cannot reach the server` banner → the backend isn't running, or `API_BASE_URL` in `frontend/js/config.js` is wrong.
* Blank page → open via `http://localhost:8000/`, not the file path; check the browser console and your internet (CDNs).
* `CHECK`/syntax errors during `init_db` → you're on MySQL older than 8.0.16.
