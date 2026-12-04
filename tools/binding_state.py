"""Pure seat reduction shared by legacy snapshots and binding-state reads.

Source timestamp cohorts, receipt admission and presence-dependent activity are
independent facts. The binding read exposes these facts without changing the
legacy snapshot's choice of values or representative sample.
"""

FIELDS = ('presence', 'activity', 'needs_input')
PREFIX = 'openrig.seat.'
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_RECORD_BYTES = 4096


def reduce_field(points, name, when, ttl, blocked=False):
    candidates = [point for point in points if point['name'] == name]
    latest = max((int(point['observed_ns']) for point in candidates), default=None)
    cohort = [point for point in candidates if int(point['observed_ns']) == latest]
    age = int(when) - latest if latest is not None else None
    freshness = ('no_sample' if age is None else 'future' if age < 0 else
                 'fresh' if age <= ttl else 'stale')
    reason = ('future_at_receipt' if blocked else 'no_sample' if not cohort else
              'future_at_read' if freshness == 'future' else
              'stale' if freshness == 'stale' else
              'null_value' if any(point['value'] is None for point in cohort) else 'fresh')
    value = 'unknown'
    if reason == 'fresh':
        if name.endswith('.needs_input'):
            value = 'yes' if int(cohort[0]['value']) > 0 else 'no'
        else:
            ones = [point['data']['label'] for point in cohort if point['value'] == '1']
            if len(ones) == 1:
                value = ones[0]
            else:
                reason = 'ambiguous'
    return {'value': value, 'reason': reason, 'support_freshness': freshness,
            'source_ns': str(latest) if latest is not None else None, 'support': cohort}


def reduce_seat(node, points, blocked, bindings, roster, when, ttl):
    """Keep the established snapshot reduction, including blocked sample choice."""
    fields = {field: reduce_field(points, PREFIX + field, when, ttl,
                                  PREFIX + field in blocked) for field in FIELDS}
    presence = fields['presence']['value']
    label = bindings.get(node)
    newest = (max(blocked.values(), key=lambda item: item[0])[1] if blocked else
              max(points, key=lambda point: int(point['observed_ns'])) if points else None)
    return {'node_id': node, 'seat': label,
            'team': roster[label]['team'] if label else 'unmapped',
            'runtime': newest['data'].get('runtime') if newest else None,
            'presence': presence,
            'activity': fields['activity']['value'] if presence == 'running' else 'unknown',
            'needs_input': fields['needs_input']['value'],
            'sample_ns': newest['observed_ns'] if newest else None}
