# DevScope 2.0 · GitHub Profile Analyzer

Explore a developer’s public repositories, compare two profiles and see how activity changes over time. DevScope runs locally with Python and JavaScript. You can try it without a GitHub account or API key.

**[Download the latest release](https://github.com/Ashu1021/-DevScope-GitHub-Profile-Analyzer/releases/latest)** · [Source code](v2/) · [Technical guide](v2/README.md) · [Test suite](v2/tests/)

Start on **Home** with a GitHub username, profile URL or example. Choose **Light** or **Dark** in the upper-right corner. After analysis, the dashboard shows repositories, languages and activity.

![Sample analysis of the public karpathy profile showing repository counts, contributions and primary languages](docs/devscope-overview.png)

## Run it locally

From the repository root, use Python 3.10 or newer.

```sh
python v2/server.py
```

The home page opens in your browser. The Python server uses only the standard library. To run the packaged Windows app, open **DevScope.exe** from the release. The Windows build is unsigned.

For a portable version, download **DevScope.html** and open it locally. The portable version uses repository creation history when a recent contribution calendar is unavailable.

## Explore a profile

- On **Home**, enter a username or GitHub profile URL and select **Analyze**. You can also open a profile from **Examples**, **Recent** or **Saved**.
- Choose **Light** or **Dark** on either screen. Your browser remembers your choice for this address.
- **Filter repositories** by language, keywords, topics and fork status.
- **Compare** two accounts side by side. Review stars, forks, primary languages and contributions in the same view.
- **Review a portfolio** for missing project descriptions, links and topics. The checklist uses rules that you can inspect in the code.
- **Export** filtered repositories to CSV, download a JSON snapshot or print a report.

## How the analysis works

The [Python client](v2/github_data.py) reads up to five pages of public repositories, removes duplicate repository IDs and normalizes the fields used by the dashboard. It collects recent public events and reads GitHub’s contribution calendar separately. DevScope flags incomplete results if the account has more than 500 repositories or a page fails to load.

The [JavaScript analysis module](v2/web/model.js) calculates language shares, aggregates stars and forks, and finds the longest streak of active days in a selected period. Each repository with a primary language contributes one observation.

**Why the denominator matters** — In the [sample above](v2/sample/karpathy.json), GitHub identified a primary language for 56 of 63 repositories. Python was primary in 26, so it accounts for **46.4% of classified repositories**. The breakdown reports the seven unclassified repositories separately. This statistic measures how often a language appears as the primary language across projects.

## Run the tests

The offline tests cover app startup, pagination, missing data, aggregation, streaks, input validation, filtering, CSV output and the portable build. The JavaScript tests require Node.js 20 or newer.

```sh
cd v2
python -m unittest discover -s tests
node --test tests/model.test.js
```

## Versions

The current application and build instructions are in [v2](v2/README.md). The original Python, pandas and Tkinter application remains at the repository root. See the [version 1 guide](README-v1.md) for its dependencies and launch command.
