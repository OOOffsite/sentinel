const ROUTE = "/api/v1/namespaces";

export function parseNamespaces(payload) {
  if (!payload || payload.schema_version !== "1.0.0" || !Array.isArray(payload.namespaces)) throw new TypeError("Invalid namespace registry response");
  const ids = new Set();
  return payload.namespaces.map(item => {
    if (!item || typeof item.id !== "string" || !/^[a-z][a-z0-9-]{0,62}$/.test(item.id) || typeof item.display_name !== "string" || typeof item.project_id !== "string" || typeof item.config_digest !== "string" || ids.has(item.id)) throw new TypeError("Invalid namespace entry");
    ids.add(item.id); return item;
  });
}

export function namespaceRoute(id, resource = "status") {
  if (!/^[a-z][a-z0-9-]{0,62}$/.test(id) || !["status", "roster", "snapshot", "history", "events"].includes(resource)) throw new TypeError("Invalid namespace route");
  return `${ROUTE}/${id}/${resource}`;
}

export function summaryRows(entry, status) {
  if (!status || status.namespace !== entry.id || status.project_id !== entry.project_id) throw new TypeError("Namespace response identity mismatch");
  return [["Namespace", entry.id], ["Project", entry.project_id], ["Display", entry.display_name], ["Records", String(status.record_count)], ["Cursor", String(status.cursor)], ["Configuration", entry.config_digest]];
}

function text(node, value) { node.textContent = value; }
function renderRows(target, rows) { target.replaceChildren(...rows.flatMap(([key, value]) => { const dt = document.createElement("dt"), dd = document.createElement("dd"); text(dt, key); text(dd, value); return [dt, dd]; })); }

export function mount(documentRef = document, fetchImpl = fetch) {
  const select = documentRef.querySelector("#namespace"), state = documentRef.querySelector("#namespace-state"), summary = documentRef.querySelector("#summary");
  let entries = new Map(), request = 0;
  const message = (value, error = false) => { text(state, value); state.classList.toggle("error", error); };
  const clear = () => renderRows(summary, [["State", "Loading selected namespace. Previous data is cleared."]]);
  async function choose(id) {
    const entry = entries.get(id); if (!entry) return;
    const current = ++request; clear(); message(`Loading ${id}…`);
    try {
      const response = await fetchImpl(namespaceRoute(id), {headers: {Accept: "application/json"}, credentials: "same-origin"});
      if (!response.ok) throw new Error(`Namespace request failed (${response.status})`);
      const rows = summaryRows(entry, await response.json());
      if (current !== request) return;
      renderRows(summary, rows); message(`Showing explicit namespace ${id}.`);
    } catch (error) { if (current === request) { clear(); message(error.message, true); } }
  }
  async function start() {
    try {
      const response = await fetchImpl(ROUTE, {headers: {Accept: "application/json"}, credentials: "same-origin"});
      if (!response.ok) throw new Error(`Namespace registry unavailable (${response.status})`);
      const rows = parseNamespaces(await response.json());
      entries = new Map(rows.map(item => [item.id, item]));
      select.replaceChildren(...rows.map(item => { const option = documentRef.createElement("option"); option.value = item.id; option.textContent = item.id; return option; }));
      select.disabled = false; message("Select a registered namespace.");
    } catch (error) { message(error.message, true); }
  }
  select.addEventListener("change", () => choose(select.value));
  start();
  return {choose};
}

if (typeof document !== "undefined") mount();
