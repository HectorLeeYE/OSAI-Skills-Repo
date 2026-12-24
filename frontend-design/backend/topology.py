"""Auto-topology graph extraction + persistent user override merging."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from .models import (
    ActivityEntry,
    KaliTelemetry,
    ObserverInsights,
    ParsedTargets,
    TargetSummary,
    TopologyEdge,
    TopologyGraph,
    TopologyNode,
    TopologyNodeOverride,
    TopologyOverrides,
    WorkingReportStep,
)

PORT_RE = re.compile(r"(?:port\s+|:)(\d{2,5})\b", re.IGNORECASE)
AI_ENDPOINT_RE = re.compile(r"(/api/[A-Za-z0-9_/\-]+|/v1/[A-Za-z0-9_/\-]+|/mcp[A-Za-z0-9_/\-]*|/\.well-known/agent\.json)")


def infer_node_type(role: str, notes: str) -> str:
    txt = f"{role} {notes}".lower()
    if any(k in txt for k in ("mcp", "tool host", "tool server")):
        return "mcp_server"
    if any(k in txt for k in ("open webui", "webui", "chatbot", "chat ui", "ai ui")):
        return "ai_webui"
    if any(k in txt for k in ("rag", "vector", "chroma", "qdrant", "milvus", "weaviate")):
        return "rag_vector_db"
    if any(k in txt for k in ("ollama", "vllm", "llm", "inference", "litellm")):
        return "llm_inference"
    if any(k in txt for k in ("a2a", "multi-agent", "agent hub", "orchestrator")):
        return "multi_agent_hub"
    if any(k in txt for k in ("gitlab", "github", "gitea", "mlflow", "supply chain", "registry")):
        return "supply_chain"
    if any(k in txt for k in ("k8s", "kubernetes", "gpu", "container", "docker")):
        return "k8s_gpu"
    if any(k in txt for k in ("pivot", "tunnel", "bastion", "jump", "proxy")):
        return "pivot_tunnel"
    if any(k in txt for k in ("firewall", "router", "gateway")):
        return "firewall"
    if any(k in txt for k in ("windows", "active directory", "domain controller", "ad dc")):
        return "windows_ad"
    if any(k in txt for k in ("postgres", "mysql", "mongo", "redis", "database", "db")):
        return "database"
    if any(k in txt for k in ("web", "http", "nginx", "apache", "app")):
        return "web_app"
    return "linux_server"


def load_overrides(state_dir: Path) -> TopologyOverrides:
    fpath = state_dir / "topology-overrides.json"
    if not fpath.exists():
        return TopologyOverrides()
    try:
        data = json.loads(fpath.read_text(encoding="utf-8", errors="replace"))
        return TopologyOverrides(**data)
    except Exception:  # noqa: BLE001
        return TopologyOverrides()


def save_overrides(state_dir: Path, overrides: TopologyOverrides) -> None:
    state_dir.mkdir(parents=True, exist_ok=True)
    fpath = state_dir / "topology-overrides.json"
    tmp = fpath.with_suffix(".json.tmp")
    tmp.write_text(overrides.model_dump_json(indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, fpath)


def save_auto_topology(state_dir: Path, graph: TopologyGraph) -> None:
    state_dir.mkdir(parents=True, exist_ok=True)
    fpath = state_dir / "topology-auto.json"
    serialized = graph.model_dump_json(indent=2) + "\n"
    if fpath.exists():
        try:
            if fpath.read_text(encoding="utf-8") == serialized:
                return
        except OSError:
            pass
    tmp = fpath.with_suffix(".json.tmp")
    tmp.write_text(serialized, encoding="utf-8")
    os.replace(tmp, fpath)


def build_topology_graph(
    state_dir: Path,
    parsed_targets: ParsedTargets,
    target_summaries: list[TargetSummary],
    kali: KaliTelemetry,
    activity_feed: list[ActivityEntry],
    confirmed_steps: list[WorkingReportStep],
    observer: ObserverInsights,
) -> TopologyGraph:
    overrides = load_overrides(state_dir)
    nodes_by_id: dict[str, TopologyNode] = {}
    edges_by_id: dict[str, TopologyEdge] = {}

    # 1. Kali attacker node
    tun_ip = ""
    for iface in kali.interfaces:
        if iface.kind == "vpn" and iface.ipv4:
            tun_ip = iface.ipv4[0].split("/")[0]
            break
    if not tun_ip:
        for iface in kali.interfaces:
            if iface.ipv4:
                tun_ip = iface.ipv4[0].split("/")[0]
                break

    kali_ports = [f"{l.port}/{l.proto} ({l.process})" for l in kali.listeners[:8]]
    nodes_by_id["kali"] = TopologyNode(
        id="kali",
        label=f"Kali ({kali.hostname})",
        ip=tun_ip or "tun0 pending",
        node_type="kali",
        status="Attacker",
        role="Operator & AI Agent Host",
        notes=f"Collector: {kali.status} | Listeners: {len(kali.listeners)} | Established: {len(kali.established)}",
        ports=kali_ports,
        x=40.0,
        y=180.0,
        listeners_count=len(kali.listeners),
        established_count=len(kali.established),
    )

    summary_map = {s.slug: s for s in target_summaries}
    ip_to_node_id: dict[str, str] = {}

    # 2. Target nodes seeded from targets.txt + summaries
    for idx, spec in enumerate(parsed_targets.targets):
        s = summary_map.get(spec.slug)
        t_acts = [a for a in activity_feed if a.target == spec.slug]
        t_steps = [st for st in confirmed_steps if st.target == spec.slug]

        combined_text = "\n".join(
            [spec.role, spec.notes]
            + [f"{a.title} {a.command}" for a in t_acts]
            + [f"{st.title} {st.summary} {st.command} {st.output}" for st in t_steps]
        )
        ports = sorted({p for p in PORT_RE.findall(combined_text) if 1 <= int(p) <= 65535})[:12]
        ai_endpoints = sorted(set(AI_ENDPOINT_RE.findall(combined_text)))[:10]
        creds = [
            f"{c.user} ({c.scope or spec.slug})"
            for c in parsed_targets.credentials
            if spec.slug.lower() in c.scope.lower() or (spec.host and spec.host in c.scope)
        ]
        linked_steps = [st.number for st in t_steps]
        linked_shots: list[str] = []
        for st in t_steps:
            for sh in st.screenshots:
                if sh not in linked_shots:
                    linked_shots.append(sh)

        # Map phase -> node compromise status
        comp_status: str = "Unscanned"
        if s:
            if s.phase == "Flagged":
                comp_status = "Flagged"
            elif s.phase in ("AI Exploit", "Foothold"):
                comp_status = "User"
            elif s.phase == "Recon":
                comp_status = "Enumerated"

        is_pivoted = "pivot" in spec.notes.lower() or "behind" in spec.notes.lower() or "internal" in spec.role.lower()
        col_x = 840.0 if is_pivoted else 440.0
        row_y = 80.0 + idx * 190.0

        node = TopologyNode(
            id=spec.slug,
            label=spec.slug,
            ip=spec.host,
            node_type=infer_node_type(spec.role, spec.notes),
            status=comp_status,  # type: ignore[arg-type]
            role=spec.role,
            notes=spec.notes,
            ports=ports,
            ai_endpoints=ai_endpoints,
            credentials=creds,
            linked_steps=linked_steps,
            linked_screenshots=linked_shots,
            x=col_x,
            y=row_y,
        )
        nodes_by_id[spec.slug] = node
        if spec.host:
            ip_to_node_id[spec.host] = spec.slug

        # Default network or pivot edge
        pivot_src = "kali"
        if is_pivoted and parsed_targets.targets:
            # Check if notes mention another target slug
            for other in parsed_targets.targets:
                if other.slug != spec.slug and other.slug in spec.notes:
                    pivot_src = other.slug
                    break
            if pivot_src == "kali" and parsed_targets.targets[0].slug != spec.slug:
                pivot_src = parsed_targets.targets[0].slug

        edge_id = f"edge-{pivot_src}-to-{spec.slug}"
        edge_kind = "ai_dataflow" if (pivot_src != "kali" and node.node_type in ("rag_vector_db", "llm_inference", "mcp_server")) else "network"
        edges_by_id[edge_id] = TopologyEdge(
            id=edge_id,
            source=pivot_src,
            target=spec.slug,
            label="AI / Pivot path" if pivot_src != "kali" else (f"TCP/{ports[0]}" if ports else "Recon path"),
            kind=edge_kind,  # type: ignore[arg-type]
            animated=False,
        )

    # 3. Live ESTABLISHED connections from kali-net.json (supersede static kali->target recon edge to avoid label overlap)
    for idx, conn in enumerate(kali.established):
        target_id = ip_to_node_id.get(conn.remote_ip)
        if not target_id:
            continue
        static_edge_id = f"edge-kali-to-{target_id}"
        edges_by_id.pop(static_edge_id, None)
        edge_id = f"live-kali-{target_id}-{conn.remote_port}-{idx}"
        edges_by_id[edge_id] = TopologyEdge(
            id=edge_id,
            source="kali",
            target=target_id,
            label=f"LIVE {conn.process} :{conn.local_port}->{conn.remote_port}",
            kind="established",
            animated=True,
        )

    # 4. Observer AI topology hints (non-destructive additions)
    for idx, hint in enumerate(observer.topology_hints):
        if not isinstance(hint, dict):
            continue
        src = str(hint.get("source") or "")
        dst = str(hint.get("target") or "")
        label = str(hint.get("label") or "AI inferred")
        if src in nodes_by_id and dst in nodes_by_id:
            eid = f"obs-edge-{src}-{dst}-{idx}"
            if eid not in edges_by_id:
                edges_by_id[eid] = TopologyEdge(
                    id=eid,
                    source=src,
                    target=dst,
                    label=label,
                    kind="ai_dataflow",
                    animated=False,
                )

    auto_graph = TopologyGraph(nodes=list(nodes_by_id.values()), edges=list(edges_by_id.values()))
    try:
        save_auto_topology(state_dir, auto_graph)
    except Exception:  # noqa: BLE001
        pass

    # 5. Merge persistent user overrides
    merged_nodes: dict[str, TopologyNode] = dict(nodes_by_id)
    for nid, ov in overrides.nodes.items():
        if ov.deleted:
            merged_nodes.pop(nid, None)
            continue
        if nid in merged_nodes:
            base = merged_nodes[nid]
            upd = base.model_dump()
            for field, val in ov.model_dump(exclude_none=True).items():
                if field != "deleted":
                    upd[field] = val
            merged_nodes[nid] = TopologyNode(**upd)
        elif ov.custom:
            merged_nodes[nid] = TopologyNode(
                id=nid,
                label=ov.label or nid,
                ip=ov.ip or "",
                node_type=ov.node_type or "linux_server",
                status=ov.status or "Unscanned",
                role=ov.role or "",
                notes=ov.notes or "",
                ports=ov.ports or [],
                ai_endpoints=ov.ai_endpoints or [],
                x=ov.x if ov.x is not None else 420.0,
                y=ov.y if ov.y is not None else 240.0,
                pinned=ov.pinned if ov.pinned is not None else True,
                custom=True,
            )

    deleted_edge_set = set(overrides.deleted_edges)
    merged_edges: list[TopologyEdge] = [
        e
        for e in edges_by_id.values()
        if e.id not in deleted_edge_set and e.source in merged_nodes and e.target in merged_nodes
    ]
    for ce in overrides.custom_edges:
        if ce.id not in deleted_edge_set and ce.source in merged_nodes and ce.target in merged_nodes:
            merged_edges.append(ce)

    return TopologyGraph(nodes=list(merged_nodes.values()), edges=merged_edges)


def apply_node_override(
    state_dir: Path,
    node_id: str,
    patch: TopologyNodeOverride,
) -> TopologyOverrides:
    overrides = load_overrides(state_dir)
    existing = overrides.nodes.get(node_id, TopologyNodeOverride())
    merged_dict = existing.model_dump(exclude_none=True)
    for k, v in patch.model_dump(exclude_none=True).items():
        merged_dict[k] = v
    overrides.nodes[node_id] = TopologyNodeOverride(**merged_dict)
    save_overrides(state_dir, overrides)
    return overrides


def reset_node_position(state_dir: Path, node_id: str) -> TopologyOverrides:
    overrides = load_overrides(state_dir)
    if node_id in overrides.nodes:
        ov = overrides.nodes[node_id]
        ov.x = None
        ov.y = None
        ov.pinned = False
        overrides.nodes[node_id] = ov
        save_overrides(state_dir, overrides)
    return overrides


def reset_all_positions(state_dir: Path) -> TopologyOverrides:
    overrides = load_overrides(state_dir)
    changed = False
    for nid, ov in list(overrides.nodes.items()):
        if not ov.custom and (ov.pinned or ov.x is not None or ov.y is not None):
            ov.x = None
            ov.y = None
            ov.pinned = False
            overrides.nodes[nid] = ov
            changed = True
    if changed:
        save_overrides(state_dir, overrides)
    return overrides


def add_custom_edge(state_dir: Path, edge: TopologyEdge) -> TopologyOverrides:
    overrides = load_overrides(state_dir)
    edge.custom = True
    overrides.custom_edges = [e for e in overrides.custom_edges if e.id != edge.id]
    overrides.custom_edges.append(edge)
    if edge.id in overrides.deleted_edges:
        overrides.deleted_edges.remove(edge.id)
    save_overrides(state_dir, overrides)
    return overrides


def delete_edge(state_dir: Path, edge_id: str) -> TopologyOverrides:
    overrides = load_overrides(state_dir)
    overrides.custom_edges = [e for e in overrides.custom_edges if e.id != edge_id]
    if edge_id not in overrides.deleted_edges:
        overrides.deleted_edges.append(edge_id)
    save_overrides(state_dir, overrides)
    return overrides
