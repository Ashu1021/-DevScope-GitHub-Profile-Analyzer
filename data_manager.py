import os
from datetime import datetime
import pandas as pd
from typing import Dict, Any, List, Tuple

def format_number(n: int) -> str:
    """Format integers into readable k/M strings (e.g. 1200 -> 1.2k)."""
    if n is None:
        return "0"
    try:
        n = int(n)
    except (ValueError, TypeError):
        return "0"

    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M".replace(".0M", "M")
    elif n >= 1_000:
        return f"{n / 1_000:.1f}k".replace(".0k", "k")
    return str(n)

def calculate_account_age(created_at_iso: str) -> str:
    """Calculate account age from ISO 8601 created_at timestamp string."""
    if not created_at_iso:
        return "N/A"
    try:
        # Handle ISO strings like 2020-05-12T14:20:00Z
        clean_ts = created_at_iso.replace("Z", "+00:00")
        created_date = datetime.fromisoformat(clean_ts)
        now = datetime.now(created_date.tzinfo)
        diff_years = (now - created_date).days // 365
        if diff_years <= 0:
            months = (now - created_date).days // 30
            return f"{max(1, months)} Mos"
        return f"{diff_years} Year{'s' if diff_years > 1 else ''}"
    except Exception:
        return "N/A"

class DataManager:
    """
    Pandas-powered data processing and CSV persistence engine for DevScope.
    """
    SEARCH_HISTORY_FILE = "github_search_history.csv"
    REPOSITORIES_FILE = "github_repositories.csv"

    @staticmethod
    def process_repositories(username: str, repos_json: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Processes repository JSON list into Pandas DataFrame and computes analytics.
        """
        if not repos_json:
            df = pd.DataFrame(columns=[
                "name", "description", "language", "stargazers_count",
                "forks_count", "html_url", "updated_at"
            ])
        else:
            df = pd.DataFrame(repos_json)
            # Ensure standard required columns exist
            for col in ["description", "language", "stargazers_count", "forks_count", "html_url"]:
                if col not in df.columns:
                    df[col] = None

        # Clean null values
        df["language"] = df["language"].fillna("Other")
        df["description"] = df["description"].fillna("No description provided.")
        df["stargazers_count"] = pd.to_numeric(df["stargazers_count"], errors="coerce").fillna(0).astype(int)
        df["forks_count"] = pd.to_numeric(df["forks_count"], errors="coerce").fillna(0).astype(int)

        # 1. Total statistics
        total_repos = len(df)
        total_stars = int(df["stargazers_count"].sum()) if not df.empty else 0
        total_forks = int(df["forks_count"].sum()) if not df.empty else 0

        # 2. Language distribution breakdown
        if not df.empty:
            # Filter out non-code or generic
            valid_lang_df = df[df["language"] != "Other"]
            if not valid_lang_df.empty:
                lang_counts = valid_lang_df["language"].value_counts()
                total_lang_repos = lang_counts.sum()
                lang_distribution = {
                    lang: round((count / total_lang_repos) * 100, 1)
                    for lang, count in lang_counts.items()
                }
            else:
                lang_distribution = {"Other": 100.0}
        else:
            lang_distribution = {}

        # Top 5 languages for Tech Stack
        top_languages = list(lang_distribution.keys())[:5]

        # 3. Top repositories sorted by stars descending
        if not df.empty:
            top_repos_df = df.sort_values(by="stargazers_count", ascending=False).head(5)
            top_repos = top_repos_df.to_dict(orient="records")
        else:
            top_repos = []

        # 4. Generate AI Insights based on Pandas DataFrame metrics
        ai_insights = DataManager._generate_ai_insights(top_languages, total_repos, total_stars, total_forks)

        # 5. Export repositories to CSV
        DataManager.export_repositories(username, df)

        return {
            "df": df,
            "total_repos": total_repos,
            "total_stars": total_stars,
            "total_forks": total_forks,
            "language_distribution": lang_distribution,
            "top_languages": top_languages,
            "top_repos": top_repos,
            "ai_insights": ai_insights
        }

    @staticmethod
    def _generate_ai_insights(top_languages: List[str], total_repos: int, total_stars: int, total_forks: int) -> List[str]:
        """Dynamically generate developer insights from metrics."""
        insights = []

        if top_languages:
            primary_lang = top_languages[0]
            if primary_lang in ["JavaScript", "TypeScript", "HTML", "CSS", "Vue", "React"]:
                insights.append(f"Strong frontend expertise, heavily favoring the {primary_lang} ecosystem.")
            elif primary_lang in ["Python", "Jupyter Notebook", "R"]:
                insights.append(f"Data science and backend focus, primarily driven by {primary_lang}.")
            elif primary_lang in ["C++", "C", "Rust", "Go"]:
                insights.append(f"Systems programming emphasis with high-performance {primary_lang} code.")
            else:
                insights.append(f"Primary technical focus centered around {primary_lang} development.")
        else:
            insights.append("Versatile contributor across multi-disciplinary codebases.")

        if total_stars > 500:
            insights.append(f"High technical impact with over {format_number(total_stars)} total stars earned across repositories.")
        elif total_repos > 20:
            insights.append(f"Consistent open-source contributor with {total_repos}+ public repositories maintained.")
        else:
            insights.append("Active open-source portfolio with steady project iterations.")

        if total_forks > 50:
            insights.append("High code retention rate; repositories are widely cloned and reused.")
        else:
            insights.append("Repositories are actively maintained with clear documentation.")

        return insights

    @staticmethod
    def export_repositories(username: str, df: pd.DataFrame, filename: str = REPOSITORIES_FILE) -> str:
        """
        Export repository information to CSV file.
        Columns: Username, Repository, Description, Language, Stars, Forks, URL
        """
        if df.empty:
            export_df = pd.DataFrame(columns=[
                "Username", "Repository", "Description", "Language", "Stars", "Forks", "URL"
            ])
        else:
            export_df = pd.DataFrame({
                "Username": username,
                "Repository": df["name"],
                "Description": df["description"],
                "Language": df["language"],
                "Stars": df["stargazers_count"],
                "Forks": df["forks_count"],
                "URL": df["html_url"]
            })

        export_df.to_csv(filename, index=False)
        return filename

    @staticmethod
    def save_search_history(profile_dict: Dict[str, Any], filename: str = SEARCH_HISTORY_FILE) -> None:
        """
        Append user search into search history CSV.
        Columns: Date, Time, Username, Name, Followers, Following, Public_Repositories
        """
        now = datetime.now()
        record = {
            "Date": now.strftime("%Y-%m-%d"),
            "Time": now.strftime("%H:%M:%S"),
            "Username": profile_dict.get("login", ""),
            "Name": profile_dict.get("name") or profile_dict.get("login", ""),
            "Followers": profile_dict.get("followers", 0),
            "Following": profile_dict.get("following", 0),
            "Public_Repositories": profile_dict.get("public_repos", 0)
        }

        new_df = pd.DataFrame([record])

        if os.path.exists(filename) and os.path.getsize(filename) > 0:
            new_df.to_csv(filename, mode="a", header=False, index=False)
        else:
            new_df.to_csv(filename, index=False)

    @staticmethod
    def load_search_history(filename: str = SEARCH_HISTORY_FILE) -> pd.DataFrame:
        """Load persistent search history from CSV."""
        if os.path.exists(filename) and os.path.getsize(filename) > 0:
            try:
                return pd.read_csv(filename)
            except Exception:
                pass
        return pd.DataFrame(columns=[
            "Date", "Time", "Username", "Name", "Followers", "Following", "Public_Repositories"
        ])
