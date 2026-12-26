"""Read-only public GitHub data. All outbound destinations are fixed here."""
import concurrent.futures as futures
import json
import re
import time
import urllib.request
from html.parser import HTMLParser
from urllib.error import HTTPError

HANDLE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?")
USER_FIELDS = "login name avatar_url bio location company blog followers following public_repos created_at type".split()
REPO_FIELDS = ("name description language fork archived stargazers_count forks_count "
               "created_at pushed_at updated_at topics homepage open_issues_count").split()


def pick(obj, fields):
    return {key: obj.get(key) for key in fields}


class PublicError(Exception):
    pass


class Calendar(HTMLParser):
    """Join calendar cells to their accessible tooltips by id. Fail closed on markup changes."""
    def __init__(self):
        super().__init__()
        self.cells, self.counts, self.target = {}, {}, None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "td" and a.get("id") and re.fullmatch(r"\d{4}-\d{2}-\d{2}", a.get("data-date", "")):
            self.cells[a["id"]] = (a["data-date"], int(a.get("data-level", 0)))
        if tag == "tool-tip":
            self.target = a.get("for")

    def handle_data(self, data):
        if self.target:
            match = re.match(r"(No|[\d,]+) contributions?\b", data.strip(), re.I)
            if match:
                value = match[1].lower().replace(",", "")
                self.counts[self.target] = 0 if value == "no" else int(value)

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.target = None

    def rows(self):
        if not self.cells or self.cells.keys() - self.counts.keys():
            return []
        return sorted([date, self.counts[key], level] for key, (date, level) in self.cells.items())


def get(url, html=False):
    req = urllib.request.Request(url, headers={
        "User-Agent": "DevScope-Desktop/2.0",
        "Accept": "text/html" if html else "application/vnd.github+json",
        "Accept-Language": "en-US",
    })
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            content = resp.read(8_000_000).decode("utf-8")
            return content if html else json.loads(content)
    except HTTPError as exc:
        exc.close()
        if exc.code == 404:
            raise PublicError("No public GitHub profile found. Check the username.") from exc
        if exc.code in (403, 429):
            reset = exc.headers.get("X-RateLimit-Reset", "")
            when = time.strftime(" after %H:%M", time.localtime(int(reset))) if reset.isdigit() else " later"
            raise PublicError("GitHub limited this request. Try again" + when + " or open a saved profile.") from exc
        raise PublicError(f"GitHub returned HTTP {exc.code}. Try again later.") from exc
    except (OSError, ValueError) as exc:
        raise PublicError("Couldn't reach GitHub. Check your connection and retry.") from exc


def calendar(login):
    parser = Calendar()
    parser.feed(get(f"https://github.com/users/{login}/contributions", True))
    return parser.rows()


def load(login):
    if not HANDLE.fullmatch(login) or "--" in login:
        raise PublicError("Enter a valid GitHub username.")
    base = "https://api.github.com/users/" + login
    user = pick(get(base), USER_FIELDS)
    if not HANDLE.fullmatch(user["login"] or ""):
        raise PublicError("GitHub returned an invalid username.")
    repos, events, days = {}, None, []
    warnings = []
    with futures.ThreadPoolExecutor(max_workers=3) as pool:
        cal = pool.submit(calendar, login)
        activity = pool.submit(get, base + "/events/public?per_page=100")
        for page in range(1, 6):
            try:
                data = get(f"{base}/repos?type=owner&per_page=100&sort=updated&page={page}")
            except PublicError:
                if not repos:
                    raise
                break
            for row in data:
                if (row.get("owner", {}).get("login", "").lower() == user["login"].lower()
                        and not row.get("private")):
                    repos[row["id"]] = pick(row, REPO_FIELDS)
            if len(data) < 100 or len(repos) >= user["public_repos"]:
                break
        try:
            events = [dict(type=e["type"], repo=e["repo"]["name"], date=e["created_at"])
                      for e in activity.result()]
        except (PublicError, KeyError, TypeError):
            warnings.append("Public events are temporarily unavailable.")
        try:
            days = cal.result()
        except (PublicError, ValueError, TypeError):
            pass
    if not days:
        warnings.append("GitHub did not provide a contribution calendar.")
    return dict(user=user, repos=list(repos.values()), events=events, days=days,
                fetched=int(time.time()*1000), warnings=warnings)
