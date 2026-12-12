// Mirrors docs/api.md (MASTER_PROMPT section 7.1). Filled in from Phase 2 onwards.

export interface Health {
  status: 'ok'
  applink_mode: 'mock' | 'live'
  time: string
}
