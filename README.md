# KU Subject CLI

A Python CLI for querying MY.KU course data in batches. It surfaces course sections,
meeting times and seat counts. Authenticated record lookups cover announcements,
grades, enrollment history, exam rooms, scores, prerequisites, and registration windows.

## Offline demo

Install the dependencies and run `python demo.py`. It demonstrates filtering a single
announcement feed for multiple course codes, including a missing match, with fictional records.
It needs no KU account or API access.

## Setup

Python 3.10+ is required. Install dependencies with `python -m pip install -r requirements.txt`.
For local browser-backed authentication install Chromium with `python -m playwright install chromium`.

Live queries require an authorized KU account and a legitimate MY.KU application key.
Set `KU_APP_KEY` in the local environment. For the existing automated login flow,
copy `config/ku-credentials.example.json` to `config/ku-credentials.json` and fill
the values on your own machine. Treat the file as a local secret. Authentication
creates local session state. Keep credentials, session state and real response data out of Git.

```sh
python ku_subject.py --help
python ku_records.py --help
```

See [the records command guide](docs/agent-runtimes/ku-records.md) for examples.
