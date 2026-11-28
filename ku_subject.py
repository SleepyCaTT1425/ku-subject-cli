#!/usr/bin/env python3
"""
KU Subject Lookup
Usage:
  python ku_subject.py 01355119-64 01355203-64
  python ku_subject.py 01355119 01355203 --cohort 64
  python ku_subject.py 01355119 --year 2569 --semester summer --all-types
"""

import json
import sys
import argparse
import time
import io
import re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from colorama import init as _colorama_init

import ku_login
import ku_paths

_colorama_init()  # enable ANSI on Windows; we use raw escape codes for true color

# ── Catppuccin Mocha palette ──────────────────────────────────────────────────

RESET    = "\033[0m"
BOLD     = "\033[1m"
DIM_MOD  = "\033[2m"

def _fg(r, g, b): return f"\033[38;2;{r};{g};{b}m"

ROSEWATER = _fg(245, 224, 220)
FLAMINGO  = _fg(242, 205, 205)
PINK      = _fg(245, 194, 231)
MAUVE     = _fg(203, 166, 247)
RED       = _fg(243, 139, 168)
MAROON    = _fg(235, 160, 172)
PEACH     = _fg(250, 179, 135)
YELLOW    = _fg(249, 226, 175)
GREEN     = _fg(166, 227, 161)
TEAL      = _fg(148, 226, 213)
SKY       = _fg(137, 220, 235)
SAPPHIRE  = _fg(116, 199, 236)
BLUE      = _fg(137, 180, 250)
LAVENDER  = _fg(180, 190, 254)
TEXT      = _fg(205, 214, 244)
SUBTEXT1  = _fg(186, 194, 222)
SUBTEXT0  = _fg(166, 173, 200)
OVERLAY2  = _fg(147, 153, 178)
OVERLAY1  = _fg(127, 132, 156)
OVERLAY0  = _fg(108, 112, 134)
SURFACE2  = _fg( 88,  91, 112)

# Force UTF-8 output on Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

# ── Config ────────────────────────────────────────────────────────────────────

PROJECT_DIR = ku_paths.PROJECT_DIR
CONFIG_DIR = ku_paths.config_dir()
STATE_DIR = ku_paths.state_dir()

AUTH_FILE = CONFIG_DIR / "ku-auth.json"
BASE_URL    = "https://my.ku.th"
API_PATH    = "/myku/api/enroll/openSubjectForEnroll"
APP_KEY     = __import__("os").environ.get("KU_APP_KEY", "")
CAMPUS_CODE = "B"

SEMESTER_MAP = {"summer": "0", "1": "1", "2": "2", "0": "0"}
DEFAULT_CODE_GROUP_NAME = "Ungrouped"
_GROUP_HEADER_RE = re.compile(r"^\[([^\[\]]+)\]$")


def _auth_file_path() -> Path:
    return ku_paths.prefer_migrated_path(AUTH_FILE.name, CONFIG_DIR)


def _safe_code_label(code: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in code).strip("_") or "query"


def _raw_dump_path(code: str, output_dir: Path | None = None) -> Path:
    root = output_dir or STATE_DIR
    root.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    base = root / f"ku-subject-raw-{_safe_code_label(code)}-{stamp}.json"
    if not base.exists():
        return base
    for idx in range(1, 1000):
        candidate = root / f"ku-subject-raw-{_safe_code_label(code)}-{stamp}-{idx}.json"
        if not candidate.exists():
            return candidate
    raise RuntimeError("could not allocate unique raw dump path")


def _write_raw_dump(code: str, url: str, response: dict, output_dir: Path | None = None) -> Path:
    path = _raw_dump_path(code, output_dir)
    payload = {
        "fetchedAt": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "query": code,
        "url": url,
        "response": response,
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path

# ── Token helpers ─────────────────────────────────────────────────────────────

def read_token_from_file() -> str | None:
    """Read accesstoken from ku-auth.json. Returns None if missing/unreadable."""
    return ku_login.read_saved_token()

def token_expires_in(token: str) -> int:
    """Return seconds until token expires. Negative = already expired."""
    return ku_login.token_expires_in(token)


def ensure_token() -> str:
    """Return a valid token from the shared KU auth runtime."""
    token = read_token_from_file()
    if token and token_expires_in(token) > 60:
        return token
    token = ku_login.refresh()
    if token and token_expires_in(token) > 60:
        return token
    token = ku_login.login()
    if not token or token_expires_in(token) <= 0:
        sys.exit("[error] KU auth refresh ran but token still invalid.")
    return token

# ── API ───────────────────────────────────────────────────────────────────────

def fetch_course(code: str, year: str, semester: str, token: str, save_raw: bool = False, timeout: float = 10) -> dict:
    url = (f"{BASE_URL}{API_PATH}"
           f"?query={code}&academicYear={year}&semester={semester}"
           f"&campusCode={CAMPUS_CODE}&section=")
    req = Request(url, headers={
        "x-access-token": token,
        "app-key": APP_KEY,
    })
    try:
        with urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if save_raw:
                _write_raw_dump(code, url, data)
            return data
    except HTTPError as e:
        data = {"error": e.code, "code_query": code}
        if save_raw:
            _write_raw_dump(code, url, data)
        return data

# ── Formatting ─────────────────────────────────────────────────────────────────

def _normalize_course_query_token(token: str, cohort: str) -> tuple[str | None, str | None]:
    token = str(token or "").strip()
    if not token:
        return None, None
    if ":" in token:
        base, suffix = token.rsplit(":", 1)
        if not base or not suffix:
            return None, None
        return f"{base}-{suffix}", None
    if token.endswith("-"):
        base = token[:-1]
        if not base:
            return None, None
        return None, base
    if "-" not in token[5:]:
        if cohort:
            return f"{token}-{cohort}", None
        return None, token
    return token, None


def parse_grouped_code_input(
    raw: str,
    cohort: str,
    *,
    default_group_name: str = DEFAULT_CODE_GROUP_NAME,
) -> tuple[list[dict], bool, str | None]:
    groups: list[dict] = []
    group_lookup: dict[str, dict] = {}
    current_group: dict | None = None
    used_group_headers = False

    def ensure_group(name: str) -> dict:
        key = name.casefold()
        existing = group_lookup.get(key)
        if existing is not None:
            return existing
        group = {
            "name": name,
            "specific_codes": [],
            "wildcard_bases": [],
        }
        group_lookup[key] = group
        groups.append(group)
        return group

    for lineno, raw_line in enumerate(str(raw or "").splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("[") or line.endswith("]"):
            match = _GROUP_HEADER_RE.fullmatch(line)
            if not match:
                return [], False, f"Invalid group header on line {lineno}."
            group_name = match.group(1).strip()
            if not group_name:
                return [], False, f"Invalid group header on line {lineno}."
            current_group = ensure_group(group_name)
            used_group_headers = True
            continue

        target_group = current_group or ensure_group(default_group_name)
        for token in line.split():
            specific_code, wildcard_base = _normalize_course_query_token(token, cohort)
            if specific_code:
                target_group["specific_codes"].append(specific_code)
            elif wildcard_base:
                target_group["wildcard_bases"].append(wildcard_base)

    parsed_groups = [group for group in groups if group["specific_codes"] or group["wildcard_bases"]]
    if not parsed_groups:
        return [], False, "Please enter at least one course code."
    return parsed_groups, used_group_headers, None


def _split_property_codes(value: str | None) -> list[str]:
    if not value:
        return []
    parts = [str(value)]
    for sep in (",", ";", "|"):
        next_parts: list[str] = []
        for part in parts:
            next_parts.extend(part.split(sep))
        parts = next_parts
    return [part.strip() for part in parts if part.strip()]


def _restriction_lines(section: dict) -> list[str]:
    lines: list[str] = []
    flag = str(section.get("flagRegisCon") or "").strip()
    props = _split_property_codes(section.get("property"))
    non_props = _split_property_codes(section.get("nonProperty"))
    status_code = str(section.get("studentStatusCode") or "").strip()
    status_text = str(section.get("type") or "").strip()

    if flag:
        lines.append(f"reg-cond: {flag}")
    if props:
        lines.append(f"allowed majors: {', '.join(props)}")
    if non_props:
        lines.append(f"blocked majors: {', '.join(non_props)}")
    if flag.upper() == "Y" and not props and not non_props:
        lines.append("restriction mode: unknown")
    if status_code:
        if status_text:
            lines.append(f"student-status: {status_code} ({status_text})")
        else:
            lines.append(f"student-status: {status_code}")
    return lines


def _normalized_token(value: str | None) -> str:
    return str(value or "").strip().upper()


def _major_token_parts(value: str | None) -> tuple[str, ...]:
    token = _normalized_token(value)
    if not token:
        return ()
    return tuple(part for part in token.split("-") if part)


def _major_token_faculty_prefix(parts: tuple[str, ...]) -> str:
    if not parts:
        return ""
    prefix_chars: list[str] = []
    for ch in parts[0]:
        if ch.isalpha():
            prefix_chars.append(ch)
        else:
            break
    return "".join(prefix_chars)


def _major_token_descriptor(value: str | None) -> dict[str, str | None] | None:
    parts = _major_token_parts(value)
    if not parts:
        return None
    first = parts[0]
    second = parts[1] if len(parts) > 1 else None
    faculty = _major_token_faculty_prefix(parts) or None

    if first == "ALL":
        return {
            "faculty": None,
            "major": None,
            "year": second if second and second.isdigit() else None,
        }

    if second and second.isdigit():
        if first.isalpha():
            return {"faculty": first, "major": None, "year": second}
        return {"faculty": faculty, "major": first, "year": second}

    if second == "ALL":
        if first.isalpha():
            return {"faculty": first, "major": None, "year": None}
        return {"faculty": faculty, "major": first, "year": None}

    return {"faculty": faculty, "major": first, "year": None}


def _section_matches_allowed_major(section: dict, allowed_major: str | None) -> bool:
    if not allowed_major:
        return True
    allowed_major_norm = _normalized_token(allowed_major)
    return allowed_major_norm in {_normalized_token(token) for token in _split_property_codes(section.get("property"))}

def _major_token_maybe_matches(user_major: str, token: str) -> bool:
    user = _major_token_descriptor(user_major)
    rule = _major_token_descriptor(token)
    if not user or not rule:
        return False
    if rule["major"] is not None:
        if user["major"] is not None:
            if user["major"] != rule["major"]:
                return False
        elif user["faculty"] != rule["faculty"]:
            return False
    elif rule["faculty"] is not None and user["faculty"] != rule["faculty"]:
        return False
    rule_year = rule["year"]
    user_year = user["year"]
    return rule_year is None or user_year is None or rule_year == user_year


def _major_token_definitely_matches(user_major: str, token: str) -> bool:
    user = _major_token_descriptor(user_major)
    rule = _major_token_descriptor(token)
    if not user or not rule:
        return False
    if not _major_token_maybe_matches(user_major, token):
        return False
    rule_year = rule["year"]
    user_year = user["year"]
    if rule_year is not None and user_year is None:
        return False
    if rule["major"] is not None:
        return user["major"] == rule["major"]
    if rule["faculty"] is not None:
        return user["faculty"] == rule["faculty"]
    return True


def _section_matches_for_major(section: dict, user_major: str | None) -> bool:
    if not user_major:
        return True
    flag = _normalized_token(section.get("flagRegisCon"))
    props = _split_property_codes(section.get("property"))
    non_props = _split_property_codes(section.get("nonProperty"))
    if flag == "N":
        return True
    if props:
        return any(_major_token_maybe_matches(user_major, token) for token in props)
    if non_props:
        return not any(_major_token_definitely_matches(user_major, token) for token in non_props)
    return False


def _filter_sections(
    sections: list[dict],
    *,
    normal_only: bool,
    allowed_major: str | None = None,
    for_major: str | None = None,
) -> list[dict]:
    filtered = sections
    if normal_only:
        filtered = [s for s in filtered if s["type"] == "ปกติ"]
    if allowed_major:
        filtered = [s for s in filtered if _section_matches_allowed_major(s, allowed_major)]
    if for_major:
        filtered = [s for s in filtered if _section_matches_for_major(s, for_major)]
    return filtered


def _filter_reason(normal_only: bool, allowed_major: str | None, for_major: str | None) -> str:
    reasons: list[str] = []
    if normal_only:
        reasons.append("ปกติ")
    if allowed_major:
        reasons.append(f"allowed-major {allowed_major}")
    if for_major:
        reasons.append(f"for-major {for_major}")
    if not reasons:
        return "no matching sections"
    return "no matching sections for " + ", ".join(reasons)


def _print_sections(sections: list) -> None:
    """Print section rows (shared by normal and wildcard rendering)."""
    R = RESET
    for s in sections:
        seats    = int(s["seats"])
        enrolled = int(s["enrolled"])
        avail    = max(0, seats - enrolled)
        if avail > 0:
            tag = f"{GREEN}[{enrolled}/{seats} : ว่าง {avail}]{R}"
        else:
            tag = f"{RED}[{enrolled}/{seats} : เต็ม]{R}"
        print(f"  {OVERLAY1}หมู่ {OVERLAY1}{BOLD}{s['sec']:>3}{R}  {OVERLAY2}{s['type']:<6}{R}  {tag}")
        for slot in s["schedule"].split(","):
            print(f"           {BLUE}{slot.strip()}{R}")
        print(f"           {LAVENDER}อาจารย์: {s['teacher']}{R}")
        for line in _restriction_lines(s):
            print(f"           {PEACH}{line}{R}")


def format_results(
    results: list,
    normal_only: bool,
    *,
    allowed_major: str | None = None,
    for_major: str | None = None,
) -> None:
    found = [r for r in results if r.get("found")]
    not_found = [r for r in results if not r.get("found")]

    for course in found:

        # ── Wildcard (multi-cohort) course ─────────────────────────────────
        if course.get("is_wildcard"):
            R = RESET
            cohort_groups = [
                {
                    **g,
                    "sections": _filter_sections(
                        g["sections"],
                        normal_only=normal_only,
                        allowed_major=allowed_major,
                        for_major=for_major,
                    ),
                }
                for g in course["cohorts"]
            ]
            cohort_groups = [g for g in cohort_groups if g["sections"]]

            if not cohort_groups:
                not_found.append({
                    "code":   course["code_base"],
                    "nameTh": course.get("nameTh"),
                    "nameEn": course.get("nameEn"),
                    "reason": _filter_reason(normal_only, allowed_major, for_major),
                })
                continue

            all_sections   = [s for g in cohort_groups for s in g["sections"]]
            total_seats    = sum(int(s["seats"])    for s in all_sections)
            total_enrolled = sum(int(s["enrolled"]) for s in all_sections)
            total_avail    = sum(max(0, int(s["seats"]) - int(s["enrolled"])) for s in all_sections)
            avail_str      = f"{GREEN}ว่าง {total_avail}{R}" if total_avail > 0 else f"{RED}เต็ม{R}"

            print(f"\n{SURFACE2}{'─'*60}{R}")
            print(f"  {MAUVE}{BOLD}{course['code_base']}{R}  {TEXT}{BOLD}{course['nameTh']}{R}")
            print(f"  {SUBTEXT1}{course['nameEn']}{R}  {OVERLAY1}|  {course['credits']} หน่วยกิต{R}")
            print(f"  {OVERLAY0}รวม {len(all_sections)} หมู่  |  รับ {total_seats}  |  ลงทะเบียนแล้ว {total_enrolled}  |{R}  {avail_str}")
            if course.get("replaces"):
                print(f"  {PEACH}แทนวิชา: {course['replaces']}{R}")
            print()

            for g_idx, g in enumerate(cohort_groups):
                secs   = g["sections"]
                g_avail = sum(max(0, int(s["seats"]) - int(s["enrolled"])) for s in secs)
                g_avail_str = f"{GREEN}ว่าง {g_avail}{R}" if g_avail > 0 else f"{RED}เต็ม{R}"
                if g_idx > 0:
                    print(f"  {SURFACE2}{'·'*56}{R}")


                g_cohort = g["cohort"]
                if g_cohort:
                    print(f"  {OVERLAY1}── cohort {PEACH}{BOLD}-{g_cohort}{R}  "
                          f"{OVERLAY1}({len(secs)} หมู่  |{R}  {g_avail_str}{OVERLAY1}){R}")
                _print_sections(secs)
            print()
            continue

        # ── Normal (single-cohort) course ──────────────────────────────────
        sections = _filter_sections(
            course["sections"],
            normal_only=normal_only,
            allowed_major=allowed_major,
            for_major=for_major,
        )
        if not sections:
            not_found.append({
                "code":    course["code"],
                "nameTh":  course.get("nameTh"),
                "nameEn":  course.get("nameEn"),
                "reason":  _filter_reason(normal_only, allowed_major, for_major),
            })
            continue

        total_seats    = sum(int(s["seats"])    for s in sections)
        total_enrolled = sum(int(s["enrolled"]) for s in sections)

        R = RESET
        print(f"\n{SURFACE2}{'─'*60}{R}")
        print(f"  {MAUVE}{BOLD}{course['code']}{R}  {TEXT}{BOLD}{course['nameTh']}{R}")
        print(f"  {SUBTEXT1}{course['nameEn']}{R}  {OVERLAY1}|  {course['credits']} หน่วยกิต{R}")
        total_avail = sum(max(0, int(s["seats"]) - int(s["enrolled"])) for s in sections)
        avail_str = f"{GREEN}ว่าง {total_avail}{R}" if total_avail > 0 else f"{RED}เต็ม{R}"
        print(f"  {OVERLAY0}{len(sections)} หมู่  |  รับ {total_seats}  |  ลงทะเบียนแล้ว {total_enrolled}  |{R}  {avail_str}")
        if course.get("replaces"):
            print(f"  {PEACH}แทนวิชา: {course['replaces']}{R}")

        print()

        _print_sections(sections)

    if not_found:
        R = RESET
        print(f"\n{SURFACE2}{'─'*60}{R}")
        print(f"  {MAROON}{BOLD}ไม่พบข้อมูล (not offered this semester):{R}")
        for r in not_found:
            name    = f"  {TEXT}{r['nameTh']}{R}"          if r.get("nameTh") else ""
            name_en = f"  {SUBTEXT0}({r['nameEn']}){R}"   if r.get("nameEn") else ""
            reason  = f"  {OVERLAY1}{r['reason']}{R}"      if r.get("reason") else ""
            print(f"    {YELLOW}{BOLD}{r['code']}{R}{name}{name_en}{reason}")

# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Look up KU subjects via the my.ku.th API.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  # codes already include cohort suffix
  python ku_subject.py 01355119-64 01355203-64 01355209-64

  # codes without suffix — add --cohort as global default
  python ku_subject.py 01355119 01355203 01355209 --cohort 64

  # mixed cohorts — use code:cohort syntax per code
  python ku_subject.py 01355107:64 01355107:67 01355119:64

  # mix inline and global default
  python ku_subject.py 01355107:64 01355107:67 01355119 --cohort 64

  # wildcard: trailing dash fetches all cohorts
  python ku_subject.py 01355119-

  # wildcard: bare code without --cohort also fetches all cohorts
  python ku_subject.py 01355119

  # different semester / year
  python ku_subject.py 01355119-64 --year 2568 --semester 2

  # include พิเศษ (special) sections (default shows ปกติ only)
  python ku_subject.py 01355119-64 --all-types

auth:
  A valid session is read from ku-auth.json (same directory as this script).
  If the file is missing or the token has expired, a browser window opens
  automatically and waits for you to log in to my.ku.th, then saves the session.
        """
    )
    parser.add_argument("codes", nargs="+",
                        help="One or more course codes. Accepted forms: "
                             "01355119-64 (suffix included), "
                             "01355119:64 (colon for per-code cohort), "
                             "01355119- (trailing dash = wildcard, all cohorts), "
                             "01355119 (bare; uses --cohort if given, else wildcard).")
    parser.add_argument("--cohort", default=None, metavar="N",
                        help="Default cohort suffix for codes that have no suffix. "
                             "Per-code cohort (01355119:64) takes priority over this.")
    parser.add_argument("--year", default="2569", metavar="YYYY",
                        help="Academic year in Buddhist Era (default: 2569).")
    parser.add_argument("--semester", default="summer",
                        choices=["summer", "0", "1", "2"],
                        help="Semester: summer/0 = ภาคฤดูร้อน, 1 = ภาคต้น, 2 = ภาคปลาย "
                             "(default: summer).")
    parser.add_argument("--all-types", action="store_true",
                        help="Include พิเศษ (special) sections. "
                             "By default only ปกติ (regular) sections are shown.")
    parser.add_argument("--allowed-major", default=None, metavar="CODE",
                        help="Exact raw property token filter only, e.g. E09, E09-All, or ALL-All. Does not expand hierarchy.")
    parser.add_argument("--for-major", default=None, metavar="CODE",
                        help="Eligibility check for a major, e.g. E09. Expands hierarchy, so E09 matches ALL-All, E-All, and E09-All when allowed.")
    parser.add_argument("--save-raw", action="store_true",
                        help="Save each raw openSubjectForEnroll response to new JSON file in state/. Never overwrites.")
    args = parser.parse_args()

    # Normalise codes
    # Accepted forms: 01355119-64  /  01355119:64  /  01355119- (wildcard)  /
    #                 01355119 (bare: uses --cohort if given, else wildcard)
    specific_codes: list[str] = []
    wildcard_bases: list[str] = []
    for c in args.codes:
        if ":" in c:                        # inline cohort: 01355119:64
            base, sfx = c.rsplit(":", 1)
            specific_codes.append(f"{base}-{sfx}")
        elif c.endswith("-"):               # explicit wildcard: 01355119-
            wildcard_bases.append(c[:-1])
        elif "-" not in c[5:]:              # bare code — no cohort suffix
            if args.cohort:
                specific_codes.append(f"{c}-{args.cohort}")
            else:
                wildcard_bases.append(c)   # fetch all cohorts
        else:
            specific_codes.append(c)

    semester = SEMESTER_MAP[args.semester]

    # Token — auto login if needed
    token = ensure_token()
    ttl   = token_expires_in(token)
    if ttl < 300:
        print(f"[warn] Token expires in {ttl}s — will need to renew soon.")

    total = len(specific_codes) + len(wildcard_bases)
    print(f"Fetching {total} course(s)  |  ปีการศึกษา {args.year}  |  "
          f"{'ภาคฤดูร้อน' if args.semester == 'summer' else 'ภาค'+args.semester}")

    # Build fetch list: specific codes + wildcard queries (base + "-")
    wildcard_fetch = {f"{base}-": base for base in wildcard_bases}
    all_fetch = specific_codes + list(wildcard_fetch.keys())

    # Parallel fetch
    raw: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=min(len(all_fetch), 8)) as pool:
        futures = {pool.submit(fetch_course, code, args.year, semester, token, args.save_raw): code
                   for code in all_fetch}
        for future in as_completed(futures):
            code = futures[future]
            raw[code] = future.result()

    def make_sections(api_results):
        return sorted(
            [
                {
                    "sec":      s["sectionCode"],
                    "type":     s["stdStatusTh"],
                    "schedule": s["coursedateth"],
                    "seats":    s["totalSeat"],
                    "enrolled": s["totalRegistered"],
                    "teacher":  s["teacherNameEn"],
                    "flagRegisCon": s.get("flagRegisCon"),
                    "property": s.get("property"),
                    "nonProperty": s.get("nonProperty"),
                    "studentStatusCode": s.get("studentStatusCode"),
                    "midterm":  s.get("midternDate", "-"),
                    "final":    s.get("finalDate", "-"),
                }
                for s in api_results
            ],
            key=lambda s: int(s["sec"]) if s["sec"].isdigit() else s["sec"],
        )

    # Check for auth errors
    for code in all_fetch:
        if raw[code].get("error") == 401:
            sys.exit("[error] 401 Unauthorized — token may have expired mid-run.")

    # Parse specific codes (preserve input order)
    results = []
    for code in specific_codes:
        d = raw[code]
        if not d.get("results"):
            results.append({"code": code, "found": False})
            continue
        first = d["results"][0]
        results.append({
            "code":     code,
            "found":    True,
            "nameTh":   first["subjectNameTh"],
            "nameEn":   first["subjectNameEn"],
            "credits":  first["maxCredit"],
            "replaces": first.get("relateSubjectCode"),
            "sections": make_sections(d["results"]),
        })

    # Parse wildcard codes — group sections by cohort suffix
    for base in wildcard_bases:
        d = raw.get(f"{base}-", {})
        if not d.get("results"):
            results.append({"code": base, "found": False})
            continue

        first = d["results"][0]

        cohort_map: dict[str, list] = {}
        for s in d["results"]:
            subj   = s.get("subjectCode", "")
            cohort = subj.rsplit("-", 1)[-1] if "-" in subj[5:] else ""
            cohort_map.setdefault(cohort, []).append(s)

        def _cohort_key(c):
            try: return -int(c)
            except ValueError: return 0

        cohort_groups = [
            {
                "cohort":   c,
                "code":     f"{base}-{c}" if c else base,
                "sections": make_sections(secs),
            }
            for c, secs in sorted(cohort_map.items(), key=lambda kv: _cohort_key(kv[0]))
            if c
        ]

        if not cohort_groups and "" in cohort_map:
            cohort_groups = [{"cohort": None, "code": base, "sections": make_sections(cohort_map[""])}]

        if cohort_groups:
            results.append({
                "code_base":   base,
                "found":       True,
                "is_wildcard": True,
                "nameTh":      first["subjectNameTh"],
                "nameEn":      first["subjectNameEn"],
                "credits":     first["maxCredit"],
                "replaces":    first.get("relateSubjectCode"),
                "cohorts":     cohort_groups,
            })
        else:
            results.append({"code": base, "found": False})

    format_results(
        results,
        normal_only=not args.all_types,
        allowed_major=args.allowed_major,
        for_major=args.for_major,
    )

if __name__ == "__main__":
    main()
