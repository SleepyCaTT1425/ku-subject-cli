# KU Subject CLI

**English** · [ภาษาไทย](README.th.md)

Query MY.KU course offerings and academic records from a Python CLI, with results that an agent can use to answer questions across courses.

## Demo · Ask Codex

These screenshots show actual Codex sessions using KU Subject CLI. The results reflect MY.KU at the time of capture.

### 1. Check term announcements

![Codex summarizes three MY.KU announcements for semester 2569/2](docs/portfolio/announcements.png)

`ku_records.py announcements` uses `getAnnounceStd` to fetch the account's announcement feed for the selected term. Codex summarizes the three Google Classroom notices shown here.

### 2. Review course and enrollment status

![Codex summarizes registered credits, sections, seats and course announcements](docs/portfolio/seats.png)

Codex combines `enrollment-history` (`searchEnrollResult`), section lookups (`openSubjectForEnroll`) and the announcement feed. The screenshot shows the enrollment summary and the first rows of the section table.

## Setup

Requires Python 3.10+. Install dependencies with `python -m pip install -r requirements.txt`. The offline demo requires no KU account or network call to MY.KU.

For live queries, use an authorized KU account and set `KU_APP_KEY` locally. Install the browser runtime with `python -m playwright install chromium`. Copy `config/ku-credentials.example.json` to `config/ku-credentials.json` and fill in your local values. Keep credentials and session files out of Git.

```sh
python ku_subject.py --help
python ku_records.py --help
```

The [records command guide](docs/agent-runtimes/ku-records.md) covers grades, prerequisites, registration history and more.
