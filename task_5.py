import os
import sys
import unittest
import pandas as pd
from typing import Dict, Any, List
from github_api import GitHubAPI
from data_manager import DataManager, format_number, calculate_account_age
from data_manager import DataManager, format_number, calculate_account_age
class TestDevScope(unittest.TestCase):
    """
    Automated test suite validating key business logic, API error handling,
    Pandas processing, CSV export, and calculations.
    """

    def test_number_formatting(self):
        """Validate format_number converts numbers to readable k/M strings."""
        self.assertEqual(format_number(0), "0")
        self.assertEqual(format_number(500), "500")
        self.assertEqual(format_number(1200), "1.2k")
        self.assertEqual(format_number(3400), "3.4k")
        self.assertEqual(format_number(1500000), "1.5M")
        self.assertEqual(format_number(None), "0")

    def test_username_validation(self):
        """Validate input username checking."""
        api = GitHubAPI()
        self.assertIsNotNone(api.validate_username(""))
        self.assertIsNotNone(api.validate_username("   "))
        self.assertIsNone(api.validate_username("octocat"))

    def test_account_age_calculation(self):
        """Validate account age calculation from ISO string."""
        self.assertEqual(calculate_account_age(""), "N/A")
        # 2020 timestamp should be around 6 years ago in 2026
        age = calculate_account_age("2020-01-01T00:00:00Z")
        self.assertIn("Year", age)

    def test_language_analysis_and_pandas_processing(self):
        """Validate Pandas processing of repositories, language counts, and star calculations."""
        mock_repos = [
            {"name": "repo1", "language": "Python", "stargazers_count": 100, "forks_count": 10, "description": "Py repo", "html_url": "https://github.com/u/repo1"},
            {"name": "repo2", "language": "Python", "stargazers_count": 200, "forks_count": 20, "description": "Py repo 2", "html_url": "https://github.com/u/repo2"},
            {"name": "repo3", "language": "JavaScript", "stargazers_count": 50, "forks_count": 5, "description": "JS repo", "html_url": "https://github.com/u/repo3"},
            {"name": "repo4", "language": "HTML", "stargazers_count": 10, "forks_count": 1, "description": "HTML repo", "html_url": "https://github.com/u/repo4"}
        ]

        processed = DataManager.process_repositories("testuser", mock_repos)

        self.assertEqual(processed["total_repos"], 4)
        self.assertEqual(processed["total_stars"], 360)
        self.assertEqual(processed["total_forks"], 36)

        # Check language breakdown
        # Python: 2/4 = 50%, JS: 1/4 = 25%, HTML: 1/4 = 25%
        lang_dist = processed["language_distribution"]
        self.assertEqual(lang_dist["Python"], 50.0)
        self.assertEqual(lang_dist["JavaScript"], 25.0)

        # Check top repositories sorting (repo2 should be first with 200 stars)
        top_repos = processed["top_repos"]
        self.assertEqual(top_repos[0]["name"], "repo2")
        self.assertEqual(top_repos[0]["stargazers_count"], 200)

    def test_csv_exports(self):
        """Validate export of repositories and search history to CSV files."""
        # 1. Repositories CSV
        mock_repos = [
            {"name": "demo_repo", "language": "Python", "stargazers_count": 42, "forks_count": 5, "description": "Test", "html_url": "https://github.com/user/demo_repo"}
        ]
        df_mock = pd.DataFrame(mock_repos)
        repo_csv_path = "test_repositories.csv"
        DataManager.export_repositories("testuser", df_mock, filename=repo_csv_path)
        
        self.assertTrue(os.path.exists(repo_csv_path))
        df_read = pd.read_csv(repo_csv_path)
        self.assertEqual(len(df_read), 1)
        self.assertEqual(df_read.iloc[0]["Repository"], "demo_repo")
        self.assertEqual(df_read.iloc[0]["Username"], "testuser")

        # Cleanup test repo CSV
        if os.path.exists(repo_csv_path):
            os.remove(repo_csv_path)

        # 2. Search History CSV
        hist_csv_path = "test_search_history.csv"
        if os.path.exists(hist_csv_path):
            os.remove(hist_csv_path)

        profile = {
            "login": "octocat",
            "name": "The Octocat",
            "followers": 1000,
            "following": 5,
            "public_repos": 8
        }
        DataManager.save_search_history(profile, filename=hist_csv_path)
        self.assertTrue(os.path.exists(hist_csv_path))

        df_hist = DataManager.load_search_history(filename=hist_csv_path)
        self.assertEqual(len(df_hist), 1)
        self.assertEqual(df_hist.iloc[0]["Username"], "octocat")
        self.assertEqual(df_hist.iloc[0]["Followers"], 1000)

        # Cleanup test history CSV
        if os.path.exists(hist_csv_path):
            os.remove(hist_csv_path)

    def test_api_error_messages(self):
        """Validate human-readable API error messages."""
        api = GitHubAPI()
        # Empty user
        err = api.validate_username("")
        self.assertEqual(err, "Please enter a GitHub username.")

def run_tests():
    """Run all automated unit tests and print success confirmation."""
    print("=" * 60)
    print("Running DevScope Automated Test Suite...")
    print("=" * 60)

    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(TestDevScope)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    if result.wasSuccessful():
        print("\nALL TESTS PASSED SUCCESSFULLY\n")
        sys.exit(0)
    else:
        print("\nTEST SUITE FAILED\n")
        sys.exit(1)

def main():
    if "--test" in sys.argv:
        run_tests()
    else:
        import tkinter as tk
        from ui import DevScopeUI

        root = tk.Tk()
        app = DevScopeUI(root)
        root.mainloop()

if __name__ == "__main__":
    main()
