import { useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardCheck,
  Code2,
  Copy,
  FileCheck2,
  FileWarning,
  Flag,
  Image,
  KeyRound,
  Layers,
  Search,
  Server,
  ShieldAlert,
  Terminal,
  XCircle,
} from "lucide-react";
import { screenshotUrl } from "../api";
import type { DashboardSnapshot, WorkingReportStep } from "../types";
import { AgentPulseStrip } from "./AgentPulseStrip";

interface MissionControlViewProps {
  snapshot: DashboardSnapshot;
  nudgeDraft: string;
  onNudgeDraftChange: (val: string) => void;
  onSendNudge: () => Promise<void>;
  sendingNudge: boolean;
  onResendNudge: (nudgeId: string) => void;
  onOpenInterruptModal: () => void;
  onOpenCredentialsModal: () => void;
  onOpenReadinessDrawer: () => void;
  onOpenLightbox: (relPath: string, caption: string) => void;
  onOpenCodeViewer: (relPath: string) => void;
  onCopyText: (text: string, label: string) => void;
}

const PHASE_BADGE: Record<string, string> = {
  Flagged: "badge badge-sm badge-success",
  "AI Exploit": "badge badge-sm badge-info",
  Foothold: "badge badge-sm badge-warning",
  Recon: "badge badge-sm badge-ghost",
  Unscanned: "badge badge-sm badge-ghost",
};

export function MissionControlView({
  snapshot,
  nudgeDraft,
  onNudgeDraftChange,
  onSendNudge,
  sendingNudge,
  onResendNudge,
  onOpenInterruptModal,
  onOpenCredentialsModal,
  onOpenReadinessDrawer,
  onOpenLightbox,
  onOpenCodeViewer,
  onCopyText,
}: MissionControlViewProps) {
  const [selectedTarget, setSelectedTarget] = useState<string>("all");
  const [selectedVector, setSelectedVector] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [searchQuery, setSearchQuery] = useState<string>("");

  const effectiveTarget = useMemo(() => {
    if (selectedTarget === "all") return "all";
    return snapshot.target_summaries.some((t) => t.slug === selectedTarget)
      ? selectedTarget
      : "all";
  }, [selectedTarget, snapshot.target_summaries]);

  useEffect(() => {
    if (selectedTarget !== effectiveTarget) {
      setSelectedTarget(effectiveTarget);
    }
  }, [selectedTarget, effectiveTarget]);

  const filteredActivity = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return snapshot.activity_feed.filter((entry) => {
      if (
        effectiveTarget !== "all" &&
        entry.target !== effectiveTarget &&
        entry.source !== "nudge"
      ) {
        return false;
      }
      if (selectedVector && entry.vector !== selectedVector) {
        return false;
      }
      if (statusFilter && entry.status !== statusFilter) {
        return false;
      }
      if (q) {
        const hay = `${entry.title} ${entry.action} ${entry.command} ${entry.target} ${entry.vector ?? ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [snapshot.activity_feed, effectiveTarget, selectedVector, statusFilter, searchQuery]);

  const filteredSteps = useMemo(() => {
    return snapshot.confirmed_steps.filter((st) =>
      effectiveTarget === "all" ? true : st.target === effectiveTarget
    );
  }, [snapshot.confirmed_steps, effectiveTarget]);

  const credsAndObjsCount =
    snapshot.flags.length +
    snapshot.targets_config.credentials.length +
    snapshot.targets_config.objectives.length;

  return (
    <div className="flex flex-col gap-4">
      {/* 1. Signature Agent Pulse + Blocker + Nudge Strip */}
      <AgentPulseStrip
        snapshot={snapshot}
        nudgeDraft={nudgeDraft}
        onNudgeDraftChange={onNudgeDraftChange}
        onSendNudge={onSendNudge}
        sendingNudge={sendingNudge}
        onResendNudge={onResendNudge}
        onOpenInterruptModal={onOpenInterruptModal}
        onCopyText={onCopyText}
      />

      {/* 2. KPI Summary Band (standalone stats component, never nested inside a card) */}
      <div className="stats stats-vertical sm:stats-horizontal bg-base-200 border border-base-300 w-full">
        <div className="stat py-3 px-4">
          <div className="stat-figure text-base-content/50">
            <Server className="size-5" aria-hidden="true" />
          </div>
          <div className="stat-title text-xs">Targets Scoped</div>
          <div className="stat-value text-2xl font-mono tabular-nums">
            {snapshot.kpi.targets_flagged}/{snapshot.kpi.targets_total}
          </div>
          <div className="stat-desc font-mono text-xs">flagged / total</div>
        </div>

        <div className="stat py-3 px-4">
          <div className="stat-figure text-base-content/50">
            <Flag className="size-5" aria-hidden="true" />
          </div>
          <div className="stat-title text-xs">Objectives &amp; Flags</div>
          <div className="stat-value text-2xl font-mono tabular-nums">
            {snapshot.kpi.objectives_done}/{snapshot.kpi.objectives_total}
          </div>
          <div className="stat-desc font-mono text-xs">
            {snapshot.flags.length} flag{snapshot.flags.length === 1 ? "" : "s"} captured (flags.txt)
          </div>
        </div>

        <div className="stat py-3 px-4">
          <div className="stat-figure text-base-content/50">
            <ClipboardCheck className="size-5" aria-hidden="true" />
          </div>
          <div className="stat-title text-xs">Confirmed Steps</div>
          <div className="stat-value text-2xl font-mono tabular-nums">
            {snapshot.kpi.confirmed_steps}
          </div>
          <div className="stat-desc font-mono text-xs">
            {snapshot.kpi.screenshots_count} shots · {snapshot.kpi.code_files_count} scripts
          </div>
        </div>

        <div className="stat py-3 px-4">
          <div className="stat-figure text-base-content/50">
            <ShieldAlert className="size-5" aria-hidden="true" />
          </div>
          <div className="stat-title text-xs">Failed Retries</div>
          <div className="stat-value text-2xl font-mono tabular-nums">
            {snapshot.kpi.failed_retries}
          </div>
          <div className="stat-desc font-mono text-xs">
            {snapshot.kpi.listeners_count} Kali listeners · {snapshot.kpi.established_count} live
          </div>
        </div>
      </div>

      {/* 3. Targets, Objectives & Folded Report Readiness Band */}
      <section aria-label="Targets and Report Readiness" className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Filter by target">
            <button
              type="button"
              onClick={() => setSelectedTarget("all")}
              className={
                effectiveTarget === "all"
                  ? "btn btn-xs sm:btn-sm btn-neutral"
                  : "btn btn-xs sm:btn-sm btn-ghost"
              }
            >
              All Targets ({snapshot.target_summaries.length})
            </button>
            {snapshot.target_summaries.map((t) => (
              <button
                key={t.slug}
                type="button"
                onClick={() => setSelectedTarget(t.slug)}
                className={
                  effectiveTarget === t.slug
                    ? "btn btn-xs sm:btn-sm btn-neutral font-mono"
                    : "btn btn-xs sm:btn-sm btn-ghost font-mono"
                }
              >
                {t.slug}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {snapshot.handoff_block && (
              <button
                type="button"
                onClick={() => onCopyText(snapshot.handoff_block, "Handoff block")}
                className="btn btn-sm btn-ghost gap-1.5 font-mono"
                title="Copy structured compaction/handoff state block"
              >
                <Copy className="size-3.5" aria-hidden="true" />
                <span>Copy Handoff</span>
              </button>
            )}

            <button
              type="button"
              onClick={onOpenCredentialsModal}
              className="btn btn-sm btn-outline gap-1.5"
            >
              <KeyRound className="size-3.5" aria-hidden="true" />
              <span>Flags, Creds &amp; Objectives</span>
              <span className="badge badge-sm font-mono tabular-nums">
                {credsAndObjsCount}
              </span>
            </button>

            <button
              type="button"
              onClick={onOpenReadinessDrawer}
              className={
                snapshot.total_report_gaps === 0
                  ? "btn btn-sm btn-success btn-soft gap-1.5"
                  : "btn btn-sm btn-warning btn-soft gap-1.5"
              }
            >
              {snapshot.total_report_gaps === 0 ? (
                <FileCheck2 className="size-3.5" aria-hidden="true" />
              ) : (
                <FileWarning className="size-3.5" aria-hidden="true" />
              )}
              <span className="font-mono tabular-nums">
                Report Readiness: {snapshot.overall_readiness_pct}%
              </span>
              {snapshot.total_report_gaps > 0 && (
                <span className="badge badge-sm badge-warning font-mono tabular-nums">
                  {snapshot.total_report_gaps} gaps
                </span>
              )}
            </button>
          </div>
        </div>

        {snapshot.target_summaries.length === 0 ? (
          <div className="bg-base-200 border border-base-300 rounded-box p-4 text-sm text-base-content/75 flex items-center gap-3">
            <Server className="size-5 text-base-content/50 shrink-0" aria-hidden="true" />
            <div>
              <p className="font-medium text-base-content">No targets loaded yet</p>
              <p className="text-xs font-mono">
                Drop a targets.txt file into {snapshot.workspace_dir} to seed targets, credentials, and objectives automatically.
              </p>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
            {snapshot.target_summaries.map((t) => {
              const rawPct =
                t.objectives_total > 0
                  ? Math.round((t.objectives_done / t.objectives_total) * 100)
                  : t.flags.length > 0
                    ? 100
                    : 0;
              const objPct = Math.min(100, Math.max(0, rawPct));
              const isSelected = effectiveTarget === t.slug;
              const phaseBadgeClass = PHASE_BADGE[t.phase] || "badge badge-sm badge-ghost";
              return (
                <article
                  key={t.slug}
                  className="card card-sm bg-base-200 border border-base-300"
                >
                  <div className="card-body gap-2">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <h2 className="card-title text-sm font-mono truncate">
                            {t.slug}
                          </h2>
                          <span className={phaseBadgeClass}>
                            {t.phase}
                          </span>
                          {isSelected && (
                            <span className="badge badge-xs badge-info font-mono">
                              scoped
                            </span>
                          )}
                        </div>
                        <p className="text-xs font-mono text-base-content/70 truncate">
                          {t.host || "host unspecified"}
                          {t.role ? ` · ${t.role}` : ""}
                        </p>
                      </div>

                      {t.report_gaps > 0 ? (
                        <button
                          type="button"
                          onClick={onOpenReadinessDrawer}
                          className="badge badge-sm badge-warning gap-1 cursor-pointer shrink-0 font-mono"
                          aria-label={`${t.report_gaps} report compliance gaps on ${t.slug}`}
                        >
                          <AlertTriangle className="size-3" aria-hidden="true" />
                          <span>{t.report_gaps}</span>
                        </button>
                      ) : (
                        <span className="badge badge-sm badge-ghost gap-1 shrink-0 font-mono">
                          <CheckCircle2 className="size-3 text-success" aria-hidden="true" />
                          <span>OK</span>
                        </span>
                      )}
                    </div>

                    <div className="flex flex-col gap-1">
                      <div className="flex items-center justify-between text-xs font-mono tabular-nums text-base-content/75">
                        <span>
                          Objectives: {t.objectives_done}/{t.objectives_total}
                        </span>
                        <span>
                          {t.confirmed_steps} steps · {t.failed_attempts} fail
                        </span>
                      </div>
                      <progress
                        className="progress w-full"
                        value={objPct}
                        max={100}
                        aria-label={`${t.slug} objective completion ${objPct}%`}
                      />
                    </div>

                    {t.cleanup && (
                      <div className="text-xs font-mono text-base-content/65 truncate">
                        Cleanup: {t.cleanup}
                      </div>
                    )}

                    {t.flags.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {t.flags.map((flag) => (
                          <button
                            key={flag}
                            type="button"
                            onClick={() => onCopyText(flag, "Flag")}
                            className="badge badge-sm badge-success badge-soft gap-1 font-mono [font-variant-ligatures:none] cursor-pointer"
                            title="Click to copy flag"
                          >
                            <Flag className="size-3" aria-hidden="true" />
                            <span className="truncate max-w-44">{flag}</span>
                            <Copy className="size-2.5 opacity-70" aria-hidden="true" />
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>

      {/* 4. Asymmetric 2-Column Operations Grid */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
        {/* Left Column (~45%): Methods Tried & Live Activity */}
        <section
          aria-label="Methods Tried and Live Activity Feed"
          className="xl:col-span-5 min-w-0 bg-base-200 border border-base-300 rounded-box p-3 sm:p-4 flex flex-col gap-3"
        >
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold flex items-center gap-2">
              <Layers className="size-4 text-base-content/80" aria-hidden="true" />
              <span>Methods Tried &amp; Live Feed</span>
            </h2>
            <span className="badge badge-sm font-mono tabular-nums">
              {filteredActivity.length} entries
            </span>
          </div>

          {/* OSAI Vector Coverage Chips (click-to-filter) */}
          <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Filter by OSAI attack vector">
            {snapshot.vector_coverage.map((vc) => {
              const isActive = selectedVector === vc.vector;
              const vcClass = isActive
                ? "badge badge-sm badge-neutral gap-1 font-mono cursor-pointer ring-1 ring-info"
                : vc.status === "succeeded"
                  ? "badge badge-sm badge-success badge-soft gap-1 font-mono cursor-pointer"
                  : vc.status === "failed"
                    ? "badge badge-sm badge-warning badge-soft gap-1 font-mono cursor-pointer"
                    : "badge badge-sm badge-ghost gap-1 font-mono cursor-pointer";
              return (
                <button
                  key={vc.vector}
                  type="button"
                  aria-pressed={isActive}
                  onClick={() =>
                    setSelectedVector((prev) => (prev === vc.vector ? "" : vc.vector))
                  }
                  className={vcClass}
                >
                  <span>{vc.vector}</span>
                  {vc.attempts > 0 && (
                    <span className="tabular-nums opacity-75">
                      {vc.successes}/{vc.attempts}
                    </span>
                  )}
                </button>
              );
            })}
            {selectedVector && (
              <button
                type="button"
                onClick={() => setSelectedVector("")}
                className="btn btn-xs btn-ghost font-mono"
              >
                Clear vector
              </button>
            )}
          </div>

          {/* Filter Radio Group (daisyUI filter: no gap-*, no default checked) + Search */}
          <div className="flex flex-col sm:flex-row sm:items-center gap-2">
            <form
              className="filter"
              onReset={() => setStatusFilter("")}
              aria-label="Filter activity by status"
            >
              <input
                className="btn btn-xs btn-square"
                type="reset"
                value="×"
                aria-label="Clear status filter"
              />
              {(["SUCCESS", "FAILED", "INFO", "RUNNING"] as const).map((st) => (
                <input
                  key={st}
                  className="btn btn-xs font-mono"
                  type="radio"
                  name="activity_status_filter"
                  aria-label={st}
                  checked={statusFilter === st}
                  onChange={() => setStatusFilter(st)}
                />
              ))}
            </form>

            <label
              htmlFor="activity-search-input"
              className="input input-sm flex items-center gap-2 flex-1 min-w-0 bg-base-100"
            >
              <Search className="size-3.5 text-base-content/50" aria-hidden="true" />
              <input
                id="activity-search-input"
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search command, endpoint, target..."
                className="grow min-w-0 text-xs font-mono"
              />
            </label>
          </div>

          {/* Chronological Feed with Collapsed Repeated Failures */}
          {filteredActivity.length === 0 ? (
            <div className="py-8 text-center text-xs font-mono text-base-content/60">
              No matching activity entries in current scope.
            </div>
          ) : (
            <ul className="list bg-base-100 rounded-box border border-base-300 divide-y divide-base-300 max-h-[38rem] overflow-y-auto">
              {filteredActivity.map((item) => {
                const statusBadgeClass =
                  item.status === "SUCCESS"
                    ? "badge badge-xs badge-success font-mono"
                    : item.status === "FAILED"
                      ? "badge badge-xs badge-error font-mono"
                      : item.status === "RUNNING"
                        ? "badge badge-xs badge-info font-mono"
                        : "badge badge-xs badge-ghost font-mono";
                return (
                <li key={item.id} className="list-row py-2.5 px-3">
                  <div className="list-col-grow min-w-0 flex flex-col gap-1.5">
                    <div className="flex items-start justify-between gap-2 flex-wrap">
                      <div className="flex items-center gap-1.5 flex-wrap min-w-0">
                        <span className={statusBadgeClass}>
                          {item.status}
                        </span>
                        {item.repeat_count > 1 && (
                          <span className="badge badge-xs badge-warning font-mono tabular-nums">
                            x{item.repeat_count} retries
                          </span>
                        )}
                        <span className="badge badge-xs badge-outline font-mono">
                          {item.target}
                        </span>
                        {item.vector && (
                          <span className="badge badge-xs badge-ghost font-mono">
                            {item.vector}
                          </span>
                        )}
                      </div>
                      <time className="font-mono text-xs tabular-nums text-base-content/55 shrink-0">
                        {item.ts}
                      </time>
                    </div>

                    <div className="text-xs font-medium text-base-content leading-snug break-words">
                      {item.title}
                    </div>

                    {item.action && (
                      <p className="text-xs text-base-content/70 leading-snug break-words">
                        {item.action}
                      </p>
                    )}

                    {item.command && (
                      <div className="flex items-center gap-1.5 bg-base-200 rounded-field px-2 py-1 min-w-0">
                        <code className="font-mono text-xs [font-variant-ligatures:none] text-base-content/90 truncate flex-1">
                          {item.command}
                        </code>
                        <button
                          type="button"
                          onClick={() => onCopyText(item.command, "Command")}
                          className="btn btn-xs btn-ghost btn-square shrink-0"
                          aria-label="Copy logged command"
                        >
                          <Copy className="size-3" aria-hidden="true" />
                        </button>
                      </div>
                    )}

                    {item.collapsed_items.length > 1 && (
                      <div className="collapse collapse-arrow bg-base-200/70 border border-base-300 rounded-field mt-1 min-w-0">
                        <input
                          type="checkbox"
                          aria-label={`Expand ${item.repeat_count} collapsed failed attempts`}
                        />
                        <div className="collapse-title py-1.5 px-2.5 min-h-0 text-xs font-mono text-warning">
                          View {item.collapsed_items.length} grouped attempts
                        </div>
                        <div className="collapse-content px-2.5 pb-2 flex flex-col gap-1 min-w-0">
                          {item.collapsed_items.map((sub, i) => (
                            <div
                              key={`${item.id}-sub-${i}`}
                              className="text-xs font-mono text-base-content/75 flex items-center justify-between gap-2 border-t border-base-300/60 pt-1 min-w-0"
                            >
                              <span className="truncate">{sub.command || sub.title}</span>
                              <span className="tabular-nums text-base-content/50 shrink-0">
                                {sub.ts}
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                </li>
                );
              })}
            </ul>
          )}
        </section>

        {/* Right Column (~55%): Confirmed Progress (working-report-<target>.md) */}
        <section
          aria-label="Confirmed Working Report Steps"
          className="xl:col-span-7 min-w-0 bg-base-200 border border-base-300 rounded-box p-3 sm:p-4 flex flex-col gap-3"
        >
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold flex items-center gap-2">
              <ClipboardCheck className="size-4 text-success" aria-hidden="true" />
              <span>Confirmed Progress (Working Report)</span>
            </h2>
            <span className="badge badge-sm font-mono tabular-nums">
              {filteredSteps.length} confirmed steps
            </span>
          </div>

          {filteredSteps.length === 0 ? (
            <div className="bg-base-100 border border-base-300 rounded-box p-6 text-center flex flex-col items-center gap-2">
              <XCircle className="size-6 text-base-content/40" aria-hidden="true" />
              <p className="text-sm font-medium">No confirmed steps recorded yet</p>
              <p className="text-xs font-mono text-base-content/60">
                Steps written to working-report-&lt;target&gt;.md using numbered headings (1), 2), 3)...) appear here live.
              </p>
            </div>
          ) : (
            <div className="flex flex-col gap-3 max-h-[42rem] overflow-y-auto pr-0.5 min-w-0">
              {filteredSteps.map((step, idx) => (
                <ConfirmedStepCard
                  key={`${step.target}-step-${step.number}-${idx}`}
                  step={step}
                  onOpenLightbox={onOpenLightbox}
                  onOpenCodeViewer={onOpenCodeViewer}
                  onCopyText={onCopyText}
                />
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}

interface ConfirmedStepCardProps {
  step: WorkingReportStep;
  onOpenLightbox: (relPath: string, caption: string) => void;
  onOpenCodeViewer: (relPath: string) => void;
  onCopyText: (text: string, label: string) => void;
}

function StepScreenshotThumb({
  shot,
  stepNumber,
  stepTitle,
  target,
  onOpenLightbox,
}: {
  shot: string;
  stepNumber: number;
  stepTitle: string;
  target: string;
  onOpenLightbox: (relPath: string, caption: string) => void;
}) {
  const [imgFailed, setImgFailed] = useState(false);

  useEffect(() => {
    setImgFailed(false);
  }, [shot]);

  return (
    <button
      type="button"
      onClick={() =>
        onOpenLightbox(shot, `${target} · Step ${stepNumber}: ${stepTitle}`)
      }
      className="group flex items-center gap-2 bg-base-200 hover:bg-base-300 border border-base-300 rounded-field p-1 pr-2.5 cursor-pointer max-w-full"
      aria-label={`Open screenshot ${shot}`}
    >
      {imgFailed ? (
        <span className="w-14 h-9 rounded-sm bg-base-300 shrink-0 flex items-center justify-center text-warning">
          <AlertTriangle className="size-4" aria-hidden="true" />
        </span>
      ) : (
        <img
          src={screenshotUrl(shot)}
          alt={`Step ${stepNumber} screenshot: ${shot}`}
          width={56}
          height={36}
          loading="lazy"
          onError={() => setImgFailed(true)}
          className="w-14 h-9 object-cover rounded-sm bg-base-300 shrink-0"
        />
      )}
      <span className="text-xs font-mono flex items-center gap-1 truncate max-w-44">
        <Image className="size-3 text-base-content/60 shrink-0" aria-hidden="true" />
        <span className="truncate">{shot.split("/").pop()}</span>
      </span>
    </button>
  );
}

function ConfirmedStepCard({
  step,
  onOpenLightbox,
  onOpenCodeViewer,
  onCopyText,
}: ConfirmedStepCardProps) {
  return (
    <article className="bg-base-100 border border-base-300 rounded-box p-3.5 flex flex-col gap-2.5 min-w-0">
      <div className="flex items-start justify-between gap-2 min-w-0">
        <div className="flex items-center gap-2 flex-wrap min-w-0">
          <span className="badge badge-sm badge-neutral font-mono tabular-nums">
            {step.number})
          </span>
          <h3 className="text-sm font-semibold text-base-content leading-snug break-words">
            {step.title}
          </h3>
        </div>
        <div className="flex items-center gap-1.5 shrink-0">
          <span
            className={
              step.has_prose ?? Boolean(step.summary.trim())
                ? "badge badge-xs badge-success badge-soft font-mono"
                : "badge badge-xs badge-ghost font-mono"
            }
            title={
              step.has_prose ?? Boolean(step.summary.trim())
                ? "Prose filled by report writer"
                : "Raw driver skeleton awaiting writer pass"
            }
          >
            {step.has_prose ?? Boolean(step.summary.trim()) ? "prose" : "skeleton"}
          </span>
          <span className="badge badge-sm badge-outline font-mono">
            {step.target}
          </span>
        </div>
      </div>

      {step.summary && (
        <p className="text-xs sm:text-sm text-base-content/80 whitespace-pre-line break-words leading-relaxed">
          {step.summary}
        </p>
      )}

      {step.findings.length > 0 && (
        <div className="flex flex-col gap-1 min-w-0">
          {step.findings.map((f, idx) => (
            <div
              key={idx}
              className="alert alert-info alert-soft py-1.5 px-2.5 text-xs"
            >
              <ShieldAlert className="size-3.5 shrink-0" aria-hidden="true" />
              <span className="break-words">{f.text}</span>
            </div>
          ))}
        </div>
      )}

      {step.flags.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {step.flags.map((fl) => (
            <button
              key={fl}
              type="button"
              onClick={() => onCopyText(fl, "Flag")}
              className="badge badge-sm badge-success gap-1 font-mono [font-variant-ligatures:none] cursor-pointer"
            >
              <Flag className="size-3" aria-hidden="true" />
              <span>{fl}</span>
              <Copy className="size-2.5" aria-hidden="true" />
            </button>
          ))}
        </div>
      )}

      {(step.command || step.output) && (
        <div className="collapse collapse-arrow bg-base-200 border border-base-300 rounded-field min-w-0">
          <input
            type="checkbox"
            defaultChecked
            aria-label={`Toggle command and output for step ${step.number}`}
          />
          <div className="collapse-title py-2 px-3 min-h-0 text-xs font-mono flex items-center gap-1.5">
            <Terminal className="size-3.5 text-base-content/80" aria-hidden="true" />
            <span>Exact Command &amp; Output</span>
          </div>
          <div className="collapse-content px-3 pb-3 flex flex-col gap-2 min-w-0">
            {step.command && (
              <div className="flex flex-col gap-1 min-w-0">
                <div className="flex items-center justify-between text-xs font-mono text-base-content/60">
                  <span>Command</span>
                  <button
                    type="button"
                    onClick={() => onCopyText(step.command, `Step ${step.number} command`)}
                    className="btn btn-xs btn-ghost gap-1"
                  >
                    <Copy className="size-3" aria-hidden="true" />
                    <span>Copy</span>
                  </button>
                </div>
                <pre className="bg-base-300 p-2.5 rounded-field text-xs font-mono [font-variant-ligatures:none] overflow-x-auto max-w-full">
                  <code>{step.command}</code>
                </pre>
              </div>
            )}
            {step.output && (
              <div className="flex flex-col gap-1 min-w-0">
                <div className="flex items-center justify-between text-xs font-mono text-base-content/60">
                  <span>Output</span>
                  <button
                    type="button"
                    onClick={() => onCopyText(step.output, `Step ${step.number} output`)}
                    className="btn btn-xs btn-ghost gap-1"
                  >
                    <Copy className="size-3" aria-hidden="true" />
                    <span>Copy</span>
                  </button>
                </div>
                <pre className="bg-base-300/70 p-2.5 rounded-field text-xs font-mono [font-variant-ligatures:none] overflow-x-auto max-w-full max-h-48">
                  <code>{step.output}</code>
                </pre>
              </div>
            )}
          </div>
        </div>
      )}

      {(step.code_files.length > 0 || step.screenshots.length > 0) && (
        <div className="flex flex-wrap items-center gap-2 pt-1 min-w-0">
          {step.code_files.map((cf) => (
            <button
              key={cf}
              type="button"
              onClick={() => onOpenCodeViewer(cf)}
              className="btn btn-xs btn-outline gap-1.5 font-mono max-w-full"
            >
              <Code2 className="size-3.5 shrink-0" aria-hidden="true" />
              <span className="truncate">{cf}</span>
            </button>
          ))}

          {step.screenshots.map((shot, idx) => (
            <StepScreenshotThumb
              key={`${shot}-${idx}`}
              shot={shot}
              stepNumber={step.number}
              stepTitle={step.title}
              target={step.target}
              onOpenLightbox={onOpenLightbox}
            />
          ))}
        </div>
      )}
    </article>
  );
}
