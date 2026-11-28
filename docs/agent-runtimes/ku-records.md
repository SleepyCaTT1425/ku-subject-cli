# KU Academic Records CLI

Run `python ku_records.py --help` from the project root. Commands reuse the active MY.KU account and emit JSON. They make academic data lookups only. Keep the output private because it may include grades, scores and registration records.

| Command | Example arguments |
| --- | --- |
| `grades` | GPA by term, GPAX and all available course grades |
| `announcements` | `01355108 01355109 --year 2569 --semester 2` |
| `enrollment-history` | `--year 2569 --semester 1` or omit both filters for all available years and terms |
| `exams` | `--year 2569 --semester 2` |
| `scores` | One or more MY.KU section IDs, obtainable from `section-detail` |
| `prerequisites` | `01204313-65 --year 2569 --semester 2` |
| `section-detail` | `01204313-65 --section 2 --year 2569 --semester 2` |
| `registration-window` | `--year 2569 --semester 2` |

The announcement list covers what KU exposes to the active account for the requested term. A missing course is reported separately and does not establish that it has no announcements. Scores can be empty when nothing has been published. PRE/CO is queried once per course and preserves grouped rules and the account result. Section details preserve the KU eligibility fields and raw group quota notation. The registration window is informational.

The enrollment and exam lookups use read-only POST endpoints. Use `--timeout SECONDS` before the subcommand to set the per-request timeout.
