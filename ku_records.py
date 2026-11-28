"""Read academic records for the active MY.KU account."""
import argparse
import base64
import json
import re
import sys
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from ku_subject import APP_KEY, ensure_token

BASE_URL = "https://my.ku.th/myku/api/"


class Records:
    def __init__(self, token, timeout):
        self.token = token
        self.timeout = timeout
        self.claims = json.loads(base64.urlsafe_b64decode(token.split(".")[1] + "==="))

    def student(self, claim):
        value = self.claims.get(claim)
        if not value:
            raise ValueError(f"Active KU session has no {claim} claim")
        return value

    def read(self, endpoint, params=None, *, body=None):
        url = BASE_URL + endpoint
        if params:
            url += "?" + urlencode(params)
        headers = {"x-access-token": self.token, "app-key": APP_KEY}
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode()
        try:
            with urlopen(Request(url, data=data, headers=headers), timeout=self.timeout) as response:
                result = json.load(response)
        except (OSError, ValueError) as exc:
            raise ValueError(f"{endpoint}: request failed ({getattr(exc, 'code', type(exc).__name__)})") from None
        if not isinstance(result, dict):
            raise ValueError(f"{endpoint}: unexpected response")
        if "code" in result and str(result["code"]).lower() != "success":
            raise ValueError(f"{endpoint}: KU returned {result['code']}")
        return result

    def term(self, args):
        return {"academicYear": args.year, "semester": args.semester, "stdId": self.student("stdid")}

    def grades(self, args):
        student = {"stdId": self.student("stdid")}
        return {
            "cumulative": self.read("stddashboard/gpax", student)["results"],
            "term_gpa": self.read("stddashboard/gpachart", student)["results"],
            "course_grades": self.read("std-profile/checkGrades", {"idcode": self.student("idcode")})["results"],
        }

    def announcements(self, args):
        rows = self.read("advisor/getAnnounceStd", self.term(args))["results"]
        codes = set(args.codes)
        rows = [row for row in rows if not codes or row["subject_code"] in codes
                or row["subject_code"].split("-")[0] in codes]
        found = {row["subject_code"] for row in rows}
        found.update(code.split("-")[0] for code in tuple(found))
        return {"scope": "account-term", "announcements": rows, "codes_without_matches": sorted(codes - found)}

    def enrollment_history(self, args):
        student = self.student("stdid")
        if args.year:
            years = [args.year]
        else:
            data = self.read("enroll/getEnrollYear", body={"stdId": int(student)})
            years = sorted({str(row["year"]) for row in data["enrollYear"]}, reverse=True)
        results = {}
        for year in years:
            for semester in ([args.semester] if args.semester is not None else ["2", "1", "0"]):
                results[f"{year}/{semester}"] = self.read("enroll/searchEnrollResult", body={
                    "academicYear": year, "semester": semester, "stdid": str(student),
                })
        return results

    def exams(self, args):
        return self.read("cls-exam/searchCheckExamRoomByStdCode", body={
            "textSearch": self.student("idcode"), "academicYear": int(args.year),
            "semester": int(args.semester), "examType": args.exam_type,
        })

    def scores(self, args):
        return {section: self.read("eva-grading-student/student/statistic-scores",
                                   {"section_id": section}) for section in args.section_ids}

    def prerequisites(self, args):
        term = self.term(args)
        return {code: self.read("enroll/checkNewPreCo", dict(term, subjectCode=code))["results"]
                for code in args.codes}

    def section_detail(self, args):
        term = self.term(args)
        sections = self.read("enroll/searchSection", dict(term, subjectCode=args.code))["sections"]
        if args.section:
            sections = [row for row in sections if str(row["sectionCode"]) == args.section]
        return [{"section": row, "detail": self.read("enroll/searchSectionDetail", {
            "stdId": term["stdId"], "sectionId": row["sectionId"],
        })["sectionDetail"]} for row in sections]

    def registration_window(self, args):
        return self.read("enroll/checkScheduleEnroll", self.term(args))["results"]


def subject_code(value):
    if not re.fullmatch(r"[0-9]{8}(?:-[0-9]{2})?", value):
        raise argparse.ArgumentTypeError("expected an 8-digit course code with optional curriculum suffix")
    return value


def curriculum_code(value):
    value = subject_code(value)
    if "-" not in value:
        raise argparse.ArgumentTypeError("include the curriculum suffix, e.g. 01204313-65")
    return value


def academic_year(value):
    if not re.fullmatch(r"[0-9]{4}", value):
        raise argparse.ArgumentTypeError("expected a four-digit academic year")
    return value


def positive_int(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("expected a positive number")
    return number


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=positive_int, default=15, help="seconds per request")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("grades", help="cumulative GPA, term GPA and course grades")
    announcements = commands.add_parser("announcements", help="announcements visible to this account for a term")
    announcements.add_argument("codes", nargs="*", type=subject_code)
    history = commands.add_parser("enrollment-history", help="actual enrollment results across terms")
    exams = commands.add_parser("exams", help="exam room lookup for the active account")
    exams.add_argument("--exam-type", default="", help="KU exam type filter (default: all)")
    scores = commands.add_parser("scores", help="published scores and statistics for MY.KU section IDs")
    scores.add_argument("section_ids", nargs="+", type=positive_int)
    prerequisites = commands.add_parser("prerequisites", help="course PRE/CO rules and account-specific results")
    prerequisites.add_argument("codes", nargs="+", type=curriculum_code)
    detail = commands.add_parser("section-detail", help="section eligibility, group quotas and schedule")
    detail.add_argument("code", type=curriculum_code)
    detail.add_argument("--section", help="section number displayed in MY.KU")
    windows = commands.add_parser("registration-window", help="account registration dates and times")
    for command in (announcements, history, exams, prerequisites, detail, windows):
        command.add_argument("--year", type=academic_year, required=command is not history)
        command.add_argument("--semester", choices=("0", "1", "2"), required=command is not history)
    return parser


def private_fields_removed(value):
    if isinstance(value, list):
        return [private_fields_removed(item) for item in value]
    if isinstance(value, dict):
        return {key: private_fields_removed(item) for key, item in value.items()
                if str(key).lower().replace("_", "") not in {"stdid", "stdcode", "studentid", "studentcode", "idcode"}}
    return value


def main():
    args = build_parser().parse_args()
    try:
        records = Records(ensure_token(), args.timeout)
        handler = getattr(records, args.command.replace("-", "_"))
        result = private_fields_removed(handler(args))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (RuntimeError, ValueError, KeyError, IndexError) as exc:
        print(f"KU records: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
