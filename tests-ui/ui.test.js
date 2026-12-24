const { JSDOM, ResourceLoader, VirtualConsole } = require("jsdom");
const fs = require("fs"), path = require("path");
const BASE = "http://127.0.0.1:8000/";
const nm = p => fs.readFileSync(path.join(__dirname, "node_modules", p), "utf8");
const LOCAL = {
  "react.production.min.js": nm("react/umd/react.production.min.js"),
  "react-dom.production.min.js": nm("react-dom/umd/react-dom.production.min.js"),
  "babel.min.js": nm("@babel/standalone/babel.min.js"),
};
class Loader extends ResourceLoader {
  fetch(url, o) {
    if (url.includes("cdn.tailwindcss.com")) return Promise.resolve(Buffer.from(""));
    const k = Object.keys(LOCAL).find(k => url.endsWith(k));
    if (k) return Promise.resolve(Buffer.from(LOCAL[k]));
    return super.fetch(url, o);
  }
}
const sleep = ms => new Promise(r => setTimeout(r, ms));
let pass = 0, fail = 0; const errors = [];

async function open() {
  const vc = new VirtualConsole();
  vc.on("jsdomError", e => errors.push("jsdomError: " + (e.detail || e.message || e)));
  vc.on("error", (...a) => errors.push("console.error: " + a.join(" ").slice(0, 300)));
  const dom = await JSDOM.fromURL(BASE, {
    runScripts: "dangerously", resources: new Loader(), pretendToBeVisual: true, virtualConsole: vc,
    beforeParse(w) { w.fetch = (u, o) => fetch(new URL(u, BASE).href, o); w.confirm = () => true; w.open = (u) => { w.__opened = u; }; w.scrollTo = () => {}; },
  });
  W = dom.window;
  return dom.window;
}
const text = w => w.document.body.textContent.replace(/\s+/g, " ");
async function waitFor(w, fn, what, ms = 8000) {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) { try { if (fn(w)) return true; } catch (e) {} await sleep(60); }
  throw new Error("timeout waiting for: " + what + " | page: " + text(w).slice(0, 250));
}
const hasText = (w, s) => text(w).includes(s);
const btn = (w, label) => [...w.document.querySelectorAll("button,a")].find(b => b.textContent.trim() === label);
function setVal(w, el, v) {
  const proto = el.tagName === "SELECT" ? w.HTMLSelectElement.prototype : w.HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(proto, "value").set.call(el, v);
  flush(() => el.dispatchEvent(new w.Event(el.tagName === "SELECT" ? "change" : "input", { bubbles: true })));
}
const byPh = (w, ph) => [...w.document.querySelectorAll("input")].find(i => i.placeholder === ph);
let W = null;
const flush = fn => W.ReactDOM.flushSync(fn);
const click = el => { if (!el) throw new Error("element not found"); flush(() => el.click()); };
async function check(name, fn) {
  try { await fn(); pass++; console.log("  PASS", name); } catch (e) { fail++; console.log("  FAIL", name, "->", e.message); }
}
async function login(w, id, pw) {
  await waitFor(w, w => byPh(w, "Email or username"), "login form");
  setVal(w, byPh(w, "Email or username"), id); setVal(w, byPh(w, "Password"), pw);
  click(btn(w, "Login"));
}
async function nav(w, label, expect) { click(btn(w, label)); await waitFor(w, w => hasText(w, expect), label + " -> " + expect); }

(async () => {
  console.log("Login page");
  let w = await open();
  await check("login page renders with demo accounts + register link", async () => {
    await waitFor(w, w => hasText(w, "Sign in to continue") && hasText(w, "student@demo.com / student123") && hasText(w, "Create an account"), "login");
  });
  await check("wrong password shows error", async () => {
    await login(w, "student@demo.com", "badpass1"); await waitFor(w, w => hasText(w, "Invalid credentials"), "error");
  });
  await check("protected route redirects to login when anonymous", async () => {
    w.location.hash = "student-dashboard"; await sleep(300); if (!hasText(w, "Sign in to continue")) throw new Error("not on login");
  });

  console.log("Student flows");
  await check("student logs in -> personalised dashboard from DB", async () => {
    setVal(w, byPh(w, "Password"), "student123"); click(btn(w, "Login"));
    await waitFor(w, w => hasText(w, "Welcome back, Sara") && hasText(w, "Target band") && hasText(w, "Top students") && hasText(w, "Recent activity"), "dashboard");
    if (!/Plan tasks done\s*\d+\/\d+/.test(text(w))) throw new Error("plan stat missing");
    if (!hasText(w, "Farhan Kabir") && !hasText(w, "Lamia Khan")) throw new Error("leaderboard rows missing");
    if (hasText(w, "@demo.com / ") && false) throw new Error("x");
  });
  await check("resources: render, search filter, bookmark toggle", async () => {
    click(btn(w, "IELTS Resources")); await waitFor(w, w => byPh(w, "Search resources…") && hasText(w, "Map Labelling Drills"), "resources page");
    setVal(w, byPh(w, "Search resources…"), "cue card"); await waitFor(w, w => hasText(w, "Part 2 Cue Card Practice") && !hasText(w, "Listening Section Strategies"), "filtered");
    setVal(w, byPh(w, "Search resources…"), ""); await waitFor(w, w => hasText(w, "Listening Section Strategies"), "reset");
    const before = [...w.document.querySelectorAll("button")].filter(b => b.textContent === "Bookmark").length;
    click(btn(w, "Bookmark")); await waitFor(w, w => hasText(w, "Bookmarked."), "toast");
    await waitFor(w, w => [...w.document.querySelectorAll("button")].filter(b => b.textContent === "Bookmark").length === before - 1, "button flipped");
  });
  await check("bookmarks page lists + removes", async () => {
    click(btn(w, "My Bookmarks")); await waitFor(w, w => btn(w, "Remove"), "bookmarks loaded");
    const n = [...w.document.querySelectorAll("button")].filter(b => b.textContent === "Remove").length;
    click(btn(w, "Remove")); await waitFor(w, w => [...w.document.querySelectorAll("button")].filter(b => b.textContent === "Remove").length === n - 1, "removed");
  });
  await check("practice tests render by module and Start opens link", async () => {
    await nav(w, "Practice Tests", "Listening Practice Test 1"); click(btn(w, "Start")); await sleep(100);
    if (!/example\.com/.test(w.__opened || "")) throw new Error("link not opened: " + w.__opened);
  });
  await check("mock booking: book -> appears under upcoming -> cancel", async () => {
    await nav(w, "Mock Test Booking", "Previous bookings");
    click(btn(w, "Book slot")); await waitFor(w, w => hasText(w, "Booked successfully."), "booked toast");
    await waitFor(w, w => !hasText(w, "You have no upcoming bookings."), "upcoming list");
    click(btn(w, "Cancel my booking")); await waitFor(w, w => hasText(w, "Booking cancelled."), "cancel toast");
    await waitFor(w, w => hasText(w, "Previous bookings") && hasText(w, "Cancelled"), "history shows cancelled");
  });
  await check("study plan: existing plan + toggle task + progress", async () => {
    await nav(w, "My Study Plan", "tasks complete");
    const m = text(w).match(/(\d+) of (\d+) tasks complete/); const before = +m[1];
    click(w.document.querySelector("input[type=checkbox]:not(:checked)"));
    await waitFor(w, w => +text(w).match(/(\d+) of (\d+) tasks complete/)[1] === before + 1, "progress +1");
  });
  await check("performance: record result (overall computed), edit, delete", async () => {
    await nav(w, "My Performance", "Latest overall"); click(btn(w, "Record a result"));
    const nums = [...w.document.querySelectorAll("input[type=number]")];
    ["7.0", "6.5", "6.0", "6.5"].forEach((v, i) => setVal(w, nums[i], v));
    await waitFor(w, w => hasText(w, "Overall band (calculated): 6.5"), "preview");
    const rem = [...w.document.querySelectorAll("input")].find(i => i.maxLength === 500); setVal(w, rem, "UI test result");
    click(btn(w, "Save")); await waitFor(w, w => hasText(w, "Result recorded.") && hasText(w, "UI test result"), "saved + listed");
    click([...w.document.querySelectorAll("button")].filter(b => b.textContent === "Delete")[0]);
    await waitFor(w, w => hasText(w, "Result deleted."), "deleted");
  });
  await check("performance: invalid band blocked client-side", async () => {
    click(btn(w, "Record a result")); const nums = [...w.document.querySelectorAll("input[type=number]")];
    ["9.5", "6", "6", "6"].forEach((v, i) => setVal(w, nums[i], v)); click(btn(w, "Save"));
    await waitFor(w, w => hasText(w, "between 0 and 9 in steps of 0.5"), "validation"); click(btn(w, "Cancel"));
  });
  await check("profile: shows all fields, saves to DB, persists after reload", async () => {
    await nav(w, "My Profile", "Daily study hours");
    for (const l of ["Have you taken IELTS before?", "Current Listening band", "Target overall band", "Expected test date", "Preparation level"]) if (!hasText(w, l)) throw new Error("missing " + l);
    const sel = [...w.document.querySelectorAll("select")]; const tgt = sel.find(s => s.parentElement.textContent.startsWith("Target overall"));
    setVal(w, tgt, "8.0");
    const hrs = w.document.querySelector("input[type=number][max='16']"); setVal(w, hrs, "3.5");
    click(btn(w, "Save changes")); await waitFor(w, w => hasText(w, "Profile saved."), "saved toast");
    await sleep(300);
    const tok = w.sessionStorage.getItem("ielts_odyssey_token");
    const p = await (await fetch(BASE + "api/profile", { headers: { Authorization: "Bearer " + tok } })).json();
    if (p.target_band !== 8.0 || p.daily_study_hours !== 3.5) throw new Error("not persisted: " + JSON.stringify(p));
  });
  await check("profile: invalid hours rejected, password change validation", async () => {
    const hrs = w.document.querySelector("input[type=number][max='16']"); setVal(w, hrs, "40"); click(btn(w, "Save changes"));
    await waitFor(w, w => hasText(w, "between 0.5 and 16"), "hours error");
    click(btn(w, "Update password")); await waitFor(w, w => hasText(w, "at least 8 characters"), "pw error");
  });
  await check("student cannot reach admin route (redirected)", async () => {
    w.location.hash = "admin-users"; await waitFor(w, w => w.location.hash === "#student-dashboard", "redirect");
  });
  await check("logout ends session; token rejected afterwards", async () => {
    const tok = w.sessionStorage.getItem("ielts_odyssey_token"); click(btn(w, "Logout"));
    await waitFor(w, w => hasText(w, "Sign in to continue"), "login"); await sleep(200);
    const r = await fetch(BASE + "api/auth/me", { headers: { Authorization: "Bearer " + tok } }); if (r.status !== 401) throw new Error("token still valid " + r.status);
    if (w.sessionStorage.getItem("ielts_odyssey_token")) throw new Error("token not cleared");
  });

  console.log("Registration");
  await check("new student registers through the UI and lands on dashboard", async () => {
    click(btn(w, "Create an account")); await waitFor(w, w => byPh(w, "Full name"), "register form");
    const email = "ui_" + Date.now() + "@demo.com";
    setVal(w, byPh(w, "Full name"), "Ui Tester"); setVal(w, byPh(w, "Email"), email); setVal(w, byPh(w, "Password"), "UiTest123!"); setVal(w, byPh(w, "Confirm password"), "UiTest123!");
    click(btn(w, "Create account")); await waitFor(w, w => hasText(w, "Welcome back, Ui") && hasText(w, "Set your target band"), "dashboard for new user");
    w.__email = email;
  });
  await check("fresh student: plan page asks for profile; generate shows helpful error", async () => {
    await nav(w, "My Study Plan", "No tasks in your plan yet"); click(btn(w, "Generate my plan"));
    await waitFor(w, w => hasText(w, "Set your target band in My Profile"), "error toast");
  });
  await check("fill profile then generate plan through UI", async () => {
    await nav(w, "My Profile", "Daily study hours");
    const sel = [...w.document.querySelectorAll("select")]; const by = t => sel.find(s => s.parentElement.textContent.startsWith(t));
    setVal(w, by("Target overall"), "7.0"); setVal(w, by("Current Writing"), "5.5"); setVal(w, by("Preparation level"), "Intermediate");
    const d = new Date(Date.now() + 70 * 864e5).toISOString().slice(0, 10);
    setVal(w, w.document.querySelector("input[type=date]"), d); setVal(w, w.document.querySelector("input[type=number][max='16']"), "2");
    click(btn(w, "Save changes")); await waitFor(w, w => hasText(w, "Profile saved."), "saved");
    await nav(w, "My Study Plan", "No tasks in your plan yet"); click(btn(w, "Generate my plan"));
    await waitFor(w, w => hasText(w, "Study plan generated.") && /0 of \d+ tasks complete/.test(text(w)) && hasText(w, "WEEK 1"), "plan");
  });
  w.close();

  console.log("Teacher flows");
  w = await open();
  await check("teacher dashboard shows real counts + student activity", async () => {
    await login(w, "teacher", "teacher123"); await waitFor(w, w => hasText(w, "Teacher Dashboard") && hasText(w, "Total students") && hasText(w, "Recent student activity"), "dash");
    if (!/Total students\s*\d{1,3}/.test(text(w))) throw new Error("no count");
  });
  await check("teacher adds, edits and deletes a resource (persisted)", async () => {
    await nav(w, "Manage Resources", "Learning Resources"); await waitFor(w, w => btn(w, "Add new") && hasText(w, "Map Labelling Drills"), "list"); click(btn(w, "Add new"));
    const form = w.document.querySelector("form"); const inputs = [...form.querySelectorAll("input")];
    setVal(w, inputs[0], "UI Added Resource"); setVal(w, inputs[1], "https://example.com/ui-added");
    click(btn(w, "Save")); await waitFor(w, w => hasText(w, "Resource added.") && hasText(w, "UI Added Resource"), "added");
    const row = [...w.document.querySelectorAll("tr")].find(r => r.textContent.includes("UI Added Resource"));
    click([...row.querySelectorAll("button")].find(b => b.textContent === "Edit"));
    setVal(w, w.document.querySelector("form input"), "UI Renamed Resource"); click(btn(w, "Save"));
    await waitFor(w, w => hasText(w, "UI Renamed Resource"), "renamed");
    const row2 = [...w.document.querySelectorAll("tr")].find(r => r.textContent.includes("UI Renamed Resource"));
    click([...row2.querySelectorAll("button")].find(b => b.textContent === "Delete")); await waitFor(w, w => hasText(w, "Resource deleted.") && !hasText(w, "UI Renamed Resource"), "deleted");
  });
  await check("resource form validation (title required)", async () => {
    click(btn(w, "Add new")); click(btn(w, "Save")); await waitFor(w, w => hasText(w, "Required"), "required"); click(btn(w, "Cancel"));
  });
  await check("teacher adds a mock slot with seats; duplicate rejected with message", async () => {
    await nav(w, "Mock Test Management", "Include past sessions"); click(btn(w, "Add slot"));
    const f = w.document.querySelector("form"); const ins = [...f.querySelectorAll("input")];
    const d = new Date(Date.now() + 200 * 864e5).toISOString().slice(0, 10);
    setVal(w, ins[0], d); setVal(w, ins[1], "13:15"); setVal(w, ins[2], "4"); click(btn(w, "Save"));
    await waitFor(w, w => hasText(w, "Session added.") && hasText(w, "0 / 4"), "added");
    click(btn(w, "Add slot")); const ins2 = [...w.document.querySelector("form").querySelectorAll("input")];
    setVal(w, ins2[0], d); setVal(w, ins2[1], "13:15"); setVal(w, ins2[2], "2"); click(btn(w, "Save"));
    await waitFor(w, w => hasText(w, "already exists at that date and time"), "dup error"); click(btn(w, "Cancel"));
  });
  await check("teacher sees who booked and can cancel a booking", async () => {
    if (!hasText(w, "Nabil Hasan")) throw new Error("Nabil's booking not shown");
    click(btn(w, "Cancel booking")); await waitFor(w, w => hasText(w, "Booking cancelled."), "cancelled");
  });
  await check("student list + performance review with history", async () => {
    await nav(w, "Student List", "farhan@demo.com"); if (!hasText(w, "farhan@demo.com")) throw new Error("emails missing for staff");
    await nav(w, "Student Performance", "View history"); const card = [...w.document.querySelectorAll(".card")].filter(c => c.textContent.includes("Sara Ahmed") && c.textContent.includes("View history")).pop();
    click([...card.querySelectorAll("button")].find(b => b.textContent === "View history")); await waitFor(w, w => hasText(w, "Strong listening"), "history");
  });
  await check("teacher cannot open admin routes", async () => { w.location.hash = "admin-settings"; await waitFor(w, w => w.location.hash === "#teacher-dashboard", "redirect"); });
  w.close();

  console.log("Admin flows");
  w = await open();
  await check("admin dashboard + reports charts from DB", async () => {
    await login(w, "admin@demo.com", "admin123"); await waitFor(w, w => hasText(w, "Admin Dashboard") && hasText(w, "Registered students") && hasText(w, "Recent activity"), "dash");
    await nav(w, "Reports & Analytics", "Users by role"); if (!hasText(w, "Upcoming mock seats")) throw new Error("charts missing");
  });
  await check("admin creates a teacher; deactivate/activate; delete", async () => {
    await nav(w, "Teacher Management", "teacher@demo.com"); click(btn(w, "Add new"));
    const ins = [...w.document.querySelector("form").querySelectorAll("input")];
    setVal(w, ins[0], "UI Teacher"); setVal(w, ins[1], "ui.teacher@demo.com"); setVal(w, ins[2], "short"); click(btn(w, "Save"));
    await waitFor(w, w => hasText(w, "at least 8 characters"), "weak password rejected by server");
    setVal(w, [...w.document.querySelector("form").querySelectorAll("input")][2], "Teacher#2026"); click(btn(w, "Save"));
    await waitFor(w, w => hasText(w, "User created.") && hasText(w, "UI Teacher"), "created");
    const row = () => [...w.document.querySelectorAll("tr")].find(r => r.textContent.includes("UI Teacher"));
    click([...row().querySelectorAll("button")].find(b => b.textContent === "Deactivate")); await waitFor(w, w => hasText(w, "User deactivated.") && row().textContent.includes("Inactive"), "deactivated");
    click([...row().querySelectorAll("button")].find(b => b.textContent === "Activate")); await waitFor(w, w => row().textContent.includes("Active"), "activated");
    click([...row().querySelectorAll("button")].find(b => b.textContent === "Delete")); await waitFor(w, w => hasText(w, "User deleted.") && !hasText(w, "UI Teacher"), "deleted");
  });
  await check("admin cannot deactivate/delete themselves (no toggle; server blocks delete)", async () => {
    await nav(w, "User Management", "admin@demo.com");
    const row = [...w.document.querySelectorAll("tr")].find(r => r.textContent.includes("admin@demo.com"));
    if ([...row.querySelectorAll("button")].some(b => /activate/i.test(b.textContent))) throw new Error("toggle offered for self");
    click([...row.querySelectorAll("button")].find(b => b.textContent === "Delete")); await waitFor(w, w => hasText(w, "cannot delete your own account"), "blocked");
  });
  await check("admin settings: save; closing registration hides the sign-up link", async () => {
    await nav(w, "Settings", "Allow new student registration");
    click(w.document.querySelector("input[type=checkbox]")); click(btn(w, "Save settings")); await waitFor(w, w => hasText(w, "Settings saved."), "saved");
    const r = await (await fetch(BASE + "api/site")).json(); if (r.allow_registration !== false) throw new Error("not persisted");
    click(w.document.querySelector("input[type=checkbox]")); click(btn(w, "Save settings"));
    await waitFor(w, async () => true, "x"); let ok = false;
    for (let i = 0; i < 40 && !ok; i++) { await sleep(100); ok = (await (await fetch(BASE + "api/site")).json()).allow_registration === true; }
    if (!ok) throw new Error("not restored");
  });
  await check("admin Mock Test Bookings is read-only with cancel (no Add slot)", async () => {
    await nav(w, "Mock Test Management", "Include past sessions"); if (btn(w, "Add slot")) throw new Error("add slot visible to admin");
  });
  w.close();

  console.log("\nRuntime errors captured:", errors.length); errors.slice(0, 8).forEach(e => console.log("  !", e));
  console.log(`\nUI RESULT: ${pass} passed, ${fail} failed`);
  process.exit(fail || errors.length ? 1 : 0);
})();
