import os
import requests
from typing import Dict, Any, Tuple, Optional, List

class GitHubAPI:
    """
    GitHub REST API integration client for DevScope.
    Implements endpoints for profile, repositories, and public activity
    with comprehensive error handling and custom request headers.
    """
    BASE_URL = "https://api.github.com"

    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self.session = requests.Session()

    def _get_headers(self) -> Dict[str, str]:
        """Construct required GitHub API headers."""
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2026-03-10",
            "User-Agent": "DevScope-GitHub-Analyzer"
        }
        token = os.getenv("GITHUB_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def validate_username(self, username: str) -> Optional[str]:
        """Validate input username string."""
        if not username or not username.strip():
            return "Please enter a GitHub username."
        return None

    def fetch_user_data(self, username: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """
        Fetch user profile data from GitHub.
        Returns (profile_dict, error_message)
        """
        validation_err = self.validate_username(username)
        if validation_err:
            return None, validation_err

        username = username.strip()
        url = f"{self.BASE_URL}/users/{username}"

        try:
            response = self.session.get(url, headers=self._get_headers(), timeout=self.timeout)
            
            if response.status_code == 404:
                return None, "GitHub user not found"
            elif response.status_code == 403:
                remaining = response.headers.get("X-RateLimit-Remaining", "0")
                return None, f"GitHub API rate limit reached. Remaining requests: {remaining}"
            elif response.status_code >= 500:
                return None, f"GitHub server error (HTTP {response.status_code}). Please try again later."
            elif response.status_code != 200:
                return None, f"GitHub API error (HTTP {response.status_code}): {response.reason}"

            return response.json(), None

        except requests.exceptions.Timeout:
            return None, "GitHub request timed out."
        except requests.exceptions.ConnectionError:
            return None, "Unable to connect to GitHub. Check your internet connection."
        except requests.exceptions.RequestException as e:
            return None, f"Network error occurred: {str(e)}"

    def fetch_user_repos(self, username: str) -> Tuple[Optional[List[Dict[str, Any]]], Optional[str]]:
        """
        Fetch user public repositories from GitHub (up to 100 recent repos).
        Returns (repo_list, error_message)
        """
        validation_err = self.validate_username(username)
        if validation_err:
            return None, validation_err

        username = username.strip()
        url = f"{self.BASE_URL}/users/{username}/repos?per_page=100&sort=updated"

        try:
            response = self.session.get(url, headers=self._get_headers(), timeout=self.timeout)

            if response.status_code == 404:
                return None, "GitHub user not found"
            elif response.status_code == 403:
                remaining = response.headers.get("X-RateLimit-Remaining", "0")
                return None, f"GitHub API rate limit reached. Remaining requests: {remaining}"
            elif response.status_code >= 500:
                return None, f"GitHub server error (HTTP {response.status_code}). Please try again later."
            elif response.status_code != 200:
                return None, f"GitHub API error (HTTP {response.status_code}): {response.reason}"

            return response.json(), None

        except requests.exceptions.Timeout:
            return None, "GitHub request timed out."
        except requests.exceptions.ConnectionError:
            return None, "Unable to connect to GitHub. Check your internet connection."
        except requests.exceptions.RequestException as e:
            return None, f"Network error occurred: {str(e)}"

    def fetch_user_events(self, username: str) -> Tuple[Optional[List[Dict[str, Any]]], Optional[str]]:
        """
        Fetch recent public events/activity for user.
        Returns (events_list, error_message)
        """
        validation_err = self.validate_username(username)
        if validation_err:
            return None, validation_err

        username = username.strip()
        url = f"{self.BASE_URL}/users/{username}/events/public?per_page=30"

        try:
            response = self.session.get(url, headers=self._get_headers(), timeout=self.timeout)

            if response.status_code != 200:
                return [], None

            return response.json(), None

        except requests.exceptions.RequestException:
            return [], None
