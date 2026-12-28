# DevScope 2

DevScope turns a public GitHub username into a portfolio overview. Explore repositories by language, see activity patterns, compare two profiles and find projects that could use clearer descriptions.

## Start the app

On Windows, double-click **DevScope.exe** if you have the release build. The home page opens in your default browser. It runs on your own machine and needs no GitHub sign-in. Closing the app tabs stops the local server after about three minutes.

From the extracted source folder, run the following command with Python 3.10 or newer. The app uses only the standard library.

```sh
python server.py
```

For a browser-only version, open **DevScope.html** directly. This version uses the public GitHub API for live lookups. GitHub serves its contribution calendar separately, so the portable view uses repository creation history when no recent calendar is available. Run the Python or Windows version for live contribution calendars.

## Try it

1. On **Home**, enter a username or GitHub profile URL and choose **Analyze**. Or select **Ashu1021** under **Examples** to open a snapshot. Use the refresh icon to fetch its latest data.
2. Select **Python** in the language chart. Search for **devscope**, then click the repository name to inspect its metadata. The CSV button exports only matching rows across all pages.
3. Open **Profile review** for specific suggestions about the profile and its projects. The public profile repository check only verifies the name. It does not check README contents.
4. Select **Compare** and choose another account. **Export** offers a comparison CSV, the two profiles as JSON or a printable view. You can choose Save as PDF in the print dialog.
5. Return with **Home** or your browser’s Back button. The home page includes **Examples**, **Recent** searches and **Saved** profiles. Select **Light** or **Dark** in the upper-right corner on either screen. Your browser remembers the theme for this address.
6. Press **/** to search, **?** for help or **Esc** to dismiss a dialog or cancel a lookup.

On Home, the green tiles pulse toward the GitHub logo during a lookup. Turn on reduced motion in your device settings to skip animations. The **Analyzing** label still shows when a lookup is in progress.

## Reading the results

- The public repository count comes from the profile. Stars and forks are sums over the loaded repositories, including forks and archived projects. DevScope loads at most five pages of 100 repositories in order of latest update. A notice identifies partial results.
- Each repository with a primary language has equal weight. If two of ten repositories have a language and both use Python, Python represents 100% of the two classified projects. **View breakdown** shows the denominator and excluded records.
- The calendar counts contributions shown publicly by GitHub. Choose the latest 365, 182 or 91 days. The longest streak counts consecutive active days inside that period. The separate recent activity feed shows up to 100 public events.
- The profile review uses transparent checks on public fields. The results describe presentation and project metadata, not a developer's abilities.
- GitHub may limit unauthenticated requests. A failed lookup can fall back to a dated local copy. The desktop calendar reader also depends on the format of GitHub's public calendar page.

## Architecture

| File | Role |
| --- | --- |
| `server.py` | Starts a loopback-only HTTP server, serves the UI and accepts read-only profile lookups. |
| `github_data.py` | Validates usernames, requests public data, handles pagination, reads calendar tooltips and normalizes responses. |
| `web/model.js` | Computes repository totals, language counts and streaks. Handles filtering, sorting and CSV output. |
| `web/app.js` | Renders the interface and manages user interactions, local data and browser-only requests. |
| `web/style.css` | Responsive layouts, dark and light themes, print styles and reduced motion. |
| `build.py` | Embeds code, assets, notices and starter profiles in a portable HTML file. |
| `sample/` | Four public snapshots for the first run and offline exploration. Each stores a retrieval time. |

The app sends requests to GitHub for public profile data, repositories, events, avatars and contribution calendars. It has no analytics service or account write access. The browser stores recent searches, bookmarks, preferences and up to ten fetched profiles locally. Open **Help & shortcuts** to clear local app data. Search history and bookmarked usernames are separate from the repository export.

## Test and build

Run the Python and JavaScript tests offline. The JavaScript tests use Node.js 20 or newer. Node is optional for running the app.

```sh
python -m unittest discover -s tests
node --test tests/model.test.js
python build.py
```

For a Windows release, run the following after the HTML build in a Python virtual environment on Windows.

```sh
python -m pip install pyinstaller==6.22.3
python -m PyInstaller DevScope.spec
```

The executable is written to `dist/DevScope.exe`. Local builds are unsigned.

## Credits

[GitHub](https://github.com/) provides the public data and avatars. Quick access includes [Ashu1021](https://github.com/Ashu1021), [ggerganov](https://github.com/ggerganov), [karpathy](https://github.com/karpathy) and [torvalds](https://github.com/torvalds). These examples do not imply endorsement. The UI uses Inter, Lucide icons and the GitHub mark from Simple Icons. The assets folder contains their license notices.
