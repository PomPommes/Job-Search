#!/usr/bin/env python3
"""Vienna finance job alert bot.

Checks job boards for new part-time / entry-level finance jobs in Vienna and
pushes each new one to your phone via ntfy. Remembers what it has already sent
in seen.json so you only get each job once.

Usage:
    python jobbot.py            # normal run: notify about new jobs
    python jobbot.py --dry-run  # print matches, send nothing, save nothing
    python jobbot.py --test     # send one test notification
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.error
import urllib.request

NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "")  # keep secret: anyone with the name can read it
NTFY_SERVER = os.environ.get("NTFY_SERVER", "https://ntfy.sh")
SEEN_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "seen.json")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")

# ---------------------------------------------------------------- filters ---
# Search terms sent to the job boards (each is a separate search).
SEARCH_TERMS = [
    "finance", "controlling", "accounting", "buchhaltung", "rechnungswesen",
    "audit", "wirtschaftsprüfung", "steuerberatung", "tax", "treasury",
    "bank", "banking", "corporate finance", "investment", "asset management",
    "risk management", "financial analyst", "M&A", "private equity",
    "fp&a", "kredit", "versicherung", "werkstudent", "praktikum finance",
]

# A job title must contain at least one of these (case-insensitive) ...
TITLE_MUST_MATCH = [
    "financ", "finanz", "controll", "accounting", "accountant", "buchhalt",
    "rechnungswesen", "audit", "prüfung", "pruefung", "assurance", "tax",
    "steuer", "treasury", "bank", "invest", "asset", "portfolio", "fund",
    "risk", "risiko", "kredit", "credit", "m&a", "deal", "valuation",
    "equity", "capital", "kapitalmarkt", "fp&a", "analyst", "reporting",
    "versicherung", "insurance", "wealth", "vermögen", "börse", "trading",
    "fixed income", "payment", "zahlungsverkehr", "kreditor", "debitor",
    "consolidat", "konsolid", "bilanz", "economic", "ökonom",
]

# ... and none of these (too senior / needs a certification you don't have yet).
TITLE_EXCLUDE = [
    "senior", "sr.", "head", "leitung", "leiter", "lead", "director",
    "direktor", "chief", "cfo", "teamleit", "abteilungsleit", "manager:in mit",
    "principal", "partner", "geschäftsführ", "prokurist", "expert",
    "bilanzbuchhalter", "lohnverrechn", "personalverrechn", "steuerberater:in",
    "steuerberater (", "wirtschaftsprüfer:in", "wirtschaftsprüfer (",
    "lehrling", "lehre ", "fundrais", "engineer", "entwickler", "developer",
    "pflege", "verkauf", "sales", "mit erfahrung", "erfahrene", "jurist",
    "arzt", "ärzt", "legal", "datenschutz", "medizin", "it-", "infosec", "schadenreferent",
]


def title_ok(title: str) -> bool:
    t = title.lower()
    if any(x in t for x in TITLE_EXCLUDE):
        return False
    # "Manager" roles are usually senior, unless explicitly junior
    if "manager" in t and "junior" not in t:
        return False
    # qualified tax advisers are senior; trainee tax advisers (Anwärter) are fine
    if "steuerberater" in t and "anwärter" not in t:
        return False
    return any(x in t for x in TITLE_MUST_MATCH)


# ---------------------------------------------------------------- helpers ---
def http_get(url: str) -> str:
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept-Language": "de-AT,de;q=0.9,en;q=0.8"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


# ---------------------------------------------------------------- sources ---
# karriere.at filter IDs: employmentTypes 3961 = Teilzeit, 3963 = Praktika
KARRIERE_FILTERS = "employmentTypes%5B%5D=3961&employmentTypes%5B%5D=3963"


def source_karriere():
    jobs = {}
    for term in SEARCH_TERMS:
        slug = urllib.parse.quote(term.lower())
        url = f"https://www.karriere.at/jobs/{slug}/wien?{KARRIERE_FILTERS}"
        try:
            html = http_get(url)
            start = html.index("window.VUE_INITIAL_STATE = ") + 27
            state, _ = json.JSONDecoder().raw_decode(html, start)
            items = state["jobsSearchList"]["activeItems"]["items"]
        except Exception as e:  # one failing search shouldn't stop the rest
            print(f"[karriere.at] '{term}' failed: {e}", file=sys.stderr)
            continue
        for it in items:
            j = it.get("jobsItem")
            if not j:
                continue
            jobs["karriere:" + j["id"]] = {
                "title": j.get("title", ""),
                "company": (j.get("company") or {}).get("name", ""),
                "type": j.get("employmentTypes", ""),
                "salary": j.get("salary", ""),
                "date": j.get("date", ""),
                "url": j.get("link", ""),
                "source": "karriere.at",
            }
        time.sleep(1.5)  # be polite
    return jobs


SOURCES = [source_karriere]


# ----------------------------------------------------------------- notify ---
def notify(title: str, message: str, url: str = "", tags: str = "moneybag"):
    headers = {"Title": title.encode("utf-8"), "Tags": tags, "Priority": "high"}
    if url:
        headers["Click"] = url
        headers["Actions"] = f"view, Open job, {url}"
    req = urllib.request.Request(f"{NTFY_SERVER}/{NTFY_TOPIC}",
                                 data=message.encode("utf-8"), headers=headers)
    for attempt in range(4):  # retry if ntfy rate-limits us
        try:
            urllib.request.urlopen(req, timeout=30).read()
            return
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 3:
                raise
            time.sleep(10 * (attempt + 1))


def describe(job):
    bits = [job["company"], job["type"], job["salary"], job["date"],
            f"via {job['source']}"]
    return "\n".join(b for b in bits if b)


# ------------------------------------------------------------------- main ---
def main():
    args = set(sys.argv[1:])
    if not NTFY_TOPIC and "--dry-run" not in args:
        sys.exit("Set the NTFY_TOPIC environment variable (or GitHub secret) first.")
    if "--test" in args:
        notify("Job bot is working ✅",
               f"You'll get alerts on topic {NTFY_TOPIC}.", tags="white_check_mark")
        print("Test notification sent.")
        return

    dry = "--dry-run" in args
    first_run = not os.path.exists(SEEN_FILE)
    seen = {} if first_run else json.load(open(SEEN_FILE))

    found = {}
    for src in SOURCES:
        found.update(src())
    matches = {k: v for k, v in found.items() if title_ok(v["title"])}
    new = {k: v for k, v in matches.items() if k not in seen}
    print(f"{len(found)} listings scanned, {len(matches)} match, {len(new)} new")

    if dry:
        for v in matches.values():
            print(f"- {v['title']} | {describe(v)} | {v['url']}".replace("\n", " · "))
        return

    if first_run:
        # Don't spam dozens of old jobs: send one summary, then only new ones.
        notify("Job bot started 🚀",
               f"Tracking {len(matches)} current matching jobs in Vienna. "
               "From now on you'll get a push for every new one.",
               tags="rocket")
    else:
        for k, v in new.items():
            try:
                notify(v["title"], describe(v), v["url"])
            except Exception as e:
                print(f"notify failed: {e}", file=sys.stderr)
                matches.pop(k)  # not marked seen -> retried next run
            time.sleep(0.5)

    now = int(time.time())
    for k in matches:
        seen.setdefault(k, now)
    # forget jobs older than 90 days to keep the file small
    seen = {k: t for k, t in seen.items() if now - t < 90 * 86400}
    with open(SEEN_FILE, "w") as f:
        json.dump(seen, f, indent=0, sort_keys=True)


if __name__ == "__main__":
    main()
