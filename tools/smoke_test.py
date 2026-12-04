"""Smoke test against a RUNNING Kifaro server (no extra libraries needed).

Run:   python tools/smoke_test.py                      (default http://127.0.0.1:5000)
       python tools/smoke_test.py https://NAME.pythonanywhere.com

It logs in as the demo account (create it with `python seed_demo.py`), opens
every main page and checks each one answers 200 OK. Used by GitHub Actions
to prove the real server starts and works, not just the unit tests.
"""
import http.cookiejar
import re
import sys
import urllib.parse
import urllib.request

PUBLIC = ["/login", "/register", "/install", "/offline", "/sw.js", "/manifest.webmanifest"]
PRIVATE = ["/", "/transactions/", "/transactions/new", "/transactions/search?q=petrol",
           "/budget/", "/budget/edit", "/insights/", "/forecast/", "/goal/", "/history/",
           "/categories/", "/categories/tailor", "/recurring/", "/alerts/", "/account",
           "/reports/", "/reports/monthly", "/reports/transactions.csv", "/api/categories"]


def main(base: str) -> int:
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    failures = 0

    def get(path):
        try:
            with opener.open(base + path, timeout=20) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, ""

    for path in PUBLIC:
        status, _ = get(path)
        print(f"{'OK  ' if status == 200 else 'FAIL'} {status} {path}")
        failures += status != 200

    # Log in like a browser: read the CSRF token from the form, then POST it.
    _, page = get("/login")
    token = re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)
    data = urllib.parse.urlencode({"csrf_token": token, "username": "demo",
                                   "password": "demo1234"}).encode()
    # Over HTTPS, Flask-WTF also checks that the form came from this site
    # (the Referer header), as a real browser would show. Send it too.
    request = urllib.request.Request(base + "/login", data=data,
                                     headers={"Referer": base + "/login"})
    with opener.open(request, timeout=20) as r:
        logged_in = "Hi demo" in r.read().decode("utf-8", "replace")
    print(f"{'OK  ' if logged_in else 'FAIL'} login as demo")
    failures += not logged_in

    for path in PRIVATE:
        status, _ = get(path)
        print(f"{'OK  ' if status == 200 else 'FAIL'} {status} {path}")
        failures += status != 200

    print("All pages OK." if not failures else f"{failures} check(s) failed.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main((sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5000").rstrip("/")))
