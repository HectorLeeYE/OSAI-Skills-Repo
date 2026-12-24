import { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  createTopologyEdge,
  deleteTopologyEdge,
  exportAntigravityContext,
  fetchCodeFile,
  fetchSettings,
  fetchSnapshot,
  resendNudge,
  resetTopologyLayout,
  resetTopologyNodePosition,
  saveTopologyNode,
  sendInterrupt,
  sendNudge,
  triggerObserverAnalyze,
  updateObjective,
  updateSettings,
} from "./api";
import {
  AddEdgeModal,
  AddNodeModal,
  CodeViewerModal,
  CredentialsModal,
  InterruptModal,
  LightboxModal,
  PreflightModal,
  RightDrawerContent,
  type DrawerMode,
} from "./components/DrawersAndModals";
import { MissionControlView } from "./components/MissionControlView";
import { TopNavbar, type ActiveTab } from "./components/TopNavbar";
import type {
  DashboardSnapshot,
  PublicSettings,
  TopologyEdgeData,
  TopologyNodeData,
} from "./types";

const NetworkTopologyView = lazy(() =>
  import("./components/NetworkTopologyView").then((m) => ({
    default: m.NetworkTopologyView,
  }))
);

interface ToastItem {
  id: number;
  kind: "info" | "success" | "error";
  text: string;
}

export function App() {
  const [snapshot, setSnapshot] = useState<DashboardSnapshot | null>(null);
  const [settings, setSettings] = useState<PublicSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [wsConnected, setWsConnected] = useState(false);

  const [activeTab, setActiveTab] = useState<ActiveTab>("mission");
  const [drawerMode, setDrawerMode] = useState<DrawerMode>("none");
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  const [nudgeDraft, setNudgeDraft] = useState("");
  const [sendingNudge, setSendingNudge] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);

  const [interruptOpen, setInterruptOpen] = useState(false);
  const [credsOpen, setCredsOpen] = useState(false);
  const [preflightOpen, setPreflightOpen] = useState(false);
  const [addNodeOpen, setAddNodeOpen] = useState(false);
  const [addEdgeOpen, setAddEdgeOpen] = useState(false);

  const [lightbox, setLightbox] = useState<{
    relPath: string;
    caption: string;
  } | null>(null);
  const [codeViewer, setCodeViewer] = useState<{
    relPath: string;
    content: string;
    loading: boolean;
    error?: string;
  } | null>(null);

  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const toastCounter = useRef(1);

  const pushToast = useCallback(
    (text: string, kind: "info" | "success" | "error" = "info") => {
      const id = toastCounter.current++;
      setToasts((prev) => [...prev.slice(-3), { id, kind, text }]);
      window.setTimeout(() => {
        setToasts((prev) => prev.filter((t) => t.id !== id));
      }, 3500);
    },
    []
  );

  // Initial REST load
  useEffect(() => {
    let cancelled = false;
    Promise.all([fetchSnapshot(), fetchSettings()])
      .then(([snap, cfg]) => {
        if (cancelled) return;
        setSnapshot(snap);
        setSettings(cfg);
        setLoadError(null);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setLoadError(err instanceof Error ? err.message : "Failed to load backend");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Live WebSocket stream with automatic reconnect
  useEffect(() => {
    let ws: WebSocket | null = null;
    let retryTimer: number | null = null;
    let closed = false;

    const connect = () => {
      if (closed) return;
      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      ws = new WebSocket(`${proto}//${window.location.host}/ws/live`);
      ws.onopen = () => {
        setWsConnected(true);
      };
      ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data);
          if (msg?.type === "snapshot" && msg.data) {
            setSnapshot(msg.data as DashboardSnapshot);
            setLoadError(null);
            setLoading(false);
          }
        } catch {
          // ignore malformed frame
        }
      };
      ws.onclose = () => {
        setWsConnected(false);
        if (!closed) {
          retryTimer = window.setTimeout(connect, 2500);
        }
      };
      ws.onerror = () => {
        ws?.close();
      };
    };

    connect();
    return () => {
      closed = true;
      if (retryTimer) window.clearTimeout(retryTimer);
      ws?.close();
    };
  }, []);

  const handleCopyText = useCallback(
    (text: string, label: string) => {
      if (!text) return;
      navigator.clipboard
        ?.writeText(text)
        .then(() => pushToast(`Copied ${label} to clipboard`, "success"))
        .catch(() => pushToast(`Unable to access clipboard for ${label}`, "error"));
    },
    [pushToast]
  );

  const handleAnalyzeNow = async () => {
    setAnalyzing(true);
    try {
      const res = await triggerObserverAnalyze();
      if (res.error) {
        pushToast(`Observer warning: ${res.error}`, "error");
      } else {
        pushToast(`Observer (${res.provider}) analysis updated`, "success");
      }
    } catch (err: unknown) {
      pushToast(
        err instanceof Error ? err.message : "Observer analysis failed",
        "error"
      );
    } finally {
      setAnalyzing(false);
    }
  };

  const handleSendNudge = async () => {
    const trimmed = nudgeDraft.trim();
    if (!trimmed) return;
    setSendingNudge(true);
    try {
      const rec = await sendNudge(trimmed, snapshot?.agent_pulse.target_hint || undefined);
      setNudgeDraft("");
      pushToast(`Nudge ${rec.id}: ${rec.detail || rec.status}`, "success");
    } catch (err: unknown) {
      pushToast(err instanceof Error ? err.message : "Failed to send nudge", "error");
    } finally {
      setSendingNudge(false);
    }
  };

  const handleConfirmInterrupt = async (
    mode: "soft_escape" | "hard_sigint",
    followup: string
  ) => {
    try {
      const rec = await sendInterrupt(mode, followup);
      pushToast(`Interrupt ${rec.id} queued (${mode})`, "success");
    } catch (err: unknown) {
      pushToast(err instanceof Error ? err.message : "Interrupt failed", "error");
    }
  };

  const handleResendNudge = async (nudgeId: string) => {
    try {
      const rec = await resendNudge(nudgeId);
      pushToast(`Re-queued nudge ${rec.id}: ${rec.detail || rec.status}`, "success");
    } catch (err: unknown) {
      pushToast(err instanceof Error ? err.message : "Failed to resend nudge", "error");
    }
  };

  const handleUpdateObjectiveStatus = async (
    objectiveId: string,
    status: "pending" | "in_progress" | "completed"
  ) => {
    try {
      const updated = await updateObjective(objectiveId, { status });
      setSnapshot(updated);
      pushToast(`Objective ${objectiveId} marked ${status}`, "success");
    } catch (err: unknown) {
      pushToast(err instanceof Error ? err.message : "Failed to update objective", "error");
    }
  };

  const handleLoadNudgeFromDrawer = (text: string) => {
    setNudgeDraft(text);
    setDrawerMode("none");
    setActiveTab("mission");
    pushToast("Loaded directive into Operator Nudge Composer", "info");
  };

  const handleOpenCodeViewer = async (relPath: string) => {
    setCodeViewer({ relPath, content: "", loading: true });
    try {
      const content = await fetchCodeFile(relPath);
      setCodeViewer({ relPath, content, loading: false });
    } catch (err: unknown) {
      setCodeViewer({
        relPath,
        content: "",
        loading: false,
        error: err instanceof Error ? err.message : "Unable to load script",
      });
    }
  };

  const handleSelectNode = (nodeId: string) => {
    setSelectedNodeId(nodeId);
    setDrawerMode("node");
  };

  const handlePersistNodePosition = useCallback(
    async (nodeId: string, x: number, y: number) => {
      try {
        const updated = await saveTopologyNode(nodeId, { x, y, pinned: true });
        setSnapshot(updated);
      } catch (err: unknown) {
        pushToast(
          err instanceof Error ? err.message : "Failed to save node position",
          "error"
        );
      }
    },
    [pushToast]
  );

  const handleSaveNodeOverride = async (
    nodeId: string,
    patch: Partial<TopologyNodeData> & { deleted?: boolean }
  ) => {
    try {
      const updated = await saveTopologyNode(nodeId, patch);
      setSnapshot(updated);
      pushToast(`Saved topology override for ${nodeId}`, "success");
    } catch (err: unknown) {
      pushToast(err instanceof Error ? err.message : "Save failed", "error");
    }
  };

  const handleResetNodePosition = async (nodeId: string) => {
    try {
      const updated = await resetTopologyNodePosition(nodeId);
      setSnapshot(updated);
      pushToast(`Reset pinned position for ${nodeId}`, "info");
    } catch (err: unknown) {
      pushToast(err instanceof Error ? err.message : "Reset failed", "error");
    }
  };

  const handleAutoLayout = async () => {
    if (!snapshot) return;
    try {
      const fresh = await resetTopologyLayout();
      setSnapshot(fresh);
      pushToast("Recomputed automatic topology layout", "info");
    } catch (err: unknown) {
      pushToast(err instanceof Error ? err.message : "Auto-layout failed", "error");
    }
  };

  const handleAddEdge = async (edge: TopologyEdgeData) => {
    try {
      const updated = await createTopologyEdge(edge);
      setSnapshot(updated);
      pushToast(`Added edge ${edge.source} -> ${edge.target}`, "success");
    } catch (err: unknown) {
      pushToast(err instanceof Error ? err.message : "Failed to add edge", "error");
    }
  };

  const handleDeleteEdge = async (edgeId: string) => {
    try {
      const updated = await deleteTopologyEdge(edgeId);
      setSnapshot(updated);
      pushToast("Removed topology edge", "info");
    } catch (err: unknown) {
      pushToast(err instanceof Error ? err.message : "Failed to delete edge", "error");
    }
  };

  const handleSaveSettings = async (
    patch: Partial<PublicSettings> & {
      observer_api_key?: string;
      clear_observer_api_key?: boolean;
    }
  ) => {
    try {
      const next = await updateSettings(patch);
      setSettings(next);
      pushToast("Observer & threshold settings saved", "success");
    } catch (err: unknown) {
      pushToast(err instanceof Error ? err.message : "Failed to save settings", "error");
    }
  };

  const handleExportAntigravity = async () => {
    try {
      await exportAntigravityContext();
      pushToast(
        "Wrote .dashboard/state/observer-request.json for Antigravity",
        "success"
      );
    } catch (err: unknown) {
      pushToast(err instanceof Error ? err.message : "Export failed", "error");
    }
  };

  const selectedNode = useMemo(() => {
    if (!snapshot || !selectedNodeId) return null;
    return snapshot.topology.nodes.find((n) => n.id === selectedNodeId) ?? null;
  }, [snapshot, selectedNodeId]);

  const tmuxTarget =
    snapshot?.kali.tmux_target ||
    snapshot?.targets_config.paths["tmux_target"] ||
    null;

  const drawerOpen = drawerMode !== "none";

  return (
    <div className="drawer drawer-end min-h-screen bg-base-100 text-base-content">
      <input
        id="osai-right-drawer"
        type="checkbox"
        className="drawer-toggle"
        checked={drawerOpen}
        onChange={(e) => {
          if (!e.target.checked) setDrawerMode("none");
        }}
        aria-label="Toggle right inspection drawer"
      />

      <div className="drawer-content flex flex-col min-h-screen min-w-0 overflow-x-clip">
        <TopNavbar
          snapshot={snapshot}
          settings={settings}
          activeTab={activeTab}
          onTabChange={setActiveTab}
          onAnalyzeNow={() => void handleAnalyzeNow()}
          analyzing={analyzing}
          onOpenSettings={() => setDrawerMode("settings")}
          onOpenPreflight={() => setPreflightOpen(true)}
          wsConnected={wsConnected}
        />

        <main className="flex-1 w-full max-w-[1680px] mx-auto px-3 sm:px-5 py-4">
          {loading ? (
            <div className="flex flex-col gap-4" aria-label="Loading dashboard">
              <div className="skeleton h-32 w-full rounded-box" />
              <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
                <div className="skeleton h-24 w-full rounded-box" />
                <div className="skeleton h-24 w-full rounded-box" />
                <div className="skeleton h-24 w-full rounded-box" />
                <div className="skeleton h-24 w-full rounded-box" />
              </div>
              <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
                <div className="skeleton h-96 xl:col-span-5 rounded-box" />
                <div className="skeleton h-96 xl:col-span-7 rounded-box" />
              </div>
            </div>
          ) : loadError && !snapshot ? (
            <div role="alert" className="alert alert-error">
              <span>
                Unable to reach OSAI Dashboard backend: {loadError}. Verify the
                FastAPI container is running on 127.0.0.1:8080.
              </span>
            </div>
          ) : snapshot ? (
            activeTab === "mission" ? (
              <MissionControlView
                snapshot={snapshot}
                nudgeDraft={nudgeDraft}
                onNudgeDraftChange={setNudgeDraft}
                onSendNudge={handleSendNudge}
                sendingNudge={sendingNudge}
                onResendNudge={(id) => void handleResendNudge(id)}
                onOpenInterruptModal={() => setInterruptOpen(true)}
                onOpenCredentialsModal={() => setCredsOpen(true)}
                onOpenReadinessDrawer={() => setDrawerMode("readiness")}
                onOpenLightbox={(relPath, caption) =>
                  setLightbox({ relPath, caption })
                }
                onOpenCodeViewer={(relPath) => void handleOpenCodeViewer(relPath)}
                onCopyText={handleCopyText}
              />
            ) : (
              <Suspense
                fallback={
                  <div className="flex flex-col gap-3" aria-label="Loading network topology">
                    <div className="skeleton h-12 w-full rounded-box" />
                    <div className="skeleton h-[30rem] w-full rounded-box" />
                  </div>
                }
              >
                <NetworkTopologyView
                  snapshot={snapshot}
                  selectedNodeId={selectedNodeId}
                  onSelectNode={handleSelectNode}
                  onPersistNodePosition={(id, x, y) =>
                    void handlePersistNodePosition(id, x, y)
                  }
                  onAutoLayout={handleAutoLayout}
                  onOpenAddNodeModal={() => setAddNodeOpen(true)}
                  onOpenAddEdgeModal={() => setAddEdgeOpen(true)}
                />
              </Suspense>
            )
          ) : null}
        </main>
      </div>

      {/* Right Slide-Over Drawer (Report Readiness | Node Inspector | Settings) */}
      <div className="drawer-side z-40">
        <label
          htmlFor="osai-right-drawer"
          aria-label="close sidebar"
          className="drawer-overlay"
          onClick={() => setDrawerMode("none")}
        />
        <aside className="relative z-20 bg-base-100 border-l border-base-300 text-base-content shadow-xl min-h-full w-full max-w-md p-4 overflow-y-auto">
          <RightDrawerContent
            mode={drawerMode}
            snapshot={snapshot}
            settings={settings}
            selectedNode={selectedNode}
            onClose={() => setDrawerMode("none")}
            onOpenLightbox={(relPath, caption) => setLightbox({ relPath, caption })}
            onOpenCodeViewer={(relPath) => void handleOpenCodeViewer(relPath)}
            onSaveNodeOverride={handleSaveNodeOverride}
            onResetNodePosition={handleResetNodePosition}
            onDeleteEdge={handleDeleteEdge}
            onSaveSettings={handleSaveSettings}
            onExportAntigravity={handleExportAntigravity}
            onLoadNudgeDraft={handleLoadNudgeFromDrawer}
            onCopyText={handleCopyText}
          />
        </aside>
      </div>

      {/* Modals */}
      <InterruptModal
        open={interruptOpen}
        tmuxTarget={tmuxTarget}
        onClose={() => setInterruptOpen(false)}
        onConfirmInterrupt={handleConfirmInterrupt}
      />

      <CredentialsModal
        open={credsOpen}
        snapshot={snapshot}
        onClose={() => setCredsOpen(false)}
        onUpdateObjectiveStatus={(id, st) => void handleUpdateObjectiveStatus(id, st)}
        onCopyText={handleCopyText}
      />

      <PreflightModal
        open={preflightOpen}
        snapshot={snapshot}
        onClose={() => setPreflightOpen(false)}
      />

      <LightboxModal
        screenshot={lightbox}
        onClose={() => setLightbox(null)}
        onCopyText={handleCopyText}
      />

      <CodeViewerModal
        codeState={codeViewer}
        onClose={() => setCodeViewer(null)}
        onCopyText={handleCopyText}
      />

      <AddNodeModal
        open={addNodeOpen}
        onClose={() => setAddNodeOpen(false)}
        onAddNode={handleSaveNodeOverride}
      />

      <AddEdgeModal
        open={addEdgeOpen}
        nodes={snapshot?.topology.nodes ?? []}
        onClose={() => setAddEdgeOpen(false)}
        onAddEdge={handleAddEdge}
      />

      {/* Non-focus-stealing Toasts */}
      {toasts.length > 0 && (
        <div
          className="toast toast-end toast-bottom z-40"
          role="status"
          aria-live="polite"
        >
          {toasts.map((t) => {
            const toastClass =
              t.kind === "success"
                ? "alert alert-success py-2 px-3 text-xs font-mono"
                : t.kind === "error"
                  ? "alert alert-error py-2 px-3 text-xs font-mono"
                  : "alert alert-info py-2 px-3 text-xs font-mono";
            return (
              <div key={t.id} className={toastClass}>
                <span>{t.text}</span>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

export default App;
