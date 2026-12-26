'use strict';
// The same calculations power the dashboard, comparisons, review and exports.
const Model = (() => {
  const handle = /^[a-z0-9](?:[a-z0-9-]{0,37}[a-z0-9])?$/i;
  function username(value) {
    let s = String(value).trim();
    const match = s.match(/^(?:https?:\/\/)?(?:www\.)?github\.com\/([^/?#]+)\/?(?:[?#].*)?$/i);
    if (match) s = match[1];
    else s = s.replace(/^@/, '');
    return handle.test(s) && !s.includes('--') ? s : '';
  }
  function stats(data) {
    const byLang = new Map();
    let stars = 0,
      forks = 0,
      known = 0;
    for (const r of data.repos) {
      stars += r.stargazers_count;
      forks += r.forks_count;
      if (r.language) {
        known++;
        byLang.set(r.language, (byLang.get(r.language) || 0) + 1);
      }
    }
    const langs = [...byLang.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
    return {
      stars,
      forks,
      known,
      langs,
      originals: data.repos.filter((r) => !r.fork),
      partial: data.repos.length < data.user.public_repos,
    };
  }
  function activity(days, span = 365) {
    const rows = days.slice(-span);
    let total = 0,
      active = 0,
      longest = 0,
      streak = 0,
      best = null;
    for (const [day, n] of rows) {
      total += n;
      active += n > 0 ? 1 : 0;
      streak = n > 0 ? streak + 1 : 0;
      longest = Math.max(longest, streak);
      if (n && (!best || best[1] < n)) best = [day, n];
    }
    return { rows, total, active, longest, best };
  }
  function filterRepos(repos, { query = '', language = '', kind = '', sort = 'stars' } = {}) {
    const q = query.trim().toLowerCase();
    const result = repos.filter(
      (r) =>
        (!q || [r.name, r.description, ...(r.topics || [])].join(' ').toLowerCase().includes(q)) &&
        (!language || (r.language || 'Unspecified') === language) &&
        (!kind || (kind === 'original' ? !r.fork : kind === 'fork' ? r.fork : r.archived)),
    );
    const updated = (a, b) =>
      (b.pushed_at || b.updated_at || '').localeCompare(a.pushed_at || a.updated_at || '');
    const compare = {
      stars: (a, b) => b.stargazers_count - a.stargazers_count,
      forks: (a, b) => b.forks_count - a.forks_count,
      updated,
      name: (a, b) => a.name.localeCompare(b.name),
      newest: (a, b) => b.created_at.localeCompare(a.created_at),
    };
    return result.sort(
      (a, b) => (compare[sort] || compare.stars)(a, b) || updated(a, b) || a.name.localeCompare(b.name),
    );
  }
  function csv(login, rows) {
    const cell = (v) => {
      let s = String(v ?? '');
      if (/^[\s\uFEFF]*[=+\-@]|^[\t\r\n]/.test(s)) s = "'" + s;
      return '"' + s.replaceAll('"', '""') + '"';
    };
    const table = [
      [
        'Owner',
        'Repository',
        'Description',
        'Language',
        'Stars',
        'Forks',
        'Is fork',
        'Archived',
        'Last push',
        'Topics',
        'URL',
      ],
    ];
    for (const r of rows)
      table.push([
        login,
        r.name,
        r.description,
        r.language,
        r.stargazers_count,
        r.forks_count,
        r.fork,
        r.archived,
        r.pushed_at,
        (r.topics || []).join(' '),
        'https://github.com/' + login + '/' + encodeURIComponent(r.name),
      ]);
    return '\uFEFF' + table.map((row) => row.map(cell).join(',')).join('\r\n');
  }
  return { username, stats, activity, filterRepos, csv };
})();
if (typeof module !== 'undefined') module.exports = Model;
