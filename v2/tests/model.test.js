const test = require('node:test');
const assert = require('node:assert/strict');
const { username, filterRepos, activity, csv, stats } = require('../web/model.js');
const sample = require('../sample/Ashu1021.json');
test('usernames, @handles and profile URLs normalize to the same login', () => {
  for (const x of [
    'Ashu1021',
    ' @Ashu1021 ',
    'https://github.com/Ashu1021/?tab=repositories',
    'github.com/Ashu1021',
  ])
    assert.equal(username(x), 'Ashu1021');
});
test('reject malformed handles and unrelated URLs', () => {
  for (const x of [
    '',
    'ab--c',
    '-oops',
    'test-',
    'x'.repeat(40),
    'github.com/user/repo',
    'https://example.org/user',
    'https://github.com.example.org/user',
  ])
    assert.equal(username(x), '');
});
test('unclassified repositories do not dilute the known language share', () => {
  const s = stats(sample);
  assert.equal(s.known, 2);
  assert.deepEqual(s.langs, [['Python', 2]]);
  assert.equal(s.partial, false);
});
test('when no repositories exist counts are zero', () => {
  const s = stats({ repos: [], user: { public_repos: 0 } });
  assert.equal(s.stars + s.forks + s.known, 0);
  assert.deepEqual(s.langs, []);
});
test('stars and forks aggregate across the loaded set and partial coverage is flagged', () => {
  const s = stats({
    user: { public_repos: 3 },
    repos: [
      { stargazers_count: 20, forks_count: 2 },
      { stargazers_count: 3, forks_count: 10, fork: true },
    ],
  });
  assert.equal(s.stars, 23);
  assert.equal(s.forks, 12);
  assert.equal(s.originals.length, 1);
  assert.equal(s.partial, true);
});
test('text and language filters combine without altering input order', () => {
  const order = sample.repos.map((r) => r.name);
  const rows = filterRepos(sample.repos, { query: 'devScope', language: 'Python', kind: 'original' });
  assert.equal(rows.length, 1);
  assert.equal(rows[0].name, '-DevScope-GitHub-Profile-Analyzer');
  assert.deepEqual(
    order,
    sample.repos.map((r) => r.name),
  );
});
test('topic and fork filters work together', () => {
  const rows = filterRepos(
    [
      { name: 'One', topics: ['Python'], fork: true },
      { name: 'Two', topics: ['python'] },
    ],
    { query: 'python', kind: 'fork' },
  );
  assert.equal(rows[0].name, 'One');
  assert.equal(rows.length, 1);
});
test('best streak and totals are scoped to the selected time range', () => {
  const days = [10, 1, 0, 2, 5, 2, 0, 1].map((x, i) => [i, x, 1]);
  const s = activity(days, 6);
  assert.equal(s.active, 4);
  assert.equal(s.total, 10);
  assert.equal(s.longest, 3);
  assert.deepEqual(s.best, [4, 5]);
  assert.equal(activity([], 365).longest, 0);
});
test('CSV preserves punctuation and guards spreadsheet formula prefixes', () => {
  const text = csv('octocat', [
    { name: '-repo', description: '=SUM(1,2) "quoted"', topics: ['go', 'data'] },
  ]);
  assert.match(text, /"'-repo"/);
  assert.ok(text.includes('"\u0027=SUM(1,2) ""quoted"""'));
  assert.ok(text.includes('https://github.com/octocat/-repo'));
});
