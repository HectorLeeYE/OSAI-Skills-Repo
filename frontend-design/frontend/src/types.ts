export type ObserverMode =
  | "deterministic"
  | "openai_compat"
  | "cli_runner"
  | "antigravity";

export interface PublicSettings {
  poll_interval_seconds: number;
  idle_threshold_minutes: number;
  loop_threshold_count: number;
  observer_mode: ObserverMode;
  observer_base_url: string;
  observer_has_api_key: boolean;
  observer_model: string;
  observer_cli_cmd: string;
  observer_cli_readonly?: boolean;
  observer_auto_analyze: boolean;
  observer_debounce_seconds: number;
}

export interface EngagementMeta {
  name: string;
  mode?: "evidence-only" | "full" | "off";
  exam_start: string | null;
  duration_hours: number;
  timezone?: string | null;
}

export interface TargetSpec {
  slug: string;
  host: string;
  role: string;
  notes: string;
  raw: string;
}

export interface CredentialEntry {
  id: string;
  user: string;
  secret: string;
  scope: string;
  source: string;
}

export interface ObjectiveEntry {
  id: string;
  target: string;
  label: string;
  status: "pending" | "in_progress" | "completed";
  flag_value: string | null;
  notes?: string;
  manual_override?: boolean;
}

export interface ParsedTargets {
  exists: boolean;
  paths: Record<string, string>;
  engagement: EngagementMeta;
  targets: TargetSpec[];
  credentials: CredentialEntry[];
  objectives: ObjectiveEntry[];
  raw_unparsed: string[];
}

export interface PreflightCheckItem {
  key: string;
  path: string;
  required: boolean;
  exists: boolean;
  writable?: boolean | null;
  readable?: boolean | null;
  ok: boolean;
  message: string;
}

export interface PreflightStatus {
  present: boolean;
  ts: string | null;
  agent: string;
  passed: boolean;
  tmux_target: string | null;
  checks: PreflightCheckItem[];
}

export interface KaliInterface {
  name: string;
  state: string;
  ipv4: string[];
  kind: string;
}

export interface KaliRoute {
  dst: string;
  dev: string;
  gateway: string;
}

export interface KaliListener {
  proto: string;
  bind_ip: string;
  port: number;
  pid: number | null;
  process: string;
  role: string;
  state: string;
}

export interface KaliConnection {
  local_ip: string;
  local_port: number;
  remote_ip: string;
  remote_port: number;
  pid: number | null;
  process: string;
  role: string;
  state: string;
}

export interface KaliTelemetry {
  status: "online" | "stale" | "offline";
  age_seconds: number | null;
  ts: string | null;
  hostname: string;
  collector_pid: number | null;
  uptime_s: number;
  agent_mode: string;
  tmux_target: string | null;
  tmux_ready: boolean;
  interfaces: KaliInterface[];
  routes: KaliRoute[];
  listeners: KaliListener[];
  established: KaliConnection[];
}

export interface ActivityEntry {
  id: string;
  ts: string;
  target: string;
  source: "activity_log" | "agent_event" | "nudge";
  title: string;
  action: string;
  command: string;
  status: "SUCCESS" | "FAILED" | "INFO" | "RUNNING";
  agent: string;
  tool: string;
  vector: string | null;
  repeat_count: number;
  collapsed_items: Array<{
    ts: string;
    title: string;
    command: string;
    action: string;
  }>;
}

export interface WorkingReportStep {
  number: number;
  target: string;
  title: string;
  summary: string;
  has_prose?: boolean;
  command: string;
  output: string;
  code_files: string[];
  screenshots: string[];
  flags: string[];
  findings: Array<{ text: string }>;
}

export interface FlagRecord {
  id: string;
  time: string;
  hostname: string;
  ip: string;
  flag_name: string;
  flag_contents: string;
  target: string;
  in_working_report: boolean;
  source: "flags.txt" | "working_report";
}

export interface ReportAgentStatus {
  present: boolean;
  last_pass_ts: string | null;
  age_seconds: number | null;
  status: "active" | "stale" | "missing";
  pass_count: number;
  latest_summary: string;
  reported_gaps: string[];
  report_md_exists: boolean;
  report_md_size_bytes: number;
  report_md_updated_ts: string | null;
  skeleton_steps_count: number;
  prose_steps_count: number;
}

export interface LintIssue {
  target: string;
  file: string;
  severity: "error" | "warning";
  code: string;
  message: string;
  line: number | null;
}

export interface ReportReadinessTarget {
  target: string;
  report_file: string | null;
  step_count: number;
  screenshot_count: number;
  code_file_count: number;
  error_count: number;
  warning_count: number;
  readiness_pct: number;
  issues: LintIssue[];
}

export interface EvidenceFile {
  target: string;
  rel_path: string;
  name: string;
  size_bytes: number;
  referenced: boolean;
}

export interface TargetSummary {
  slug: string;
  host: string;
  role: string;
  notes: string;
  phase: "Unscanned" | "Recon" | "Foothold" | "AI Exploit" | "Flagged";
  objectives_total: number;
  objectives_done: number;
  flags: string[];
  confirmed_steps: number;
  attempts_total: number;
  failed_attempts: number;
  report_gaps: number;
  cleanup?: string;
}

export interface NudgeRecord {
  id: string;
  ts: string;
  type: "text_nudge" | "interrupt";
  message: string;
  mode: "soft_escape" | "hard_sigint" | null;
  followup_nudge: string;
  tmux_target: string | null;
  status: "queued" | "inbox_only" | "delivered" | "ack" | "failed" | "rejected";
  detail: string;
  ack_ts: string | null;
}

export interface AgentPulse {
  state: "running" | "idle" | "possible_loop" | "offline";
  agent: string;
  model: string;
  current_tool: string;
  current_command: string;
  target_hint: string;
  last_activity_ts: string | null;
  elapsed_seconds: number | null;
  loop_alert: string | null;
  loop_stem: string | null;
  loop_count: number;
}

export interface ObserverInsights {
  ts: string | null;
  provider: string;
  model: string;
  strategy_summary: string;
  blocker_alert: string | null;
  suggested_nudge: string;
  recommended_next_steps: string[];
  topology_hints: Array<Record<string, unknown>>;
  error: string | null;
}

export type TopologyNodeStatus =
  | "Unscanned"
  | "Enumerated"
  | "User"
  | "Root/Admin"
  | "Flagged"
  | "Attacker";

export interface TopologyNodeData {
  id: string;
  label: string;
  ip: string;
  node_type: string;
  status: TopologyNodeStatus;
  role: string;
  notes: string;
  ports: string[];
  ai_endpoints: string[];
  credentials: string[];
  linked_steps: number[];
  linked_screenshots: string[];
  x: number;
  y: number;
  pinned: boolean;
  custom: boolean;
  listeners_count: number;
  established_count: number;
}

export interface TopologyEdgeData {
  id: string;
  source: string;
  target: string;
  label: string;
  kind: "network" | "established" | "ai_dataflow";
  animated: boolean;
  custom: boolean;
}

export interface TopologyGraph {
  nodes: TopologyNodeData[];
  edges: TopologyEdgeData[];
}

export interface VectorCoverage {
  vector: string;
  status: "untouched" | "attempted" | "succeeded" | "failed";
  attempts: number;
  successes: number;
}

export interface DashboardSnapshot {
  generated_at: string;
  workspace_dir: string;
  targets_config: ParsedTargets;
  preflight: PreflightStatus;
  kali: KaliTelemetry;
  agent_pulse: AgentPulse;
  target_summaries: TargetSummary[];
  vector_coverage: VectorCoverage[];
  activity_feed: ActivityEntry[];
  confirmed_steps: WorkingReportStep[];
  flags: FlagRecord[];
  report_agent: ReportAgentStatus;
  report_readiness: ReportReadinessTarget[];
  overall_readiness_pct: number;
  total_report_gaps: number;
  screenshots: EvidenceFile[];
  code_files: EvidenceFile[];
  nudges: NudgeRecord[];
  topology: TopologyGraph;
  observer: ObserverInsights;
  handoff_block: string;
  kpi: {
    targets_total: number;
    targets_flagged: number;
    objectives_total: number;
    objectives_done: number;
    flags_captured?: number;
    confirmed_steps: number;
    failed_retries: number;
    listeners_count: number;
    established_count: number;
    screenshots_count: number;
    code_files_count: number;
  };
}
