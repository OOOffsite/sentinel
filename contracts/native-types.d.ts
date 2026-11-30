/** Optional native read projection. Not a delivery/read/acceptance bridge. */
export type NativeState = 'available' | 'partial' | 'unavailable' | 'unsupported';
export type NativeTime = string | null;
export interface NativeDomain { state: NativeState; reason: string; }
export interface NativePayload {
  schema_version: '1.0.0'; config_digest: string; source_version: string;
  source_boot: string | null; observed_ns: string;
  transport: NativeDomain & { truncated: boolean; rows: Array<{
    id: string; from_address: string; to_address: string; recorded_ns: NativeTime;
    delivery_ns: NativeTime; state: 'pending'|'sending'|'delivered'|'failed'|'indeterminate'|'retained'|'retired';
  }> };
  health: NativeDomain & { scope:'rig'; coverage_scope:'source_global'; evaluated_ns:null; source_evaluated_ns:NativeTime; truncated: boolean;
    coverage: Array<{source:string;evaluated_ns:NativeTime;partial:boolean;unavailable:boolean}>;
    rows: Array<{id:string;detector:string;category:string;severity:'info'|'warning'|'critical';status:'active'|'cleared'|'indeterminate';started_ns:NativeTime;last_ns:NativeTime;freshness:'fresh'|'stale'|'unknown'}>;
  };
  missions: NativeDomain & {declared_total:number;indexed_count:number;rows:Array<{
    id:string;authored_status:'active'|'complete'|'planned'|'blocked'|'unknown'|null;
    readiness:'ready'|'not-ready'|'indeterminate'|'unknown'|null;
  }>};
}
export interface NativeSnapshot {
  state: 'waiting'|'fresh'|'stale'; sample_id:number|null;
  received_ns:NativeTime; admission:'current'|'boot_changed'|'clock_regression'|'future_clock'|'unknown_boot'|'retired_boot'|null; payload:NativePayload|null;
}
