'use strict';
const $ = (id) => document.getElementById(id);
const esc = (s) =>
  String(s ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
const fmt = (n) => Number(n).toLocaleString('en-US');
const compact = (n) =>
  n < 10000 ? fmt(n) : Intl.NumberFormat('en', { notation: 'compact', maximumFractionDigits: 1 }).format(n);
const icon = (name, w = 18) =>
  `<svg aria-hidden="true" class="icon" width="${w}" height="${w}" viewBox="0 0 24 24" fill="${name === 'github' ? 'currentColor' : 'none'}" stroke="${name === 'github' ? 'none' : 'currentColor'}" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">${icons[name] || ''}</svg>`;
const dt = (time, kind = 'date') =>
  !time
    ? '—'
    : new Date(time).toLocaleDateString('en-US', {
        month: 'short',
        year: 'numeric',
        ...(kind === 'date' ? { day: 'numeric' } : {}),
        timeZone: 'UTC',
      });
const signedLink = (url, label, cls = '') =>
  `<a class="${cls}" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${label}</a>`;
const home = (login) => 'https://github.com/' + encodeURIComponent(login);
const repoURL = (r) => home(current.user.login) + '/' + encodeURIComponent(r.name);
const fieldOptions = (options, value) =>
  options
    .map(
      ([id, label]) =>
        `<option value="${esc(id)}" ${id === value ? 'selected' : ''}>${esc(label)}</option>`,
    )
    .join('');
const palette = ['#52dfaf', '#8b91ff', '#ffc36b', '#f580a5', '#59bffb', '#607085'];
const hosted = location.protocol === 'http:' && location.hostname === '127.0.0.1';
const key = 'devscope.v2.';
function get(k, fallback) {
  try {
    return JSON.parse(localStorage.getItem(key + k)) ?? fallback;
  } catch {
    return fallback;
  }
}
function put(k, value) {
  try {
    localStorage.setItem(key + k, JSON.stringify(value));
    return true;
  } catch {
    return false;
  }
}
function cache(d) {
  const login = d.user.login.toLowerCase();
  memory.set(login, d);
  const ids = [login, ...get('cache', []).filter((x) => x !== login)].slice(0, 10);
  try {
    for (const old of get('cache', []))
      if (!ids.includes(old)) localStorage.removeItem(key + 'data.' + old);
    if (put('data.' + login, d)) put('cache', ids);
  } catch {}
}
const memory = new Map();
const readCache = (id) =>
  memory.get(id) || get('data.' + id, null) || (Object.hasOwn(examples, id) ? examples[id] : null);
const searchForm = $('searchForm');
let current = null,
  stats = null,
  second = null,
  view = 'home',
  span = 365,
  page = 1,
  mode = get('theme', 'dark') === 'light' ? 'light' : 'dark',
  saved = get('saved', []),
  historyList = get('history', []),
  pending,
  filters = { query: '', language: '', kind: '', sort: 'stars' },
  timer,
  lastFocus,
  topSort = 'stars';
function applyTheme() {
  document.documentElement.dataset.theme = mode;
  for (const b of document.querySelectorAll('[data-act="theme"]'))
    b.setAttribute('aria-pressed', String(b.dataset.id === mode));
}
function setup() {
  for (const b of document.querySelectorAll('[data-act="theme"]'))
    b.innerHTML =
      icon(b.dataset.id === 'light' ? 'sun' : 'moon', 16) + '<span>' + b.textContent + '</span>';
  $('homeHelp').innerHTML = icon('circle-help', 17) + '<span>Help</span>';
  $('menu').innerHTML = icon('menu', 22);
  $('glass').innerHTML = icon('search', 19);
  $('analyze').innerHTML = 'Analyze ' + icon('arrow-right', 17);
  $('compareBtn').innerHTML = icon('git-compare-arrows') + '<span>Compare</span>';
  $('exportBtn').innerHTML = icon('download', 17) + '<span>Export</span>' + icon('chevron-down', 14);
  applyTheme();
  history.replaceState({ screen: 'home' }, '');
  render();
}
function notify(text, error = false) {
  clearTimeout(timer);
  const box = $('message');
  box.innerHTML =
    icon(error ? 'circle-alert' : 'circle-check') +
    '<span>' +
    esc(text) +
    '</span><button class="bare" data-act="dismiss" aria-label="Dismiss">' +
    icon('x', 16) +
    '</button>';
  box.className = error ? 'error' : '';
  box.hidden = false;
  timer = setTimeout(() => (box.hidden = true), error ? 8000 : 3600);
}
function avatar(data, size = 30) {
  const u = data.user,
    src = examples[u.login.toLowerCase()]?.avatar;
  const url = /^https:\/\/avatars\.githubusercontent\.com\//.test(u.avatar_url)
    ? u.avatar_url + '&s=240'
    : '';
  const image = data.avatar || url || src;
  return `<span aria-hidden="true" class="avatar" style="--size:${size}px">${esc(u.login.charAt(0).toUpperCase())}${image ? `<img alt="" src="${esc(image)}" data-fallback="${esc(u.login.toLowerCase())}">` : ''}</span>`;
}
document.addEventListener(
  'error',
  (e) => {
    if (e.target.tagName === 'IMG' && e.target.dataset.fallback) {
      const src = examples[e.target.dataset.fallback]?.avatar;
      if (src && e.target.src !== src) e.target.src = src;
      else e.target.hidden = true;
    }
  },
  true,
);
const navs = [
  ['overview', 'layout-dashboard', 'Overview'],
  ['repos', 'book-marked', 'Repositories'],
  ['activity', 'activity', 'Activity'],
  ['review', 'list-checks', 'Profile review'],
  ['saved', 'bookmark', 'Saved profiles'],
  ['history', 'history', 'History'],
];
const starters = ['ashu1021', 'ggerganov', 'karpathy', 'torvalds'];
const collections = [
  ['examples', 'layers', 'Examples'],
  ['recent', 'history', 'Recent'],
  ['saved', 'bookmark', 'Saved'],
];
let collection = historyList.length ? 'recent' : 'examples';

// Decorative squares are independent of the statistics on the results screen.
function contributionMark() {
  const tiles = [];
  for (let col = -20; col <= 20; col++) {
    if (Math.abs(col) < 4) continue;
    // The two sides share a delay so the wave starts at the GitHub mark.
    tiles.push(`<g style="--step:${Math.abs(col) - 4}">`);
    for (let row = -3; row <= 3; row++) {
      const seed = Math.abs(Math.sin(col * 37.7 + row * 17.3) * 3812) % 1;
      const weight = (1 - (Math.abs(col) - 4) / 18) * (1 - Math.abs(row) * 0.14);
      const level = seed < 0.52 ? 0 : seed < 0.77 ? 1 : seed < 0.94 ? 2 : 3;
      tiles.push(
        `<rect x="${col * 14 - 5.5}" y="${row * 14 - 5.5}" width="11" height="11" rx="2.8" class="tile${level}" opacity="${weight.toFixed(2)}"/>`,
      );
    }
    tiles.push('</g>');
  }
  return `<svg class="tiles" viewBox="-287 -56 574 112">${tiles.join('')}</svg><div class="githubMark">${icon('github', 46)}</div>`;
}
function displayCollection() {
  const ids = { examples: starters, recent: historyList, saved }[collection];
  for (const button of $('collections').children)
    button.setAttribute('aria-pressed', String(button.dataset.id === collection));
  $('profiles').innerHTML =
    ids
      .map((id) => {
        const d = readCache(id) || { user: { login: id } };
        const n = d.user.public_repos;
        const detail = n == null ? 'Load profile' : fmt(n) + (n === 1 ? ' repository' : ' repositories');
        return `<button class="shortcut" data-act="open" data-id="${esc(id)}" title="Open @${esc(d.user.login)}">
      ${avatar(d, 36)}<span class="shortcutName"><strong>${esc(d.user.login)}</strong><small>${detail}</small></span>${icon('chevron-right', 16)}
    </button>`;
      })
      .join('') ||
    `<p class="emptyCollection">${collection === 'saved' ? 'Use the bookmark on a profile to save it here.' : 'Your recent searches will appear here.'}</p>`;
}
function showHome() {
  document.title = 'DevScope · GitHub profile analyzer';
  $('main').replaceChildren($('homePage').content.cloneNode(true));
  $('constellation').innerHTML = contributionMark();
  $('lookup').append(searchForm);
  $('search').placeholder = 'GitHub username or profile URL';
  $('search').setAttribute('aria-describedby', 'lookupError');
  $('search').removeAttribute('aria-invalid');
  $('publicHint').innerHTML = icon('shield-check', 15) + 'Public data only · No sign-in required';
  $('collections').innerHTML = collections
    .map(
      ([id, ic, label]) =>
        `<button data-act="collection" data-id="${id}" aria-controls="profiles">${icon(ic, 16)}${label}</button>`,
    )
    .join('');
  displayCollection();
}
function side() {
  const nav = (items) =>
    items
      .map(
        ([id, ic, text]) =>
          `<button data-act="nav" data-id="${id}" class="nav ${view === id ? 'active' : ''}" ${view === id ? 'aria-current="page"' : ''}>${icon(ic, 18)}${text}${id === 'saved' && saved.length ? `<span class="badge">${saved.length}</span>` : ''}</button>`,
      )
      .join('');
  $('side').innerHTML =
    `<button data-act="nav" data-id="home" class="brand" title="Return home"><img src="${logo}" alt="">DevScope</button>
  <nav aria-label="Main"><button data-act="nav" data-id="home" class="nav homeLink">${icon('arrow-right', 17)}Home</button><h4>Workspace</h4>${nav(navs.slice(0, 4))}<div class="rule"></div>${nav(navs.slice(4))}</nav>
  <div class="quick"><h4>Quick access</h4>${starters
    .map((id) => {
      const d = readCache(id);
      return `<button data-act="open" data-id="${id}" class="quickrow">${avatar(d, 26)}${esc(d.user.login)}${id === current.user.login.toLowerCase() ? '<i class="dot"></i>' : ''}</button>`;
    })
    .join('')}</div>
  <div class="sidebot"><button class="nav" data-act="help">${icon('circle-help')}Help &amp; shortcuts</button>
  <div class="status"><i class="dot"></i>${hosted ? 'Desktop mode' : 'Browser mode'}<span>v2.0</span></div></div>`;
}
function art() {
  // Sweep two families of curves through a field of fine dots.
  let lines = '';
  for (let i = 0; i < 39; i++) {
    const t = i / 38;
    lines += `<path d="M-40 ${105 + 95 * t} C 110 ${210 + 22 * t}, 150 ${-30 + 145 * t}, 311 ${84 + 95 * t} S 535 ${218 - 286 * t}, 708 ${67 - 115 * t}" opacity="${0.26 + 0.55 * t}"/>`;
  }
  for (let i = 0; i < 25; i++) {
    let t = i / 24;
    lines += `<path d="M110 ${210 - 70 * t} C310 ${300 - 210 * t},410 ${-116 + 180 * t},730 ${80 + 91 * t}" opacity="${0.14 + t * 0.18}"/>`;
  }
  return `<svg class="wave" viewBox="0 0 670 200" fill="none" preserveAspectRatio="none" aria-hidden="true"><defs>
   <pattern id="dots" width="15" height="15" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r=".85" fill="currentColor" opacity=".29"/></pattern>
   <linearGradient id="sea"><stop stop-color="#248e80" stop-opacity=".06"/><stop offset=".5" stop-color="#42e5bf" stop-opacity=".79"/><stop offset="1" stop-color="#3eab9c"/></linearGradient>
  </defs><rect width="100%" height="100%" fill="url(#dots)"/><g stroke="url(#sea)" stroke-width=".85">${lines}</g></svg>`;
}
function starBtn(d = current) {
  const on = saved.includes(d.user.login.toLowerCase());
  return `<button class="square ${on ? 'mint' : ''}" data-act="save" title="${on ? 'Remove from saved profiles' : 'Save profile'}" aria-label="Save profile" aria-pressed="${on}">${icon(on ? 'bookmark-check' : 'bookmark', 18)}</button>`;
}
function hero() {
  const u = current.user,
    login = u.login;
  const facts = [
    ['map-pin', u.location],
    ['building-2', u.company],
    ['calendar-days', 'Joined ' + dt(u.created_at, 'month')],
  ];
  return `<section class="hero card">${art()}
    <div class="identity">${avatar(current, 94)}
    <div class="who"><div class="name"><h1>${esc(u.name || login)}</h1>${signedLink(home(login), '@' + esc(login), 'handle')}</div>
    ${u.bio ? `<p dir="auto">${esc(u.bio)}</p>` : ''}
    <div class="facts">${facts
      .filter((f) => f[1])
      .map(([ic, x]) => `<span>${icon(ic, 14)}${esc(x)}</span>`)
      .join('')}</div>
    </div></div>
    <div class="hero-actions"><button class="square" data-act="refresh" title="Refresh public data" aria-label="Refresh public data">${icon('refresh-cw', 16)}</button>${starBtn()}${signedLink(home(login), icon('github', 17) + 'View GitHub' + icon('arrow-up-right', 15), 'button')}</div>
    </section>
    ${stats.partial ? `<div class="notice">${icon('info', 16)}Showing ${fmt(current.repos.length)} of ${fmt(u.public_repos)} repositories. Totals and languages reflect the loaded set.</div>` : ''}
    ${current.warnings.length ? `<div class="notice">${esc(current.warnings.join(' '))}</div>` : ''}`;
}
function metrics() {
  const u = current.user;
  const list = [
    [
      'book-marked',
      'Public repositories',
      u.public_repos,
      0,
      'All public repositories owned by this account',
    ],
    ['star', 'Total stars', stats.stars, 2, 'Stars across the loaded repositories'],
    ['git-fork', 'Total forks', stats.forks, 1, 'Forks received by the loaded repositories'],
    ['users', 'Followers', u.followers, 4, fmt(u.following) + ' following'],
  ];
  return `<div class="metrics">${list
    .map(
      ([ic, label, val, c, hint]) =>
        `<div class="card stat" data-tip="${esc(hint)}"><span class="stat-icon" style="--c:${palette[c]}">${icon(ic, 22)}</span><div><div>${label}</div><strong>${fmt(val)}</strong></div></div>`,
    )
    .join('')}</div>`;
}
function contributions() {
  const { rows, active, total, longest } = Model.activity(current.days, span);
  if (!rows.length) return timeline();
  const offset = new Date(rows[0][0]).getUTCDay(),
    cols = Math.ceil((rows.length + offset) / 7);
  let labels = '',
    cells = '',
    month = '',
    prev = -7;
  rows.forEach(([date, count, level], i) => {
    const c = Math.floor((i + offset) / 7),
      m = new Date(date).toLocaleDateString('en-US', { month: 'short', timeZone: 'UTC' });
    if (month !== m) {
      if (
        (i !== 0 || new Date(date).getUTCDate() <= 8) &&
        c - prev >= Math.ceil(cols / 16) &&
        c < cols - 1
      ) {
        labels += `<span style="grid-column:${c + 1}">${m}</span>`;
        prev = c;
      }
      month = m;
    }
    const tip = `${fmt(count)} contribution${count === 1 ? '' : 's'} · ${dt(date)}`;
    cells += `<i data-tip="${tip}" class="lv${level}" style="grid-column:${c + 1};grid-row:${((i + offset) % 7) + 1}"></i>`;
  });
  return `<section class="card chart" id="calendar">
    <div class="heading"><h2>Contributions</h2><select id="period" aria-label="Contribution period">${fieldOptions(
      [
        [365, 'Last year'],
        [182, '6 months'],
        [91, '3 months'],
      ],
      span,
    )}</select></div>
    <div class="calScroll"><div class="cal" style="--weeks:${cols}" role="img" aria-label="${total} contributions across ${active} days from ${dt(rows[0][0])} to ${dt(rows.at(-1)[0])}">
    <div class="months">${labels}</div><div class="weekday"><span>Mon</span><span>Wed</span><span>Fri</span></div>
    <div class="days">${cells}</div></div></div>
    <div class="scale"><span>Less</span>${[0, 1, 2, 3, 4].map((i) => `<i class="lv${i}"></i>`).join('')}<span>More</span></div>
    <div class="totals">${[
      ['git-commit-horizontal', fmt(total), 'Contributions'],
      ['calendar-days', fmt(active), 'Active days'],
      ['flame', longest + 'd', 'Longest streak'],
    ]
      .map(([ic, n, t]) => `<div><strong>${n}</strong><span>${t}</span></div>`)
      .join('')}</div></section>`;
}
function languages() {
  const langs = stats.langs,
    known = stats.known;
  if (!known)
    return `<section class="card chart"><h2>Languages</h2>${empty('code-xml', 'No language data', 'GitHub hasn’t assigned a primary language to these repositories.')}</section>`;
  const grouped =
    langs.length > 6
      ? [...langs.slice(0, 5), ['Other', langs.slice(5).reduce((a, b) => a + b[1], 0)]]
      : langs;
  let sum = 0,
    arcs = '';
  const legend = grouped
    .map(([label, count], i) => {
      const percent = (100 * count) / known,
        gap = grouped.length > 1 ? Math.min(0.65, percent * 0.23) : 0;
      const tip = esc(label + ' · ' + count + ' of ' + known + ' repositories');
      arcs += `<circle data-act="language" data-id="${esc(label)}" data-li="${i}" data-tip="${tip}" cx="65" cy="65" r="55" fill="none" stroke-width="16" stroke="${palette[i]}" pathLength="100" stroke-dasharray="${percent - gap} ${100 - percent + gap}" stroke-dashoffset="${-sum}" />`;
      sum += percent;
      return `<button data-li="${i}" class="lang" data-act="language" data-id="${esc(label)}" data-tip="${tip}"><i style="background:${palette[i]}"></i><span>${esc(label)}</span><strong>${+percent.toFixed(1)}%</strong></button>`;
    })
    .join('');
  return `<section class="card chart languages"><div class="heading"><h2>Languages</h2><button class="bare" data-act="alllangs" aria-label="Language breakdown" title="Language breakdown">${icon('info', 17)}</button></div>
   <div class="languagebody"><div class="ring"><svg viewBox="0 0 130 130" aria-hidden="true">${arcs}</svg><div><strong>${langs.length}</strong><span>${langs.length === 1 ? 'Language' : 'Languages'}</span></div></div>
   <div class="legend">${legend}</div></div>
   <button class="textlink" data-act="alllangs">View breakdown ${icon('arrow-right', 15)}</button></section>`;
}
function empty(ic, title, body) {
  return `<div class="empty">${icon(ic, 26)}<h3>${esc(title)}</h3><p>${esc(body)}</p></div>`;
}
function langdot(language) {
  const idx = stats.langs.findIndex((x) => x[0] === language);
  return `<span class="langtag"><i style="background:${idx < 0 ? palette[5] : palette[idx % 6]}"></i>${esc(language || 'Unspecified')}</span>`;
}
const sorts = [
  ['stars', 'Most stars'],
  ['updated', 'Last pushed'],
  ['forks', 'Most forks'],
  ['newest', 'Newest'],
  ['name', 'Name A–Z'],
];
function repoTable(rows) {
  if (!rows.length)
    return empty(
      'book-open',
      current.repos.length ? 'No matching repositories' : 'No repositories',
      current.repos.length
        ? 'Try another search or reset the filters.'
        : 'This account has no public repositories.',
    );
  return `<div class="table" role="list">${rows
    .map(
      (r) => `<div class="repo" role="listitem">
    <span class="repoIcon">${icon(r.fork ? 'git-fork' : r.archived ? 'archive' : 'book', 18)}</span>
    <div class="repoCopy"><button class="repoName" data-act="repo" data-id="${esc(r.name)}">${esc(r.name)}</button>
    <p dir="auto">${esc(r.description || (r.fork ? 'Forked repository' : 'No description'))}</p></div>
    ${langdot(r.language)}
    <span class="repoNum" data-tip="${fmt(r.stargazers_count)} stars">${icon('star', 15)}${compact(r.stargazers_count)}</span>
    <span class="repoNum" data-tip="${fmt(r.forks_count)} forks">${icon('git-fork', 15)}${compact(r.forks_count)}</span>
    ${signedLink(repoURL(r), icon('arrow-up-right', 17) + `<span class="sr">Open ${esc(r.name)} on GitHub</span>`, 'jump')}</div>`,
    )
    .join('')}</div>`;
}
function topRepos() {
  return `<section class="card repoCard" id="topRepos"><div class="heading"><h2>Top repositories</h2><div class="right"><select id="topSort" aria-label="Sort top repositories">${fieldOptions(sorts.slice(0, 3), topSort)}</select>
    <button class="textlink" data-act="nav" data-id="repos">View all ${icon('arrow-right', 15)}</button></div></div>
    ${repoTable(Model.filterRepos(current.repos, { sort: topSort }).slice(0, 5))}</section>`;
}
const matching = () => Model.filterRepos(current.repos, filters);
function tablePage() {
  const rows = matching(),
    start = (page - 1) * 12;
  return `<div class="heading"><span class="muted">${fmt(rows.length)} ${rows.length === 1 ? 'repository' : 'repositories'}</span><button class="textlink" data-act="reset">Reset filters</button></div>${repoTable(rows.slice(start, start + 12))}
    ${rows.length > 12 ? `<div class="pager"><button data-act="prev" ${page === 1 ? 'disabled' : ''}>${icon('chevron-left', 15)} Previous</button>Page ${page} of ${Math.ceil(rows.length / 12)}<button data-act="next" ${page * 12 >= rows.length ? 'disabled' : ''}>Next ${icon('chevron-right', 15)}</button></div>` : ''}`;
}
function repositories() {
  const ls = stats.langs.map(([l]) => [l, l]);
  if (stats.known < current.repos.length) ls.push(['Unspecified', 'Unspecified']);
  return `<div class="filterbar"><label class="field">${icon('search')}<input id="repoQuery" aria-label="Filter repositories" type="search" placeholder="Find a repository or topic" value="${esc(filters.query)}"></label>
    <select id="language" aria-label="Filter language">${fieldOptions([['', 'All languages'], ...ls], filters.language)}</select>
    <select id="kind" aria-label="Repository type">${fieldOptions(
      [
        ['', 'All types'],
        ['original', 'Originals'],
        ['fork', 'Forks'],
        ['archived', 'Archived'],
      ],
      filters.kind,
    )}</select>
    <select id="sort" aria-label="Sort repositories">${fieldOptions(sorts, filters.sort)}</select>
    <button data-act="csv">${icon('download', 16)}CSV</button></div><section class="card repoCard" id="rows">${tablePage()}</section>`;
}
function timeline() {
  const rows = new Map();
  for (const r of current.repos) {
    const year = (r.created_at || '').slice(0, 4);
    if (year) rows.set(year, (rows.get(year) || 0) + 1);
  }
  const max = Math.max(1, ...rows.values());
  return `<section class="card chart"><div class="heading"><h2>Repository creation</h2><span class="muted">By year</span></div>
    <div class="bars">${
      [...rows]
        .sort()
        .map(
          ([year, n]) =>
            `<div data-tip="${year} · ${n} created"><strong>${n}</strong><i style="height:${(n / max) * 72}%"></i>${year.slice(-2).padStart(3, '’')}</div>`,
        )
        .join('') || empty('calendar', 'No repository history', 'No creation dates to display.')
    }</div></section>`;
}
const eventTypes = {
  PushEvent: 'Pushed to',
  WatchEvent: 'Starred',
  ForkEvent: 'Forked',
  CreateEvent: 'Created a ref or repository in',
  PullRequestEvent: 'Pull request in',
  IssuesEvent: 'Issue activity in',
  IssueCommentEvent: 'Commented in',
  DeleteEvent: 'Deleted a ref in',
  ReleaseEvent: 'Published a release in',
  PullRequestReviewEvent: 'Reviewed changes in',
  PullRequestReviewCommentEvent: 'Reviewed code in',
  PublicEvent: 'Made public',
  MemberEvent: 'Membership change in',
  CommitCommentEvent: 'Commented on a commit in',
};
function events() {
  const list = current.events;
  return `<section class="card repoCard"><div class="heading"><h2>Recent public activity</h2><span class="muted">${list ? list.length + (list.length === 1 ? ' event' : ' events') : 'Unavailable'}</span></div>
  ${
    list?.length
      ? list
          .map(
            (e) =>
              `<div class="event">${icon(e.type === 'WatchEvent' ? 'star' : 'git-branch', 17)}<div>${esc(eventTypes[e.type] || e.type.replace(/Event$/, '') + ' in')} ${signedLink('https://github.com/' + e.repo.split('/').map(encodeURIComponent).join('/'), esc(e.repo))}</div><time>${dt(e.date)}</time></div>`,
          )
          .join('')
      : empty(
          'activity',
          list ? 'No recent public events' : 'Couldn’t load events',
          list
            ? 'GitHub’s public event feed covers a shorter period than the contribution calendar.'
            : 'Refresh this profile to retry.',
        )
  }</section>`;
}
function review() {
  const u = current.user,
    projects = stats.originals.filter((r) => !r.archived);
  const checks = [
    [
      !!u.name,
      'Display name',
      u.name || 'Add your preferred name so recruiters can match your profile to your résumé.',
    ],
    [
      !!u.bio,
      'Profile bio',
      u.bio || 'Add a sentence about your focus, the tools you use and the role you want.',
    ],
    [
      !!u.blog,
      'Portfolio link',
      u.blog || 'Link a demo, portfolio or professional profile from your GitHub settings.',
    ],
    [
      projects.some((r) => r.name.toLowerCase() === u.login.toLowerCase()),
      'Profile repository',
      'A public repository matching your username can host your introduction in README.md. This check only verifies the repository name.',
    ],
  ];
  const focus = Model.filterRepos(projects, { sort: 'stars' }).slice(0, 5);
  return `<section class="card review"><h2>Profile essentials</h2><p class="muted">Visible details on @${esc(u.login)}. These checks do not measure coding ability.</p>
    ${checks.map(([ok, title, desc]) => `<div class="checkrow ${ok ? 'pass' : ''}">${icon(ok ? 'circle-check' : 'circle-dashed', 20)}<div><h3>${title}</h3><p dir="auto">${esc(desc)}</p></div></div>`).join('')}</section>
    <section class="card review"><h2>Portfolio checklist</h2><p class="muted">The top five active, original repositories by stars. Add links only where a demo or documentation is useful.</p>
    ${
      focus
        .map((r) => {
          let todo = [
            !r.description && 'Explain what the project does in one sentence.',
            !r.topics?.length && 'Add topics for the main tools and use case.',
            !r.homepage && 'Consider adding a demo or documentation link.',
          ].filter(Boolean);
          return `<div class="checkrow ${todo.length ? '' : 'pass'}">${icon(todo.length ? 'lightbulb' : 'circle-check', 19)}<div><button class="repoName" data-act="repo" data-id="${esc(r.name)}">${esc(r.name)}</button><p>${todo.join(' ') || 'Includes a description, topics and a project link.'}</p></div></div>`;
        })
        .join('') ||
      empty('book', 'No active originals', 'This checklist excludes archived projects and forks.')
    }</section>`;
}
function library() {
  const list = view === 'saved' ? saved : historyList;
  return `<section class="card review"><div class="heading"><h2>${view === 'saved' ? 'Saved profiles' : 'Recent searches'}</h2>${view === 'history' && list.length ? '<button class="textlink" data-act="clear">Clear history</button>' : ''}</div>
  ${
    list
      .map((login) => {
        const d = readCache(login) || { user: { login } };
        return `<div class="library"><button class="quickrow" data-act="open" data-id="${esc(login)}">${avatar(d, 36)}<span>${esc(d.user.name || d.user.login)} <small>@${esc(d.user.login)}</small></span></button>
    <button data-act="remove" data-id="${esc(login)}" class="bare" aria-label="Remove ${esc(login)}">${icon('x', 17)}</button></div>`;
      })
      .join('') ||
    empty(
      view === 'saved' ? 'bookmark' : 'history',
      view === 'saved' ? 'No saved profiles yet' : 'No recent searches',
      view === 'saved'
        ? 'Use the bookmark beside View GitHub to keep a profile here.'
        : 'Analyze a username to see it here.',
    )
  }</section>`;
}
function compare() {
  const a = current,
    b = second,
    c = Model.stats(b);
  const tile = (d) =>
    `<div class="card person">${avatar(d, 55)}<div><h2>${esc(d.user.name || d.user.login)}</h2>${signedLink(home(d.user.login), '@' + esc(d.user.login), 'handle')}<p class="muted">${d.repos.length} repos analyzed · ${dt(d.fetched)}</p></div></div>`;
  const metrics = [
    ['Public repositories', a.user.public_repos, b.user.public_repos],
    ['Originals', stats.originals.length, c.originals.length],
    ['Stars received', stats.stars, c.stars],
    ['Forks received', stats.forks, c.forks],
    ['Followers', a.user.followers, b.user.followers],
    ['Primary languages', stats.langs.length, c.langs.length],
  ];
  if (a.days.length && b.days.length)
    metrics.push(['Contributions · 365 days', Model.activity(a.days).total, Model.activity(b.days).total]);
  return `<div class="split">${tile(a)}${tile(b)}</div>
    ${stats.partial || c.partial ? '<div class="notice">Some repositories were not loaded. Repository metrics cover the displayed sample for each profile.</div>' : ''}
    <section class="card review">${metrics
      .map(
        ([
          name,
          x,
          y,
        ]) => `<div class="versus"><div>${fmt(x)}<i><b style="width:${(x / Math.max(x, y, 1)) * 100}%"></b></i></div>
    <span>${name}</span><div><i><b style="width:${(y / Math.max(x, y, 1)) * 100}%"></b></i>${fmt(y)}</div></div>`,
      )
      .join('')}</section>
    <div class="heading"><button data-act="compare">${icon('git-compare-arrows')}Change profile</button><button data-act="swap">Swap sides ${icon('arrow-left-right')}</button></div>`;
}
function footer() {
  const label = current.avatar ? 'Snapshot' : 'Fetched';
  return `<footer><span>${icon('github', 15)} Public GitHub data · ${label} ${dt(current.fetched)}${stats.partial ? ' · Partial coverage' : ''}</span><button class="textlink" data-act="refresh">${icon('refresh-cw', 14)}Refresh</button></footer>`;
}
function render() {
  $('tip').hidden = true;
  document.body.classList.toggle('at-home', view === 'home');
  if (view === 'home') {
    $('side').replaceChildren();
    showHome();
    return;
  }
  if (!searchForm.closest('header')) {
    $('menu').after(searchForm);
    $('search').placeholder = 'Search GitHub username or URL';
    $('search').removeAttribute('aria-describedby');
    $('search').removeAttribute('aria-invalid');
  }
  side();
  document.title = `${current.user.login} · DevScope`;
  const title = view === 'compare' ? 'Compare profiles' : navs.find((n) => n[0] === view)?.[2];
  const head = `<div class="pagehead"><div><button class="bare" data-act="nav" data-id="overview">${icon('chevron-left', 15)}Overview</button><h1>${title}</h1></div>
    ${['repos', 'activity', 'review'].includes(view) ? `<button data-act="nav" data-id="overview">${avatar(current, 24)}@${esc(current.user.login)}</button>` : ''}</div>`;
  const body = {
    overview: () =>
      `${hero()}${metrics()}<div class="charts">${contributions()}${languages()}</div>${topRepos()}`,
    repos: repositories,
    activity: () =>
      `<div class="charts">${current.days.length ? contributions() : languages()}${timeline()}</div>${events()}`,
    review,
    saved: library,
    history: library,
    compare,
  };
  $('main').innerHTML =
    (view === 'overview' ? '' : head) +
    body[view]() +
    (!['history', 'saved', 'compare'].includes(view) ? footer() : '');
  $('compareBtn').classList.toggle('mint', view === 'compare');
}
function goto(target, restored = false) {
  document.body.classList.remove('menuopen');
  if (!restored && target === 'overview' && view === 'home') history.pushState({ screen: 'results' }, '');
  if (target === 'home') {
    if (!restored && history.state?.screen === 'results') {
      history.back();
      return;
    }
    $('message').hidden = true;
    $('search').value = '';
    collection = historyList.length ? 'recent' : 'examples';
  }
  view = target;
  render();
  window.scrollTo(0, 0);
  $('main').focus({ preventScroll: true });
}
window.addEventListener('popstate', (e) => {
  stop();
  close();
  goto(e.state?.screen === 'results' && current ? 'overview' : 'home', true);
});
function selectData(d) {
  current = d;
  stats = Model.stats(d);
  page = 1;
  filters = { query: '', language: '', kind: '', sort: 'stars' };
}
function modal(title, body) {
  if (!$('dialog').open) lastFocus = document.activeElement;
  $('dialog').innerHTML =
    `<div class="heading"><h2 id="dialogTitle">${esc(title)}</h2><button class="bare" aria-label="Close" data-act="close">${icon('x', 20)}</button></div>${body}`;
  if (!$('dialog').open) $('dialog').showModal();
}
function close() {
  if ($('dialog').open) $('dialog').close();
}
function repoDetail(name) {
  const r = current.repos.find((r) => r.name === name);
  if (!r) return;
  modal(
    r.name,
    `<p dir="auto">${esc(r.description || 'No description provided.')}</p>
    <div class="pills">${(r.topics || []).map((t) => `<span>${esc(t)}</span>`).join('')}</div>
    ${[
      ['Language', r.language || 'Unspecified'],
      ['Type', (r.archived ? 'Archived · ' : '') + (r.fork ? 'Fork' : 'Original')],
      ['Stars', fmt(r.stargazers_count)],
      ['Forks', fmt(r.forks_count)],
      ['Open issues & PRs', fmt(r.open_issues_count)],
      ['Created', dt(r.created_at)],
      ['Last push', dt(r.pushed_at)],
    ]
      .map(([k, v]) => `<div class="pair">${k}<strong>${esc(v)}</strong></div>`)
      .join('')}
    <div class="right end">${signedLink(repoURL(r), icon('github') + 'Open repository' + icon('arrow-up-right', 16), 'button primary')}</div>`,
  );
}
function allLangs() {
  modal(
    'Language breakdown',
    `<p>${stats.known} of ${current.repos.length} repositories have a primary language. Each classified repository counts once. Select a language to see its projects.</p>
    ${stats.langs.map(([label, n]) => `<button data-act="language" class="pair" data-id="${esc(label)}">${langdot(label)}<span>${n} · ${+((100 * n) / stats.known).toFixed(1)}%</span></button>`).join('')}
    ${stats.known < current.repos.length ? `<button class="pair" data-act="language" data-id="Unspecified">Unspecified <span>${current.repos.length - stats.known} excluded</span></button>` : ''}`,
  );
}
function compareDialog() {
  const name = current.user.login;
  modal(
    'Compare profiles',
    `<p>Compare @${esc(name)} with another developer using public GitHub data.</p><form id="compareForm"><label class="field">${icon('search')}<input id="other" required maxlength="240" aria-label="Second GitHub username" placeholder="Username or profile URL" autocomplete="off" spellcheck="false"></label>
    <button class="primary">Compare ${icon('arrow-right', 16)}</button></form><div class="bad" role="alert" id="compareError"></div>
    <h4>Quick access</h4>${starters
      .filter((x) => x !== name.toLowerCase())
      .map((x) => {
        const d = readCache(x);
        return `<button class="quickrow" data-act="versus" data-id="${x}">${avatar(d)}${esc(d.user.login)}${icon('chevron-right', 16)}</button>`;
      })
      .join('')}`,
  );
  $('other').focus();
}
function exportDialog() {
  const compareView = view === 'compare';
  modal(
    'Export report',
    `<p>${compareView ? 'Comparison of @' + esc(current.user.login) + ' and @' + esc(second.user.login) : '@' + esc(current.user.login) + ' · ' + (view === 'repos' ? matching().length + ' matching' : current.repos.length + ' loaded') + ' ' + ((view === 'repos' ? matching() : current.repos).length === 1 ? 'repository' : 'repositories')}</p>` +
      [
        ['csv', 'file-spreadsheet', compareView ? 'Comparison CSV' : 'Repositories CSV'],
        ['json', 'file-json', compareView ? 'Both profiles as JSON' : 'Full profile JSON'],
        ['print', 'printer', 'Print or save this view as PDF'],
      ]
        .map(
          ([a, i, n]) =>
            `<button class="quickrow" data-act="${a}">${icon(i)}${n}${icon('chevron-right', 16)}</button>`,
        )
        .join(''),
  );
}
function download(ext) {
  const d = current,
    u = d.user,
    comp = view === 'compare',
    name = u.login + (comp ? '-vs-' + second.user.login : '');
  const clean = ({ avatar, ...data }) => data;
  let text;
  if (ext === 'json') text = JSON.stringify(comp ? [clean(d), clean(second)] : clean(d), null, 2);
  else if (comp)
    text =
      'Username,Public repos,Loaded repos,Stars,Forks,Followers,Languages,Contributions (365d)\r\n' +
      [current, second]
        .map((d) => {
          const s = Model.stats(d);
          return [
            d.user.login,
            d.user.public_repos,
            d.repos.length,
            s.stars,
            s.forks,
            d.user.followers,
            s.langs.length,
            d.days.length ? Model.activity(d.days).total : '',
          ].join(',');
        })
        .join('\r\n');
  else text = Model.csv(u.login, view === 'repos' ? matching() : d.repos);
  const url = URL.createObjectURL(
    new Blob([text], { type: ext === 'csv' ? 'text/csv;charset=utf-8' : 'application/json' }),
  );
  const a = document.createElement('a');
  a.href = url;
  a.download = `DevScope-${name}.${ext}`;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 8000);
}
function help() {
  modal(
    'About DevScope',
    `<p>Analyze a public GitHub username or profile URL. Press <kbd>/</kbd> to search and <kbd>Esc</kbd> to close a dialog. Select a repository for details.</p>
    <h3>Where the numbers come from</h3><p>GitHub supplies public profile data, up to 500 recently updated repositories including forks, and up to 100 recent events. Calendar contributions and events measure different things. Stars and forks belong to the loaded repositories.</p>
    <h3>Snapshots and privacy</h3><p>Quick access includes four dated examples. Search or refresh to update them. The last ten fetched profiles are cached locally. Bookmarks and search history stay on this device. The analyzer never asks for a password or token.</p>
    <p>${hosted ? 'The desktop app reads public GitHub contribution calendars. Close its tabs to stop the local server automatically.' : 'Live browser searches use GitHub’s API. Open the desktop version for contribution calendars on new profiles. In the browser, the creation chart replaces unavailable calendars.'}</p>
    <button data-act="cleardata">${icon('trash-2', 15)}Clear local app data</button>`,
  );
}
async function request(url, signal) {
  let res;
  try {
    res = await fetch(url, { signal, credentials: 'omit', cache: 'no-store' });
  } catch (e) {
    if (signal.aborted) throw e;
    throw Error(
      'Unable to reach ' +
        (hosted ? 'the local app. Reopen DevScope.' : 'GitHub. Check your connection and try again.'),
    );
  }
  const data = await res.json().catch(() => null);
  if (!res.ok || !data) {
    if (hosted && data?.error) throw Error(data.error);
    if (res.status === 404) throw Error('No public GitHub profile found. Check the username.');
    if ([403, 429].includes(res.status))
      throw Error('GitHub limited this request. Try again later or use Quick access.');
    throw Error('GitHub data unavailable. Try again later.');
  }
  return data;
}
async function load(login, signal) {
  if (hosted) return request('/api/profile/' + encodeURIComponent(login), signal);
  const base = 'https://api.github.com/users/' + encodeURIComponent(login);
  const pick = (o, keys) => Object.fromEntries(keys.split(' ').map((k) => [k, o[k]]));
  const user = pick(
    await request(base, signal),
    'login name avatar_url bio location company blog followers following public_repos created_at type',
  );
  const repos = new Map();
  for (let p = 1; p <= 5; p++) {
    let rows;
    try {
      rows = await request(base + '/repos?type=owner&per_page=100&sort=updated&page=' + p, signal);
    } catch (e) {
      if (signal.aborted || !repos.size) throw e;
      break;
    }
    for (const r of rows)
      if (!r.private && r.owner.login.toLowerCase() === user.login.toLowerCase())
        repos.set(
          r.id,
          pick(
            r,
            'name description language fork archived stargazers_count forks_count created_at pushed_at updated_at topics homepage open_issues_count',
          ),
        );
    if (rows.length < 100 || repos.size >= user.public_repos) break;
  }
  const warnings = [];
  let events = null;
  try {
    events = (await request(base + '/events/public?per_page=100', signal)).map((e) => ({
      type: e.type,
      date: e.created_at,
      repo: e.repo.name,
    }));
  } catch (e) {
    if (signal.aborted) throw e;
    warnings.push('Public events are temporarily unavailable.');
  }
  const example = examples[user.login.toLowerCase()];
  let days = [];
  if (example?.days && Date.now() - example.fetched < 86400000) days = example.days;
  return { user, repos: [...repos.values()], events, days, fetched: Date.now(), warnings };
}
function busy(on) {
  document.body.classList.toggle('busy', on);
  searchForm.setAttribute('aria-busy', String(on));
  $('analyze').innerHTML = on
    ? 'Analyzing ' + icon('refresh-cw', 15)
    : 'Analyze ' + icon('arrow-right', 17);
  $('analyze').disabled = on;
  $('search').readOnly = on;
  if ($('compareForm'))
    for (const b of $('dialog').querySelectorAll('button:not([data-act="close"])')) b.disabled = on;
}
async function analyze(raw, { other = false, local = false, refresh = false } = {}) {
  const login = Model.username(raw).toLowerCase();
  if ($('lookupError')) $('lookupError').hidden = true;
  const error = (text) => {
    if (other && $('dialog').open && $('compareError')) $('compareError').textContent = text;
    else if (view === 'home') {
      $('lookupError').textContent = text;
      $('lookupError').hidden = false;
      if (!local) {
        $('search').setAttribute('aria-invalid', 'true');
        $('search').focus();
      }
    } else notify(text, true);
  };
  if (!login) return error('Enter a GitHub username or a profile URL, such as github.com/Ashu1021.');
  if (other && login === current.user.login.toLowerCase())
    return error('Choose a different profile to compare.');
  pending?.abort();
  const control = (pending = new AbortController()),
    timeout = setTimeout(() => control.abort('timeout'), 45000);
  busy(true);
  try {
    let d = local && readCache(login),
      fail = '';
    if (!d) {
      try {
        d = await load(login, control.signal);
        cache(d);
      } catch (e) {
        if (control.signal.aborted || !readCache(login) || e.message.startsWith('No public')) throw e;
        d = readCache(login);
        fail = e.message + ' Showing the copy from ' + dt(d.fetched) + '.';
      }
    }
    if (control !== pending || control.signal.aborted) return;
    if (!refresh && !local) {
      historyList = [login, ...historyList.filter((x) => x !== login)].slice(0, 30);
      put('history', historyList);
    }
    close();
    if (other) {
      second = d;
      goto('compare');
    } else {
      selectData(d);
      $('search').value = '';
      goto(refresh ? view : 'overview');
    }
    if (fail) notify(fail, true);
    else if (!local) notify('Updated @' + d.user.login + ' from GitHub');
  } catch (e) {
    if (control === pending && (!control.signal.aborted || control.signal.reason === 'timeout'))
      error(control.signal.aborted ? 'The lookup timed out. Please retry.' : e.message);
  } finally {
    clearTimeout(timeout);
    if (control === pending) {
      pending = null;
      busy(false);
    }
  }
}
function stop() {
  pending?.abort();
  pending = null;
  busy(false);
}
function reset() {
  page = 1;
  filters = { query: '', language: '', kind: '', sort: 'stars' };
}
function updateRows() {
  page = 1;
  $('rows').innerHTML = tablePage();
}
document.addEventListener('submit', (e) => {
  e.preventDefault();
  if (e.target.id === 'searchForm') analyze($('search').value);
  if (e.target.id === 'compareForm') analyze($('other').value, { other: true });
});
document.addEventListener('input', (e) => {
  if (e.target.id === 'search' && $('lookupError')) {
    $('lookupError').hidden = true;
    $('search').removeAttribute('aria-invalid');
  }
  if (e.target.id === 'repoQuery') {
    filters.query = e.target.value;
    updateRows();
  }
});
document.addEventListener('change', (e) => {
  const { id, value } = e.target;
  if (id === 'period') {
    span = Number(value);
    $('calendar').outerHTML = contributions();
  }
  if (id === 'topSort') {
    topSort = value;
    $('topRepos').outerHTML = topRepos();
  }
  if (['language', 'kind', 'sort'].includes(id)) {
    filters[id] = value;
    updateRows();
  }
});
document.addEventListener('click', (e) => {
  const target = e.target.closest('[data-act]');
  if (!target) return;
  const { act, id } = target.dataset;
  $('tip').hidden = true;
  if (pending && ['nav', 'open', 'close', 'compare', 'versus', 'swap', 'language'].includes(act)) stop();
  switch (act) {
    case 'menu':
      document.body.classList.add('menuopen');
      break;
    case 'closemenu':
      document.body.classList.remove('menuopen');
      break;
    case 'dismiss':
      $('message').hidden = true;
      break;
    case 'theme':
      mode = id;
      put('theme', mode);
      applyTheme();
      break;
    case 'collection':
      collection = id;
      displayCollection();
      break;
    case 'nav':
      if (id === 'repos') reset();
      goto(id);
      break;
    case 'open':
      analyze(id, { local: true });
      break;
    case 'refresh':
      analyze(current.user.login, { refresh: true });
      break;
    case 'help':
      help();
      break;
    case 'close':
      close();
      break;
    case 'compare':
      compareDialog();
      break;
    case 'versus':
      analyze(id, { local: true, other: true });
      break;
    case 'swap': {
      const old = current;
      selectData(second);
      second = old;
      render();
      break;
    }
    case 'repo':
      repoDetail(id);
      break;
    case 'alllangs':
      allLangs();
      break;
    case 'language':
      if (id === 'Other' && !stats.langs.some(([l]) => l === 'Other')) {
        allLangs();
        break;
      }
      close();
      reset();
      filters.language = id;
      goto('repos');
      break;
    case 'prev':
    case 'next':
      page += act === 'next' ? 1 : -1;
      $('rows').innerHTML = tablePage();
      window.scrollTo(0, 0);
      break;
    case 'reset':
      reset();
      render();
      break;
    case 'save': {
      const name = current.user.login.toLowerCase(),
        has = saved.includes(name);
      saved = has ? saved.filter((s) => s !== name) : [name, ...saved];
      const ok = put('saved', saved);
      side();
      target.outerHTML = starBtn();
      notify(
        !ok
          ? 'Storage is unavailable. Saved for this session only.'
          : has
            ? 'Removed from saved profiles'
            : 'Profile saved',
      );
      break;
    }
    case 'remove':
      if (view === 'saved') {
        saved = saved.filter((n) => n !== id);
        put('saved', saved);
      } else {
        historyList = historyList.filter((n) => n !== id);
        put('history', historyList);
      }
      render();
      break;
    case 'clear':
      historyList = [];
      put('history', []);
      render();
      break;
    case 'cleardata':
      modal(
        'Clear local app data?',
        `<p>Remove cached profiles, history, bookmarks and preferences on this device? Your GitHub account will stay unchanged.</p><div class="right end"><button data-act="close">Cancel</button><button data-act="confirmclear">Clear local data</button></div>`,
      );
      break;
    case 'confirmclear':
      try {
        for (const k of Object.keys(localStorage)) if (k.startsWith(key)) localStorage.removeItem(k);
        location.reload();
      } catch {
        close();
        notify('Local storage unavailable.', true);
      }
      break;
    case 'export':
      exportDialog();
      break;
    case 'csv':
    case 'json':
      close();
      download(act);
      break;
    case 'print':
      close();
      window.print();
      break;
  }
});
$('dialog').addEventListener('cancel', stop);
$('dialog').addEventListener('close', () => {
  if (lastFocus?.isConnected) lastFocus.focus({ preventScroll: true });
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    document.body.classList.remove('menuopen');
    $('message').hidden = true;
    stop();
  }
  if (
    !$('dialog').open &&
    !['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName) &&
    !e.ctrlKey &&
    !e.metaKey
  ) {
    if (e.key === '/') {
      e.preventDefault();
      $('search').focus();
    }
    if (e.key === '?') help();
  }
});
document.addEventListener('pointerover', (e) => {
  const hit = e.target.closest('[data-tip]'),
    tip = $('tip');
  const li = e.target.closest('[data-li]');
  document
    .querySelectorAll('[data-li]')
    .forEach((el) => el.classList.toggle('dim', !!li && el.dataset.li !== li.dataset.li));
  if (!hit || $('dialog').open) {
    tip.hidden = true;
    return;
  }
  const box = hit.getBoundingClientRect();
  tip.textContent = hit.dataset.tip;
  tip.hidden = false;
  tip.style.left =
    Math.max(
      8,
      Math.min(innerWidth - tip.offsetWidth - 8, box.left + box.width / 2 - tip.offsetWidth / 2),
    ) + 'px';
  tip.style.top =
    (box.top > tip.offsetHeight + 10 ? box.top - tip.offsetHeight - 7 : box.bottom + 7) + 'px';
});
document.addEventListener('scroll', () => ($('tip').hidden = true), true);
document.addEventListener('pointerout', (e) => {
  if (!e.relatedTarget) $('tip').hidden = true;
});
setup();
if (hosted) setInterval(() => fetch('/alive').catch(() => {}), 25000);
