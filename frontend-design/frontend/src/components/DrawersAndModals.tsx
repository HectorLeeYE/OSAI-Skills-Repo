import { useEffect, useRef, useState } from "react";
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  Code2,
  Copy,
  Eye,
  EyeOff,
  FileCheck2,
  Flag,
  Image,
  KeyRound,
  Link2,
  OctagonX,
  Plus,
  RefreshCw,
  RotateCcw,
  Save,
  Settings,
  SlidersHorizontal,
  Trash2,
  X,
} from "lucide-react";
import { screenshotUrl } from "../api";
import type {
  DashboardSnapshot,
  ObserverMode,
  PublicSettings,
  TopologyEdgeData,
  TopologyNodeData,
  TopologyNodeStatus,
} from "../types";
import { NODE_TYPES } from "./topologyIcons";

export type DrawerMode = "none" | "readiness" | "node" | "settings";

/* -------------------------------------------------------------------------- */
/* Right-Hand Drawer Panel (Report Readiness | Node Inspector | Settings)     */
/* -------------------------------------------------------------------------- */

interface RightDrawerContentProps {
  mode: DrawerMode;
  snapshot: DashboardSnapshot | null;
  settings: PublicSettings | null;
  selectedNode: TopologyNodeData | null;
  onClose: () => void;
  onRetryLoadSettings: () => void;
  onOpenLightbox: (relPath: string, caption: string) => void;
  onOpenCodeViewer: (relPath: string) => void;
  onSaveNodeOverride: (
    nodeId: string,
    patch: Partial<TopologyNodeData> & { deleted?: boolean }
  ) => Promise<boolean>;
  onResetNodePosition: (nodeId: string) => Promise<boolean>;
  onDeleteEdge: (edgeId: string) => Promise<boolean>;
  onSaveSettings: (
    patch: Partial<PublicSettings> & {
      observer_api_key?: string;
      clear_observer_api_key?: boolean;
    }
  ) => Promise<boolean>;
  onExportAntigravity: () => Promise<void>;
  onLoadNudgeDraft: (text: string) => void;
  onCopyText: (text: string, label: string) => void;
}

export function RightDrawerContent({
  mode,
  snapshot,
  settings,
  selectedNode,
  onClose,
  onRetryLoadSettings,
  onOpenLightbox,
  onOpenCodeViewer,
  onSaveNodeOverride,
  onResetNodePosition,
  onDeleteEdge,
  onSaveSettings,
  onExportAntigravity,
  onLoadNudgeDraft,
  onCopyText,
}: RightDrawerContentProps) {
  if (mode === "readiness" && snapshot) {
    return (
      <ReadinessDrawerPanel
        snapshot={snapshot}
        onClose={onClose}
        onOpenLightbox={onOpenLightbox}
        onOpenCodeViewer={onOpenCodeViewer}
        onLoadNudgeDraft={onLoadNudgeDraft}
        onCopyText={onCopyText}
      />
    );
  }
  if (mode === "node" && selectedNode && snapshot) {
    return (
      <NodeInspectorPanel
        node={selectedNode}
        snapshot={snapshot}
        onClose={onClose}
        onSaveNodeOverride={onSaveNodeOverride}
        onResetNodePosition={onResetNodePosition}
        onDeleteEdge={onDeleteEdge}
        onOpenLightbox={onOpenLightbox}
        onCopyText={onCopyText}
      />
    );
  }
  if (mode === "settings") {
    if (!settings) {
      return (
        <div className="flex flex-col gap-4">
          <div className="flex items-center justify-between gap-2 border-b border-base-300 pb-3">
            <div className="flex items-center gap-2">
              <Settings className="size-4 text-base-content/80" aria-hidden="true" />
              <h2 className="text-sm font-semibold">Observer &amp; Threshold Settings</h2>
            </div>
            <button
              type="button"
              onClick={onClose}
              className="btn btn-xs btn-ghost btn-square"
              aria-label="Close settings drawer"
            >
              <X className="size-4" aria-hidden="true" />
            </button>
          </div>
          <div role="alert" className="alert alert-warning alert-soft text-xs">
            <AlertTriangle className="size-4 shrink-0" aria-hidden="true" />
            <span>Settings could not be loaded yet from the backend.</span>
          </div>
          <button
            type="button"
            onClick={onRetryLoadSettings}
            className="btn btn-sm btn-outline gap-1.5 self-start"
          >
            <RefreshCw className="size-3.5" aria-hidden="true" />
            <span>Retry Load Settings</span>
          </button>
        </div>
      );
    }
    return (
      <SettingsDrawerPanel
        settings={settings}
        onClose={onClose}
        onSaveSettings={onSaveSettings}
        onExportAntigravity={onExportAntigravity}
      />
    );
  }
  return null;
}

function DrawerScreenshotImage({
  relPath,
  alt,
  width,
  height,
  className,
}: {
  relPath: string;
  alt: string;
  width: number;
  height: number;
  className: string;
}) {
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setFailed(false);
  }, [relPath]);

  if (failed) {
    return (
      <div
        className={`${className} flex flex-col items-center justify-center gap-1 text-warning text-xs font-mono`}
      >
        <AlertTriangle className="size-4" aria-hidden="true" />
        <span>Missing</span>
      </div>
    );
  }

  return (
    <img
      src={screenshotUrl(relPath)}
      alt={alt}
      width={width}
      height={height}
      loading="lazy"
      onError={() => setFailed(true)}
      className={className}
    />
  );
}

function ReadinessDrawerPanel({
  snapshot,
  onClose,
  onOpenLightbox,
  onOpenCodeViewer,
  onLoadNudgeDraft,
  onCopyText,
}: {
  snapshot: DashboardSnapshot;
  onClose: () => void;
  onOpenLightbox: (relPath: string, caption: string) => void;
  onOpenCodeViewer: (relPath: string) => void;
  onLoadNudgeDraft: (text: string) => void;
  onCopyText: (text: string, label: string) => void;
}) {
  const handleLoadGapsAsNudge = () => {
    const allIssues = snapshot.report_readiness.flatMap((rr) => rr.issues);
    const summaryParts = allIssues.slice(0, 6).map((iss) => {
      const loc = iss.line != null ? `:${iss.line}` : "";
      return `${iss.file}${loc} [${iss.code}] ${iss.message}`;
    });
    const suffix = allIssues.length > 6 ? ` (+${allIssues.length - 6} more)` : "";
    onLoadNudgeDraft(
      `Fix report-skills.md compliance gaps before continuing: ${summaryParts.join("; ")}${suffix}`
    );
  };

  const writer = snapshot.report_agent;
  const writerAgeLabel =
    writer?.age_seconds != null
      ? writer.age_seconds < 60
        ? `${Math.round(writer.age_seconds)}s ago`
        : `${Math.floor(writer.age_seconds / 60)}m ago`
      : "no pass logged";
  const writerBadgeClass =
    writer?.status === "active"
      ? "badge badge-xs badge-success font-mono"
      : writer?.status === "stale"
        ? "badge badge-xs badge-warning font-mono"
        : "badge badge-xs badge-ghost font-mono";

  return (
    <div className="flex flex-col gap-4 h-full">
      <div className="flex items-center justify-between gap-2 border-b border-base-300 pb-3">
        <div className="flex items-center gap-2">
          <FileCheck2 className="size-4 text-base-content/80" aria-hidden="true" />
          <h2 className="text-sm font-semibold">
            Report Readiness &amp; Evidence Audit
          </h2>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="btn btn-xs btn-ghost btn-square"
          aria-label="Close report readiness drawer"
        >
          <X className="size-4" aria-hidden="true" />
        </button>
      </div>

      <div className="flex flex-col gap-2 bg-base-200 border border-base-300 rounded-box p-3">
        <div className="flex items-center justify-between">
          <div>
            <div className="text-xs font-mono text-base-content/70">
              report-skills.md Compliance · MODE={snapshot.targets_config.engagement.mode || "evidence-only"}
            </div>
            <div className="text-lg font-bold font-mono tabular-nums">
              {snapshot.overall_readiness_pct}% Ready
            </div>
          </div>
          <span
            className={
              snapshot.total_report_gaps === 0
                ? "badge badge-sm badge-success font-mono tabular-nums"
                : "badge badge-sm badge-warning font-mono tabular-nums"
            }
          >
            {snapshot.total_report_gaps} gaps
          </span>
        </div>
        <div className="flex flex-wrap gap-2">
          {snapshot.total_report_gaps > 0 && (
            <button
              type="button"
              onClick={handleLoadGapsAsNudge}
              className="btn btn-xs btn-warning btn-soft font-mono"
            >
              Load Gap Summary into Nudge
            </button>
          )}
          {snapshot.handoff_block && (
            <button
              type="button"
              onClick={() => onCopyText(snapshot.handoff_block, "Handoff block")}
              className="btn btn-xs btn-outline font-mono gap-1"
            >
              <Copy className="size-3" aria-hidden="true" />
              <span>Copy Handoff Block</span>
            </button>
          )}
        </div>
      </div>

      {/* Independent Report Agent (Writer) Status */}
      {writer && (
        <div className="bg-base-200 border border-base-300 rounded-box p-3 flex flex-col gap-2">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-semibold">Report Agent (15m Writer)</span>
            <span className={writerBadgeClass}>
              {writer.status.toUpperCase()}
            </span>
          </div>
          <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs font-mono text-base-content/75 tabular-nums">
            <span>Last pass: {writerAgeLabel}</span>
            <span>Passes: {writer.pass_count}</span>
            <span>
              Steps: {writer.prose_steps_count} prose / {writer.skeleton_steps_count} skeleton
            </span>
          </div>
          <div className="text-xs font-mono text-base-content/70">
            report.md:{" "}
            {writer.report_md_exists
              ? `${writer.report_md_size_bytes} bytes`
              : "not assembled yet"}
          </div>
          {writer.latest_summary && (
            <p className="text-xs text-base-content/80 break-words">
              {writer.latest_summary}
            </p>
          )}
          {writer.reported_gaps.length > 0 && (
            <ul className="flex flex-col gap-1 pt-1 border-t border-base-300">
              {writer.reported_gaps.map((gap, idx) => (
                <li key={idx} className="text-xs font-mono text-warning break-words">
                  - {gap}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {/* Per-target compliance */}
      <div className="flex flex-col gap-2">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-base-content/70">
          Per-Target Linter Checks
        </h3>
        {snapshot.report_readiness.length === 0 ? (
          <p className="text-xs font-mono text-base-content/60">
            No targets or working reports discovered yet.
          </p>
        ) : snapshot.report_readiness.map((rr) => {
          const rrBadgeClass =
            rr.error_count > 0
              ? "badge badge-xs badge-error font-mono tabular-nums"
              : rr.warning_count > 0
                ? "badge badge-xs badge-warning font-mono tabular-nums"
                : "badge badge-xs badge-success font-mono tabular-nums";
          return (
          <div
            key={rr.target}
            className="bg-base-200 border border-base-300 rounded-box p-3 flex flex-col gap-2"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono text-xs font-semibold">{rr.target}</span>
              <span className={rrBadgeClass}>
                {rr.readiness_pct}% ({rr.step_count} steps)
              </span>
            </div>

            {rr.issues.length === 0 ? (
              <p className="text-xs text-success flex items-center gap-1.5">
                <CheckCircle2 className="size-3.5" aria-hidden="true" />
                <span>All numbering, ASCII, image &amp; code checks passed.</span>
              </p>
            ) : (
              <ul className="flex flex-col gap-1.5">
                {rr.issues.map((iss, idx) => (
                  <li
                    key={idx}
                    className="text-xs font-mono bg-base-100 border border-base-300 rounded-field px-2 py-1.5 flex items-start gap-2"
                  >
                    {iss.severity === "error" ? (
                      <AlertOctagon
                        className="size-3.5 text-error shrink-0 mt-0.5"
                        aria-hidden="true"
                      />
                    ) : (
                      <AlertTriangle
                        className="size-3.5 text-warning shrink-0 mt-0.5"
                        aria-hidden="true"
                      />
                    )}
                    <div className="min-w-0 break-words">
                      <span className="font-semibold">{iss.code}</span>
                      {iss.line != null && (
                        <span className="text-base-content/60">
                          {" "}
                          (L{iss.line})
                        </span>
                      )}
                      : {iss.message}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
          );
        })}
      </div>

      {/* Unified Screenshot Gallery */}
      <div className="flex flex-col gap-2">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-base-content/70 flex items-center gap-1.5">
          <Image className="size-3.5" aria-hidden="true" />
          <span>Screenshot Gallery ({snapshot.screenshots.length})</span>
        </h3>
        {snapshot.screenshots.length === 0 ? (
          <p className="text-xs font-mono text-base-content/60">
            No screenshots found under screenshots/&lt;target&gt;/.
          </p>
        ) : (
          <div className="grid grid-cols-2 gap-2">
            {snapshot.screenshots.map((sh) => {
              const refBadgeClass = sh.referenced
                ? "badge badge-xs badge-success badge-soft font-mono"
                : "badge badge-xs badge-warning badge-soft font-mono";
              return (
              <button
                key={sh.rel_path}
                type="button"
                onClick={() => onOpenLightbox(sh.rel_path, sh.rel_path)}
                className="bg-base-200 border border-base-300 rounded-field overflow-hidden text-left hover:border-info cursor-pointer"
              >
                <DrawerScreenshotImage
                  relPath={sh.rel_path}
                  alt={sh.rel_path}
                  width={200}
                  height={120}
                  className="w-full h-24 object-cover bg-base-300"
                />
                <div className="p-1.5 flex items-center justify-between gap-1">
                  <span className="font-mono text-xs truncate">{sh.name}</span>
                  <span className={refBadgeClass}>
                    {sh.referenced ? "linked" : "unused"}
                  </span>
                </div>
              </button>
              );
            })}
          </div>
        )}
      </div>

      {/* Unified Code PoC Browser */}
      <div className="flex flex-col gap-2">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-base-content/70 flex items-center gap-1.5">
          <Code2 className="size-3.5" aria-hidden="true" />
          <span>Saved Code PoCs ({snapshot.code_files.length})</span>
        </h3>
        {snapshot.code_files.length === 0 ? (
          <p className="text-xs font-mono text-base-content/60">
            No scripts found under code/&lt;target&gt;/.
          </p>
        ) : (
          <ul className="list bg-base-200 border border-base-300 rounded-box divide-y divide-base-300">
            {snapshot.code_files.map((cf) => (
              <li
                key={cf.rel_path}
                className="list-row py-2 px-3 items-center justify-between"
              >
                <div className="min-w-0">
                  <div className="font-mono text-xs truncate">{cf.rel_path}</div>
                  <div className="font-mono text-xs text-base-content/55 tabular-nums">
                    {cf.size_bytes} bytes · {cf.referenced ? "linked" : "unlinked"}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => onOpenCodeViewer(cf.rel_path)}
                  className="btn btn-xs btn-outline"
                >
                  View
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

function NodeInspectorPanel({
  node,
  snapshot,
  onClose,
  onSaveNodeOverride,
  onResetNodePosition,
  onDeleteEdge,
  onOpenLightbox,
  onCopyText,
}: {
  node: TopologyNodeData;
  snapshot: DashboardSnapshot;
  onClose: () => void;
  onSaveNodeOverride: (
    nodeId: string,
    patch: Partial<TopologyNodeData> & { deleted?: boolean }
  ) => Promise<boolean>;
  onResetNodePosition: (nodeId: string) => Promise<boolean>;
  onDeleteEdge: (edgeId: string) => Promise<boolean>;
  onOpenLightbox: (relPath: string, caption: string) => void;
  onCopyText: (text: string, label: string) => void;
}) {
  const [label, setLabel] = useState(node.label);
  const [ip, setIp] = useState(node.ip);
  const [nodeType, setNodeType] = useState(node.node_type);
  const [status, setStatus] = useState<TopologyNodeStatus>(node.status);
  const [role, setRole] = useState(node.role);
  const [notes, setNotes] = useState(node.notes);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deletingEdgeId, setDeletingEdgeId] = useState<string | null>(null);

  // Sync form state only when switching to a different node ID so live WS updates never wipe unsaved edits
  useEffect(() => {
    setLabel(node.label);
    setIp(node.ip);
    setNodeType(node.node_type);
    setStatus(node.status);
    setRole(node.role);
    setNotes(node.notes);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [node.id]);

  const connectedEdges = snapshot.topology.edges.filter(
    (e) => e.source === node.id || e.target === node.id
  );

  const linkedReportSteps = snapshot.confirmed_steps.filter(
    (st) => st.target === node.id && node.linked_steps.includes(st.number)
  );

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await onSaveNodeOverride(node.id, {
        label,
        ip,
        node_type: nodeType,
        status,
        role,
        notes,
      });
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={handleSave} className="flex flex-col gap-3">
      <div className="flex items-center justify-between gap-2 border-b border-base-300 pb-3">
        <div className="min-w-0">
          <h2 className="text-sm font-semibold font-mono truncate">
            Node Inspector: {node.id}
          </h2>
          <p className="text-xs font-mono text-base-content/60">
            Persists to topology-overrides.json
          </p>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="btn btn-xs btn-ghost btn-square"
          aria-label="Close node inspector drawer"
        >
          <X className="size-4" aria-hidden="true" />
        </button>
      </div>

      <fieldset className="fieldset min-w-0 bg-base-200 border border-base-300 rounded-box p-3 gap-2">
        <legend className="fieldset-legend text-xs">Identity &amp; Status</legend>

        <label className="label text-xs" htmlFor="node-label-input">
          Display Label
        </label>
        <input
          id="node-label-input"
          type="text"
          className="input input-sm w-full font-mono"
          value={label}
          onChange={(e) => setLabel(e.target.value)}
        />

        <label className="label text-xs" htmlFor="node-ip-input">
          IP / Hostname
        </label>
        <input
          id="node-ip-input"
          type="text"
          className="input input-sm w-full font-mono"
          value={ip}
          onChange={(e) => setIp(e.target.value)}
        />

        <label className="label text-xs" htmlFor="node-type-select">
          Subsystem Icon / Type
        </label>
        <select
          id="node-type-select"
          className="select select-sm w-full"
          value={nodeType}
          onChange={(e) => setNodeType(e.target.value)}
        >
          {NODE_TYPES.map((t) => (
            <option key={t.value} value={t.value}>
              [{t.category}] {t.label}
            </option>
          ))}
        </select>

        <label className="label text-xs" htmlFor="node-status-select">
          Compromise Status
        </label>
        <select
          id="node-status-select"
          className="select select-sm w-full"
          value={status}
          onChange={(e) => setStatus(e.target.value as TopologyNodeStatus)}
        >
          {(
            [
              "Unscanned",
              "Enumerated",
              "User",
              "Root/Admin",
              "Flagged",
              "Attacker",
            ] as TopologyNodeStatus[]
          ).map((st) => (
            <option key={st} value={st}>
              {st}
            </option>
          ))}
        </select>

        <label className="label text-xs" htmlFor="node-role-input">
          Role
        </label>
        <input
          id="node-role-input"
          type="text"
          className="input input-sm w-full"
          value={role}
          onChange={(e) => setRole(e.target.value)}
        />

        <label className="label text-xs" htmlFor="node-notes-input">
          Operator Notes
        </label>
        <textarea
          id="node-notes-input"
          className="textarea textarea-sm w-full h-20"
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
        />
      </fieldset>

      <div className="flex flex-wrap gap-2">
        <button
          type="submit"
          disabled={saving || deleting}
          className="btn btn-sm btn-neutral gap-1.5 flex-1"
        >
          <Save className="size-3.5" aria-hidden="true" />
          <span>Save Override</span>
        </button>
        <button
          type="button"
          disabled={saving || deleting}
          onClick={async () => {
            setSaving(true);
            try {
              await onResetNodePosition(node.id);
            } finally {
              setSaving(false);
            }
          }}
          className="btn btn-sm btn-outline gap-1.5"
        >
          <RotateCcw className="size-3.5" aria-hidden="true" />
          <span>Reset Pos</span>
        </button>
        {node.custom && (
          <button
            type="button"
            disabled={saving || deleting}
            onClick={async () => {
              setDeleting(true);
              try {
                const ok = await onSaveNodeOverride(node.id, { deleted: true });
                if (ok) onClose();
              } finally {
                setDeleting(false);
              }
            }}
            className="btn btn-sm btn-error btn-outline btn-square"
            aria-label="Delete custom node"
          >
            <Trash2 className="size-3.5" aria-hidden="true" />
          </button>
        )}
      </div>

      {/* Ports & AI Endpoints */}
      {(node.ports.length > 0 || node.ai_endpoints.length > 0) && (
        <div className="bg-base-200 border border-base-300 rounded-box p-3 flex flex-col gap-2">
          <h3 className="text-xs font-semibold">Ports &amp; AI Endpoints</h3>
          {node.ports.length > 0 && (
            <div className="flex flex-wrap gap-1">
              {node.ports.map((p) => (
                <span key={p} className="badge badge-sm font-mono">
                  {p}
                </span>
              ))}
            </div>
          )}
          {node.ai_endpoints.length > 0 && (
            <div className="flex flex-col gap-1">
              {node.ai_endpoints.map((ep) => (
                <div
                  key={ep}
                  className="flex items-center justify-between gap-2 bg-base-100 px-2 py-1 rounded-field text-xs font-mono"
                >
                  <span className="truncate">{ep}</span>
                  <button
                    type="button"
                    onClick={() => onCopyText(ep, "Endpoint")}
                    className="btn btn-xs btn-ghost btn-square"
                    aria-label={`Copy endpoint ${ep}`}
                  >
                    <Copy className="size-3" aria-hidden="true" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Associated Credentials */}
      {node.credentials.length > 0 && (
        <div className="bg-base-200 border border-base-300 rounded-box p-3 flex flex-col gap-1.5">
          <h3 className="text-xs font-semibold">Associated Credentials</h3>
          {node.credentials.map((c) => (
            <div key={c} className="text-xs font-mono">
              {c}
            </div>
          ))}
        </div>
      )}

      {/* Linked Working-Report Steps */}
      {node.linked_steps.length > 0 && (
        <div className="bg-base-200 border border-base-300 rounded-box p-3 flex flex-col gap-1.5">
          <h3 className="text-xs font-semibold">
            Linked Report Steps ({node.linked_steps.length})
          </h3>
          {linkedReportSteps.length > 0 ? (
            <ul className="flex flex-col gap-1">
              {linkedReportSteps.map((st, idx) => (
                <li
                  key={`${st.target}-${st.number}-${idx}`}
                  className="text-xs font-mono bg-base-100 px-2 py-1 rounded-field flex items-start gap-1.5"
                >
                  <span className="font-semibold shrink-0">{st.number})</span>
                  <span className="break-words min-w-0">{st.title}</span>
                </li>
              ))}
            </ul>
          ) : (
            <div className="flex flex-wrap gap-1">
              {node.linked_steps.map((num) => (
                <span key={num} className="badge badge-xs badge-outline font-mono">
                  Step {num}
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Linked Screenshots */}
      {node.linked_screenshots.length > 0 && (
        <div className="bg-base-200 border border-base-300 rounded-box p-3 flex flex-col gap-2">
          <h3 className="text-xs font-semibold">
            Linked Report Screenshots ({node.linked_screenshots.length})
          </h3>
          <div className="grid grid-cols-2 gap-2">
            {node.linked_screenshots.map((sh) => (
              <button
                key={sh}
                type="button"
                onClick={() => onOpenLightbox(sh, `${node.label} · ${sh}`)}
                className="rounded-field overflow-hidden border border-base-300 cursor-pointer"
              >
                <DrawerScreenshotImage
                  relPath={sh}
                  alt={sh}
                  width={180}
                  height={100}
                  className="w-full h-20 object-cover bg-base-300"
                />
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Connected Edges */}
      {connectedEdges.length > 0 && (
        <div className="bg-base-200 border border-base-300 rounded-box p-3 flex flex-col gap-1.5">
          <h3 className="text-xs font-semibold">Connected Edges</h3>
          {connectedEdges.map((edge) => (
            <div
              key={edge.id}
              className="flex items-center justify-between gap-2 text-xs font-mono bg-base-100 px-2 py-1 rounded-field min-w-0"
            >
              <span className="truncate min-w-0">
                {edge.source} -&gt; {edge.target} ({edge.label || edge.kind})
              </span>
              <button
                type="button"
                disabled={deletingEdgeId === edge.id}
                onClick={async () => {
                  setDeletingEdgeId(edge.id);
                  try {
                    await onDeleteEdge(edge.id);
                  } finally {
                    setDeletingEdgeId(null);
                  }
                }}
                className="btn btn-xs btn-ghost btn-square text-error shrink-0"
                aria-label={`Remove edge ${edge.id}`}
              >
                <Trash2 className="size-3" aria-hidden="true" />
              </button>
            </div>
          ))}
        </div>
      )}
    </form>
  );
}

function SettingsDrawerPanel({
  settings,
  onClose,
  onSaveSettings,
  onExportAntigravity,
}: {
  settings: PublicSettings;
  onClose: () => void;
  onSaveSettings: (
    patch: Partial<PublicSettings> & {
      observer_api_key?: string;
      clear_observer_api_key?: boolean;
    }
  ) => Promise<boolean>;
  onExportAntigravity: () => Promise<void>;
}) {
  const [mode, setMode] = useState<ObserverMode>(settings.observer_mode);
  const [baseUrl, setBaseUrl] = useState(settings.observer_base_url);
  const [model, setModel] = useState(settings.observer_model);
  const [apiKey, setApiKey] = useState("");
  const [autoAnalyze, setAutoAnalyze] = useState(settings.observer_auto_analyze);
  const [idleMinsInput, setIdleMinsInput] = useState(String(settings.idle_threshold_minutes));
  const [loopCountInput, setLoopCountInput] = useState(String(settings.loop_threshold_count));
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setMode(settings.observer_mode);
    setBaseUrl(settings.observer_base_url);
    setModel(settings.observer_model);
    setAutoAnalyze(settings.observer_auto_analyze);
    setIdleMinsInput(String(settings.idle_threshold_minutes));
    setLoopCountInput(String(settings.loop_threshold_count));
  }, [settings]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const parsedIdle = Number.parseInt(idleMinsInput, 10);
    const parsedLoop = Number.parseInt(loopCountInput, 10);
    const clampedIdle = Number.isNaN(parsedIdle)
      ? settings.idle_threshold_minutes
      : Math.min(120, Math.max(1, parsedIdle));
    const clampedLoop = Number.isNaN(parsedLoop)
      ? settings.loop_threshold_count
      : Math.min(20, Math.max(2, parsedLoop));

    setSaving(true);
    try {
      const ok = await onSaveSettings({
        observer_mode: mode,
        observer_base_url: baseUrl.trim(),
        observer_model: model.trim(),
        observer_api_key: apiKey || undefined,
        observer_auto_analyze: autoAnalyze,
        idle_threshold_minutes: clampedIdle,
        loop_threshold_count: clampedLoop,
      });
      if (ok) {
        setApiKey("");
        setIdleMinsInput(String(clampedIdle));
        setLoopCountInput(String(clampedLoop));
      }
    } finally {
      setSaving(false);
    }
  };

  const handleClearApiKey = async () => {
    setSaving(true);
    try {
      const ok = await onSaveSettings({ clear_observer_api_key: true });
      if (ok) setApiKey("");
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-4">
      <div className="flex items-center justify-between gap-2 border-b border-base-300 pb-3">
        <div className="flex items-center gap-2">
          <Settings className="size-4 text-base-content/80" aria-hidden="true" />
          <h2 className="text-sm font-semibold">Observer &amp; Threshold Settings</h2>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="btn btn-xs btn-ghost btn-square"
          aria-label="Close settings drawer"
        >
          <X className="size-4" aria-hidden="true" />
        </button>
      </div>

      <fieldset className="fieldset min-w-0 bg-base-200 border border-base-300 rounded-box p-3 gap-2">
        <legend className="fieldset-legend text-xs">Pluggable Observer AI</legend>

        <label className="label text-xs" htmlFor="observer-mode-select">
          Provider Mode
        </label>
        <select
          id="observer-mode-select"
          className="select select-sm w-full"
          value={mode}
          onChange={(e) => setMode(e.target.value as ObserverMode)}
        >
          <option value="deterministic">4. Deterministic Only (Zero LLM)</option>
          <option value="openai_compat">
            1. OpenAI-Compatible API (DeepSeek / Mistral / Ollama)
          </option>
          <option value="cli_runner">2. CLI Subprocess Runner</option>
          <option value="antigravity">3. Antigravity Bridge (Dropbox + REST)</option>
        </select>

        {mode === "openai_compat" && (
          <>
            <label className="label text-xs" htmlFor="observer-url-input">
              Base URL
            </label>
            <input
              id="observer-url-input"
              type="url"
              required
              className="input input-sm w-full font-mono"
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              placeholder="https://api.deepseek.com/v1"
            />

            <label className="label text-xs" htmlFor="observer-model-input">
              Model Name
            </label>
            <input
              id="observer-model-input"
              type="text"
              className="input input-sm w-full font-mono"
              value={model}
              onChange={(e) => setModel(e.target.value)}
              placeholder="deepseek-chat"
            />

            <label className="label text-xs" htmlFor="observer-key-input">
              API Key{" "}
              {settings.observer_has_api_key ? "(stored in memory)" : "(unset)"}
            </label>
            <div className="join w-full">
              <input
                id="observer-key-input"
                type="password"
                className="input input-sm join-item flex-1 min-w-0 font-mono"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder="Leave blank to keep existing key"
              />
              {settings.observer_has_api_key && (
                <button
                  type="button"
                  disabled={saving}
                  onClick={() => void handleClearApiKey()}
                  className="btn btn-sm btn-outline btn-error join-item"
                >
                  Clear
                </button>
              )}
            </div>
            <p className="label text-xs whitespace-normal break-words">
              Keys stay in container memory/env and are never written to shared disk.
            </p>
          </>
        )}

        {mode === "cli_runner" && (
          <>
            <label className="label text-xs" htmlFor="observer-cli-input">
              CLI Command (env-configured, read-only)
            </label>
            <input
              id="observer-cli-input"
              type="text"
              disabled
              className="input input-sm w-full font-mono"
              value={settings.observer_cli_cmd || "(unset — set OBSERVER_CLI_CMD in .env)"}
            />
            <p className="label text-xs whitespace-normal break-words">
              Configured exclusively via OBSERVER_CLI_CMD in .env to prevent remote command injection.
            </p>
          </>
        )}

        {mode === "antigravity" && (
          <div className="bg-base-100 border border-base-300 rounded-field p-2.5 flex flex-col gap-2 text-xs">
            <p className="text-base-content/80">
              Writes snapshot to{" "}
              <code className="font-mono">.dashboard/state/observer-request.json</code>{" "}
              and reads insights from{" "}
              <code className="font-mono">observer-insights.json</code> or{" "}
              <code className="font-mono">POST /api/observer/insights</code>.
            </p>
            <button
              type="button"
              onClick={() => void onExportAntigravity()}
              className="btn btn-xs btn-outline gap-1.5 self-start"
            >
              <RefreshCw className="size-3" aria-hidden="true" />
              <span>Export Snapshot Now</span>
            </button>
          </div>
        )}

        <label className="label cursor-pointer justify-start gap-2.5 pt-2">
          <input
            type="checkbox"
            className="toggle toggle-sm"
            checked={autoAnalyze}
            onChange={(e) => setAutoAnalyze(e.target.checked)}
          />
          <span className="text-xs">Auto-analyze on debounced workspace changes</span>
        </label>
      </fieldset>

      <fieldset className="fieldset min-w-0 bg-base-200 border border-base-300 rounded-box p-3 gap-2">
        <legend className="fieldset-legend text-xs flex items-center gap-1.5">
          <SlidersHorizontal className="size-3" aria-hidden="true" />
          <span>Deterministic Heuristics</span>
        </legend>

        <label className="label text-xs" htmlFor="idle-threshold-input">
          Idle Alert Threshold (minutes)
        </label>
        <input
          id="idle-threshold-input"
          type="number"
          min={1}
          max={120}
          required
          className="input input-sm w-full font-mono tabular-nums"
          value={idleMinsInput}
          onChange={(e) => setIdleMinsInput(e.target.value)}
        />

        <label className="label text-xs" htmlFor="loop-threshold-input">
          Repeated-Failure Loop Threshold (consecutive fails)
        </label>
        <input
          id="loop-threshold-input"
          type="number"
          min={2}
          max={20}
          required
          className="input input-sm w-full font-mono tabular-nums"
          value={loopCountInput}
          onChange={(e) => setLoopCountInput(e.target.value)}
        />
      </fieldset>

      <button type="submit" disabled={saving} className="btn btn-sm btn-neutral gap-1.5">
        <Save className="size-3.5" aria-hidden="true" />
        <span>Save Settings</span>
      </button>
    </form>
  );
}

/* -------------------------------------------------------------------------- */
/* Native <dialog className="modal"> Modals                                   */
/* -------------------------------------------------------------------------- */

function useDialogSync(open: boolean) {
  const ref = useRef<HTMLDialogElement | null>(null);
  useEffect(() => {
    const dlg = ref.current;
    if (!dlg) return;
    if (open && !dlg.open) {
      dlg.showModal();
    } else if (!open && dlg.open) {
      dlg.close();
    }
  }, [open]);
  return ref;
}

export function InterruptModal({
  open,
  tmuxTarget,
  onClose,
  onConfirmInterrupt,
}: {
  open: boolean;
  tmuxTarget: string | null;
  onClose: () => void;
  onConfirmInterrupt: (
    mode: "soft_escape" | "hard_sigint",
    followup: string
  ) => Promise<boolean>;
}) {
  const ref = useDialogSync(open);
  const [mode, setMode] = useState<"soft_escape" | "hard_sigint">("soft_escape");
  const [followup, setFollowup] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!open) {
      setMode("soft_escape");
      setFollowup("");
    }
  }, [open]);

  const handleConfirm = async () => {
    setSubmitting(true);
    try {
      const ok = await onConfirmInterrupt(mode, followup);
      if (ok) {
        setFollowup("");
        onClose();
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <dialog
      ref={ref}
      id="interrupt-modal"
      className="modal"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClose={() => {
        if (open) onClose();
      }}
    >
      <div className="modal-box max-w-lg flex flex-col gap-3">
        <div className="flex items-center gap-2 text-error">
          <OctagonX className="size-5" aria-hidden="true" />
          <h3 className="text-base font-bold">Guarded Agent Interrupt</h3>
        </div>

        <div role="alert" className="alert alert-warning alert-soft py-2 text-xs">
          <AlertTriangle className="size-4 shrink-0" aria-hidden="true" />
          <span>
            Target allowlisted tmux pane:{" "}
            <strong className="font-mono">{tmuxTarget || "unconfigured"}</strong>.
            Only this pane can receive the signal.
          </span>
        </div>

        <fieldset className="fieldset gap-2">
          <legend className="fieldset-legend text-xs">Interrupt Signal Mode</legend>

          <label className="label cursor-pointer justify-start gap-2.5 bg-base-200 border border-base-300 rounded-field p-2.5">
            <input
              type="radio"
              name="interrupt_mode"
              className="radio radio-sm"
              checked={mode === "soft_escape"}
              onChange={() => setMode("soft_escape")}
            />
            <span className="text-xs">
              <strong className="font-mono">Soft Cancel (Esc)</strong> — cancels
              active generation/input in OpenCode or Mistral Vibe TUIs.
            </span>
          </label>

          <label className="label cursor-pointer justify-start gap-2.5 bg-base-200 border border-base-300 rounded-field p-2.5">
            <input
              type="radio"
              name="interrupt_mode"
              className="radio radio-sm radio-error"
              checked={mode === "hard_sigint"}
              onChange={() => setMode("hard_sigint")}
            />
            <span className="text-xs">
              <strong className="font-mono">Hard Interrupt (Ctrl+C)</strong> —
              terminates a hung shell or tool call immediately.
            </span>
          </label>

          <label className="label text-xs pt-1" htmlFor="interrupt-followup-input">
            Optional Follow-Up Nudge (sent 500ms after interrupt)
          </label>
          <textarea
            id="interrupt-followup-input"
            className="textarea textarea-sm w-full font-mono text-xs h-20"
            value={followup}
            onChange={(e) => setFollowup(e.target.value)}
            placeholder="e.g., Skip brute-forcing /api/chat and enumerate MCP tools instead."
          />
        </fieldset>

        <div className="modal-action mt-1">
          <button
            type="button"
            onClick={onClose}
            className="btn btn-sm btn-ghost"
          >
            Cancel
          </button>
          <button
            type="button"
            disabled={submitting || !tmuxTarget}
            onClick={() => void handleConfirm()}
            className="btn btn-sm btn-error gap-1.5"
          >
            {submitting ? (
              <span className="loading loading-spinner loading-xs" />
            ) : (
              <OctagonX className="size-3.5" aria-hidden="true" />
            )}
            <span>
              Confirm {mode === "soft_escape" ? "Esc" : "Ctrl+C"}
            </span>
          </button>
        </div>
      </div>
      <form method="dialog" className="modal-backdrop">
        <button type="submit" onClick={onClose}>
          close
        </button>
      </form>
    </dialog>
  );
}

export function CredentialsModal({
  open,
  snapshot,
  onClose,
  onUpdateObjectiveStatus,
  onCopyText,
}: {
  open: boolean;
  snapshot: DashboardSnapshot | null;
  onClose: () => void;
  onUpdateObjectiveStatus: (
    objectiveId: string,
    status: "pending" | "in_progress" | "completed"
  ) => void;
  onCopyText: (text: string, label: string) => void;
}) {
  const ref = useDialogSync(open);
  const [revealed, setRevealed] = useState<Record<string, boolean>>({});

  useEffect(() => {
    if (!open) {
      setRevealed({});
    }
  }, [open]);

  const flags = snapshot?.flags ?? [];
  const creds = snapshot?.targets_config.credentials ?? [];
  const objs = snapshot?.targets_config.objectives ?? [];

  return (
    <dialog
      ref={ref}
      id="creds-objectives-modal"
      className="modal"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClose={() => {
        if (open) onClose();
      }}
    >
      <div className="modal-box w-11/12 max-w-4xl flex flex-col gap-4">
        <div className="flex items-center justify-between">
          <h3 className="text-base font-bold flex items-center gap-2">
            <KeyRound className="size-4 text-base-content/80" aria-hidden="true" />
            <span>Flags (flags.txt), Credentials &amp; Objectives</span>
          </h3>
          <button
            type="button"
            onClick={onClose}
            className="btn btn-xs btn-ghost btn-square"
            aria-label="Close credentials and objectives modal"
          >
            <X className="size-4" aria-hidden="true" />
          </button>
        </div>

        <div className="flex flex-col gap-2 min-w-0">
          <h4 className="text-xs font-semibold uppercase tracking-wide text-base-content/70 flex items-center gap-1.5">
            <Flag className="size-3.5 text-success" aria-hidden="true" />
            <span>Captured Flags — Submission Handoff ({flags.length})</span>
          </h4>
          <div className="max-w-full overflow-x-auto rounded-box border border-base-300">
            <table className="table table-sm">
              <thead>
                <tr className="font-mono text-xs">
                  <th>Flag</th>
                  <th>Host / IP</th>
                  <th>Value</th>
                  <th>Parity</th>
                  <th>Copy</th>
                </tr>
              </thead>
              <tbody className="font-mono text-xs">
                {flags.map((f) => {
                  const parityBadge =
                    f.source === "flags.txt" && f.in_working_report
                      ? "badge badge-xs badge-success"
                      : "badge badge-xs badge-warning";
                  const parityLabel =
                    f.source === "flags.txt"
                      ? f.in_working_report
                        ? "flags.txt + report"
                        : "missing in report"
                      : "missing in flags.txt";
                  return (
                    <tr key={f.id}>
                      <td>
                        <div>{f.flag_name || "-"}</div>
                        {f.time && (
                          <div className="text-[11px] text-base-content/55 tabular-nums">
                            {f.time}
                          </div>
                        )}
                      </td>
                      <td>
                        {f.hostname || f.target || "-"}
                        {f.ip ? ` (${f.ip})` : ""}
                      </td>
                      <td className="[font-variant-ligatures:none] break-all">
                        {f.flag_contents}
                      </td>
                      <td>
                        <span className={parityBadge}>{parityLabel}</span>
                      </td>
                      <td>
                        <button
                          type="button"
                          onClick={() =>
                            onCopyText(f.flag_contents, f.flag_name || "Flag")
                          }
                          className="btn btn-xs btn-ghost btn-square"
                          aria-label={`Copy flag ${f.flag_name || f.id}`}
                        >
                          <Copy className="size-3.5" aria-hidden="true" />
                        </button>
                      </td>
                    </tr>
                  );
                })}
                {flags.length === 0 && (
                  <tr>
                    <td colSpan={5} className="text-center text-base-content/60 py-3">
                      No flags recorded in flags.txt or working reports yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="flex flex-col gap-2 min-w-0">
          <h4 className="text-xs font-semibold uppercase tracking-wide text-base-content/70">
            Credentials — targets.txt + credentials.md ({creds.length})
          </h4>
          <div className="max-w-full overflow-x-auto rounded-box border border-base-300">
            <table className="table table-sm">
              <thead>
                <tr className="font-mono text-xs">
                  <th>User</th>
                  <th>Secret / Key Path</th>
                  <th>Scope</th>
                  <th>Source</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody className="font-mono text-xs">
                {creds.map((c) => {
                  const isShown = Boolean(revealed[c.id]);
                  return (
                    <tr key={c.id}>
                      <td>{c.user}</td>
                      <td className="[font-variant-ligatures:none]">
                        {isShown ? c.secret : "••••••••••••"}
                      </td>
                      <td>{c.scope || "-"}</td>
                      <td>
                        <span className="badge badge-xs badge-ghost font-mono">
                          {c.source}
                        </span>
                      </td>
                      <td className="flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() =>
                            setRevealed((prev) => ({ ...prev, [c.id]: !prev[c.id] }))
                          }
                          className="btn btn-xs btn-ghost btn-square"
                          aria-label={isShown ? `Mask secret for ${c.user}` : `Reveal secret for ${c.user}`}
                        >
                          {isShown ? (
                            <EyeOff className="size-3.5" aria-hidden="true" />
                          ) : (
                            <Eye className="size-3.5" aria-hidden="true" />
                          )}
                        </button>
                        <button
                          type="button"
                          onClick={() => onCopyText(c.secret, `Secret for ${c.user}`)}
                          className="btn btn-xs btn-ghost btn-square"
                          aria-label={`Copy secret for ${c.user}`}
                        >
                          <Copy className="size-3.5" aria-hidden="true" />
                        </button>
                      </td>
                    </tr>
                  );
                })}
                {creds.length === 0 && (
                  <tr>
                    <td colSpan={5} className="text-center text-base-content/60 py-3">
                      No credentials defined in targets.txt or credentials.md.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="flex flex-col gap-2 min-w-0">
          <h4 className="text-xs font-semibold uppercase tracking-wide text-base-content/70">
            Objectives &amp; Exam Questions ({objs.length})
          </h4>
          <div className="max-w-full overflow-x-auto rounded-box border border-base-300">
            <table className="table table-sm">
              <thead>
                <tr className="font-mono text-xs">
                  <th>ID</th>
                  <th>Target</th>
                  <th>Objective</th>
                  <th>Status / Flag</th>
                </tr>
              </thead>
              <tbody className="text-xs">
                {objs.map((o) => (
                  <tr key={o.id}>
                    <td className="font-mono">{o.id}</td>
                    <td className="font-mono">{o.target || "-"}</td>
                    <td>{o.label}</td>
                    <td>
                      <div className="flex items-center gap-1.5 flex-wrap">
                        <select
                          aria-label={`Status for objective ${o.id}`}
                          className="select select-xs font-mono w-auto"
                          value={o.status}
                          onChange={(e) =>
                            onUpdateObjectiveStatus(
                              o.id,
                              e.target.value as "pending" | "in_progress" | "completed"
                            )
                          }
                        >
                          <option value="pending">pending</option>
                          <option value="in_progress">in_progress</option>
                          <option value="completed">completed</option>
                        </select>
                        {o.flag_value && (
                          <button
                            type="button"
                            onClick={() => onCopyText(o.flag_value!, `Flag ${o.id}`)}
                            className="badge badge-xs badge-outline font-mono [font-variant-ligatures:none] cursor-pointer"
                          >
                            {o.flag_value}
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
                {objs.length === 0 && (
                  <tr>
                    <td colSpan={4} className="text-center text-base-content/60 py-3 font-mono">
                      No objectives defined under [OBJECTIVES] in targets.txt.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="modal-action mt-0">
          <button type="button" onClick={onClose} className="btn btn-sm">
            Close
          </button>
        </div>
      </div>
      <form method="dialog" className="modal-backdrop">
        <button type="submit" onClick={onClose}>
          close
        </button>
      </form>
    </dialog>
  );
}

export function PreflightModal({
  open,
  snapshot,
  onClose,
}: {
  open: boolean;
  snapshot: DashboardSnapshot | null;
  onClose: () => void;
}) {
  const ref = useDialogSync(open);
  const pf = snapshot?.preflight;

  return (
    <dialog
      ref={ref}
      id="preflight-modal"
      className="modal"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClose={() => {
        if (open) onClose();
      }}
    >
      <div className="modal-box max-w-2xl flex flex-col gap-3">
        <div className="flex items-center justify-between">
          <h3 className="text-base font-bold">Pre-Flight Path Verification</h3>
          <button
            type="button"
            onClick={onClose}
            className="btn btn-xs btn-ghost btn-square"
            aria-label="Close pre-flight modal"
          >
            <X className="size-4" aria-hidden="true" />
          </button>
        </div>

        {!pf?.present ? (
          <div role="alert" className="alert alert-warning alert-soft text-xs">
            <AlertTriangle className="size-4 shrink-0" aria-hidden="true" />
            <span>
              No <code className="font-mono">.dashboard/telemetry/preflight.json</code>{" "}
              found yet. Run{" "}
              <code className="font-mono">
                python3 kali-collector.py --targets /mnt/hgfs/.../targets.txt --check-preflight
              </code>{" "}
              inside Kali before starting recon.
            </span>
          </div>
        ) : (
          <>
            <div className="text-xs font-mono text-base-content/70 flex flex-wrap gap-3">
              <span>Agent: {pf.agent}</span>
              <span>Checked: {pf.ts || "unknown"}</span>
              <span>tmux: {pf.tmux_target || "disabled"}</span>
            </div>
            <div className="max-w-full overflow-x-auto rounded-box border border-base-300">
              <table className="table table-sm">
                <thead>
                  <tr className="font-mono text-xs">
                    <th>Key</th>
                    <th>Path</th>
                    <th>Status</th>
                    <th>Detail</th>
                  </tr>
                </thead>
                <tbody className="font-mono text-xs">
                  {pf.checks.map((c, idx) => {
                    const checkClass = c.ok
                      ? "badge badge-xs badge-success"
                      : c.required
                        ? "badge badge-xs badge-error"
                        : "badge badge-xs badge-warning";
                    return (
                    <tr key={`${c.key}-${idx}`}>
                      <td>{c.key}</td>
                      <td className="break-all">{c.path}</td>
                      <td>
                        <span className={checkClass}>
                          {c.ok ? "OK" : c.required ? "FAIL" : "WARN"}
                        </span>
                      </td>
                      <td>{c.message}</td>
                    </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </>
        )}

        <div className="modal-action mt-0">
          <button type="button" onClick={onClose} className="btn btn-sm">
            Close
          </button>
        </div>
      </div>
      <form method="dialog" className="modal-backdrop">
        <button type="submit" onClick={onClose}>
          close
        </button>
      </form>
    </dialog>
  );
}

export function LightboxModal({
  screenshot,
  onClose,
  onCopyText,
}: {
  screenshot: { relPath: string; caption: string } | null;
  onClose: () => void;
  onCopyText: (text: string, label: string) => void;
}) {
  const ref = useDialogSync(Boolean(screenshot));
  const [imgError, setImgError] = useState(false);

  useEffect(() => {
    setImgError(false);
  }, [screenshot?.relPath]);

  return (
    <dialog
      ref={ref}
      id="lightbox-modal"
      className="modal"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClose={() => {
        if (screenshot) onClose();
      }}
    >
      <div className="modal-box w-11/12 max-w-5xl flex flex-col gap-3">
        <div className="flex items-center justify-between gap-2">
          <div className="min-w-0">
            <h3 className="text-sm font-semibold truncate">
              {screenshot?.caption || "Screenshot"}
            </h3>
            <p className="text-xs font-mono text-base-content/60 truncate">
              {screenshot?.relPath}
            </p>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            {screenshot && (
              <button
                type="button"
                onClick={() =>
                  onCopyText(`![${screenshot.caption}](${screenshot.relPath})`, "Markdown link")
                }
                className="btn btn-xs btn-outline gap-1"
              >
                <Copy className="size-3" aria-hidden="true" />
                <span>Copy MD Link</span>
              </button>
            )}
            <button
              type="button"
              onClick={onClose}
              className="btn btn-xs btn-ghost btn-square"
              aria-label="Close screenshot lightbox"
            >
              <X className="size-4" aria-hidden="true" />
            </button>
          </div>
        </div>

        {screenshot && (
          <div className="bg-base-300 rounded-box p-2 flex items-center justify-center max-h-[72vh] overflow-auto">
            {imgError ? (
              <div role="alert" className="alert alert-error alert-soft text-xs my-6">
                <AlertOctagon className="size-4 shrink-0" aria-hidden="true" />
                <span className="font-mono break-all">
                  Unable to load screenshot: {screenshot.relPath}
                </span>
              </div>
            ) : (
              <img
                src={screenshotUrl(screenshot.relPath)}
                alt={screenshot.caption}
                width={1280}
                height={720}
                onError={() => setImgError(true)}
                className="w-full max-h-[68vh] object-contain rounded-field"
              />
            )}
          </div>
        )}
      </div>
      <form method="dialog" className="modal-backdrop">
        <button type="submit" onClick={onClose}>
          close
        </button>
      </form>
    </dialog>
  );
}

export function CodeViewerModal({
  codeState,
  onClose,
  onCopyText,
}: {
  codeState: { relPath: string; content: string; loading: boolean; error?: string } | null;
  onClose: () => void;
  onCopyText: (text: string, label: string) => void;
}) {
  const ref = useDialogSync(Boolean(codeState));

  return (
    <dialog
      ref={ref}
      id="code-viewer-modal"
      className="modal"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClose={() => {
        if (codeState) onClose();
      }}
    >
      <div className="modal-box w-11/12 max-w-4xl flex flex-col gap-3">
        <div className="flex items-center justify-between gap-2">
          <h3 className="text-sm font-semibold font-mono truncate flex items-center gap-2">
            <Code2 className="size-4 text-base-content/80 shrink-0" aria-hidden="true" />
            <span className="truncate">{codeState?.relPath}</span>
          </h3>
          <div className="flex items-center gap-1.5 shrink-0">
            {codeState && !codeState.loading && !codeState.error && (
              <button
                type="button"
                onClick={() => onCopyText(codeState.content, codeState.relPath)}
                className="btn btn-xs btn-outline gap-1"
              >
                <Copy className="size-3" aria-hidden="true" />
                <span>Copy Source</span>
              </button>
            )}
            <button
              type="button"
              onClick={onClose}
              className="btn btn-xs btn-ghost btn-square"
              aria-label="Close code viewer modal"
            >
              <X className="size-4" aria-hidden="true" />
            </button>
          </div>
        </div>

        {codeState?.loading ? (
          <div className="flex flex-col gap-2">
            <div className="skeleton h-4 w-48" />
            <div className="skeleton h-48 w-full" />
          </div>
        ) : codeState?.error ? (
          <div role="alert" className="alert alert-error alert-soft text-xs">
            <span>{codeState.error}</span>
          </div>
        ) : (
          <pre className="bg-base-300 border border-base-content/10 rounded-box p-3 text-xs font-mono [font-variant-ligatures:none] overflow-auto max-h-[65vh]">
            <code>{codeState?.content}</code>
          </pre>
        )}
      </div>
      <form method="dialog" className="modal-backdrop">
        <button type="submit" onClick={onClose}>
          close
        </button>
      </form>
    </dialog>
  );
}

export function AddNodeModal({
  open,
  existingNodes,
  onClose,
  onAddNode,
}: {
  open: boolean;
  existingNodes: TopologyNodeData[];
  onClose: () => void;
  onAddNode: (
    id: string,
    payload: Partial<TopologyNodeData> & { custom: boolean }
  ) => Promise<boolean>;
}) {
  const ref = useDialogSync(open);
  const [label, setLabel] = useState("");
  const [ip, setIp] = useState("");
  const [nodeType, setNodeType] = useState("mcp_server");
  const [role, setRole] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open) {
      setLabel("");
      setIp("");
      setNodeType("mcp_server");
      setRole("");
    }
  }, [open]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmedLabel = label.trim();
    if (!trimmedLabel) return;
    setSaving(true);
    try {
      const existingIds = new Set(existingNodes.map((n) => n.id));
      const basePart =
        trimmedLabel
          .toLowerCase()
          .replace(/[^a-z0-9]+/g, "-")
          .replace(/^-|-$/g, "") || "node";
      let slug = `custom-${basePart}`;
      let suffix = 2;
      while (existingIds.has(slug)) {
        slug = `custom-${basePart}-${suffix++}`;
      }

      const customCount = existingNodes.filter((n) => n.custom).length;
      const spawnX = 420 + (customCount % 4) * 44;
      const spawnY = 260 + (customCount % 4) * 44;

      const ok = await onAddNode(slug, {
        label: trimmedLabel,
        ip: ip.trim(),
        node_type: nodeType,
        role: role.trim(),
        status: "Unscanned",
        x: spawnX,
        y: spawnY,
        pinned: true,
        custom: true,
      });
      if (ok) {
        setLabel("");
        setIp("");
        setRole("");
        onClose();
      }
    } finally {
      setSaving(false);
    }
  };

  return (
    <dialog
      ref={ref}
      id="add-node-modal"
      className="modal"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClose={() => {
        if (open) onClose();
      }}
    >
      <form onSubmit={handleSubmit} className="modal-box max-w-md flex flex-col gap-3">
        <div className="flex items-center justify-between gap-2">
          <h3 className="text-base font-bold flex items-center gap-2">
            <Plus className="size-4 text-base-content/80" aria-hidden="true" />
            <span>Add Custom Topology Node</span>
          </h3>
          <button
            type="button"
            onClick={onClose}
            className="btn btn-xs btn-ghost btn-square"
            aria-label="Close add node modal"
          >
            <X className="size-4" aria-hidden="true" />
          </button>
        </div>

        <fieldset className="fieldset gap-2">
          <label className="label text-xs" htmlFor="new-node-label">
            Node Label
          </label>
          <input
            id="new-node-label"
            type="text"
            required
            className="input input-sm w-full font-mono"
            value={label}
            onChange={(e) => setLabel(e.target.value)}
            placeholder="internal-qdrant-01"
          />

          <label className="label text-xs" htmlFor="new-node-ip">
            IP / Hostname
          </label>
          <input
            id="new-node-ip"
            type="text"
            className="input input-sm w-full font-mono"
            value={ip}
            onChange={(e) => setIp(e.target.value)}
            placeholder="172.16.10.40"
          />

          <label className="label text-xs" htmlFor="new-node-type">
            Subsystem Type
          </label>
          <select
            id="new-node-type"
            className="select select-sm w-full"
            value={nodeType}
            onChange={(e) => setNodeType(e.target.value)}
          >
            {NODE_TYPES.map((t) => (
              <option key={t.value} value={t.value}>
                [{t.category}] {t.label}
              </option>
            ))}
          </select>

          <label className="label text-xs" htmlFor="new-node-role">
            Role / Notes
          </label>
          <input
            id="new-node-role"
            type="text"
            className="input input-sm w-full"
            value={role}
            onChange={(e) => setRole(e.target.value)}
            placeholder="Internal vector store behind MCP"
          />
        </fieldset>

        <div className="modal-action mt-1">
          <button type="button" onClick={onClose} className="btn btn-sm btn-ghost">
            Cancel
          </button>
          <button type="submit" disabled={saving} className="btn btn-sm btn-neutral">
            Add Node
          </button>
        </div>
      </form>
      <form method="dialog" className="modal-backdrop">
        <button type="submit" onClick={onClose}>
          close
        </button>
      </form>
    </dialog>
  );
}

export function AddEdgeModal({
  open,
  nodes,
  onClose,
  onAddEdge,
}: {
  open: boolean;
  nodes: TopologyNodeData[];
  onClose: () => void;
  onAddEdge: (edge: TopologyEdgeData) => Promise<boolean>;
}) {
  const ref = useDialogSync(open);
  const [source, setSource] = useState("");
  const [target, setTarget] = useState("");
  const [kind, setKind] = useState<"network" | "established" | "ai_dataflow">(
    "ai_dataflow"
  );
  const [label, setLabel] = useState("");
  const [saving, setSaving] = useState(false);

  const sourceRef = useRef(source);
  const targetRef = useRef(target);
  sourceRef.current = source;
  targetRef.current = target;

  useEffect(() => {
    if (!open) {
      setKind("ai_dataflow");
      setLabel("");
      return;
    }
    if (nodes.length < 2) {
      setSource(nodes[0]?.id ?? "");
      setTarget("");
      return;
    }
    const validIds = new Set(nodes.map((n) => n.id));
    const curSource = sourceRef.current;
    const curTarget = targetRef.current;
    const nextSource = curSource && validIds.has(curSource) ? curSource : nodes[0].id;
    const nextTarget =
      curTarget && validIds.has(curTarget) && curTarget !== nextSource
        ? curTarget
        : (nodes.find((n) => n.id !== nextSource)?.id ?? "");
    setSource(nextSource);
    setTarget(nextTarget);
  }, [nodes, open]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!source || !target || source === target) return;
    setSaving(true);
    try {
      const ok = await onAddEdge({
        id: `custom-edge-${source}-${target}-${Date.now()}`,
        source,
        target,
        label: label.trim() || kind,
        kind,
        animated: kind === "established",
        custom: true,
      });
      if (ok) {
        setLabel("");
        onClose();
      }
    } finally {
      setSaving(false);
    }
  };

  return (
    <dialog
      ref={ref}
      id="add-edge-modal"
      className="modal"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClose={() => {
        if (open) onClose();
      }}
    >
      <form onSubmit={handleSubmit} className="modal-box max-w-md flex flex-col gap-3">
        <div className="flex items-center justify-between gap-2">
          <h3 className="text-base font-bold flex items-center gap-2">
            <Link2 className="size-4 text-base-content/80" aria-hidden="true" />
            <span>Add Custom Topology Edge</span>
          </h3>
          <button
            type="button"
            onClick={onClose}
            className="btn btn-xs btn-ghost btn-square"
            aria-label="Close add edge modal"
          >
            <X className="size-4" aria-hidden="true" />
          </button>
        </div>

        {nodes.length < 2 && (
          <div role="alert" className="alert alert-warning alert-soft py-2 text-xs">
            <AlertTriangle className="size-4 shrink-0" aria-hidden="true" />
            <span>At least two topology nodes are required to create an edge.</span>
          </div>
        )}

        <fieldset className="fieldset gap-2">
          <label className="label text-xs" htmlFor="edge-source-select">
            Source Node
          </label>
          <select
            id="edge-source-select"
            className="select select-sm w-full font-mono"
            value={source}
            onChange={(e) => setSource(e.target.value)}
          >
            {nodes.map((n) => (
              <option key={n.id} value={n.id}>
                {n.label} ({n.ip || n.id})
              </option>
            ))}
          </select>

          <label className="label text-xs" htmlFor="edge-target-select">
            Target Node
          </label>
          <select
            id="edge-target-select"
            className="select select-sm w-full font-mono"
            value={target}
            onChange={(e) => setTarget(e.target.value)}
          >
            {nodes.map((n) => (
              <option key={n.id} value={n.id}>
                {n.label} ({n.ip || n.id})
              </option>
            ))}
          </select>

          <label className="label text-xs" htmlFor="edge-kind-select">
            Relationship Kind
          </label>
          <select
            id="edge-kind-select"
            className="select select-sm w-full"
            value={kind}
            onChange={(e) =>
              setKind(e.target.value as "network" | "established" | "ai_dataflow")
            }
          >
            <option value="network">Verified Network Path (Solid)</option>
            <option value="established">Live Reverse Shell / Tunnel (Animated)</option>
            <option value="ai_dataflow">Logical AI Dataflow (Dashed)</option>
          </select>

          <label className="label text-xs" htmlFor="edge-label-input">
            Edge Label
          </label>
          <input
            id="edge-label-input"
            type="text"
            className="input input-sm w-full font-mono"
            value={label}
            onChange={(e) => setLabel(e.target.value)}
            placeholder="MCP SSE / SOCKS5 :1080"
          />

          {nodes.length >= 2 && source && target && source === target && (
            <p className="text-xs text-warning font-mono">
              Source and target nodes must be different.
            </p>
          )}
        </fieldset>

        <div className="modal-action mt-1">
          <button type="button" onClick={onClose} className="btn btn-sm btn-ghost">
            Cancel
          </button>
          <button
            type="submit"
            disabled={saving || !source || !target || source === target}
            className="btn btn-sm btn-neutral"
          >
            Add Edge
          </button>
        </div>
      </form>
      <form method="dialog" className="modal-backdrop">
        <button type="submit" onClick={onClose}>
          close
        </button>
      </form>
    </dialog>
  );
}
