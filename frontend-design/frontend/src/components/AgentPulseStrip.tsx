import { useEffect, useRef, useState } from "react";
import {
  AlertOctagon,
  AlertTriangle,
  Check,
  Copy,
  CornerDownLeft,
  Inbox,
  OctagonX,
  RotateCw,
  Send,
  Sparkles,
  Terminal,
} from "lucide-react";
import type { DashboardSnapshot } from "../types";

interface AgentPulseStripProps {
  snapshot: DashboardSnapshot;
  nudgeDraft: string;
  onNudgeDraftChange: (val: string) => void;
  onSendNudge: () => Promise<void>;
  sendingNudge: boolean;
  onResendNudge: (nudgeId: string) => void;
  onOpenInterruptModal: () => void;
  onCopyText: (text: string, label: string) => void;
}

function formatElapsed(seconds: number | null): string {
  if (seconds == null) return "no signal";
  if (seconds < 60) return `${Math.max(0, Math.round(seconds))}s ago`;
  const m = Math.floor(seconds / 60);
  const s = Math.round(seconds % 60);
  return `${m}m ${s}s ago`;
}

export function AgentPulseStrip({
  snapshot,
  nudgeDraft,
  onNudgeDraftChange,
  onSendNudge,
  sendingNudge,
  onResendNudge,
  onOpenInterruptModal,
  onCopyText,
}: AgentPulseStripProps) {
  const [copiedCmd, setCopiedCmd] = useState(false);
  const [nowMs, setNowMs] = useState(() => Date.now());
  const copyTimerRef = useRef<number | null>(null);
  const snapshotReceivedAtRef = useRef<number>(Date.now());
  const lastGeneratedAtRef = useRef<string | null>(null);

  const { agent_pulse: pulse, observer, preflight, kali, nudges } = snapshot;

  useEffect(() => {
    if (snapshot.generated_at !== lastGeneratedAtRef.current) {
      lastGeneratedAtRef.current = snapshot.generated_at;
      snapshotReceivedAtRef.current = Date.now();
    }
  }, [snapshot.generated_at]);

  useEffect(() => {
    const id = window.setInterval(() => setNowMs(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, []);

  useEffect(() => {
    setCopiedCmd(false);
    if (copyTimerRef.current !== null) {
      window.clearTimeout(copyTimerRef.current);
      copyTimerRef.current = null;
    }
  }, [pulse.current_command]);

  useEffect(() => {
    return () => {
      if (copyTimerRef.current !== null) {
        window.clearTimeout(copyTimerRef.current);
      }
    };
  }, []);

  const liveElapsedSeconds =
    pulse.elapsed_seconds != null
      ? pulse.elapsed_seconds + Math.max(0, (nowMs - snapshotReceivedAtRef.current) / 1000)
      : null;

  const tmuxTarget =
    kali.tmux_target || snapshot.targets_config.paths["tmux_target"] || null;
  const tmuxActive = Boolean(tmuxTarget && kali.tmux_ready);

  const failedPreflightPaths =
    preflight.present && !preflight.passed
      ? preflight.checks.filter((c) => c.required && !c.ok).map((c) => c.path)
      : [];
  const fallbackPreflightPaths =
    preflight.present && !preflight.passed && failedPreflightPaths.length === 0
      ? preflight.checks.filter((c) => !c.ok).map((c) => c.path)
      : [];
  const allFailedPreflightPaths =
    failedPreflightPaths.length > 0 ? failedPreflightPaths : fallbackPreflightPaths;

  const activeBlocker =
    preflight.present && !preflight.passed
      ? allFailedPreflightPaths.length > 0
        ? `Pre-flight path failure: ${allFailedPreflightPaths.join(", ")}`
        : "Pre-flight verification failed — inspect Pre-Flight status details"
      : pulse.loop_alert || observer.blocker_alert;

  const isCriticalAlert =
    (preflight.present && !preflight.passed) || pulse.state === "possible_loop";

  const recentNudges = nudges.slice(0, 3);

  const handleCopyCurrentCmd = () => {
    if (!pulse.current_command) return;
    onCopyText(pulse.current_command, "Active command");
    setCopiedCmd(true);
    if (copyTimerRef.current !== null) {
      window.clearTimeout(copyTimerRef.current);
    }
    copyTimerRef.current = window.setTimeout(() => {
      setCopiedCmd(false);
      copyTimerRef.current = null;
    }, 1500);
  };

  const pulseBadgeClass =
    pulse.state === "running"
      ? "badge badge-sm badge-success badge-soft gap-1.5 font-mono"
      : pulse.state === "possible_loop"
        ? "badge badge-sm badge-error gap-1.5 font-mono"
        : pulse.state === "idle"
          ? "badge badge-sm badge-warning badge-soft gap-1.5 font-mono"
          : "badge badge-sm badge-ghost gap-1.5 font-mono";

  const pulseDotClass =
    pulse.state === "running"
      ? "status status-xs status-success"
      : pulse.state === "possible_loop"
        ? "status status-xs status-error"
        : pulse.state === "idle"
          ? "status status-xs status-warning"
          : "status status-xs status-neutral";

  const deliveryBadgeClass = tmuxActive
    ? "badge badge-sm badge-info badge-soft gap-1.5 font-mono"
    : "badge badge-sm badge-ghost gap-1.5 font-mono";

  const blockerAlertClass = isCriticalAlert
    ? "alert alert-error alert-soft alert-vertical sm:alert-horizontal py-2.5"
    : "alert alert-warning alert-soft alert-vertical sm:alert-horizontal py-2.5";

  return (
    <section
      aria-label="Live Agent Pulse and Operator Nudge Console"
      className="bg-base-200 border border-base-300 rounded-box p-3 sm:p-4 flex flex-col gap-3"
    >
      {/* Row 1: Agent Pulse Telemetry + Strategy */}
      <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-3">
        <div className="flex flex-col gap-1.5 min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="inline-flex items-center gap-1.5 font-semibold text-base-content">
              <Terminal className="size-3.5 text-base-content/80" aria-hidden="true" />
              <span>Agent Pulse</span>
            </span>

            <span className="badge badge-sm font-mono">
              {pulse.agent || "none"}
              {pulse.model ? ` / ${pulse.model}` : ""}
            </span>

            <span className={pulseBadgeClass}>
              <span className={pulseDotClass} />
              <span>{pulse.state.replace(/_/g, " ").toUpperCase()}</span>
            </span>

            {pulse.current_tool && (
              <span className="badge badge-sm badge-ghost font-mono">
                tool: {pulse.current_tool}
              </span>
            )}

            {pulse.target_hint && (
              <span className="badge badge-sm badge-outline font-mono">
                {pulse.target_hint}
              </span>
            )}

            <span className="font-mono text-xs tabular-nums text-base-content/65">
              {formatElapsed(liveElapsedSeconds)}
            </span>
          </div>

          <div className="flex items-center gap-2 bg-base-300 border border-base-content/10 rounded-field px-3 py-2 min-w-0">
            <span
              className="font-mono text-xs text-info shrink-0"
              aria-hidden="true"
            >
              $
            </span>
            <code className="font-mono text-xs sm:text-sm [font-variant-ligatures:none] text-base-content truncate flex-1">
              {pulse.current_command ||
                "Waiting for agent-events.jsonl or activity-log updates from Kali shared folder..."}
            </code>
            {pulse.current_command && (
              <button
                type="button"
                onClick={handleCopyCurrentCmd}
                className="btn btn-xs btn-ghost btn-square shrink-0"
                aria-label="Copy current agent command"
              >
                {copiedCmd ? (
                  <Check className="size-3.5 text-success" aria-hidden="true" />
                ) : (
                  <Copy className="size-3.5" aria-hidden="true" />
                )}
              </button>
            )}
          </div>

          {observer.strategy_summary && (
            <div className="flex items-start gap-2 text-xs text-base-content/80">
              <Sparkles
                className="size-3.5 text-info shrink-0 mt-0.5"
                aria-hidden="true"
              />
              <div className="min-w-0 flex flex-col gap-1">
                <p className="leading-relaxed">
                  <span className="font-semibold text-base-content">
                    Observer ({observer.provider}):{" "}
                  </span>
                  {observer.strategy_summary}
                </p>
                {observer.recommended_next_steps.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                    <span className="font-mono text-base-content/60">Next:</span>
                    {observer.recommended_next_steps.slice(0, 3).map((step, idx) => (
                      <button
                        key={idx}
                        type="button"
                        onClick={() => onNudgeDraftChange(step)}
                        className="badge badge-sm badge-outline gap-1 cursor-pointer hover:bg-base-300 max-w-full min-w-0"
                        title="Load recommended step into Nudge Composer"
                      >
                        <span className="truncate max-w-72">{step}</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {observer.error && (
            <p className="text-xs font-mono text-error">
              Observer warning: {observer.error}
            </p>
          )}
        </div>

        {/* Delivery Mode Pill */}
        <div className="flex flex-wrap lg:flex-col items-start lg:items-end gap-1.5 shrink-0">
          <span className={deliveryBadgeClass}>
            <Inbox className="size-3" aria-hidden="true" />
            <span>
              {tmuxTarget
                ? `Live tmux: ${tmuxTarget}${tmuxActive ? "" : " (pending)"}`
                : "File Inbox only"}
            </span>
          </span>
          <span className="text-xs font-mono text-base-content/60">
            Human-triggered only · Zero auto-send
          </span>
        </div>
      </div>

      {/* Row 2: Active Blocker / Loop / Pre-Flight Exception Alert */}
      {activeBlocker && (
        <div role="alert" className={blockerAlertClass}>
          {isCriticalAlert ? (
            <AlertOctagon className="size-4 shrink-0" aria-hidden="true" />
          ) : (
            <AlertTriangle className="size-4 shrink-0" aria-hidden="true" />
          )}
          <div className="min-w-0 w-full overflow-hidden flex flex-col gap-0.5 text-left">
            <div className="text-xs font-semibold break-words">
              {activeBlocker}
            </div>
            {observer.suggested_nudge && (
              <div className="text-xs opacity-85 break-words">
                Draft suggestion: {observer.suggested_nudge}
              </div>
            )}
          </div>
          {observer.suggested_nudge && (
            <button
              type="button"
              onClick={() => onNudgeDraftChange(observer.suggested_nudge)}
              className="btn btn-xs sm:btn-sm shrink-0 relative z-10"
            >
              Load Draft into Nudge
            </button>
          )}
        </div>
      )}

      {/* Row 3: Inline Operator Nudge Composer + Guarded Interrupt */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void onSendNudge();
        }}
        className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2"
      >
        <div className="join flex-1 min-w-0">
          <label
            htmlFor="operator-nudge-input"
            className="input input-sm join-item flex items-center gap-2 flex-1 min-w-0 bg-base-100"
          >
            <CornerDownLeft
              className="size-3.5 text-base-content/60 shrink-0"
              aria-hidden="true"
            />
            <input
              id="operator-nudge-input"
              type="text"
              value={nudgeDraft}
              onChange={(e) => onNudgeDraftChange(e.target.value)}
              placeholder="Write operator nudge directive for Kali agent (delivered to operator-nudge.md + tmux if enabled)..."
              className="grow min-w-0 font-mono text-xs"
            />
          </label>
          <button
            type="button"
            onClick={() => onCopyText(nudgeDraft, "Nudge text")}
            disabled={!nudgeDraft.trim()}
            className="btn btn-sm join-item gap-1"
            aria-label="Copy nudge text to clipboard"
          >
            <Copy className="size-3.5" aria-hidden="true" />
            <span className="hidden md:inline">Copy</span>
          </button>
          <button
            type="submit"
            disabled={sendingNudge || !nudgeDraft.trim()}
            className="btn btn-sm btn-neutral join-item gap-1.5"
          >
            {sendingNudge ? (
              <span className="loading loading-spinner loading-xs" />
            ) : (
              <Send className="size-3.5" aria-hidden="true" />
            )}
            <span>Send Nudge</span>
          </button>
        </div>

        <button
          type="button"
          onClick={onOpenInterruptModal}
          disabled={!tmuxTarget}
          className="btn btn-sm btn-error btn-outline gap-1.5 shrink-0"
          title={
            tmuxTarget
              ? `Open guarded interrupt modal for ${tmuxTarget}`
              : "Configure tmux_target in targets.txt to enable live interrupt"
          }
        >
          <OctagonX className="size-3.5" aria-hidden="true" />
          <span>Interrupt</span>
        </button>
      </form>

      {/* Row 4: Latest Nudge Delivery Receipts + Expandable History */}
      {recentNudges.length > 0 && (
        <div className="flex flex-col gap-1.5 pt-1 border-t border-base-300/80 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-base-content/60">
              Recent dispatches ({nudges.length}):
            </span>
            {recentNudges.map((n) => {
              const receiptBadgeClass =
                n.status === "delivered" || n.status === "ack"
                  ? "badge badge-xs badge-success"
                  : n.status === "failed" || n.status === "rejected"
                    ? "badge badge-xs badge-error"
                    : n.status === "inbox_only"
                      ? "badge badge-xs badge-info"
                      : "badge badge-xs badge-warning";
              const canResend =
                (n.status === "failed" ||
                  n.status === "inbox_only" ||
                  n.status === "rejected") &&
                (n.type !== "interrupt" || Boolean(tmuxTarget));
              return (
                <span
                  key={n.id}
                  className="inline-flex items-center gap-1.5 bg-base-300/60 px-2 py-0.5 rounded-field font-mono text-xs max-w-full"
                >
                  <span className={receiptBadgeClass}>
                    {n.status.toUpperCase()}
                  </span>
                  <span className="truncate max-w-60">
                    {n.type === "interrupt"
                      ? `[${n.mode}] ${n.followup_nudge || "signal only"}`
                      : n.message}
                  </span>
                  {canResend && (
                    <button
                      type="button"
                      onClick={() => onResendNudge(n.id)}
                      className="btn btn-xs btn-ghost btn-square"
                      aria-label={`Resend nudge ${n.id}`}
                      title="Resend nudge"
                    >
                      <RotateCw className="size-3" aria-hidden="true" />
                    </button>
                  )}
                </span>
              );
            })}
          </div>

          {nudges.length > 3 && (
            <div className="collapse collapse-arrow bg-base-100/60 border border-base-300 rounded-field min-w-0">
              <input type="checkbox" aria-label="Toggle full nudge delivery history" />
              <div className="collapse-title py-1.5 px-2.5 min-h-0 text-xs font-mono text-base-content/70">
                View full operator nudge log ({nudges.length})
              </div>
              <div className="collapse-content px-2.5 pb-2 flex flex-col gap-1 min-w-0">
                {nudges.slice(0, 15).map((n) => (
                  <div
                    key={`hist-${n.id}`}
                    className="flex items-center justify-between gap-2 border-t border-base-300/60 pt-1 font-mono text-xs min-w-0"
                  >
                    <span className="truncate flex-1">
                      [{n.status.toUpperCase()}]{" "}
                      {n.type === "interrupt"
                        ? `${n.mode}: ${n.followup_nudge || "signal"}`
                        : n.message}
                      {n.detail ? ` — ${n.detail}` : ""}
                    </span>
                    <div className="flex items-center gap-1.5 shrink-0">
                      <time className="tabular-nums text-base-content/50">{n.ts}</time>
                      {(n.status === "failed" ||
                        n.status === "inbox_only" ||
                        n.status === "rejected") &&
                        (n.type !== "interrupt" || Boolean(tmuxTarget)) && (
                        <button
                          type="button"
                          onClick={() => onResendNudge(n.id)}
                          className="btn btn-xs btn-ghost"
                        >
                          Resend
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
