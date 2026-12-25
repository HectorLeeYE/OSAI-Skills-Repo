"""Pydantic data contracts for OSAI Mission Control & Network Topology Dashboard."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class EngagementMeta(BaseModel):
    name: str = "OSAI Engagement"
    mode: Literal["evidence-only", "full", "off"] = "evidence-only"
    exam_start: str | None = None
    duration_hours: float = 24.0
    timezone: str | None = None


class TargetSpec(BaseModel):
    slug: str
    host: str = ""
    role: str = ""
    notes: str = ""
    raw: str = ""


class CredentialEntry(BaseModel):
    id: str
    user: str
    secret: str
    scope: str = ""
    source: str = "targets.txt"


class ObjectiveEntry(BaseModel):
    id: str
    target: str = ""
    label: str
    status: Literal["pending", "in_progress", "completed"] = "pending"
    flag_value: str | None = None
    notes: str = ""
    manual_override: bool = False


class ObjectiveOverridePatch(BaseModel):
    status: Literal["pending", "in_progress", "completed"] | None = None
    flag_value: str | None = None
    notes: str | None = None


class ParsedTargets(BaseModel):
    exists: bool = False
    paths: dict[str, str] = Field(default_factory=dict)
    engagement: EngagementMeta = Field(default_factory=EngagementMeta)
    targets: list[TargetSpec] = Field(default_factory=list)
    credentials: list[CredentialEntry] = Field(default_factory=list)
    objectives: list[ObjectiveEntry] = Field(default_factory=list)
    raw_unparsed: list[str] = Field(default_factory=list)


class PreflightCheckItem(BaseModel):
    key: str
    path: str
    required: bool = True
    exists: bool = False
    writable: bool | None = None
    readable: bool | None = None
    ok: bool = False
    message: str = ""


class PreflightStatus(BaseModel):
    present: bool = False
    ts: str | None = None
    agent: str = "unknown"
    passed: bool = False
    tmux_target: str | None = None
    checks: list[PreflightCheckItem] = Field(default_factory=list)


class KaliInterface(BaseModel):
    name: str
    state: str = "UNKNOWN"
    ipv4: list[str] = Field(default_factory=list)
    kind: str = "other"


class KaliRoute(BaseModel):
    dst: str
    dev: str = ""
    gateway: str = ""


class KaliListener(BaseModel):
    proto: str
    bind_ip: str
    port: int
    pid: int | None = None
    process: str = "unknown"
    role: str = "other"
    state: str = "LISTENING"


class KaliConnection(BaseModel):
    local_ip: str
    local_port: int
    remote_ip: str
    remote_port: int
    pid: int | None = None
    process: str = "unknown"
    role: str = "other"
    state: str = "ESTABLISHED"


class KaliTelemetry(BaseModel):
    status: Literal["online", "stale", "offline"] = "offline"
    age_seconds: float | None = None
    ts: str | None = None
    hostname: str = "kali"
    collector_pid: int | None = None
    uptime_s: int = 0
    agent_mode: str = "auto"
    tmux_target: str | None = None
    tmux_ready: bool = False
    interfaces: list[KaliInterface] = Field(default_factory=list)
    routes: list[KaliRoute] = Field(default_factory=list)
    listeners: list[KaliListener] = Field(default_factory=list)
    established: list[KaliConnection] = Field(default_factory=list)


class ActivityEntry(BaseModel):
    id: str
    ts: str
    target: str
    source: Literal["activity_log", "agent_event", "nudge"]
    title: str
    action: str = ""
    command: str = ""
    status: Literal["SUCCESS", "FAILED", "INFO", "RUNNING"] = "INFO"
    agent: str = ""
    tool: str = ""
    vector: str | None = None
    repeat_count: int = 1
    collapsed_items: list[dict[str, Any]] = Field(default_factory=list)


class WorkingReportStep(BaseModel):
    number: int
    target: str
    title: str
    summary: str
    has_prose: bool = False
    command: str = ""
    output: str = ""
    code_files: list[str] = Field(default_factory=list)
    screenshots: list[str] = Field(default_factory=list)
    flags: list[str] = Field(default_factory=list)
    findings: list[dict[str, str]] = Field(default_factory=list)


class FlagRecord(BaseModel):
    id: str
    time: str = ""
    hostname: str = ""
    ip: str = ""
    flag_name: str = ""
    flag_contents: str
    target: str = ""
    in_working_report: bool = False
    source: Literal["flags.txt", "working_report"] = "flags.txt"


class ReportAgentStatus(BaseModel):
    present: bool = False
    last_pass_ts: str | None = None
    age_seconds: float | None = None
    status: Literal["active", "stale", "missing"] = "missing"
    pass_count: int = 0
    latest_summary: str = ""
    reported_gaps: list[str] = Field(default_factory=list)
    report_md_exists: bool = False
    report_md_size_bytes: int = 0
    report_md_updated_ts: str | None = None
    skeleton_steps_count: int = 0
    prose_steps_count: int = 0


class LintIssue(BaseModel):
    target: str
    file: str
    severity: Literal["error", "warning"]
    code: str
    message: str
    line: int | None = None


class ReportReadinessTarget(BaseModel):
    target: str
    report_file: str | None = None
    step_count: int = 0
    screenshot_count: int = 0
    code_file_count: int = 0
    error_count: int = 0
    warning_count: int = 0
    readiness_pct: int = 100
    issues: list[LintIssue] = Field(default_factory=list)


class EvidenceFile(BaseModel):
    target: str
    rel_path: str
    name: str
    size_bytes: int
    referenced: bool = False


class TargetSummary(BaseModel):
    slug: str
    host: str = ""
    role: str = ""
    notes: str = ""
    phase: Literal["Unscanned", "Recon", "Foothold", "AI Exploit", "Flagged"] = "Unscanned"
    objectives_total: int = 0
    objectives_done: int = 0
    flags: list[str] = Field(default_factory=list)
    confirmed_steps: int = 0
    attempts_total: int = 0
    failed_attempts: int = 0
    report_gaps: int = 0
    cleanup: str = ""


class NudgeRecord(BaseModel):
    id: str
    ts: str
    type: Literal["text_nudge", "interrupt"]
    message: str = ""
    mode: Literal["soft_escape", "hard_sigint"] | None = None
    followup_nudge: str = ""
    tmux_target: str | None = None
    status: Literal["queued", "inbox_only", "delivered", "ack", "failed", "rejected"] = "queued"
    detail: str = ""
    ack_ts: str | None = None


class NudgeRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    target_hint: str | None = None


class InterruptRequest(BaseModel):
    mode: Literal["soft_escape", "hard_sigint"] = "soft_escape"
    followup_nudge: str = Field(default="", max_length=2000)
    confirmed: bool = False


class AgentPulse(BaseModel):
    state: Literal["running", "idle", "possible_loop", "offline"] = "offline"
    agent: str = "none"
    model: str = ""
    current_tool: str = ""
    current_command: str = ""
    target_hint: str = ""
    last_activity_ts: str | None = None
    elapsed_seconds: float | None = None
    loop_alert: str | None = None
    loop_stem: str | None = None
    loop_count: int = 0


class ObserverInsights(BaseModel):
    ts: str | None = None
    provider: str = "deterministic"
    model: str = ""
    strategy_summary: str = ""
    blocker_alert: str | None = None
    suggested_nudge: str = ""
    recommended_next_steps: list[str] = Field(default_factory=list)
    topology_hints: list[dict[str, Any]] = Field(default_factory=list)
    error: str | None = None


class TopologyNode(BaseModel):
    id: str
    label: str
    ip: str = ""
    node_type: str = "linux_server"
    status: Literal["Unscanned", "Enumerated", "User", "Root/Admin", "Flagged", "Attacker"] = "Unscanned"
    role: str = ""
    notes: str = ""
    ports: list[str] = Field(default_factory=list)
    ai_endpoints: list[str] = Field(default_factory=list)
    credentials: list[str] = Field(default_factory=list)
    linked_steps: list[int] = Field(default_factory=list)
    linked_screenshots: list[str] = Field(default_factory=list)
    x: float = 0.0
    y: float = 0.0
    pinned: bool = False
    custom: bool = False
    listeners_count: int = 0
    established_count: int = 0


class TopologyEdge(BaseModel):
    id: str
    source: str
    target: str
    label: str = ""
    kind: Literal["network", "established", "ai_dataflow"] = "network"
    animated: bool = False
    custom: bool = False


class TopologyGraph(BaseModel):
    nodes: list[TopologyNode] = Field(default_factory=list)
    edges: list[TopologyEdge] = Field(default_factory=list)


class TopologyNodeOverride(BaseModel):
    label: str | None = None
    ip: str | None = None
    node_type: str | None = None
    status: Literal["Unscanned", "Enumerated", "User", "Root/Admin", "Flagged", "Attacker"] | None = None
    role: str | None = None
    notes: str | None = None
    ports: list[str] | None = None
    ai_endpoints: list[str] | None = None
    x: float | None = None
    y: float | None = None
    pinned: bool | None = None
    custom: bool | None = None
    deleted: bool | None = None


class TopologyOverrides(BaseModel):
    nodes: dict[str, TopologyNodeOverride] = Field(default_factory=dict)
    custom_edges: list[TopologyEdge] = Field(default_factory=list)
    deleted_edges: list[str] = Field(default_factory=list)


class VectorCoverage(BaseModel):
    vector: str
    status: Literal["untouched", "attempted", "succeeded", "failed"]
    attempts: int = 0
    successes: int = 0


class DashboardSnapshot(BaseModel):
    generated_at: str
    workspace_dir: str
    targets_config: ParsedTargets
    preflight: PreflightStatus
    kali: KaliTelemetry
    agent_pulse: AgentPulse
    target_summaries: list[TargetSummary] = Field(default_factory=list)
    vector_coverage: list[VectorCoverage] = Field(default_factory=list)
    activity_feed: list[ActivityEntry] = Field(default_factory=list)
    confirmed_steps: list[WorkingReportStep] = Field(default_factory=list)
    flags: list[FlagRecord] = Field(default_factory=list)
    report_agent: ReportAgentStatus = Field(default_factory=ReportAgentStatus)
    report_readiness: list[ReportReadinessTarget] = Field(default_factory=list)
    overall_readiness_pct: int = 100
    total_report_gaps: int = 0
    screenshots: list[EvidenceFile] = Field(default_factory=list)
    code_files: list[EvidenceFile] = Field(default_factory=list)
    nudges: list[NudgeRecord] = Field(default_factory=list)
    topology: TopologyGraph = Field(default_factory=TopologyGraph)
    observer: ObserverInsights = Field(default_factory=ObserverInsights)
    handoff_block: str = ""
    kpi: dict[str, Any] = Field(default_factory=dict)
