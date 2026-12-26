import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import github_data as gh
from build import build


class CalendarTests(unittest.TestCase):
    def test_tooltips_are_joined_by_id_and_dates_are_sorted(self):
        parser = gh.Calendar()
        parser.feed("""
        <td data-date="2026-05-02" id="a" data-level="4"></td>
        <td data-date="2026-05-01" id="b" data-level="0"></td>
        <tool-tip for="b">No contributions on May 1st.</tool-tip>
        <tool-tip for="a">1,120 contributions on May 2nd.</tool-tip>
        """)
        self.assertEqual(parser.rows(), [["2026-05-01", 0, 0], ["2026-05-02", 1120, 4]])

    def test_missing_tooltips_do_not_fabricate_zero_activity(self):
        parser = gh.Calendar()
        parser.feed('<td data-date="2026-05-02" id="a" data-level="0"></td>')
        self.assertEqual(parser.rows(), [])


class LookupTests(unittest.TestCase):
    @patch('github_data.get')
    def test_invalid_input_never_triggers_a_request(self, get):
        for value in ["-user", "user/repo", "name--alias", "x"*40, ""]:
            with self.assertRaises(gh.PublicError):
                gh.load(value)
        get.assert_not_called()

    @patch('github_data.get')
    def test_pagination_deduplicates_rows_and_drops_private_data(self, get):
        def reply(url, html=False):
            if html:
                return ""
            if "events/public" in url:
                return []
            if "/repos?" in url:
                seq = range(100) if url.endswith("page=1") else [99, 100, 101]
                return [dict(id=i, name=str(i), private=i==101, owner=dict(login="tester")) for i in seq]
            return dict(login="tester", public_repos=101)
        get.side_effect = reply
        data = gh.load("Tester")
        self.assertEqual(len(data["repos"]), 101)
        self.assertEqual(data["repos"][-1]["name"], "100")
        self.assertTrue(data["warnings"])

    @patch('github_data.get')
    def test_unavailable_activity_preserves_repositories(self, get):
        def reply(url, html=False):
            if url.endswith("tester") and not html:
                return dict(login="tester", public_repos=0)
            if "/repos?" in url:
                return []
            raise gh.PublicError("Busy")
        get.side_effect = reply
        data = gh.load("tester")
        self.assertEqual(data["repos"], [])
        self.assertIsNone(data["events"])
        self.assertEqual(len(data["warnings"]), 2)

    @patch('urllib.request.urlopen')
    def test_rate_limit_message(self, request):
        request.side_effect = HTTPError("https://api.github.com", 429, "Busy", {}, None)
        with self.assertRaisesRegex(gh.PublicError, "limited"):
            gh.get("https://api.github.com/users/tester")

    def test_self_contained_build(self):
        html = build().decode()
        self.assertIn("data:font/woff2;base64,", html)
        self.assertNotIn("%%SAMPLES%%", html)
        self.assertNotIn("<script src=", html)


if __name__ == "__main__":
    unittest.main()
