# Kifaro: student budget planner

![Tests and live check](https://github.com/M-H-OCodes/Finance-Budgeting-APP-1/actions/workflows/ci.yml/badge.svg)

**Live app: https://mho12codes.pythonanywhere.com** (install it from your phone's browser;
demo login `demo` / `demo1234`, or create your own account).

An installable web app (PWA) that helps a student record spending, set a
monthly budget, get warned before overspending, and reach a savings goal.
Built with Python 3.12 + Flask + SQLite, with HTML, CSS and JavaScript.

Status: Milestones 1–8 complete: all 12 success criteria and extras E1–E9.
257 automated tests, 94% coverage.

---

## 1. Run it on your computer

You need **Python 3.12** (from python.org; on Windows tick "Add python.exe to PATH").

### Windows (PowerShell, inside the `kifaro` folder)
```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1          # if blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
pip install -r requirements.txt
flask --app app run --debug
```

### Mac (Terminal, inside the `kifaro` folder)
```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
flask --app app run --debug
```

Open **http://127.0.0.1:5000** and create an account. The database file is
created automatically at `instance/kifaro.sqlite3`.

### Demo data (for testing and the video)
```bash
python seed_demo.py         # then log in as  demo / demo1234
```

### Run the tests
```bash
python -m pytest            # add -v to see every test name
python -m pytest --cov=models --cov=repositories --cov=services --cov=routes   # coverage %
python tools/check_contrast.py          # WCAG AA colour check
python tools/export_code_appendix.py    # builds docs/code_appendix.html -> Print -> Save as PDF
```

---

## 2. Try "install app" on your computer

Service workers (needed for installing) only run on **HTTPS** or on
**localhost**. So on your own computer:

1. Run the app as above and open `http://localhost:5000` in **Chrome or Edge**.
2. Click **Install app** in the sidebar (or the install icon in the address bar).
3. Kifaro opens in its own window and appears in your Start menu / Launchpad.
4. Developer check: press F12 → **Application** tab → *Manifest* (no errors) and
   *Service workers* (status "activated").

Your phone cannot use your laptop's `localhost`, and plain `http://` over Wi-Fi
is not secure enough for a service worker. To install on a phone, deploy it to
HTTPS first (section 3). That takes about 15 minutes and is free.

---

## 3. Running it from GitHub

GitHub stores the code but cannot host a Python server by itself (GitHub Pages
only serves static HTML). Three ways the app runs "from GitHub":

1. **GitHub Actions (automatic):** every push runs `.github/workflows/ci.yml`:
   installs everything on a clean Ubuntu machine, runs all 257 tests, checks
   colour contrast, then starts the real server, logs in as the demo user and
   opens every page (`tools/smoke_test.py`). See the **Actions** tab; a green
   tick means it all works.
2. **Codespaces (try it in the browser):** on the repo page click
   **Code → Codespaces → Create codespace on main**. It installs everything,
   creates the demo account and opens Kifaro on a private `https://…app.github.dev`
   address. Log in with `demo / demo1234`. Good for showing your teacher. It
   sleeps when idle (free monthly hours apply), so it is not for daily use.
3. **PythonAnywhere (the real, always-on app for your brother):** it pulls
   the code straight from GitHub. See the next section.

## 4. Deploy to PythonAnywhere (free HTTPS)

We use PythonAnywhere because its free plan keeps files between restarts, so
the SQLite database survives. (Render's free plan wipes local files on every
restart.)

1. Sign up for a free **Beginner** account at pythonanywhere.com. Your site
   will be `https://YOURNAME.pythonanywhere.com`.
2. **Consoles** tab → start a **Bash** console and get the code from GitHub.
   The repo is private, so use a GitHub *personal access token* (GitHub →
   Settings → Developer settings → Fine-grained tokens → read-only access to
   this one repo) instead of your password:
   ```bash
   git clone https://YOUR_GITHUB_NAME:YOUR_TOKEN@github.com/M-H-OCodes/Finance-Budgeting-APP-1.git kifaro
   ```
   (No GitHub? Upload `kifaro.zip` in the **Files** tab and run `unzip kifaro.zip`.)
3. Still in the Bash console:
   ```bash
   mkvirtualenv --python=/usr/bin/python3.12 kifaro-venv
   pip install -r kifaro/requirements.txt
   python -c "import secrets; print(secrets.token_hex(32))"   # copy this secret key
   ```
   If python3.12 is not available, use the newest `python3.1x` listed by
   `ls /usr/bin/python3*` (3.10 or newer works).
4. **Web** tab → **Add a new web app** → **Manual configuration** → pick the same
   Python version.
5. On the Web tab set:
   - **Source code**: `/home/YOURNAME/kifaro`
   - **Virtualenv**: `/home/YOURNAME/.virtualenvs/kifaro-venv`
   - **Static files**: URL `/static/` → Directory `/home/YOURNAME/kifaro/static/`
   - **Force HTTPS**: on
6. Click the **WSGI configuration file** link, delete everything in it, and paste:
   ```python
   import os, sys
   path = "/home/YOURNAME/kifaro"
   if path not in sys.path:
       sys.path.insert(0, path)
   os.environ["SECRET_KEY"] = "PASTE-THE-SECRET-FROM-STEP-3"
   os.environ["SESSION_COOKIE_SECURE"] = "1"
   from wsgi import application
   ```
7. Click the green **Reload** button and open `https://YOURNAME.pythonanywhere.com`.
   Optional demo account: in the Bash console run
   `cd kifaro && workon kifaro-venv && python seed_demo.py`.
8. Free web apps switch off after 1 month unless you press
   **"Run until 1 month from today"** on the Web tab. Set a phone reminder.

To update later: `cd ~/kifaro && git pull`, then press **Reload** on the Web tab.

---

## 5. Install on an iPhone (your brother's phone)

1. Open `https://YOURNAME.pythonanywhere.com` in **Safari**.
2. Tap **Share** → **Add to Home Screen** → (leave **Open as Web App** on if shown) → **Add**.
3. Open Kifaro from the home screen. It should open full screen with no Safari bar.
4. Inside the installed app: **Account → Turn on notifications** → Allow.
   iPhone only allows notifications for web apps added to the home screen.

Android: open the site in Chrome → tap **Install app** in Kifaro's top bar, or ⋮ → **Install app**.
The in-app page `/install` explains every device.

---

## 6. Project structure

```
app.py, config.py, db.py, schema.sql, wsgi.py
models/        data classes + validation (no Flask, no SQL)
repositories/  the ONLY place SQL is written (parameterised queries)
services/      pure-Python algorithms: BudgetCalculator, AlertEngine, SpendingForecaster,
               SuggestionEngine, GoalTracker, SearchService (merge sort), HistoryService,
               RecurringGenerator, UndoStack, ReportExporter, SpendingAnalyzer
routes/        thin Flask blueprints
templates/     Jinja2 HTML
static/        CSS, JavaScript modules, icons, service worker, manifest
tests/         pytest (257 tests)
tools/         contrast checker, code appendix exporter
docs/          test plan, video shot list, screenshots (proof per milestone), AI-use log
```

AI assistance (Claude) was used to generate this code; see `docs/ai_use_log.md`.
