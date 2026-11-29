# KU Subject CLI

**English** · [ภาษาไทย](README.th.md)

Query MY.KU course offerings and academic records from a Python CLI, with results that an agent can use to answer questions across courses.

## Demo · Ask Codex

Two illustrated chat workflows using fictional data.

### 1. Check announcements for registered courses

![Illustrated Codex workflow with two course announcements and one course without a match](docs/portfolio/announcements.png)

`enrollment-history` reads course codes via `searchEnrollResult`. `announcements` fetches the account's term feed once via `getAnnounceStd` and filters it locally. Run `python demo.py` after installing dependencies to reproduce the offline announcement filter.

### 2. Check seats in a section

![Illustrated Codex workflow showing 18 registrations out of 30 seats](docs/portfolio/seats.png)

`ku_subject.py` reads section times and capacity via `openSubjectForEnroll`. This example has 12 seats available.

## Setup

Requires Python 3.10+. Install dependencies with `python -m pip install -r requirements.txt`. The offline demo requires no KU account or network call to MY.KU.

For live queries, use an authorized KU account and set `KU_APP_KEY` locally. Install the browser runtime with `python -m playwright install chromium`. Copy `config/ku-credentials.example.json` to `config/ku-credentials.json` and fill in your local values. Keep credentials and session files out of Git.

```sh
python ku_subject.py --help
python ku_records.py --help
```

The [records command guide](docs/agent-runtimes/ku-records.md) covers grades, prerequisites, registration history and more.
