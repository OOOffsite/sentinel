// Deliberately no fetch, XMLHttpRequest, WebSocket, EventSource, or storage API.
// Swagger's documented userFetch hook receives this fixture-only implementation.
export const FIXTURE_ORIGIN = 'https://sentinel-fixture.invalid';
export const SCENARIOS = Object.freeze({
  fresh: 'Admitted samples are inside the 90-second TTL. Missing fields stay unknown; optional evidence sources remain disabled.',
  stale: 'The synthetic clock advances beyond the TTL. Seat fields become unknown and native evidence is explicitly stale.',
  unavailable: 'Journal-dependent reads and intake return a synthetic 503. A failure is never replaced with a success-shaped empty result.',
  replay: 'Snapshot reads use retained observation cursor 3 by default. Cursor 0 shows the empty historical boundary; source revisions use a separate cursor.',
  rejected: 'Intake returns a synthetic 403 request_forbidden envelope. Reads still work; no request is sent or committed.',
});

const copy = value => structuredClone(value);
const json = (body, status, scenario) => new Response(JSON.stringify(body, null, 2), {
  status,
  headers: {'content-type': 'application/json', 'x-sentinel-fixture': scenario, 'cache-control': 'no-store'},
});
const invalidQuery = scenario => json({error: 'invalid query'}, 400, scenario);
const intakeError = (status, code, stage, error, scenario) => json({error, code, stage, status, retryable: status === 503}, status, scenario);

/** Pure route selection over frozen examples; unknown destinations fail closed. */
export function fixtureResponse(input, init, scenario, data) {
  if (!Object.hasOwn(SCENARIOS, scenario)) throw new Error('Unknown fixture scenario');
  const url = new URL(typeof input === 'string' ? input : input.url);
  if (url.origin !== FIXTURE_ORIGIN || url.username || url.password || url.hash || url.href.length > 2048) {
    throw new Error('Fixture sandbox refused this destination. No request was sent.');
  }
  const method = (init?.method || input?.method || 'GET').toLowerCase();
  const operation = data.spec.paths[url.pathname]?.[method];
  if (!operation) throw new Error('Fixture sandbox refused an undocumented operation. No request was sent.');
  const params = operation.parameters || [];
  for (const [name, value] of url.searchParams) {
    const parameter = params.find(item => item.name === name && item.in === 'query');
    const numeric = Number(value);
    if (!parameter || url.searchParams.getAll(name).length !== 1 || !/^(0|[1-9][0-9]*)$/.test(value) ||
        !Number.isSafeInteger(numeric) || numeric < parameter.schema.minimum ||
        numeric > (parameter.schema.maximum ?? Number.MAX_SAFE_INTEGER)) return invalidQuery(scenario);
  }
  if (method === 'post') {
    if (scenario === 'rejected') return intakeError(403, 'request_forbidden', 'guard', 'local requests only', scenario);
    if (scenario === 'unavailable') return intakeError(503, 'journal_unavailable', 'commit', 'journal unavailable', scenario);
    const raw = init?.body ?? input?.body ?? '';
    if (typeof raw !== 'string') throw new Error('Fixture sandbox accepts JSON text only. No request was sent.');
    if (new TextEncoder().encode(raw).length > 2 * 1024 * 1024) {
      return intakeError(413, 'invalid_length', 'headers', 'invalid length', scenario);
    }
    let body;
    try { body = JSON.parse(raw); } catch { return intakeError(400, 'malformed_json', 'parse', 'malformed JSON', scenario); }
    const key = url.pathname.endsWith('logs') ? 'resourceLogs' : 'resourceMetrics';
    // We intentionally do not reproduce the exporter allowlist in a browser.
    // Only the documented no-record example is executable in this sandbox.
    if (!body || typeof body !== 'object' || Array.isArray(body) || !Array.isArray(body[key])) {
      return intakeError(400, 'invalid_envelope', 'validate', 'invalid envelope', scenario);
    }
    if (Object.keys(body).length !== 1 || body[key].length !== 0) {
      throw new Error('Fixture limitation: use the empty no-record example. Nonempty exporter validation requires an isolated local receiver. No request was sent.');
    }
    return json({}, 200, scenario);
  }
  // The examples intentionally leave optional GitHub/Desktop sources disabled.
  if (url.pathname === '/api/v3/evidence' || url.pathname === '/api/v3/events') return json({error: 'not found'}, 404, scenario);
  if (url.pathname === '/api/v3/hooks') {
    if (scenario === 'unavailable') return json(copy(data.examples.hook_unavailable), 503, scenario);
    const value = copy(data.examples[scenario === 'stale' ? 'stale' : 'fresh'][url.pathname]);
    value.events = value.events.slice(0, Number(url.searchParams.get('limit') || 100));
    return json(value, 200, scenario);
  }
  if (scenario === 'unavailable' && operation.responses['503'] && url.pathname !== '/api/v1/roster') {
    return json({error: 'journal unavailable'}, 503, scenario);
  }
  if (url.pathname === '/api/v2/events') {
    const counters = data.examples.fresh['/api/v3/coverage'];
    const frame = {schema_version: '1.0.0', epoch: 'fixture-epoch', observation_cursor: counters.observation_cursor, native_sample_id: counters.native_sample_id};
    return new Response(`event: snapshot\ndata: ${JSON.stringify(frame)}\n\n`, {
      status: 200, headers: {'content-type': 'text/event-stream', 'x-sentinel-fixture': `${scenario}; finite sample, not a live stream`},
    });
  }
  if (url.pathname === '/api/v1/history') {
    const after = Number(url.searchParams.get('after') || 0);
    const limit = Number(url.searchParams.get('limit') || 100);
    const remaining = data.examples.fresh[url.pathname].rows.filter(row => row.seq > after);
    const rows = copy(remaining.slice(0, limit));
    return json({rows, next_cursor: rows.at(-1)?.seq ?? after, has_more: remaining.length > limit}, 200, scenario);
  }
  const snapshot = ['/api/v1/snapshot', '/api/v2/snapshot'].includes(url.pathname);
  if (snapshot && (url.searchParams.has('at') || scenario === 'replay')) {
    const at = url.searchParams.get('at') ?? '3';
    const replay = data.examples.replays[at]?.[url.pathname];
    return replay ? json(copy(replay), 200, scenario) : invalidQuery(scenario);
  }
  return json(copy(data.examples[scenario === 'stale' ? 'stale' : 'fresh'][url.pathname]), 200, scenario);
}

export function fixtureFetch(getScenario, data, onResult = () => {}) {
  return async (input, init) => {
    const scenario = getScenario();
    const response = fixtureResponse(input, init, scenario, data);
    onResult({scenario, status: response.status});
    return response;
  };
}
