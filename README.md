# Vienna finance job alerts

Every 15 minutes this bot searches karriere.at for **part-time (Teilzeit) and internship (Praktikum)** finance jobs in **Vienna** that suit a WU BBE student or graduate. It sends a push to your phone through **ntfy** for every new posting.

It covers accounting, controlling, audit, tax trainee roles, banking, treasury, risk, FP&A, M&A and insurance. It filters out senior, manager, certified and non-finance titles.

## Setup (about 10 minutes, free)

1. **Phone:** install the **ntfy** app (iOS or Android) and tap **+**. Subscribe to the topic name you received; it's not stored in this repo, so keep it private. Anyone who knows the topic name can read your alerts.
2. **GitHub:** create a new **public** repository. Public repos get unlimited free Actions minutes, while a private repo would exceed the free quota at every-15-minute runs. Your topic name stays private because it lives in a secret.
3. Upload all files from this folder, including the hidden `.github/workflows/jobbot.yml` and `seen.json`.
4. In the repo, go to **Settings → Secrets and variables → Actions → New repository secret**. Name it `NTFY_TOPIC` and set the value to your topic name.
5. Open the **Actions** tab, enable workflows if prompted, choose **Vienna finance job alerts**, then **Run workflow**. After that it runs on its own every ~15 minutes.

## Tuning

Everything is at the top of `jobbot.py`:
- `SEARCH_TERMS`: what gets searched
- `TITLE_MUST_MATCH`: words a job title needs to contain (at least one)
- `TITLE_EXCLUDE`: words that disqualify a job

Run `python jobbot.py --dry-run` to see what currently matches without sending anything.

## Notes

- GitHub's scheduled runs can be delayed by 5–15 minutes when GitHub is busy.
- StepStone and Indeed block bots, and the AMS job board requires a login, so they're not included.
- For LinkedIn, set up a job alert in the LinkedIn app. Search "Finance", location Wien, filter Part-time + Internship + Entry level, and choose push notifications. Scraping LinkedIn breaks their terms and gets accounts banned.
