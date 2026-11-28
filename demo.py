"""Offline example of collecting course announcements with the records client."""
import json
from argparse import Namespace
from unittest.mock import patch

from ku_records import Records


def main():
    records = Records("demo.eyJzdGRpZCI6MX0.demo", timeout=5)
    example = {"results": [
        {"subject_code": "00000001-00", "announce_subject_th": "Sample lecture moved to Monday"},
        {"subject_code": "00000002-00", "announce_subject_th": "Sample lab materials are available"},
        {"subject_code": "00000003-00", "announce_subject_th": "Unrequested course"},
    ]}
    query = Namespace(year="2569", semester="2", codes=["00000001", "00000002", "00000004"])
    with patch.object(records, "read", return_value=example):
        print(json.dumps(records.announcements(query), indent=2))


if __name__ == "__main__":
    main()
