/* Passive fleet evidence. This module never fetches, launches, or controls a
 * native session. The receiver owns source qualification and scope admission.
 */
const CURRENT = new Set(['available', 'partial']);
const ADMITTED = new Set(['current', 'boot_changed']);
const STATES = new Set(['waiting', 'available', 'partial', 'unavailable', 'unsupported', 'stale']);
const TOKEN = /^[A-Za-z0-9._:-]{1,256}$/;
const SHA = /^[a-f0-9]{64}$/;
const safeId = value => typeof value === 'string' && TOKEN.test(value) && value !== '.' && value !== '..';
const text = value => value == null || value === '' ? 'Unknown' : String(value).slice(0, 512);
const state = value => STATES.has(value) ? value : 'unavailable';
const rows = value => Array.isArray(value) ? value.slice(0, 256) : [];

function origin(value) {
  if (typeof value !== 'string' || value.length > 2048) return null;
  try {
    const parsed = new URL(value);
    if (parsed.origin !== value || parsed.username || parsed.password || parsed.search || parsed.hash) return null;
    if (parsed.protocol !== 'https:' && !(parsed.protocol === 'http:' && ['127.0.0.1', 'localhost', '[::1]'].includes(parsed.hostname))) return null;
    return value;
  } catch { return null; }
}

function payloadFor(snapshot) {
  const payload = snapshot?.payload;
  return snapshot?.schema_version === 'sentinel.fleet-snapshot/1'
    && payload?.schema_version === 'sentinel.fleet-evidence/1'
    && typeof snapshot.project_id === 'string' && snapshot.project_id === payload.project_id
    && typeof snapshot.namespace === 'string' && snapshot.namespace === payload.namespace
    && typeof snapshot.scope_revision === 'string' && SHA.test(snapshot.scope_revision) && snapshot.scope_revision === payload.scope_revision
    ? payload : null;
}

/** Return one verified handoff URL, or null. `id` is the current graph node ID
 * for a pod/seat and the declared rig ID for a rig. Specs has no entity ID.
 */
export function nativeLink(snapshot, kind, id = null, nowMs = Date.now()) {
  const payload = payloadFor(snapshot);
  if (!payload || snapshot.replay !== false || !CURRENT.has(snapshot.state) || !ADMITTED.has(snapshot.admission)
      || !CURRENT.has(payload.state) || !CURRENT.has(payload.graph?.state)
      || payload.source_version !== '0.7.21' || !safeId(payload.source_boot)
      || !safeId(payload.rig_id)) return null;
  const ttl = snapshot.ttl_seconds;
  if (!Number.isInteger(ttl) || ttl < 5 || ttl > 600 || !Number.isSafeInteger(nowMs) || nowMs < 0
      || typeof payload.observed_ns !== 'string' || !/^(0|[1-9][0-9]{0,19})$/.test(payload.observed_ns)) return null;
  const observed = BigInt(payload.observed_ns), now = BigInt(nowMs) * 1000000n;
  if (observed > 18446744073709551615n || now < observed || now > observed + BigInt(ttl) * 1000000000n) return null;
  const base = origin(payload.native_origin);
  const nodes = payload.graph.nodes;
  if (!base || !Array.isArray(nodes) || nodes.length > 128
      || nodes.some(node => !node || !safeId(node.id) || !['rigNode', 'podGroup'].includes(node.type))
      || new Set(nodes.map(node => node.id)).size !== nodes.length) return null;
  const rig = encodeURIComponent(payload.rig_id);
  if (kind === 'rig') return id === payload.rig_id ? base + '/topology/rig/' + rig : null;
  if (kind === 'specs') return id === null ? base + '/specs' : null;
  const node = nodes.find(candidate => candidate.id === id);
  if (!node) return null;
  if (kind === 'pod' && node.type === 'podGroup' && safeId(node.pod_namespace)
      && nodes.filter(candidate => candidate.type === 'podGroup' && candidate.pod_namespace === node.pod_namespace).length === 1) {
    return base + '/topology/pod/' + rig + '/' + encodeURIComponent(node.pod_namespace);
  }
  if (kind === 'seat' && node.type === 'rigNode' && safeId(node.logical_id)
      && nodes.filter(candidate => candidate.type === 'rigNode' && candidate.logical_id === node.logical_id).length === 1) {
    return base + '/topology/seat/' + rig + '/' + encodeURIComponent(node.logical_id);
  }
  return null;
}

function timestamp(value) {
  if (typeof value !== 'string' || !/^(0|[1-9][0-9]{0,19})$/.test(value)) return 'Unknown';
  try {
    const milliseconds = Number(BigInt(value) / 1000000n);
    return Number.isFinite(milliseconds) ? new Date(milliseconds).toISOString() : 'Unknown';
  } catch { return 'Unknown'; }
}

function build(document, tag, value = null, className = '') {
  const element = document.createElement(tag);
  if (value !== null) element.textContent = text(value);
  if (className) element.className = className;
  return element;
}

function link(document, label, href, qualify = null) {
  if (!href) return build(document, 'span', label);
  const anchor = build(document, 'a', label);
  anchor.setAttribute('href', href);
  anchor.setAttribute('target', '_blank');
  anchor.setAttribute('rel', 'noopener noreferrer');
  anchor.setAttribute('aria-label', label + ' (native OpenRig, opens in a new tab)');
  if (qualify) anchor.addEventListener('click', event => {
    // A paused tab can retain markup beyond the source TTL. Recheck at the
    // handoff itself so old anchors cannot navigate to possibly retired IDs.
    if (qualify() !== href) {
      event.preventDefault();
      anchor.removeAttribute('href');
      anchor.setAttribute('aria-disabled', 'true');
      anchor.setAttribute('title', 'This graph observation is no longer current.');
    }
  });
  return anchor;
}

function section(document, title, status) {
  const outer = build(document, 'section', null, 'panel');
  const heading = build(document, 'div', null, 'head');
  heading.append(build(document, 'h2', title), build(document, 'span', state(status), 'tag'));
  const body = build(document, 'div', null, 'pad');
  outer.append(heading, body);
  return {outer, body};
}

function table(document, caption, headers, data) {
  const wrapper = build(document, 'div');
  wrapper.setAttribute('role', 'region');
  wrapper.setAttribute('aria-label', caption);
  wrapper.setAttribute('tabindex', '0');
  wrapper.style.overflowX = 'auto';
  wrapper.style.maxWidth = '100%';
  const table = build(document, 'table', null, 'small');
  table.style.width = '100%';
  table.style.borderCollapse = 'collapse';
  const title = build(document, 'caption', caption, 'muted');
  title.style.textAlign = 'left';
  title.style.paddingBottom = '8px';
  const head = build(document, 'thead');
  const tr = build(document, 'tr');
  for (const label of headers) {
    const cell = build(document, 'th', label);
    cell.setAttribute('scope', 'col');
    tr.append(cell);
  }
  head.append(tr);
  const body = build(document, 'tbody');
  for (const values of data) {
    const row = build(document, 'tr');
    values.forEach((value, index) => {
      const cell = build(document, index === 0 ? 'th' : 'td');
      if (index === 0) cell.setAttribute('scope', 'row');
      cell.style.textAlign = 'left';
      cell.style.verticalAlign = 'top';
      cell.style.padding = '8px 12px 8px 0';
      cell.style.borderBottom = '1px solid var(--line, #203342)';
      cell.style.overflowWrap = 'anywhere';
      if (value && typeof value === 'object' && value.nodeType) cell.append(value);
      else cell.textContent = text(value);
      row.append(cell);
    });
    body.append(row);
  }
  table.append(title, head, body);
  wrapper.append(table);
  return wrapper;
}

function hierarchy(nodes) {
  const output = [], seen = new Set();
  const ordered = [...nodes].sort((a, b) => text(a.logical_id).localeCompare(text(b.logical_id)) || text(a.id).localeCompare(text(b.id)));
  const byId = new Map(ordered.map(node => [node.id, node]));
  const add = (node, depth = 0) => {
    if (seen.has(node.id)) return;
    seen.add(node.id); output.push({node, depth});
    if (depth < 8) for (const child of ordered) if (child.parent_id === node.id) add(child, depth + 1);
  };
  for (const node of ordered) if (!node.parent_id || !byId.has(node.parent_id)) add(node);
  // Corrupt cycles still have a bounded, non-recursive display; no identity or
  // parent relationship is synthesized from the order used to show these rows.
  for (const node of ordered) add(node);
  return output;
}

function metadata(document, pairs) {
  const list = build(document, 'dl', null, 'coverage-list');
  for (const [label, value] of pairs) list.append(build(document, 'dt', label), build(document, 'dd', value));
  return list;
}

/** Replace the owned mount with one bounded view. Rendering performs no network
 * or native actions; the caller owns refresh cadence and current authorization.
 */
export function renderFleet(element, snapshot, {nowMs = Date.now()} = {}) {
  if (!element?.ownerDocument || typeof element.replaceChildren !== 'function') throw new TypeError('Fleet view requires a DOM mount');
  const document = element.ownerDocument;
  const root = build(document, 'div', null, 'sentinel-fleet-view stack');
  const payload = payloadFor(snapshot);
  const overview = section(document, 'Fleet / native topology', payload ? snapshot.state : 'unavailable');
  overview.body.append(build(document, 'p', 'Rig-scoped observations. A namespace does not establish project-exclusive fleet membership.', 'hint'));
  if (!payload) {
    overview.body.append(build(document, 'p', snapshot?.state === 'waiting' ? 'Waiting for fleet evidence. Activity remains unknown.' : 'Fleet evidence unavailable for this project and namespace.', 'empty'));
    root.append(overview.outer); element.replaceChildren(root); return;
  }
  overview.body.append(metadata(document, [
    ['Rig', payload.rig_name], ['Observation state', snapshot.replay === true ? 'Replay · ' + state(snapshot.state) + ' at receipt' : state(snapshot.state)],
    ['Revision', snapshot.revision], ['Sample time (UTC)', timestamp(payload.observed_ns)],
    ['Receipt time (UTC)', timestamp(snapshot.received_ns)], ['Source version', payload.source_version]
  ]));
  if (snapshot.replay === true) overview.body.append(build(document, 'p', 'Historical replay is qualified at receipt time. Native handoff links are unavailable.', 'unavailable-note'));
  else if (!CURRENT.has(snapshot.state)) overview.body.append(build(document, 'p', 'Retained evidence is not current. Native handoff links are unavailable.', 'unavailable-note'));
  const navigation = build(document, 'nav', null, 'footlinks');
  navigation.setAttribute('aria-label', 'Native OpenRig handoffs');
  for (const [label, kind, id] of [['Open rig', 'rig', payload.rig_id], ['Open specifications', 'specs', null]]) {
    const href = nativeLink(snapshot, kind, id, nowMs);
    if (href) navigation.append(link(document, label, href, () => nativeLink(snapshot, kind, id)));
  }
  overview.body.append(navigation, build(document, 'p', 'Opening native OpenRig is navigation only; it does not execute an action.', 'hint'));
  root.append(overview.outer);

  const graph = payload.graph ?? {};
  const fleet = section(document, 'Pods, seats and context', graph.state);
  fleet.body.append(build(document, 'p', 'Context freshness is a source flag. Context source time and age are unknown.', 'hint'));
  const nodes = Array.isArray(graph.nodes) ? graph.nodes.filter(node => node && typeof node === 'object').slice(0, 128) : [];
  const nodeRows = hierarchy(nodes).map(({node, depth}) => {
    const name = build(document, 'div');
    name.style.paddingLeft = (Math.min(depth, 8) * 12) + 'px';
    const type = node.type === 'podGroup' ? 'Pod' : 'Seat';
    const kind = node.type === 'podGroup' ? 'pod' : 'seat';
    name.append(link(document, text(node.logical_id), nativeLink(snapshot, kind, node.id, nowMs), () => nativeLink(snapshot, kind, node.id)),
      build(document, 'div', type + (node.parent_id ? ' · parent ' + text(node.parent_id) : ''), 'muted'));
    const detail = build(document, 'div');
    detail.append(build(document, 'div', [node.runtime, node.model, node.effort].filter(value => value != null && value !== '').map(text).join(' · ') || 'Unknown'),
      build(document, 'div', 'Spec: ' + text(node.resolved_spec_name) + ' · Profile: ' + text(node.profile), 'muted'));
    const status = build(document, 'div');
    status.append(build(document, 'div', 'Session: ' + text(node.status)),
      build(document, 'div', 'Startup: ' + text(node.startup_status), 'muted'),
      build(document, 'div', 'Restore: ' + text(node.restore_outcome) + ' · Orientation: ' + text(node.oriented), 'muted'),
      build(document, 'div', 'Needs attention: ' + (node.needs_attention === true ? 'yes' : node.needs_attention === false ? 'no' : 'unknown'), 'muted'));
    const context = build(document, 'div');
    const percentage = typeof node.context_used_percentage === 'number' && Number.isFinite(node.context_used_percentage)
      && node.context_used_percentage >= 0 && node.context_used_percentage <= 100 ? node.context_used_percentage + '%' : 'Unknown';
    context.append(build(document, 'div', percentage + ' used · ' + text(node.context_availability)),
      build(document, 'div', 'Fresh flag: ' + (node.context_fresh === true ? 'yes' : node.context_fresh === false ? 'no' : 'unknown') + ' · source age unknown', 'muted'),
      build(document, 'div', 'Input: ' + text(node.context_total_input_tokens) + ' · Output: ' + text(node.context_total_output_tokens), 'muted'));
    return [name, node.role, detail, status, context];
  });
  if (nodeRows.length) fleet.body.append(table(document, 'Rig hierarchy and sampled context', ['Pod / seat', 'Role', 'Runtime / specification', 'Source status', 'Context'], nodeRows));
  else fleet.body.append(build(document, 'p', 'No fleet nodes in this observation.', 'empty'));
  const edges = Array.isArray(graph.edges) ? graph.edges.filter(edge => edge && typeof edge === 'object').slice(0, 512) : [];
  const known = new Map(nodes.map(node => [node.id, node.logical_id]));
  const declared = edges.filter(edge => known.has(edge.source) && known.has(edge.target));
  const topology = build(document, 'details');
  topology.append(build(document, 'summary', 'Declared topology · ' + declared.length + ' retained edges'));
  topology.append(build(document, 'p', 'These edges are declared rig topology. They do not establish message traffic or accepted custody.', 'hint'));
  if (declared.length) topology.append(table(document, 'Declared rig relationships', ['Source', 'Target', 'Kind'], declared.map(edge => [known.get(edge.source), known.get(edge.target), edge.kind])));
  fleet.body.append(topology);
  root.append(fleet.outer);

  const catalogStates = [state(payload.skills?.state), state(payload.plugins?.state)];
  const catalogState = catalogStates.every(value => value === 'available') ? 'available'
    : catalogStates.some(value => CURRENT.has(value)) ? 'partial'
    : catalogStates.every(value => value === 'unsupported') ? 'unsupported' : 'unavailable';
  const resources = section(document, 'Approved resources', catalogState);
  resources.body.append(build(document, 'p', 'Catalog discovery does not establish seat installation, application or use. Only explicitly approved resource IDs appear.', 'hint'));
  resources.body.append(build(document, 'h3', 'Skills · ' + state(payload.skills?.state)));
  const skills = rows(payload.skills?.rows).filter(row => row && typeof row === 'object');
  if (skills.length) resources.body.append(table(document, 'Approved skill catalog', ['Name', 'ID', 'Source', 'File count'], skills.map(row => [row.name, row.id, row.source, row.file_count])));
  else resources.body.append(build(document, 'p', 'No approved skill metadata received.', 'empty'));
  resources.body.append(build(document, 'p', 'Missing approved skills: ' + (rows(payload.skills?.missing_ids).map(text).join(', ') || 'none reported'), 'hint'));
  resources.body.append(build(document, 'h3', 'Plugins · ' + state(payload.plugins?.state)));
  const plugins = rows(payload.plugins?.rows).filter(row => row && typeof row === 'object');
  if (plugins.length) resources.body.append(table(document, 'Approved plugin catalog', ['Name', 'ID / version', 'Source / runtimes', 'Skills', 'Manifest modified (UTC)'], plugins.map(row => [row.name,
    text(row.id) + ' · ' + text(row.version), text(row.source) + ' · ' + rows(row.runtimes).map(text).join(', '), row.skill_count, timestamp(row.manifest_mtime_ns)])));
  else resources.body.append(build(document, 'p', 'No approved plugin metadata received.', 'empty'));
  resources.body.append(build(document, 'p', 'Missing approved plugins: ' + (rows(payload.plugins?.missing_ids).map(text).join(', ') || 'none reported'), 'hint'),
    build(document, 'p', 'Manifest modification time is filesystem metadata, not evidence of plugin loading or use.', 'hint'));
  root.append(resources.outer);
  element.replaceChildren(root);
}
