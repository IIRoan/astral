const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { test } = require('node:test');
const vm = require('node:vm');

const workflow = fs.readFileSync(path.join(__dirname, '../.github/workflows/build-standard-bootc.yaml'), 'utf8');
const script = workflow.split('\n  report:\n')[1].split('script: |\n')[1];
const context = {repo: {owner: 'owner', repo: 'repo'}, serverUrl: 'https://github.com', runId: 123};
const metadata = {title: 'Astral Artifact Hub publication is failing', number: 7, user: {login: 'github-actions[bot]'}};

async function report(build, publication, issues = []) {
  const calls = [];
  const github = {
    paginate: async () => issues,
    rest: {issues: {
      create: async data => calls.push({action: 'create', ...data}),
      update: async data => calls.push({action: 'update', ...data}),
    }},
  };
  const process = {env: {BUILD_RESULT: build, METADATA_RESULT: publication}};
  await vm.runInNewContext(`(async () => { ${script} })()`, {github, context, process});
  return calls;
}

test('metadata failures create a separate issue and update only the bot issue on repeats', async () => {
  const other = {...metadata, number: 8, user: {login: 'owner'}};
  const created = await report('success', 'failure', [other]);
  assert.equal(created.length, 1);
  assert.equal(created[0].action, 'create');
  assert.equal(created[0].title, metadata.title);
  assert.match(created[0].body, /actions\/runs\/123/);
  const updated = await report('success', 'failure', [other, metadata]);
  assert.equal(updated.length, 1);
  assert.equal(updated[0].issue_number, 7);
  assert.match(updated[0].body, /metadata/);
});

test('only successful publication resolves the metadata alert', async () => {
  for (const result of ['skipped', 'cancelled']) {
    assert.equal((await report('success', result, [metadata])).length, 0);
  }
  const failed = await report('failure', 'skipped', [metadata]);
  assert.equal(failed.length, 1);
  assert.equal(failed[0].title, 'Automatic Astral image updates are failing');
  const resolved = await report('success', 'success', [metadata]);
  assert.equal(resolved.length, 1);
  assert.equal(resolved[0].issue_number, 7);
  assert.equal(resolved[0].state, 'closed');
});
