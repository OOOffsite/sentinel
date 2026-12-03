import validateSchema from './validator.js';
import {schema, starter} from './contract.js';
export {schema};
export const freshExample = () => structuredClone(starter);
export const pointer = parts => '/' + parts.map(p => String(p).replaceAll('~','~0').replaceAll('/','~1')).join('/');
const forbidden = new Set(['__proto__', 'prototype', 'constructor']);
const controls = /[\p{Cc}\p{Cf}]/u;

export function initialValue(rule) {
  if (Object.hasOwn(rule, 'const')) return rule.const;
  if (rule.oneOf) return initialValue(rule.oneOf[0]);
  if (rule.enum) return rule.enum[0];
  if (rule.type === 'object') return Object.fromEntries(Object.entries(rule.properties).map(([key, child]) => [key, initialValue(child)]));
  if (rule.type === 'array') return Array.from({length: rule.minItems || 0}, () => initialValue(rule.items));
  if (rule.type === 'integer' || rule.type === 'number') return rule.minimum ?? 0;
  if (rule.type === 'boolean') return false;
  return '';
}

export function safeRelative(value) {
  return typeof value === 'string' && value.trim() === value && value.length > 0 &&
    !controls.test(value) && !/[\\:]/.test(value) && !value.startsWith('~') &&
    value.split('/').every(part => part !== '' && part !== '.' && part !== '..');
}
export function safeRepositoryURL(value) {
  if (typeof value !== 'string' || /\s/u.test(value) || controls.test(value) || !value.startsWith('https://')) return false;
  try {
    const url = new URL(value);
    return url.protocol === 'https:' && !!url.hostname && !url.username && !url.password && !url.search && !url.hash && !value.includes('\\');
  } catch {return false;}
}

export function validateManifest(value) {
  const errors = [];
  const add = (path, message, kind='preparation') => errors.push({path, message, kind});
  const seen = new WeakSet();
  function inspect(item, parts=[], depth=0) {
    if (depth > 12) {add(pointer(parts), 'Nested input exceeds the project schema depth.', 'safety'); return;}
    if (!item || typeof item !== 'object') return;
    if (seen.has(item)) {add(pointer(parts), 'Cyclic or shared object input is unsupported.', 'safety'); return;}
    seen.add(item);
    if (!Array.isArray(item) && ![Object.prototype, null].includes(Object.getPrototypeOf(item))) add(pointer(parts), 'Use a plain JSON object.', 'safety');
    for (const key of Object.keys(item)) {
      if (forbidden.has(key)) add(pointer([...parts,key]), 'Unsafe object key is not permitted.', 'safety');
      const descriptor = Object.getOwnPropertyDescriptor(item, key);
      if (!Object.hasOwn(descriptor, 'value')) add(pointer([...parts,key]), 'Object accessors are not JSON values.', 'safety');
      else inspect(descriptor.value, [...parts,key], depth+1);
    }
  }
  inspect(value);
  if (errors.length) return {valid:false, errors};
  if (!validateSchema(value)) {
    for (const error of validateSchema.errors || []) {
      let path = error.instancePath;
      if (error.keyword === 'required') path += pointer([error.params.missingProperty]);
      if (error.keyword === 'additionalProperties') path += pointer([error.params.additionalProperty]);
      add(path || '/', error.message, 'schema');
    }
    return {valid:false, errors};
  }
  for (const key of ['roster','missions','briefs','guidance']) if (!safeRelative(value[key])) add('/'+key, 'Use a relative project path without traversal, empty segments, backslashes or control characters.');
  value.context_dirs.forEach((path, i) => {if (!safeRelative(path)) add(`/context_dirs/${i}`, 'Use a safe relative project directory.');});
  value.source_repositories.forEach((source, i) => {
    if (source.kind === 'snapshot' && !safeRelative(source.path)) add(`/source_repositories/${i}/path`, 'Use a safe relative snapshot path.');
    if (source.kind === 'git' && !safeRepositoryURL(source.url)) add(`/source_repositories/${i}/url`, 'Use an HTTPS repository URL without credentials, query parameters or a fragment.');
  });
  const teamIDs = new Set();
  let pilots = 0;
  value.teams.forEach((team, i) => {
    if (team.id === 'unmapped' || teamIDs.has(team.id)) add(`/teams/${i}/id`, 'Team IDs must be unique; “unmapped” is reserved.');
    teamIDs.add(team.id);
    if (!team.pilot_seats.includes(team.lead)) add(`/teams/${i}/lead`, 'The lead must be one of this team’s pilot seats.');
    pilots += team.pilot_seats.length;
  });
  if (pilots !== value.policy.initial_seats) add('/policy/initial_seats', `Initial seats must equal the ${pilots} declared pilot seats.`);
  if (value.policy.initial_seats > value.policy.max_seats) add('/policy/max_seats', 'Maximum seats must be at least the initial seat count.');
  return {valid:errors.length === 0, errors};
}
