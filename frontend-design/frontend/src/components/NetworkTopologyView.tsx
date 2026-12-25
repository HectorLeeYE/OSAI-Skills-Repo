import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Background,
  BackgroundVariant,
  Controls,
  Handle,
  MarkerType,
  MiniMap,
  Position,
  ReactFlow,
  ReactFlowProvider,
  useEdgesState,
  useNodesState,
  useReactFlow,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import {
  LayoutGrid,
  Link2,
  Maximize2,
  Pin,
  Plus,
  Radio,
  Route,
  Terminal,
} from "lucide-react";
import type { DashboardSnapshot, TopologyNodeData } from "../types";
import { getNodeTypeMeta } from "./topologyIcons";

interface NetworkTopologyViewProps {
  snapshot: DashboardSnapshot;
  selectedNodeId: string | null;
  onSelectNode: (nodeId: string) => void;
  onClearSelection: () => void;
  onPersistNodePosition: (nodeId: string, x: number, y: number) => Promise<boolean>;
  onAutoLayout: () => Promise<void>;
  onOpenAddNodeModal: () => void;
  onOpenAddEdgeModal: () => void;
}

type OsaiFlowNode = Node<TopologyNodeData & Record<string, unknown>, "osaiNode">;

const STATUS_BADGE_MAP: Record<string, string> = {
  Attacker: "badge badge-xs badge-primary font-mono",
  Flagged: "badge badge-xs badge-success font-mono",
  "Root/Admin": "badge badge-xs badge-error font-mono",
  User: "badge badge-xs badge-warning font-mono",
  Enumerated: "badge badge-xs badge-info font-mono",
  Unscanned: "badge badge-xs badge-ghost font-mono",
};

function OsaiTopologyNode({ data, selected }: NodeProps<OsaiFlowNode>) {
  const meta = getNodeTypeMeta(data.node_type);
  const Icon = meta.Icon;
  const isKali = data.node_type === "kali";

  const cardClass = selected
    ? "min-w-52 max-w-64 rounded-box border border-info ring-2 ring-info/30 bg-base-100 text-base-content shadow-sm px-3 py-2.5 flex flex-col gap-1.5"
    : isKali
      ? "min-w-52 max-w-64 rounded-box border border-primary/70 bg-base-100 text-base-content shadow-sm px-3 py-2.5 flex flex-col gap-1.5"
      : "min-w-52 max-w-64 rounded-box border border-base-content/20 bg-base-100 text-base-content shadow-sm px-3 py-2.5 flex flex-col gap-1.5";

  const iconBoxClass = isKali
    ? "p-1.5 rounded-field shrink-0 bg-neutral text-neutral-content"
    : meta.category === "OSAI AI"
      ? "p-1.5 rounded-field shrink-0 bg-info/15 text-info"
      : "p-1.5 rounded-field shrink-0 bg-base-200 text-base-content";

  const statusBadgeClass =
    STATUS_BADGE_MAP[data.status] || "badge badge-xs badge-ghost font-mono";

  return (
    <div className={cardClass}>
      <Handle
        type="target"
        position={Position.Left}
        className="!bg-base-content/60 !w-2.5 !h-2.5 !border-base-100"
      />

      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <span className={iconBoxClass}>
            <Icon className="size-4" aria-hidden={true} />
          </span>
          <div className="min-w-0">
            <div className="text-xs font-semibold font-mono truncate">
              {data.label}
            </div>
            <div className="text-xs font-mono text-base-content/65 truncate">
              {data.ip || "no IP"}
            </div>
          </div>
        </div>

        <div className="flex items-center gap-1 shrink-0">
          {data.pinned && (
            <Pin
              className="size-3 text-base-content/50"
              aria-label="Pinned coordinates"
            />
          )}
          <span className={statusBadgeClass}>{data.status}</span>
        </div>
      </div>

      {data.role && (
        <div className="text-xs text-base-content/75 truncate">{data.role}</div>
      )}

      {isKali ? (
        <div className="flex flex-wrap gap-1 pt-0.5">
          <span className="badge badge-xs badge-ghost font-mono tabular-nums">
            {data.listeners_count} listen
          </span>
          {data.established_count > 0 && (
            <span className="badge badge-xs badge-success font-mono tabular-nums">
              {data.established_count} live
            </span>
          )}
        </div>
      ) : (
        <div className="flex flex-wrap gap-1 pt-0.5">
          {data.ports.slice(0, 3).map((p) => (
            <span key={p} className="badge badge-xs badge-ghost font-mono">
              :{p.replace(/^:/, "")}
            </span>
          ))}
          {data.ai_endpoints.length > 0 && (
            <span className="badge badge-xs badge-info badge-soft font-mono">
              {data.ai_endpoints.length} AI ep
            </span>
          )}
          {data.linked_steps.length > 0 && (
            <span className="badge badge-xs badge-outline font-mono tabular-nums">
              {data.linked_steps.length} steps
            </span>
          )}
        </div>
      )}

      <Handle
        type="source"
        position={Position.Right}
        className="!bg-base-content/60 !w-2.5 !h-2.5 !border-base-100"
      />
    </div>
  );
}

const NODE_TYPE_REGISTRY = {
  osaiNode: OsaiTopologyNode,
};

function TopologyCanvasInner({
  snapshot,
  selectedNodeId,
  onSelectNode,
  onClearSelection,
  onPersistNodePosition,
  onAutoLayout,
  onOpenAddNodeModal,
  onOpenAddEdgeModal,
}: NetworkTopologyViewProps) {
  const { fitView } = useReactFlow();
  const [layingOut, setLayingOut] = useState(false);
  const draggingNodeIdRef = useRef<string | null>(null);
  const dragStartPosRef = useRef<{ x: number; y: number } | null>(null);
  const pendingPositionsRef = useRef<Map<string, { x: number; y: number }>>(
    new Map()
  );
  const fitViewTimerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (fitViewTimerRef.current !== null) {
        window.clearTimeout(fitViewTimerRef.current);
      }
    };
  }, []);

  const flowNodes: OsaiFlowNode[] = useMemo(
    () =>
      snapshot.topology.nodes.map((n) => {
        const pendingPos = pendingPositionsRef.current.get(n.id);
        return {
          id: n.id,
          type: "osaiNode",
          position: pendingPos ?? { x: n.x, y: n.y },
          selected: n.id === selectedNodeId,
          data: { ...n },
        };
      }),
    [snapshot.topology.nodes, selectedNodeId]
  );

  const flowEdges: Edge[] = useMemo(
    () =>
      snapshot.topology.edges.map((e) => {
        const strokeColor =
          e.kind === "established"
            ? "var(--color-success)"
            : e.kind === "ai_dataflow"
              ? "var(--color-secondary)"
              : "var(--color-base-content)";
        return {
          id: e.id,
          source: e.source,
          target: e.target,
          label: e.label,
          animated: e.animated || e.kind === "established",
          markerEnd: { type: MarkerType.ArrowClosed, color: strokeColor },
          style: {
            stroke: strokeColor,
            strokeWidth: e.kind === "established" ? 2.5 : 1.75,
            strokeDasharray: e.kind === "ai_dataflow" ? "6 4" : undefined,
            opacity: e.kind === "network" ? 0.65 : 0.95,
          },
          labelStyle: {
            fill: "var(--color-base-content)",
            fontSize: 11,
            fontFamily: "var(--font-mono)",
          },
          labelBgStyle: {
            fill: "var(--color-base-200)",
            fillOpacity: 0.9,
          },
        };
      }),
    [snapshot.topology.edges]
  );

  const [nodes, setNodes, onNodesChange] = useNodesState<OsaiFlowNode>(flowNodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(flowEdges);

  // Merge live snapshot updates while preserving React Flow measured dimensions and active drags
  useEffect(() => {
    setNodes((prev) => {
      const prevById = new Map(prev.map((n) => [n.id, n]));
      return flowNodes.map((next) => {
        const existing = prevById.get(next.id);
        if (!existing) return next;
        const isBeingDragged = draggingNodeIdRef.current === next.id;
        return {
          ...existing,
          ...next,
          position: isBeingDragged ? existing.position : next.position,
          dragging: existing.dragging,
          measured: existing.measured,
        };
      });
    });
  }, [flowNodes, setNodes]);

  useEffect(() => {
    setEdges(flowEdges);
  }, [flowEdges, setEdges]);

  const handleNodeDragStart = useCallback((_event: unknown, node: OsaiFlowNode) => {
    draggingNodeIdRef.current = node.id;
    dragStartPosRef.current = {
      x: Math.round(node.position.x),
      y: Math.round(node.position.y),
    };
  }, []);

  const handleNodeDragStop = useCallback(
    (_event: unknown, node: OsaiFlowNode) => {
      const nextX = Math.round(node.position.x);
      const nextY = Math.round(node.position.y);
      const startPos = dragStartPosRef.current;
      draggingNodeIdRef.current = null;
      dragStartPosRef.current = null;

      if (startPos && startPos.x === nextX && startPos.y === nextY) {
        return;
      }

      pendingPositionsRef.current.set(node.id, { x: nextX, y: nextY });
      void onPersistNodePosition(node.id, nextX, nextY).then((ok) => {
        const cur = pendingPositionsRef.current.get(node.id);
        if (cur && cur.x === nextX && cur.y === nextY) {
          pendingPositionsRef.current.delete(node.id);
        }
        if (!ok) {
          // Revert node back to server coordinates on persistence failure
          setNodes((prev) =>
            prev.map((n) => {
              if (n.id !== node.id) return n;
              const serverNode = snapshot.topology.nodes.find((sn) => sn.id === node.id);
              return serverNode
                ? { ...n, position: { x: serverNode.x, y: serverNode.y } }
                : n;
            })
          );
        }
      });
    },
    [onPersistNodePosition, setNodes, snapshot.topology.nodes]
  );

  const handleAutoLayoutClick = async () => {
    setLayingOut(true);
    pendingPositionsRef.current.clear();
    try {
      await onAutoLayout();
      if (fitViewTimerRef.current !== null) {
        window.clearTimeout(fitViewTimerRef.current);
      }
      fitViewTimerRef.current = window.setTimeout(() => {
        fitViewTimerRef.current = null;
        void fitView({ padding: 0.2 });
      }, 150);
    } finally {
      setLayingOut(false);
    }
  };

  return (
    <div className="flex flex-col gap-3">
      {/* Toolbar & Edge Legend */}
      <div className="bg-base-200 border border-base-300 rounded-box px-3 py-2 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleAutoLayoutClick}
            disabled={layingOut}
            className="btn btn-sm gap-1.5"
          >
            <LayoutGrid className="size-3.5" aria-hidden="true" />
            <span>Auto-Layout</span>
          </button>
          <button
            type="button"
            onClick={onOpenAddNodeModal}
            className="btn btn-sm gap-1.5"
          >
            <Plus className="size-3.5" aria-hidden="true" />
            <span>Add Node</span>
          </button>
          <button
            type="button"
            onClick={onOpenAddEdgeModal}
            className="btn btn-sm gap-1.5"
          >
            <Link2 className="size-3.5" aria-hidden="true" />
            <span>Add Edge</span>
          </button>
          <button
            type="button"
            onClick={() => void fitView({ padding: 0.2 })}
            className="btn btn-sm btn-ghost gap-1.5"
          >
            <Maximize2 className="size-3.5" aria-hidden="true" />
            <span>Fit View</span>
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-3 text-xs font-mono text-base-content/75">
          <span className="inline-flex items-center gap-1.5">
            <span className="inline-block w-5 h-0.5 bg-base-content/60" />
            <span>Network path</span>
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="inline-block w-5 h-0.5 bg-success" />
            <span>Established shell / tunnel</span>
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="inline-block w-5 border-t-2 border-dashed border-secondary" />
            <span>AI dataflow</span>
          </span>
        </div>
      </div>

      {/* Interactive React Flow Canvas */}
      <div className="relative isolate z-0 h-[30rem] lg:h-[34rem] w-full rounded-box border border-base-300 bg-base-300 overflow-hidden">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          nodeTypes={NODE_TYPE_REGISTRY}
          onNodeClick={(_e, node) => onSelectNode(node.id)}
          onPaneClick={onClearSelection}
          onNodeDragStart={handleNodeDragStart}
          onNodeDragStop={handleNodeDragStop}
          deleteKeyCode={null}
          colorMode="dark"
          fitView
          fitViewOptions={{ padding: 0.28 }}
          proOptions={{ hideAttribution: true }}
        >
          <Background variant={BackgroundVariant.Dots} gap={18} size={1} />
          <Controls />
          <MiniMap pannable zoomable className="hidden lg:block" />
        </ReactFlow>
      </div>

      {/* Docked Collapsible Tray: Live Kali Listeners, Established Shells & Pivot Routes */}
      <div className="collapse collapse-arrow bg-base-200 border border-base-300 rounded-box min-w-0 max-w-full overflow-hidden">
        <input
          type="checkbox"
          defaultChecked
          aria-label="Toggle live Kali listeners and tunnels tray"
        />
        <div className="collapse-title py-3 px-4 min-h-0 flex flex-wrap items-center justify-between gap-2 min-w-0">
          <div className="flex items-center gap-2 text-sm font-semibold min-w-0">
            <Terminal className="size-4 text-base-content/80 shrink-0" aria-hidden="true" />
            <span className="truncate">Live Kali Listeners, Tunnels &amp; Pivot Routes</span>
          </div>
          <div className="flex flex-wrap items-center gap-2 pr-6">
            <span className="badge badge-sm font-mono tabular-nums">
              {snapshot.kali.listeners.length} listening
            </span>
            <span className="badge badge-sm badge-success badge-soft font-mono tabular-nums">
              {snapshot.kali.established.length} established
            </span>
            <span className="badge badge-sm badge-ghost font-mono tabular-nums">
              {snapshot.kali.routes.length} routes
            </span>
          </div>
        </div>

        <div className="collapse-content px-4 pb-4 flex flex-col gap-4 min-w-0 overflow-hidden">
          {/* Interfaces Pills */}
          {snapshot.kali.interfaces.length > 0 && (
            <div className="flex flex-wrap items-center gap-2 text-xs font-mono">
              <span className="text-base-content/60 inline-flex items-center gap-1">
                <Radio className="size-3.5" aria-hidden="true" />
                <span>Interfaces:</span>
              </span>
              {snapshot.kali.interfaces.map((iface) => {
                const ifaceClass =
                  iface.kind === "vpn"
                    ? "badge badge-sm badge-success badge-soft font-mono"
                    : iface.kind === "pivot"
                      ? "badge badge-sm badge-info badge-soft font-mono"
                      : "badge badge-sm badge-ghost font-mono";
                return (
                  <span key={iface.name} className={ifaceClass}>
                    {iface.name}: {iface.ipv4.join(", ") || iface.state}
                  </span>
                );
              })}
            </div>
          )}

          {/* Listeners + Established Table */}
          <div className="min-w-0">
            <div className="max-w-full overflow-x-auto rounded-box border border-base-300 bg-base-100">
              <table className="table table-sm">
                <thead>
                  <tr className="font-mono text-xs">
                    <th>Status</th>
                    <th>Proto</th>
                    <th>Local Bind</th>
                    <th>Remote Peer</th>
                    <th>Process / PID</th>
                    <th>Role</th>
                  </tr>
                </thead>
                <tbody className="font-mono text-xs tabular-nums">
                  {snapshot.kali.established.map((c, idx) => (
                    <tr key={`est-${idx}`} className="hover:bg-base-200/70">
                      <td>
                        <span className="badge badge-xs badge-success">
                          ESTABLISHED
                        </span>
                      </td>
                      <td>tcp</td>
                      <td>
                        {c.local_ip}:{c.local_port}
                      </td>
                      <td className="text-success font-semibold">
                        {c.remote_ip}:{c.remote_port}
                      </td>
                      <td>
                        {c.process}
                        {c.pid ? ` (${c.pid})` : ""}
                      </td>
                      <td>
                        <span className="badge badge-xs badge-ghost">
                          {c.role}
                        </span>
                      </td>
                    </tr>
                  ))}
                  {snapshot.kali.listeners.map((l, idx) => (
                    <tr key={`lis-${idx}`} className="hover:bg-base-200/70">
                      <td>
                        <span className="badge badge-xs badge-info badge-soft">
                          LISTENING
                        </span>
                      </td>
                      <td>{l.proto}</td>
                      <td>
                        {l.bind_ip}:{l.port}
                      </td>
                      <td className="text-base-content/50">*:*</td>
                      <td>
                        {l.process}
                        {l.pid ? ` (${l.pid})` : ""}
                      </td>
                      <td>
                        <span className="badge badge-xs badge-outline">
                          {l.role}
                        </span>
                      </td>
                    </tr>
                  ))}
                  {snapshot.kali.listeners.length === 0 &&
                    snapshot.kali.established.length === 0 && (
                      <tr>
                        <td
                          colSpan={6}
                          className="text-center py-4 text-base-content/60"
                        >
                          No active listeners or established sessions reported in kali-net.json.
                        </td>
                      </tr>
                    )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Active Pivot Routes */}
          {snapshot.kali.routes.length > 0 && (
            <div className="flex flex-wrap items-center gap-2 text-xs font-mono">
              <span className="text-base-content/60 inline-flex items-center gap-1">
                <Route className="size-3.5" aria-hidden="true" />
                <span>Routes:</span>
              </span>
              {snapshot.kali.routes.slice(0, 8).map((r, idx) => (
                <span key={idx} className="badge badge-sm badge-ghost font-mono">
                  {r.dst} via {r.gateway || r.dev} ({r.dev})
                </span>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export function NetworkTopologyView(props: NetworkTopologyViewProps) {
  return (
    <ReactFlowProvider>
      <TopologyCanvasInner {...props} />
    </ReactFlowProvider>
  );
}
