import { useEffect, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Cpu,
  Network,
  Radio,
  Settings,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import type { DashboardSnapshot, PublicSettings } from "../types";

export type ActiveTab = "mission" | "topology";

interface TopNavbarProps {
  snapshot: DashboardSnapshot | null;
  settings: PublicSettings | null;
  activeTab: ActiveTab;
  onTabChange: (tab: ActiveTab) => void;
  onAnalyzeNow: () => void;
  analyzing: boolean;
  onOpenSettings: () => void;
  onOpenPreflight: () => void;
  onOpenReadiness: () => void;
  wsConnected: boolean;
}

function formatDurationHms(totalSeconds: number): string {
  const hrs = Math.floor(totalSeconds / 3600);
  const mins = Math.floor((totalSeconds % 3600) / 60);
  const secs = totalSeconds % 60;
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${pad(hrs)}:${pad(mins)}:${pad(secs)}`;
}

function formatCountdown(examStart: string | null, durationHours: number, nowMs: number): string {
  const safeHours = durationHours > 0 ? durationHours : 24;
  if (!examStart) return `${safeHours}h window`;
  const startMs = Date.parse(examStart);
  if (Number.isNaN(startMs)) return `${safeHours}h window`;
  if (nowMs < startMs) {
    const untilStartSec = Math.ceil((startMs - nowMs) / 1000);
    return `Starts in ${formatDurationHms(untilStartSec)}`;
  }
  const endMs = startMs + safeHours * 3600 * 1000;
  const diffSec = Math.floor((endMs - nowMs) / 1000);
  if (diffSec <= 0) return "00:00:00 elapsed";
  return `${formatDurationHms(diffSec)} left`;
}

export function TopNavbar({
  snapshot,
  settings,
  activeTab,
  onTabChange,
  onAnalyzeNow,
  analyzing,
  onOpenSettings,
  onOpenPreflight,
  onOpenReadiness,
  wsConnected,
}: TopNavbarProps) {
  const [nowMs, setNowMs] = useState(() => Date.now());
  const snapshotReceivedAtRef = useRef<number>(Date.now());
  const lastGeneratedAtRef = useRef<string | null>(null);

  useEffect(() => {
    const id = window.setInterval(() => setNowMs(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, []);

  useEffect(() => {
    if (snapshot?.generated_at && snapshot.generated_at !== lastGeneratedAtRef.current) {
      lastGeneratedAtRef.current = snapshot.generated_at;
      snapshotReceivedAtRef.current = Date.now();
    }
  }, [snapshot?.generated_at]);

  const engagementName =
    snapshot?.targets_config.engagement.name || "OSAI Mission Control";
  const engagementMode =
    snapshot?.targets_config.engagement.mode || "evidence-only";
  const examStart = snapshot?.targets_config.engagement.exam_start ?? null;
  const durationHours =
    snapshot?.targets_config.engagement.duration_hours ?? 24;
  const countdownText = formatCountdown(examStart, durationHours, nowMs);

  const preflight = snapshot?.preflight;
  const preflightLabel = !preflight?.present
    ? "Pre-Flight Pending"
    : preflight.passed
      ? "Pre-Flight OK"
      : "Pre-Flight Failed";

  const kaliStatus = snapshot?.kali.status ?? "offline";
  const elapsedSinceSnapSec = Math.max(0, (nowMs - snapshotReceivedAtRef.current) / 1000);
  const liveKaliAgeSec =
    snapshot?.kali.age_seconds != null
      ? Math.max(
          0,
          Math.round(
            snapshot.kali.age_seconds +
              (kaliStatus === "offline" ? 0 : elapsedSinceSnapSec)
          )
        )
      : null;
  const kaliAge = liveKaliAgeSec != null ? `${liveKaliAgeSec}s` : "offline";

  const pulseState = snapshot?.agent_pulse.state ?? "offline";
  const agentName = snapshot?.agent_pulse.agent || "Agent";
  const observerLabel =
    settings?.observer_mode === "openai_compat"
      ? settings.observer_model || "API"
      : settings?.observer_mode === "cli_runner"
        ? "CLI"
        : settings?.observer_mode === "antigravity"
          ? "Antigravity"
          : "Deterministic";

  const listenersCount = snapshot?.kali.listeners.length ?? 0;
  const writerStatus = snapshot?.report_agent?.status ?? "missing";
  const writerDotClass =
    writerStatus === "active"
      ? "status status-xs status-success"
      : writerStatus === "stale"
        ? "status status-xs status-warning"
        : "status status-xs status-neutral";

  const preflightBtnClass = !preflight?.present
    ? "badge badge-sm badge-ghost gap-1 cursor-pointer shrink-0"
    : preflight.passed
      ? "badge badge-sm badge-success badge-soft gap-1 cursor-pointer shrink-0"
      : "badge badge-sm badge-error gap-1 cursor-pointer shrink-0";

  const missionTabClass =
    activeTab === "mission"
      ? "tab tab-active text-primary gap-1.5 text-xs sm:text-sm font-medium"
      : "tab gap-1.5 text-xs sm:text-sm font-medium";

  const topologyTabClass =
    activeTab === "topology"
      ? "tab tab-active text-primary gap-1.5 text-xs sm:text-sm font-medium"
      : "tab gap-1.5 text-xs sm:text-sm font-medium";

  const kaliDotClass =
    kaliStatus === "online"
      ? "status status-xs status-success"
      : kaliStatus === "stale"
        ? "status status-xs status-warning"
        : "status status-xs status-error";

  const pulseDotClass =
    pulseState === "running"
      ? "status status-xs status-success"
      : pulseState === "possible_loop"
        ? "status status-xs status-error"
        : pulseState === "idle"
          ? "status status-xs status-warning"
          : "status status-xs status-neutral";

  const wsIconClass = wsConnected ? "size-3 text-success" : "size-3 text-warning";

  return (
    <header className="navbar bg-base-200 border-b border-base-300 px-3 lg:px-5 gap-2 flex-wrap lg:flex-nowrap sticky top-0 z-20">
      <div className="flex items-center gap-2 min-w-0 flex-1">
        <div className="flex items-center gap-2 min-w-0">
          <ShieldCheck
            className="size-5 text-primary shrink-0"
            aria-hidden="true"
          />
          <h1 className="text-sm sm:text-base font-semibold tracking-tight truncate">
            {engagementName}
          </h1>
        </div>

        <button
          type="button"
          onClick={onOpenPreflight}
          className={preflightBtnClass}
          aria-label={`Inspect pre-flight verification status: ${preflightLabel}`}
        >
          {preflight?.passed ? (
            <CheckCircle2 className="size-3" aria-hidden="true" />
          ) : (
            <AlertTriangle className="size-3" aria-hidden="true" />
          )}
          <span className="font-mono text-xs hidden sm:inline">{preflightLabel}</span>
          <span className="font-mono text-xs sm:hidden">
            {preflight?.passed ? "OK" : "PF"}
          </span>
        </button>

        {engagementMode === "off" && (
          <span className="badge badge-xs badge-ghost font-mono shrink-0">
            MODE=off
          </span>
        )}
      </div>

      <div className="order-3 lg:order-2 w-full lg:w-auto flex justify-center shrink-0">
        <div
          role="tablist"
          aria-label="Primary dashboard views"
          className="tabs tabs-box bg-base-300 p-1"
        >
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "mission"}
            onClick={() => onTabChange("mission")}
            className={missionTabClass}
          >
            <Activity className="size-4" aria-hidden="true" />
            <span>Mission Control</span>
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "topology"}
            onClick={() => onTabChange("topology")}
            className={topologyTabClass}
          >
            <Network className="size-4" aria-hidden="true" />
            <span>Network Topology</span>
            <span className="badge badge-xs font-mono tabular-nums">
              {listenersCount}
            </span>
          </button>
        </div>
      </div>

      <div className="order-2 lg:order-3 flex items-center gap-2 shrink-0 justify-end">
        <div className="hidden lg:flex items-center gap-1.5 text-xs font-mono tabular-nums text-base-content/80 bg-base-300/70 px-2 py-1 rounded-field shrink-0">
          <Clock className="size-3.5 text-base-content/70" aria-hidden="true" />
          <span>{countdownText}</span>
        </div>

        <div className="hidden xl:flex items-center gap-1.5 text-xs shrink-0">
          <span className="badge badge-sm badge-ghost gap-1.5 font-mono shrink-0">
            <span className={kaliDotClass} />
            <span>Kali ({kaliAge})</span>
          </span>

          <span className="hidden 2xl:inline-flex badge badge-sm badge-ghost gap-1.5 font-mono shrink-0">
            <span className={pulseDotClass} />
            <span>
              {agentName}: {pulseState.replace(/_/g, " ")}
            </span>
          </span>

          {engagementMode !== "off" && (
            <button
              type="button"
              onClick={onOpenReadiness}
              className="hidden 2xl:inline-flex badge badge-sm badge-ghost gap-1.5 font-mono shrink-0 cursor-pointer"
              aria-label={`Report writer status: ${writerStatus}`}
              title="Open Report Readiness & Report Agent status drawer"
            >
              <span className={writerDotClass} />
              <span>Writer: {writerStatus === "missing" ? "idle" : writerStatus}</span>
            </button>
          )}

          <span className="hidden 2xl:inline-flex badge badge-sm badge-ghost gap-1.5 font-mono shrink-0">
            <Cpu className="size-3" aria-hidden="true" />
            <span>{observerLabel}</span>
          </span>

          <div
            className="tooltip tooltip-bottom shrink-0"
            data-tip={wsConnected ? "Live WebSocket stream active" : "Reconnecting WebSocket"}
          >
            <span
              className="badge badge-sm badge-ghost gap-1 font-mono"
              aria-label={wsConnected ? "WebSocket connected" : "WebSocket reconnecting"}
            >
              <Radio className={wsIconClass} aria-hidden="true" />
              <span>{wsConnected ? "LIVE" : "SYNC"}</span>
            </span>
          </div>
        </div>

        <button
          type="button"
          onClick={onAnalyzeNow}
          disabled={analyzing}
          className="btn btn-primary btn-sm gap-1.5 shrink-0"
        >
          {analyzing ? (
            <span className="loading loading-spinner loading-xs" />
          ) : (
            <Sparkles className="size-3.5" aria-hidden="true" />
          )}
          <span>Analyze Now</span>
        </button>

        <div className="tooltip tooltip-bottom" data-tip="Observer & Threshold Settings">
          <button
            type="button"
            onClick={onOpenSettings}
            className="btn btn-sm btn-ghost btn-square"
            aria-label="Open observer and threshold settings"
          >
            <Settings className="size-4" aria-hidden="true" />
          </button>
        </div>
      </div>
    </header>
  );
}
