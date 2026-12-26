# DevScope – GitHub Developer Profile Analyzer

**DevScope** is a high-performance, dark glassmorphic desktop application built in Python that analyzes GitHub developer profiles, repository statistics, language distributions, and public activity in real time.

---

## 🎨 UI & Design Architecture

The interface matches the exact **Modern Glassmorphic** developer dashboard design specified in `DESIGN.md` and `screen.png`:
- **Background & Surfaces**: Deep midnight navy `#0e1323` foundation with dark glass containers (`#161b2b`, `#1a1f30`, `#25293a`).
- **Accent Colors**: Primary gradient (`#adc6ff` to `#4d8eff`), Secondary purple (`#d0bcff`), and Tertiary cyan (`#4cd7f6`).
- **Typography Hierarchy**: Segoe UI / Inter for primary titles and body text, Geist for metadata labels, and Consolas / JetBrains Mono for code badges.
- **Visual Visualizations**:
  - Custom `Tkinter.Canvas` 360° ring chart for **Language Distribution**.
  - Dynamic AI Insights panel generated based on repository metrics.
  - Interactive top repository cards with live links opening in the system web browser.
  - Persistent search history viewer window.

---

## 🚀 Setup Instructions & Requirements

### Prerequisites
- Python 3.9 or higher

### Installation
1. Open a terminal in the project root directory.
2. Install the required Python packages:

```bash
pip install -r requirements.txt
```

*Dependencies*: `requests`, `pandas`, `pillow`, `customtkinter`.

---

## 💻 How to Run

Launch the DevScope Desktop Application GUI:

```bash
python task_5.py
```

### Features:
1. Enter any public GitHub username (e.g. `octocat`, `torvalds`, or your username) in the top search box and click **Analyze** or press `Enter`.
2. View real-time user avatar, bio, follower/following statistics, total stars, total forks, account age, language breakdown doughnut chart, recent public events, and top repositories.
3. Click on any repository title or **Open GitHub Profile ↗** button to open the page directly in your browser.
4. Click **Export CSV** to save repository details to `github_repositories.csv`.
5. Click **View Search History** to inspect past analyzed profiles saved to `github_search_history.csv`.

---

## 🧪 How to Test

Run the automated test suite in headless mode:

```bash
python task_5.py --test
```

### Test Validations:
- Number formatting (`format_number`) e.g., `1200` → `1.2k`, `1500000` → `1.5M`.
- Username string validation.
- Account age calculation from ISO 8601 timestamps.
- Pandas processing: language percentage calculation, total star aggregation, and top repository star sorting.
- CSV export and read operations (`github_repositories.csv` and `github_search_history.csv`).
- GitHub API error message generation (404 Not Found, 403 Rate Limit, Request Timeout, Connection Error).

Upon successful execution of all tests, the terminal prints:
`ALL TESTS PASSED SUCCESSFULLY`

---

## 📡 Explanation of API Integration (`github_api.py`)

The `GitHubAPI` class encapsulates all HTTP communication with the GitHub REST API v3:
- **Endpoints Used**:
  - `GET https://api.github.com/users/{username}`: Retrieves user profile metadata (avatar, bio, followers, following, created_at, public_repos).
  - `GET https://api.github.com/users/{username}/repos?per_page=100&sort=updated`: Fetches up to 100 recent public repositories.
  - `GET https://api.github.com/users/{username}/events/public?per_page=30`: Fetches recent public activity events (pushes, stars, forks, issues, PRs).
- **HTTP Headers Enforced**:
  - `Accept: application/vnd.github+json`
  - `X-GitHub-Api-Version: 2026-03-10`
  - `User-Agent: DevScope-GitHub-Analyzer`
  - Optional `Authorization: Bearer <GITHUB_TOKEN>` if the environment variable `GITHUB_TOKEN` is present.
- **Error Handling**:
  - **Empty input**: Prompt `"Please enter a GitHub username."`
  - **404 Not Found**: `"GitHub user not found"`
  - **403 Rate Limit**: `"GitHub API rate limit reached. Remaining requests: {X}"`
  - **Timeout / Network Error**: `"GitHub request timed out."` / `"Unable to connect to GitHub."`

---

## 📊 Explanation of Pandas Usage (`data_manager.py`)

Pandas (`pd.DataFrame`) powers all statistical calculations and data transformations:
1. **DataFrame Construction**: Converts raw repository JSON lists into structured DataFrames.
2. **Language Distribution**: Uses `value_counts()` on the `language` column to calculate precise percentage distributions across all repositories.
3. **Star & Fork Aggregation**: Calculates total stars using `df['stargazers_count'].sum()` and total forks using `df['forks_count'].sum()`.
4. **Top Repositories Ranking**: Sorts the DataFrame using `df.sort_values(by='stargazers_count', ascending=False)` to extract top starred repositories.
5. **Dynamic AI Insight Generation**: Evaluates DataFrame metrics against rules to generate natural language developer highlights.

---

## 💾 Explanation of File I/O & Persistence

- **`github_repositories.csv`**:
  - Automatically created/updated when analyzing a user or clicking **Export CSV**.
  - Columns: `Username`, `Repository`, `Description`, `Language`, `Stars`, `Forks`, `URL`.
- **`github_search_history.csv`**:
  - Appends every analyzed user profile timestamped with date and time.
  - Columns: `Date`, `Time`, `Username`, `Name`, `Followers`, `Following`, `Public_Repositories`.
  - Displayed visually inside the app via the **View Search History** window.
