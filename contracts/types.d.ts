/** Observation contract 1.1.0; source IDs and nanoseconds remain decimal strings. */
export type DecimalString = string;
export type Team = string; // validated project slug
export interface RosterSeat {seat:string;team:Team;runtime:Runtime}
export type Activity = 'working'|'idle'|'needs-input'|'unknown';
export type Presence = 'running'|'exited'|'stopped'|'detached'|'unknown';
export type Runtime = 'claude-code'|'codex'|'pi'|'omp'|'terminal'|'stub';
export interface ModuleConfig {version:'1.1.0';project_id:string;title:string;roster:RosterSeat[];namespace:string;ttl_seconds:number;bindings:Record<string,string>}
export interface SeatObservation {node_id:string;seat:string|null;team:Team|'unmapped';runtime:Runtime|null;presence:Presence;activity:Activity;needs_input:'yes'|'no'|'unknown';sample_ns:DecimalString}
export interface Observation {kind:'metric'|'log';namespace:string;instance:string;observed_ns:DecimalString;name:string;value:DecimalString|null;data:Record<string,string>}
export interface JournalRow extends Observation {seq:number;received_ns:DecimalString}
export interface History {rows:JournalRow[];next_cursor:number;has_more:boolean}
export interface Snapshot {cursor:number;high_watermark:number;as_of_ns:DecimalString;mode:'observed'|'replay';history_completeness:'unknown';ttl_seconds:number;seats:SeatObservation[];recent:(Observation & {seq:number})[];communication_available:false}

/** Fixed POST error classification; see intake-error.schema.json. */
export type IntakeErrorCode =
  | 'batch_limit' | 'instance_changed' | 'invalid_batch' | 'invalid_envelope'
  | 'invalid_length' | 'journal_unavailable' | 'malformed_json'
  | 'native_config_changed' | 'native_payload_invalid' | 'request_forbidden'
  | 'source_mismatch' | 'unsupported_media' | 'unsupported_record'
  | 'unsupported_scope' | 'unsupported_signal';
export type IntakeErrorStage = 'commit' | 'guard' | 'headers' | 'parse' | 'route' | 'validate';
export type IntakeErrorStatus = 400 | 403 | 404 | 413 | 415 | 503;
export interface IntakeError {
  error: string;
  code: IntakeErrorCode;
  stage: IntakeErrorStage;
  status: IntakeErrorStatus;
  retryable: boolean;
}

/** Canonical uint64 decimal text (0..18446744073709551615); validate at the read boundary. */
export type Uint64DecimalString = string;
/** Opaque receiver incarnation; validate /^[A-Za-z0-9._:-]{1,256}$/ at the read boundary. */
export type ReceiverEpoch = string;
/** One counted request outcome. These 17 tuples are the complete fixed vocabulary. */
export type IntakeOutcome = {
  /** Integer 1..9007199254740991; the maximum is a saturated lower bound. */
  count: number;
  /** Latest counted occurrence's wall-clock time; may regress. */
  last_ns: Uint64DecimalString;
} & (
  | {code:'batch_limit';stage:'validate';status:400;retryable:false}
  | {code:'instance_changed';stage:'commit';status:400;retryable:false}
  | {code:'invalid_batch';stage:'validate';status:400;retryable:false}
  | {code:'invalid_envelope';stage:'validate';status:400;retryable:false}
  | {code:'invalid_length';stage:'headers';status:413;retryable:false}
  | {code:'journal_unavailable';stage:'commit';status:503;retryable:true}
  | {code:'malformed_json';stage:'parse';status:400;retryable:false}
  | {code:'native_config_changed';stage:'commit';status:400;retryable:false}
  | {code:'native_payload_invalid';stage:'validate';status:400;retryable:false}
  | {code:'no_record';stage:'validate';status:200;retryable:false}
  | {code:'records_received';stage:'commit';status:200;retryable:false}
  | {code:'request_forbidden';stage:'guard';status:403;retryable:false}
  | {code:'source_mismatch';stage:'validate';status:400;retryable:false}
  | {code:'unsupported_media';stage:'headers';status:415;retryable:false}
  | {code:'unsupported_record';stage:'validate';status:400;retryable:false}
  | {code:'unsupported_scope';stage:'validate';status:400;retryable:false}
  | {code:'unsupported_signal';stage:'route';status:404;retryable:false}
);
/** Current process-lifetime POST request counts, not telemetry or historical replay. */
export interface IntakeProjection {
  schema_version: '1.0.0';
  epoch: ReceiverEpoch;
  since_ns: Uint64DecimalString;
  /** Initially empty; at most 17 unique outcome rows, ordered by code/stage/status. */
  outcomes: IntakeOutcome[];
}

/** JSON data of an SSE snapshot notification, not a snapshot or replay guarantee. */
export interface StreamEvent {
  schema_version: '1.0.0';
  /** Opaque receiver-incarnation token, independent of the source boot. */
  epoch: ReceiverEpoch;
  /** Nonnegative integer: latest committed legacy cursor. */
  observation_cursor: number;
  /** Highest inserted native sample ID, not necessarily the latest admitted sample. */
  native_sample_id: number | null;
}

/** Optional source configuration is separate from the legacy module configuration. */
export interface GithubBuildBinding {
  project_id:string; repository_id:string; owner:string; repository:string; commit_sha:string;
  workflow_id:string; workflow_path:string; event:'push'|'workflow_dispatch'; run_id:string; required_jobs:string[];
}
export type GithubBuildConfiguration = {schema_version:'1.0.0';enabled:false} |
  ({schema_version:'1.0.0';enabled:true} & GithubBuildBinding);
export type GithubJobStatus = 'queued'|'in_progress'|'completed'|'waiting'|'requested'|'pending';
export type GithubConclusion = 'success'|'failure'|'neutral'|'cancelled'|'skipped'|'timed_out'|'action_required'|'stale';
export interface GithubBuildEvidence {
  schema_version:'1.0.0'; provider:'github-actions'; config_digest:string;
  state:'disabled'|'available'|'partial'|'unavailable';
  reason:'disabled'|'complete'|'missing_jobs'|'ambiguous_jobs'|'truncated'|'source_changed'|'source_invalid'|
    'source_unavailable'|'binding_mismatch'|'access_denied'|'not_found'|'rate_limited'|'redirect_rejected'|
    'response_too_large'|'timeout'|'unsupported_state'|'request_refused';
  outcome:GithubConclusion|'pending'|'unknown'; retry_after_seconds:number|null;
  collection_start_ns:Uint64DecimalString; collection_end_ns:Uint64DecimalString;
  binding:GithubBuildBinding|null;
  run:{id:string;attempt:number;status:GithubJobStatus;conclusion:GithubConclusion|null;created_at:string;updated_at:string}|null;
  jobs:Array<{id:string;name:string;status:GithubJobStatus;conclusion:GithubConclusion|null;started_at:string|null;completed_at:string|null}>;
  coverage:{complete:boolean;truncated:boolean;jobs_seen:number;pages:number;missing:string[];ambiguous:string[]};
}
export interface DesktopEvidence {
  schema:'sentinel.desktop-evidence/1';project_id:string;host_id:string;epoch_id:string;policy_sha256:string;
  adapter_read_ns:Uint64DecimalString;state:'waiting'|'observed'|'stale'|'unknown'|'unavailable';
  reason:null|'source_unavailable'|'source_size_or_type'|'source_changed_during_read'|'source_directory_changed'|
    'invalid_source_contract'|'duplicate_json_key'|'source_binding_changed'|'source_integrity_failure'|'duplicate_thread';
  source_sha256:string|null;source:'codex.wait_threads';ttl_seconds:number;
  threads:Array<{thread_id:string;turn_id:string;reported_turn_status:'inProgress'|'completed'|'failed'|'interrupted';
    turn_started_at:number|null;turn_completed_at:number|null;collector_observed_ns:Uint64DecimalString|null;
    timestamp_precision:'unknown'|'one_second'|'nanosecond';collector_age_ns:Uint64DecimalString|null;
    freshness:'fresh'|'stale'|'unknown'|'future'}>;
  coverage:{basis:'explicit_parent_successor_binding';configured:number;observed:number;history_completeness:'unknown'};
  claims:{task_execution:'unverified';worker_process_liveness:'unknown';automatic_wake:'unverified';independent_task_acceptance:'unverified'};
}
export interface EvidenceSourcesConfiguration {
  schema_version:'1.0.0';project_id:string;
  sources:{
    github?:{interval_seconds:number;ttl_seconds:number;config:{schema_version:'1.0.0';enabled:true}&GithubBuildBinding};
    desktop?:{interval_seconds:number;ttl_seconds:number;config:{project_id:string;host_id:string;epoch_id:string;
      policy_sha256:string;thread_ids:string[];snapshot_path:string}};
  };
}
export interface EvidenceSourceView<T> {
  binding_epoch:string;config_digest:string;selection_revision:number;revision:number|null;
  received_ns:Uint64DecimalString|null;observed_ns:Uint64DecimalString|null;ttl_seconds:number;
  state:'waiting'|'current'|'stale'|'unknown';admission:null|'current'|'future_clock'|'clock_regression';
  error:null|'source_unavailable'|'source_invalid';payload:T|null;
}
/** at/cursor are evidence revisions, never legacy observation cursors. */
export interface EvidenceV3 {
  schema_version:'3.0.0';project_id:string;cursor:number;high_watermark:number;as_of_ns:Uint64DecimalString;
  mode:'current'|'replay';sources:{github:EvidenceSourceView<GithubBuildEvidence>|null;desktop:EvidenceSourceView<DesktopEvidence>|null};
}
export interface EvidenceStreamEvent {
  schema_version:'3.0.0';epoch:ReceiverEpoch;observation_cursor:number;native_sample_id:number|null;evidence_revision:number;
}
export interface CoverageDomain<T extends 'github'|'desktop'> {
  id:T;state:'disabled'|'waiting'|'current'|'partial'|'stale'|'unknown'|'unavailable';
  reason_code:null|'not_configured'|'awaiting_sample'|'stale'|'partial_coverage'|'future_clock'|'clock_regression'|'source_invalid'|'source_unavailable';
  revision:number|null;last_observed_ns:Uint64DecimalString|null;last_received_ns:Uint64DecimalString|null;
}
/** Counts have separate scopes; no ownership or liveness join is implied. */
export interface CoverageV3 {
  schema_version:'1.0.0';receiver_epoch:ReceiverEpoch;module_version:string;project_id:string;namespace:string;
  captured_ns:Uint64DecimalString;ttl_seconds:number;configured_roster_count:number;configured_binding_count:number;
  retained_observation_count:number;observed_identity_count:number;bound_observed_identity_count:number;
  observation_cursor:number;native_sample_id:number|null;last_received_ns:Uint64DecimalString|null;evidence_revision:number;
  domains:[CoverageDomain<'github'>,CoverageDomain<'desktop'>];
}
