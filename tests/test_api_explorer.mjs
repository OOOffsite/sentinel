import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile, mkdir} from 'node:fs/promises';
import {createServer} from 'node:http';
import path from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import test from 'node:test';
import data from '../site/assets/api/contract.js';
import {fixtureResponse, fixtureFetch, FIXTURE_ORIGIN, SCENARIOS} from '../site/assets/api/fixtures.js';

const root = fileURLToPath(new URL('../', import.meta.url));
const request = (route, scenario = 'fresh', init = {}) => fixtureResponse(FIXTURE_ORIGIN + route, init, scenario, data);
const sharedRoute = (version, namespace, resource) => `/api/v${version}/namespaces/${namespace}/${resource}`;

test('shared reads reuse wire schemas with explicit namespace and bounded queries', () => {
  const expected = [[1, 'status', 'status'], [1, 'roster', 'roster'], [1, 'history', 'history'],
    [2, 'snapshot', 'snapshot-v2'], [3, 'coverage', 'coverage-v3'], [3, 'binding-state', 'binding-state']];
  assert.equal(Object.keys(data.spec.paths).filter(route => route.startsWith('/api/') && route.includes('{namespace}')).length, 6);
  for (const [version, resource, schema] of expected) {
    const route = sharedRoute(version, '{namespace}', resource);
    const operation = data.spec.paths[route].get;
    const namespace = operation.parameters.find(item => item.in === 'path');
    assert.equal(namespace.name, 'namespace');
    assert.equal(namespace.required, true);
    assert.equal(namespace.example, 'orbit');
    assert.equal(namespace.schema.pattern, '^[a-z][a-z0-9-]{0,62}$');
    assert.equal(operation.responses['200'].content['application/json'].schema.$ref, `#/components/schemas/${schema}`);
    assert.ok(operation.responses['404']);
    assert.deepEqual(Object.keys(operation.responses['200'].content['application/json'].examples).sort(),
      ['harbor_fresh', 'harbor_stale', 'orbit_fresh', 'orbit_stale']);
    const query = operation.parameters.filter(item => item.in === 'query');
    assert.deepEqual(query.map(item => item.name), resource === 'history' ? ['after', 'limit'] : resource === 'snapshot' ? ['at'] : []);
    for (const parameter of query) {
      assert.equal(parameter.schema.minimum, parameter.name === 'limit' ? 1 : 0);
      assert.equal(parameter.schema.maximum, parameter.name === 'limit' ? 500 : Number.MAX_SAFE_INTEGER);
    }
  }
});

test('separate Registry projections preserve namespace identity despite overlapping node IDs', async () => {
  for (const [namespace, activity] of [['orbit', 'working'], ['harbor', 'idle']]) {
    const status = await request(sharedRoute(1, namespace, 'status')).json();
    assert.equal(status.project_id, `${namespace}-fixture`);
    assert.equal(status.namespace, namespace);
    const roster = await request(sharedRoute(1, namespace, 'roster')).json();
    assert.equal(roster[0].seat, `${namespace}.operator`);
    const snapshot = await request(sharedRoute(2, namespace, 'snapshot')).json();
    const seat = snapshot.observation.seats[0];
    assert.equal(seat.node_id, 'shared-fixture-node');
    assert.equal(seat.seat, `${namespace}.operator`);
    assert.equal(seat.team, namespace);
    assert.equal(seat.activity, activity);
    assert.equal(snapshot.native.state, 'waiting');
    assert.equal(snapshot.native.payload, null);
    assert.equal(snapshot.observation.communication_available, false);
    const coverage = await request(sharedRoute(3, namespace, 'coverage')).json();
    assert.equal(coverage.namespace, namespace);
    assert.equal(coverage.project_id, status.project_id);
    assert.equal(coverage.receiver_epoch, 'shared-fixture-epoch');
    assert.equal(coverage.observation_cursor, status.cursor);
    assert.deepEqual(coverage.domains.map(domain => domain.state), ['disabled', 'disabled']);
    seat.activity = 'tampered';
    assert.equal((await request(sharedRoute(2, namespace, 'snapshot')).json()).observation.seats[0].activity, activity);
  }
  assert.equal((await request('/api/v1/status').json()).namespace, 'fixture');
});

test('shared histories, replays, staleness and failure scenarios remain bounded and isolated', async () => {
  for (const namespace of ['orbit', 'harbor']) {
    const history = sharedRoute(1, namespace, 'history');
    const first = await request(history + '?limit=1').json();
    const second = await request(history + '?after=1&limit=1').json();
    assert.equal(first.rows.length, 1);
    assert.equal(first.next_cursor, 1);
    assert.equal(first.has_more, true);
    assert.equal(second.rows[0].seq, 2);
    assert.equal(second.rows[0].namespace, namespace);
    assert.equal(second.rows[0].instance, `${namespace}-fixture-exporter`);
    const exhausted = await request(history + '?after=9007199254740991&limit=500').json();
    assert.deepEqual(exhausted, {rows: [], next_cursor: Number.MAX_SAFE_INTEGER, has_more: false});
    const snapshot = sharedRoute(2, namespace, 'snapshot');
    assert.equal((await request(snapshot, 'stale').json()).observation.seats[0].activity, 'unknown');
    assert.equal((await request(snapshot, 'replay').json()).observation.mode, 'replay');
    const empty = await request(snapshot + '?at=0').json();
    assert.equal(empty.observation.cursor, 0);
    assert.deepEqual(empty.observation.seats, []);
    assert.equal(empty.native.state, 'waiting');
    assert.equal(request(snapshot + '?at=4').status, 400);
    for (const [version, resource] of [[1, 'status'], [1, 'history'], [2, 'snapshot'], [3, 'coverage']]) {
      const failure = request(sharedRoute(version, namespace, resource), 'unavailable');
      assert.equal(failure.status, 503);
      assert.deepEqual(await failure.json(), {error: 'journal unavailable'});
    }
    assert.equal(request(sharedRoute(1, namespace, 'roster'), 'unavailable').status, 200);
  }
});

test('unknown, missing, encoded or normalized namespace paths never fall back to legacy data', async () => {
  const invalid = [
    '/api/v1/namespaces', '/api/v1/namespaces/status', '/api/v1/namespaces//status',
    ...['other', 'fixture', 'constructor', 'Orbit', 'orbit%2fharbor', '%6frbit', '%2e', '%2e%2e', 'a'.repeat(64)]
      .map(namespace => sharedRoute(1, namespace, 'status')),
    '/api/v1/namespaces/orbit/../../status', '/api/v1/namespaces/orbit/../harbor/status',
    '/api/v1/namespaces/orbit/..\\..\\status', '/api/v1/namespaces/orbit/status/',
    '/api/v1/namespaces/orbit/coverage', '/api/v3/namespaces/orbit/status',
    '/api/v2/namespaces/orbit/intake', '/api/v3/namespaces/orbit/evidence', '/api/v3/namespaces/orbit/hooks',
  ];
  for (const route of invalid) {
    const response = request(route);
    assert.equal(response.status, 404, route);
    const value = await response.json();
    assert.equal(value.project_id, undefined, route);
    assert.equal(value.rows, undefined, route);
    assert.ok(value.error, route);
  }
});

test('shared fixture queries follow closed canonical integer and strict parsing rules', () => {
  const history = sharedRoute(1, 'orbit', 'history');
  for (const query of ['limit=0', 'limit=501', 'limit=01', 'limit=1&limit=2', 'after=-1', 'after=+1',
    'after=1.5', 'after=NaN', 'after=9007199254740992', 'other=1', 'after=', 'after',
    'after=0&', '&after=0', 'after=0&&limit=1', 'after=0&limit=1&other=1', 'at=0']) {
    assert.equal(request(history + '?' + query).status, 400, query);
  }
  assert.equal(request(history + '?%61fter=%31&limit=1').status, 200);
  assert.equal(request(sharedRoute(2, 'orbit', 'snapshot') + '?at=0&at=1').status, 400);
  assert.equal(request(sharedRoute(2, 'orbit', 'snapshot') + '?limit=1').status, 400);
  for (const [version, resource] of [[1, 'status'], [1, 'roster'], [3, 'coverage']]) {
    assert.equal(request(sharedRoute(version, 'orbit', resource) + '?at=0').status, 400);
  }
});

test('binding fixtures preserve source provenance and reject every query without replaying', async () => {
  for (const route of ['/api/v3/binding-state', sharedRoute(3, 'orbit', 'binding-state'),
    sharedRoute(3, 'harbor', 'binding-state')]) {
    const fresh = await request(route).json();
    const stale = await request(route, 'stale').json();
    assert.equal(fresh.schema_version, '1.0.0');
    assert.equal(fresh.configuration.origin, 'startup_baseline');
    assert.equal(fresh.configuration.generation, 0);
    assert.equal(fresh.configuration.operation_id, null);
    assert.equal(fresh.producer.metric_source_boot, null);
    assert.equal(fresh.external_lineage.state, 'unavailable');
    assert.equal(fresh.external_lineage.owner_witness, null);
    assert.equal(fresh.bindings[0].fields.presence.support_freshness, 'fresh');
    assert.equal(stale.bindings[0].fields.presence.support_freshness, 'stale');
    assert.equal(stale.bindings[0].presence, 'unknown');
    assert.deepEqual(stale.bindings[0].fields.presence.support, fresh.bindings[0].fields.presence.support);
    assert.equal(stale.observation_cursor, fresh.observation_cursor);
    assert.deepEqual(await request(route, 'replay').json(), fresh);
    for (const suffix of ['?', '?at=0', '?at=', '?unknown=', '?&', '?%61t=0']) {
      assert.equal(request(route + suffix).status, 400, route + suffix);
    }
    assert.equal(request(route, 'unavailable').status, 503);
  }
  for (const namespace of ['unknown', '%6frbit', 'orbit%2fharbor']) {
    assert.equal(request(sharedRoute(3, namespace, 'binding-state')).status, 404);
  }
});

test('independent hook examples preserve provenance, bounds and invalid state', async () => {
  const fresh = await request('/api/v3/hooks?limit=1').json();
  assert.equal(fresh.source, 'claude-code.project-hooks');
  assert.equal(fresh.events.length, 1);
  assert.equal(fresh.claims.agent_liveness, 'unverified');
  assert.equal((await request('/api/v3/hooks', 'stale').json()).state, 'stale');
  assert.equal(request('/api/v3/hooks?limit=251').status, 400);
  assert.equal(request('/api/v3/hooks?at=0').status, 400);
  const failure = request('/api/v3/hooks', 'unavailable');
  assert.equal(failure.status, 503);
  assert.deepEqual((await failure.json()).events, []);
});

test('fresh, stale and replay use real projection examples and preserve uncertainty', async () => {
  const fresh = await request('/api/v2/snapshot').json();
  assert.equal(fresh.native.state, 'fresh');
  assert.equal(fresh.observation.seats[0].activity, 'working');
  assert.equal(fresh.observation.history_completeness, 'unknown');
  assert.equal(fresh.observation.communication_available, false);
  const stale = await request('/api/v2/snapshot', 'stale').json();
  assert.equal(stale.native.state, 'stale');
  assert.equal(stale.observation.seats[0].activity, 'unknown');
  const replay = await request('/api/v2/snapshot', 'replay').json();
  assert.equal(replay.observation.mode, 'replay');
  assert.equal(replay.native.state, 'fresh');
  const empty = await request('/api/v2/snapshot?at=0').json();
  assert.equal(empty.observation.cursor, 0);
  assert.equal(empty.native.state, 'waiting');
  assert.deepEqual(empty.observation.seats, []);
  fresh.observation.seats[0].activity = 'tampered';
  assert.equal((await request('/api/v2/snapshot').json()).observation.seats[0].activity, 'working');
});

test('fixture pagination is bounded and cursor validation fails closed', async () => {
  const first = await request('/api/v1/history?limit=1').json();
  const second = await request('/api/v1/history?after=1&limit=1').json();
  assert.equal(first.rows.length, 1);
  assert.equal(first.has_more, true);
  assert.equal(second.rows[0].seq, 2);
  for (const query of ['limit=0', 'limit=501', 'limit=01', 'limit=1&limit=2', 'after=-1', 'after=NaN', 'after=9007199254740992', 'other=1']) {
    assert.equal(request('/api/v1/history?' + query).status, 400, query);
  }
  assert.equal(request('/api/v1/snapshot?at=999').status, 400);
  assert.equal(request('/api/v3/coverage?at=1').status, 400);
});

test('journal failure, source disablement and request rejection stay distinct', async () => {
  assert.equal(request('/api/v1/status', 'unavailable').status, 503);
  assert.equal(request('/api/v2/intake', 'unavailable').status, 200);
  assert.equal(request('/api/v3/evidence').status, 404);
  assert.equal(request('/api/v3/events').status, 404);
  assert.deepEqual((await request('/api/v3/coverage').json()).domains.map(domain => domain.state), ['disabled', 'disabled']);
  const rejected = request('/v1/logs', 'rejected', {method: 'POST', body: '{"resourceLogs":[]}'});
  assert.equal(rejected.status, 403);
  assert.equal((await rejected.json()).code, 'request_forbidden');
  assert.equal(request('/api/v1/status', 'rejected').status, 200);
});

test('intake fixture handles no-record examples without pretending to validate arbitrary OTLP', async () => {
  for (const [route, key] of [['logs', 'resourceLogs'], ['metrics', 'resourceMetrics']]) {
    assert.deepEqual(await request('/v1/' + route, 'fresh', {method: 'POST', body: JSON.stringify({[key]: []})}).json(), {});
    assert.equal(request('/v1/' + route, 'fresh', {method: 'POST', body: 'no'}).status, 400);
    assert.equal(request('/v1/' + route, 'fresh', {method: 'POST', body: '{}'}).status, 400);
    assert.throws(() => request('/v1/' + route, 'fresh', {method: 'POST', body: JSON.stringify({[key]: [{}]})}), /Fixture limitation/);
  }
  const oversized = request('/v1/logs', 'fresh', {method: 'POST', body: ' '.repeat(2 * 1024 * 1024 + 1)});
  assert.equal(oversized.status, 413);
});

test('shared ingest uses explicit namespaces and simple receiver errors, with empty fixtures only', async () => {
  for (const namespace of ['orbit', 'harbor']) {
    for (const [signal, key] of [['logs', 'resourceLogs'], ['metrics', 'resourceMetrics']]) {
      const route = `/namespaces/${namespace}/v1/${signal}`;
      const init = {method: 'POST', body: JSON.stringify({[key]: []})};
      assert.deepEqual(await request(route, 'fresh', init).json(), {});
      assert.deepEqual(await request(route, 'rejected', init).json(), {error: 'local exporter only'});
      assert.deepEqual(await request(route, 'unavailable', init).json(), {error: 'journal unavailable'});
      assert.deepEqual(await request(route, 'fresh', {...init, body: 'no'}).json(), {error: 'malformed telemetry batch'});
      assert.deepEqual(await request(route, 'fresh', {...init, body: '{}'}).json(), {error: 'unsupported or malformed telemetry batch', code: 'invalid_envelope'});
      assert.equal(request(route, 'fresh', {...init, body: ' '.repeat(2 * 1024 * 1024 + 1)}).status, 413);
      assert.throws(() => request(route, 'fresh', {...init, body: JSON.stringify({[key]: [{}]})}), /Fixture limitation/);
      assert.throws(() => request(route), /Fixture sandbox refused/);
    }
  }
  for (const route of ['/namespaces/unknown/v1/logs', '/namespaces/constructor/v1/logs',
    '/namespaces/orbit%2fharbor/v1/logs', '/namespaces/%6frbit/v1/logs',
    '/namespaces/orbit/../harbor/v1/logs', '/namespaces/orbit/../../v1/logs',
    '/namespaces/orbit/..\\..\\v1/logs', '/namespaces//v1/logs',
    '/namespaces/orbit/v1/traces', '/namespaces/orbit/v1/logs/extra',
    '/namespaces/orbit/v1/logs?namespace=harbor']) {
    assert.equal(request(route, 'fresh', {method: 'POST', body: '{"resourceLogs":[]}'}).status, 404, route);
  }
});

test('fixture adapter has no fallback network and rejects endpoint or method substitution', async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = () => {throw new Error('NETWORK MUST NOT BE USED');};
  try {
    const adapter = fixtureFetch(() => 'fresh', data);
    assert.equal((await adapter(FIXTURE_ORIGIN + '/api/v1/status', {})).status, 200);
    assert.equal((await adapter(FIXTURE_ORIGIN + sharedRoute(3, 'orbit', 'coverage'), {})).status, 200);
    assert.equal((await adapter(FIXTURE_ORIGIN + sharedRoute(3, 'unknown', 'coverage'), {})).status, 404);
    assert.equal((await adapter(FIXTURE_ORIGIN + '/namespaces/orbit/v1/logs', {method: 'POST', body: '{"resourceLogs":[]}'})).status, 200);
    for (const destination of ['http://127.0.0.1:8766/api/v1/status', 'https://example.com/api/v1/status', FIXTURE_ORIGIN + '/missing', FIXTURE_ORIGIN + '/api/v1/status#token', 'https://token@sentinel-fixture.invalid/api/v1/status']) {
      await assert.rejects(adapter(destination, {}), /Fixture sandbox refused/);
    }
    await assert.rejects(adapter(FIXTURE_ORIGIN + '/api/v1/status', {method: 'DELETE'}), /Fixture sandbox refused/);
    await assert.rejects(adapter(FIXTURE_ORIGIN + sharedRoute(1, 'orbit', 'status'), {method: 'POST', body: '{}'}), /Fixture sandbox refused/);
    assert.throws(() => request('/api/v1/status', 'unknown'), /Unknown fixture scenario/);
  } finally {globalThis.fetch = originalFetch;}
  const frame = await request('/api/v2/events').text();
  assert.match(frame, /^event: snapshot\ndata: /);
  assert.match(frame, /\n\n$/);
});

test('every published operation has a documented bounded fixture response', async () => {
  for (const scenario of Object.keys(SCENARIOS)) {
    for (const [route, methods] of Object.entries(data.spec.paths)) {
      for (const [method, operation] of Object.entries(methods)) {
        const init = {method, ...(method === 'post' ? {body: JSON.stringify(operation.requestBody.content['application/json'].example)} : {})};
        const concrete = route.replace(/\{([^}]+)\}/g, (_, name) => operation.parameters.find(item => item.in === 'path' && item.name === name).example);
        const result = request(concrete, scenario, init);
        assert.ok(operation.responses[String(result.status)], `${scenario}: ${method} ${route} -> ${result.status}`);
        assert.ok(result.headers.get('x-sentinel-fixture'));
        assert.ok((await result.text()).length > 0);
      }
    }
  }
});

test('bundled references resolve internally and distribution bytes match provenance', async () => {
  const walk = node => {
    if (!node || typeof node !== 'object') return;
    if (node.$ref) {
      assert.ok(node.$ref.startsWith('#/components/schemas/'), node.$ref);
      let target = data.spec;
      for (const part of node.$ref.slice(2).split('/')) target = target?.[part.replaceAll('~1', '/').replaceAll('~0', '~')];
      assert.notEqual(target, undefined, node.$ref);
    }
    Object.values(node).forEach(walk);
  };
  walk(data.spec);
  const canonical = JSON.parse(await readFile(path.join(root, 'contracts/openapi.json'), 'utf8'));
  assert.deepEqual(Object.keys(data.spec.paths), Object.keys(canonical.paths).sort());
  assert.equal(data.spec.info.version, canonical.info.version);
  const manifest = JSON.parse(await readFile(path.join(root, 'site/assets/api/vendor-manifest.json'), 'utf8'));
  for (const [name, item] of Object.entries(manifest.files)) {
    const bytes = await readFile(path.join(root, 'site/assets/api', name));
    assert.equal(bytes.length, item.bytes);
    assert.equal(createHash('sha256').update(bytes).digest('hex'), item.sha256);
  }
});

test('real Swagger UI executes fixtures at a GitHub Pages subpath without API network traffic', {skip: !process.env.SENTINEL_PLAYWRIGHT}, async () => {
  const {chromium} = await import(pathToFileURL(process.env.SENTINEL_PLAYWRIGHT));
  const mime = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.json': 'application/json'};
  const server = createServer(async (req, res) => {
    const pathname = new URL(req.url, 'http://fixture.invalid').pathname;
    if (!pathname.startsWith('/sentinel/')) {res.writeHead(404).end(); return;}
    const file = path.resolve(root, 'site', pathname.slice('/sentinel/'.length));
    if (!file.startsWith(path.join(root, 'site') + path.sep)) {res.writeHead(403).end(); return;}
    try {res.writeHead(200, {'Content-Type': mime[path.extname(file)] || 'text/plain'}).end(await readFile(file));}
    catch {res.writeHead(404).end();}
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const origin = `http://127.0.0.1:${server.address().port}`;
  const browser = await chromium.launch({headless: true, ...(process.env.SENTINEL_CHROME ? {executablePath: process.env.SENTINEL_CHROME} : {})});
  try {
    const page = await browser.newPage({viewport: {width: 1385, height: 935}});
    const requests = [], forbidden = [], errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.route('**/*', route => {
      const url = route.request().url();
      requests.push(url);
      if (!url.startsWith(origin + '/sentinel/') || /\/api\/v[123]\//.test(url)) {forbidden.push(url); return route.abort();}
      return route.continue();
    });
    await page.goto(origin + '/sentinel/api/index.html');
    await page.waitForSelector('.swagger-ui .info');
    await page.keyboard.press('Tab');
    await page.keyboard.press('Enter');
    assert.equal(await page.evaluate(() => document.activeElement.id), 'explorer');
    await page.keyboard.press('Tab');
    assert.ok(await page.evaluate(() => Boolean(document.activeElement.closest('#explorer'))));
    const operation = page.locator('#operations-Observation-snapshotV2');
    await operation.locator('.opblock-summary-control').click();
    await operation.getByRole('combobox', {name: 'Response example', exact: true}).waitFor();
    assert.equal(await operation.getByRole('combobox', {name: 'Response example', exact: true}).count(), 1);
    await operation.getByRole('button', {name: 'Try it out', exact: true}).click();
    for (const [scenario, expected] of [['fresh', '"fresh"'], ['stale', '"stale"'], ['unavailable', 'journal unavailable'], ['replay', '"replay"']]) {
      await page.selectOption('#scenario', scenario);
      await operation.getByRole('button', {name: 'Execute', exact: true}).click();
      await operation.locator('.responses-wrapper .live-responses-table').waitFor();
      await page.waitForFunction(({id, expected}) => document.querySelector(id + ' .live-responses-table')?.textContent.includes(expected), {id: '#operations-Observation-snapshotV2', expected});
    }
    await page.selectOption('#scenario', 'rejected');
    const ingest = page.locator('#operations-Intake-ingestLogs');
    await ingest.locator('.opblock-summary-control').click();
    await ingest.getByRole('button', {name: 'Try it out', exact: true}).click();
    await ingest.getByRole('button', {name: 'Execute', exact: true}).click();
    await page.waitForFunction(() => document.querySelector('#operations-Intake-ingestLogs .live-responses-table')?.textContent.includes('request_forbidden'));
    assert.equal(await page.locator('.errors-wrapper').count(), 0);
    assert.deepEqual(errors, []);
    assert.deepEqual(forbidden, []);
    assert.ok(requests.some(url => url.endsWith('swagger-ui-5.36.0.js')));
    await mkdir(path.join(root, 'build/api-explorer'), {recursive: true});
    await page.selectOption('#scenario', 'fresh');
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({path: path.join(root, 'build/api-explorer/desktop.png')});
    await page.setViewportSize({width: 390, height: 844});
    await page.screenshot({path: path.join(root, 'build/api-explorer/mobile.png')});
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
    // Verify the browser enforces the second boundary even if an adapter regresses.
    const blocked = await page.evaluate(async () => {
      try {await fetch('http://127.0.0.1:8766/api/v1/status'); return false;} catch {return true;}
    });
    assert.equal(blocked, true);
    assert.deepEqual(forbidden, []);
  } finally {await browser.close(); await new Promise(resolve => server.close(resolve));}
});
