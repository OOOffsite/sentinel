const ROUTE = "/api/v1/namespaces";
const RESOURCES = {v1: ["status", "roster", "snapshot", "history", "events"], v2: ["snapshot", "intake", "events"], v3: ["coverage", "evidence", "hooks", "events"]};

export function parseNamespaces(payload) {
  if (!payload || payload.schema_version !== "1.0.0" || !Array.isArray(payload.namespaces)) throw new TypeError("Invalid namespace registry response");
  const ids = new Set();
  return payload.namespaces.map(item => {
    if (!item || typeof item.id !== "string" || !/^[a-z][a-z0-9-]{0,62}$/.test(item.id) || typeof item.display_name !== "string" || typeof item.project_id !== "string" || typeof item.config_digest !== "string" || ids.has(item.id)) throw new TypeError("Invalid namespace entry");
    ids.add(item.id); return item;
  });
}

export function namespaceRoute(id, resource = "status", version = "v1") {
  if (!/^[a-z][a-z0-9-]{0,62}$/.test(id) || !RESOURCES[version]?.includes(resource)) throw new TypeError("Invalid namespace route");
  return `/api/${version}/namespaces/${id}/${resource}`;
}

export function namespaceContext(entry) {
  const identity = Object.freeze({id: entry.id, project_id: entry.project_id});
  namespaceRoute(identity.id);
  return Object.freeze({identity, streamEnabled: true, hooksEnabled: true, pollMs: 2000, route(path) {
    const match = /^\/api\/(v[123])\/([a-z]+)(\?at=(?:0|[1-9][0-9]*))?$/.exec(path);
    if (!match || !RESOURCES[match[1]]?.includes(match[2])) return null;
    return namespaceRoute(identity.id, match[2], match[1]) + (match[3] || "");
  }});
}

export function coverageLabel(entry, payload) {
  if (!payload || payload.schema_version !== "1.0.0" || payload.namespace !== entry.id || payload.project_id !== entry.project_id || !Array.isArray(payload.domains) || payload.domains.length !== 2) throw new TypeError("Invalid namespace coverage");
  const names = {github: "GitHub", desktop: "Desktop"}, states = {disabled: "not configured", waiting: "waiting", current: "current", stale: "stale", unknown: "unknown", unavailable: "unavailable", partial: "partial"};
  const seen = new Set();
  for (const row of payload.domains) {
    if (!row || !Object.hasOwn(names, row.id) || !Object.hasOwn(states, row.state) || seen.has(row.id)) throw new TypeError("Invalid source coverage");
    seen.add(row.id);
  }
  return `${entry.id} · ${payload.domains.map(row => names[row.id] + ": " + states[row.state]).join(" · ")} · Sources retain independent freshness and history.`;
}

function text(node, value) { if (node.textContent !== value) node.textContent = value; }
export async function mount(documentRef = document, fetchImpl = fetch) {
  const {mountTasks,mountRecovery,mountFleet}=await import('./task-view.js');
  const {mountLiveAdapter} = await import('./live-adapter.js');
  const {components} = await import('./sentinel-elements.js');
  const shell = documentRef.querySelector('sentinel-shell'), state = documentRef.querySelector("#namespace-state");
  const heading = documentRef.createElement('div'), word = shell.querySelector('.word');
  heading.className = 'namespace-heading'; word.replaceWith(heading); heading.append(word, documentRef.querySelector('#namespace-controls').content.cloneNode(true));
  shell.querySelector('.top').after(state);
  const select = documentRef.querySelector("#namespace-select");
  let entries = new Map(), revision = 0, adapter = null, tasks=null, recovery=null, fleet=null, coverageRequest = null, current = null;
  const message = (value, error = false) => { text(state, value); state.classList.toggle("error", error); };
  async function coverage() {
    if (!current || coverageRequest || documentRef.hidden) return;
    const entry = current, mine = revision, request = new AbortController(); coverageRequest = request;
    let timer;
    try {
      const read = async () => {
        const response = await fetchImpl(namespaceRoute(entry.id, 'coverage', 'v3'), {signal: request.signal, cache: 'no-store', credentials: 'same-origin'});
        if (!response.ok) throw new Error('Coverage unavailable');
        return coverageLabel(entry, await response.json());
      };
      const label = await Promise.race([read(), new Promise((_, reject) => {timer = setTimeout(() => {request.abort(); reject(new Error('Coverage timed out'));}, 5000);})]);
      if (mine === revision) message(label);
    } catch { if (mine === revision) message(`${entry.id} · Source coverage unavailable. Dashboard observations are checked separately.`, true); }
    finally {clearTimeout(timer); if (coverageRequest === request) coverageRequest = null;}
  }
  function choose(id) {
    const entry = entries.get(id); if (!entry || current?.id === id) return;
    revision++; adapter?.destroy(); tasks?.destroy();recovery?.destroy();fleet?.destroy(); coverageRequest?.abort(); coverageRequest = null; current = entry;
    shell.dataset.namespaceState = 'selected';
    message(`Loading ${id}… Previous namespace data is cleared.`);
    adapter = mountLiveAdapter({...namespaceContext(entry), ui: components(documentRef)});
    tasks=mountTasks({root:documentRef.querySelector('#task-root'),route:`/api/v4/namespaces/${entry.id}/tasks`,identity:{id:entry.id,project_id:entry.project_id},fetchImpl});
    fleet=mountFleet({root:documentRef.querySelector('#task-root'),route:`/api/v4/namespaces/${entry.id}/fleet`,identity:{id:entry.id,project_id:entry.project_id},fetchImpl});
    recovery=mountRecovery({root:documentRef.querySelector('#task-root'),route:`/api/v4/namespaces/${entry.id}/recovery`,identity:{id:entry.id,project_id:entry.project_id},fetchImpl});
    coverage();
  }
  async function start() {
    const request = new AbortController(), timer = setTimeout(() => request.abort(), 8000);
    try {
      const response = await fetchImpl(ROUTE, {headers: {Accept: "application/json"}, credentials: "same-origin", signal: request.signal, cache: 'no-store'});
      if (!response.ok) throw new Error(`Namespace registry unavailable (${response.status})`);
      const rows = parseNamespaces(await response.json());
      entries = new Map(rows.map(item => [item.id, item]));
      select.append(...rows.map(item => { const option = documentRef.createElement("option"); option.value = item.id; option.textContent = item.id; return option; }));
      select.disabled = false; message("Select a registered namespace.");
    } catch { message('Namespace registry unavailable. Reload to retry; no project has been selected.', true); }
    finally {clearTimeout(timer);}
  }
  select.addEventListener("change", () => choose(select.value));
  start();
  const timer = setInterval(coverage, 10000);
  return {choose, destroy() {revision++; clearInterval(timer); coverageRequest?.abort(); adapter?.destroy();tasks?.destroy();recovery?.destroy();fleet?.destroy();}};
}

if (typeof document !== "undefined") mount();
