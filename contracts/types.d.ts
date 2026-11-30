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
