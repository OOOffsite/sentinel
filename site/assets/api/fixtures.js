// Deliberately no fetch, XMLHttpRequest, WebSocket, EventSource, or storage API.
// Swagger's documented userFetch hook receives this fixture-only implementation.
export const FIXTURE_ORIGIN = 'https://sentinel-fixture.invalid';
export const SCENARIOS = Object.freeze({
  fresh: 'Admitted samples are inside the 90-second TTL. Missing fields stay unknown; optional evidence sources remain disabled.',
  stale: 'The synthetic clock advances beyond the TTL. Seat fields become unknown; retained native evidence is stale and absent native evidence stays waiting.',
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
const notFound = scenario => json({error: 'unknown or invalid namespace route'}, 404, scenario);
const intakeError = (status, code, stage, error, scenario) => json({error, code, stage, status, retryable: status === 503}, status, scenario);

/** Pure route selection over frozen examples; unknown destinations fail closed. */
export function fixtureResponse(input, init, scenario, data) {
  if (!Object.hasOwn(SCENARIOS, scenario)) throw new Error('Unknown fixture scenario');
  const raw = typeof input === 'string' ? input : input.url;
  const url = new URL(raw);
  if (url.origin !== FIXTURE_ORIGIN || url.username || url.password || url.hash || url.href.length > 2048) {
    throw new Error('Fixture sandbox refused this destination. No request was sent.');
  }
  const method = (init?.method || input?.method || 'GET').toLowerCase();
  // Inspect the supplied path before WHATWG URL dot-segment/backslash cleanup.
  // A malformed namespace request must never become a legacy default read.
  const rawPath = raw.match(/^[a-z][a-z0-9+.-]*:\/\/[^/?#]*([^?#]*)/i)?.[1] || '/';
  const shared = /^\/api\/v[1234][\/\\]namespaces(?:[\/\\]|$)/.test(rawPath);
  const sharedIngest = /^\/namespaces(?:[\/\\]|$)/.test(rawPath);
  let route = url.pathname, scoped;
  if (shared) {
    if (method !== 'get') throw new Error('Fixture sandbox refused an undocumented operation. No request was sent.');
    const match = /^\/api\/(v[1234])\/namespaces\/([a-z][a-z0-9-]{0,62})\/(status|roster|history|snapshot|coverage|binding-state|intake|events|evidence|hooks|tasks|task-history|metric-details|recovery|recovery-history|fleet|fleet-history|archive)$/.exec(rawPath);
    if (rawPath !== url.pathname || !match) return notFound(scenario);
    route = `/api/${match[1]}/namespaces/{namespace}/${match[3]}`;
    if (!Object.hasOwn(data.examples.namespaces, match[2]) || !data.spec.paths[route]?.get) return notFound(scenario);
    scoped = data.examples.namespaces[match[2]];
    // Mirror the shared receiver's strict, at-most-two-field query parsing.
    const fields = url.search.slice(1).split('&');
    if (url.search && (fields.length > 2 || fields.some(field => !field.includes('=')))) return invalidQuery(scenario);
  }
  if (sharedIngest) {
    if (method !== 'post') throw new Error('Fixture sandbox refused an undocumented operation. No request was sent.');
    const match = /^\/namespaces\/([a-z][a-z0-9-]{0,62})\/v1\/(logs|metrics)$/.exec(rawPath);
    if (rawPath !== url.pathname || !match || url.search || !Object.hasOwn(data.examples.namespaces, match[1])) return notFound(scenario);
    route = `/namespaces/{namespace}/v1/${match[2]}`;
  }
  const operation = data.spec.paths[route]?.[method];
  if (!operation) throw new Error('Fixture sandbox refused an undocumented operation. No request was sent.');
  // This current-only contract rejects even an empty query delimiter. URL.search
  // loses that distinction, so retain the original request text for this check.
  if (route.endsWith('/binding-state') && raw.includes('?')) return invalidQuery(scenario);
  const params = operation.parameters || [];
  for (const [name, value] of url.searchParams) {
    const parameter = params.find(item => item.name === name && item.in === 'query');
    const numeric = Number(value);
    if (!parameter || url.searchParams.getAll(name).length !== 1 || !/^(0|[1-9][0-9]*)$/.test(value) ||
        !Number.isSafeInteger(numeric) || numeric < parameter.schema.minimum ||
        numeric > (parameter.schema.maximum ?? Number.MAX_SAFE_INTEGER)) return invalidQuery(scenario);
  }
  if (scoped) {
    if (route.startsWith('/api/v4/') || /\/v3\/.*\/(evidence|events|hooks)$/.test(route)) return json({error:'optional source not configured in this fixture'},404,scenario);
    if (scenario === 'unavailable' && operation.responses['503'] && !route.endsWith('/roster')) {
      return json({error: 'journal unavailable'}, 503, scenario);
    }
    if (route.endsWith('/events')) {
      const counters=scoped.fresh['/api/v3/namespaces/{namespace}/coverage'];
      const frame={schema_version:'1.0.0',epoch:'fixture-epoch',observation_cursor:counters.observation_cursor,native_sample_id:counters.native_sample_id};
      return new Response(`event: snapshot\ndata: ${JSON.stringify(frame)}\n\n`,{status:200,headers:{'content-type':'text/event-stream','x-sentinel-fixture':`${scenario}; finite sample, not a live stream`}});
    }
    if(route.endsWith('/intake')) return json(copy(data.examples.fresh['/api/v2/intake']),200,scenario);
    if (route.endsWith('/history')) {
      const after = Number(url.searchParams.get('after') || 0);
      const limit = Number(url.searchParams.get('limit') || 100);
      const remaining = scoped.fresh[route].rows.filter(row => row.seq > after);
      const rows = copy(remaining.slice(0, limit));
      return json({rows, next_cursor: rows.at(-1)?.seq ?? after, has_more: remaining.length > limit}, 200, scenario);
    }
    if (route.endsWith('/snapshot') && (url.searchParams.has('at') || scenario === 'replay')) {
      const replay = scoped.replays[url.searchParams.get('at') ?? '3']?.[route];
      return replay ? json(copy(replay), 200, scenario) : invalidQuery(scenario);
    }
    return json(copy(scoped[scenario === 'stale' ? 'stale' : 'fresh'][route]), 200, scenario);
  }
  if (method === 'post') {
    const failure = (status, code, stage, error, sharedError = error) => sharedIngest
      ? json({error: sharedError, ...(code === 'invalid_envelope' ? {code} : {})}, status, scenario)
      : intakeError(status, code, stage, error, scenario);
    if (scenario === 'rejected') return failure(403, 'request_forbidden', 'guard', 'local requests only', 'local exporter only');
    if (scenario === 'unavailable') return failure(503, 'journal_unavailable', 'commit', 'journal unavailable');
    const raw = init?.body ?? input?.body ?? '';
    if (typeof raw !== 'string') throw new Error('Fixture sandbox accepts JSON text only. No request was sent.');
    if (new TextEncoder().encode(raw).length > 2 * 1024 * 1024) {
      return failure(413, 'invalid_length', 'headers', 'invalid length', 'invalid batch length');
    }
    let body;
    try { body = JSON.parse(raw); } catch { return failure(400, 'malformed_json', 'parse', 'malformed JSON', 'malformed telemetry batch'); }
    const key = url.pathname.endsWith('logs') ? 'resourceLogs' : 'resourceMetrics';
    // We intentionally do not reproduce the exporter allowlist in a browser.
    // Only the documented no-record example is executable in this sandbox.
    if (!body || typeof body !== 'object' || Array.isArray(body) || !Array.isArray(body[key])) {
      return failure(400, 'invalid_envelope', 'validate', 'invalid envelope', 'unsupported or malformed telemetry batch');
    }
    if (Object.keys(body).length !== 1 || body[key].length !== 0) {
      throw new Error('Fixture limitation: use the empty no-record example. Nonempty exporter validation requires an isolated local receiver. No request was sent.');
    }
    return json({}, 200, scenario);
  }
  if(url.pathname.startsWith('/api/v4/')) return json({error:'optional source not configured in this fixture'},404,scenario);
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
