"""Prevent stale or inconsistent aggregate measurements in the benchmark index."""
import csv
from io import StringIO
import re
from unittest import TestCase

from report import HERE, COLUMNS, records, read


class ReportTests(TestCase):
    def test_snapshot(self):
        buffer = StringIO()
        writer = csv.writer(buffer,lineterminator="\n")
        writer.writerow(COLUMNS)
        writer.writerows(records())
        self.assertEqual(buffer.getvalue(), (HERE/"results.csv").read_text("utf8"))

    def test_validation_totals(self):
        rows = {(r["language"],r["subset"]): r for r in read("validation.csv")}
        for lang in ("en","ar","fr"):
            for key in ("words","clips","base_edits","candidate_edits","routed"):
                self.assertEqual(int(rows[lang,"all"][key]),
                                 sum(int(rows[lang,k][key]) for k in ("read","noise","conversation")))
        for key, expected in (("words",33011),("clips",3411),("base_edits",2825),
                              ("candidate_edits",2336),("routed",1136)):
            self.assertEqual(sum(int(rows[l,"all"][key]) for l in ("en","ar","fr")),expected)

    def test_links(self):
        for doc in [*HERE.glob("*.md"), HERE.parent/"docs/precision-benchmark.md"]:
            for link in re.findall(r"\]\(([^)]+)\)",doc.read_text("utf8")):
                if not link.startswith(("http:", "https:", "#")):
                    self.assertTrue((doc.parent/link.split("#")[0]).exists(), (doc,link))
