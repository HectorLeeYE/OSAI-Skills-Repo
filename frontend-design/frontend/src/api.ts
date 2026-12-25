import type {
  DashboardSnapshot,
  NudgeRecord,
  ObserverInsights,
  PublicSettings,
  TopologyEdgeData,
  TopologyNodeData,
} from "./types";

async function jsonFetch<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  if (!res.ok) {
    let msg = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (body?.detail) msg = String(body.detail);
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export function fetchSnapshot(): Promise<DashboardSnapshot> {
  return jsonFetch<DashboardSnapshot>("/api/snapshot");
}

export function fetchSettings(): Promise<PublicSettings> {
  return jsonFetch<PublicSettings>("/api/settings");
}

export function updateSettings(
  patch: Partial<PublicSettings> & {
    observer_api_key?: string;
    clear_observer_api_key?: boolean;
  }
): Promise<PublicSettings> {
  return jsonFetch<PublicSettings>("/api/settings", {
    method: "PUT",
    body: JSON.stringify(patch),
  });
}

export function sendNudge(
  message: string,
  targetHint?: string
): Promise<NudgeRecord> {
  return jsonFetch<NudgeRecord>("/api/nudges", {
    method: "POST",
    body: JSON.stringify({ message, target_hint: targetHint || null }),
  });
}

export function resendNudge(nudgeId: string): Promise<NudgeRecord> {
  return jsonFetch<NudgeRecord>(
    `/api/nudges/${encodeURIComponent(nudgeId)}/resend`,
    { method: "POST" }
  );
}

export function updateObjective(
  objectiveId: string,
  patch: {
    status?: "pending" | "in_progress" | "completed";
    flag_value?: string | null;
    notes?: string;
  }
): Promise<DashboardSnapshot> {
  return jsonFetch<DashboardSnapshot>(
    `/api/objectives/${encodeURIComponent(objectiveId)}`,
    {
      method: "PUT",
      body: JSON.stringify(patch),
    }
  );
}

export function sendInterrupt(
  mode: "soft_escape" | "hard_sigint",
  followupNudge: string
): Promise<NudgeRecord> {
  return jsonFetch<NudgeRecord>("/api/interrupt", {
    method: "POST",
    body: JSON.stringify({
      mode,
      followup_nudge: followupNudge,
      confirmed: true,
    }),
  });
}

export function triggerObserverAnalyze(): Promise<ObserverInsights> {
  return jsonFetch<ObserverInsights>("/api/observer/analyze", {
    method: "POST",
  });
}

export function exportAntigravityContext(): Promise<Record<string, unknown>> {
  return jsonFetch<Record<string, unknown>>("/api/observer/context");
}

export function saveTopologyNode(
  nodeId: string,
  patch: Partial<TopologyNodeData> & { deleted?: boolean }
): Promise<DashboardSnapshot> {
  return jsonFetch<DashboardSnapshot>(
    `/api/topology/node/${encodeURIComponent(nodeId)}`,
    {
      method: "PUT",
      body: JSON.stringify(patch),
    }
  );
}

export function resetTopologyNodePosition(
  nodeId: string
): Promise<DashboardSnapshot> {
  return jsonFetch<DashboardSnapshot>(
    `/api/topology/node/${encodeURIComponent(nodeId)}/reset-position`,
    {
      method: "POST",
    }
  );
}

export function resetTopologyLayout(): Promise<DashboardSnapshot> {
  return jsonFetch<DashboardSnapshot>("/api/topology/reset-layout", {
    method: "POST",
  });
}

export function createTopologyEdge(
  edge: TopologyEdgeData
): Promise<DashboardSnapshot> {
  return jsonFetch<DashboardSnapshot>("/api/topology/edge", {
    method: "POST",
    body: JSON.stringify(edge),
  });
}

export function deleteTopologyEdge(edgeId: string): Promise<DashboardSnapshot> {
  return jsonFetch<DashboardSnapshot>(
    `/api/topology/edge/${encodeURIComponent(edgeId)}`,
    {
      method: "DELETE",
    }
  );
}

function normalizeRelPath(relPath: string): string {
  return relPath
    .trim()
    .replace(/\\/g, "/")
    .replace(/^(\.\/)+/, "")
    .replace(/^\/+/, "");
}

export function screenshotUrl(relPath: string): string {
  const normalized = normalizeRelPath(relPath);
  return `/api/evidence/screenshot/${normalized
    .split("/")
    .map(encodeURIComponent)
    .join("/")}`;
}

export async function fetchCodeFile(relPath: string): Promise<string> {
  const normalized = normalizeRelPath(relPath);
  const url = `/api/evidence/code/${normalized
    .split("/")
    .map(encodeURIComponent)
    .join("/")}`;
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`Failed to load ${relPath}: ${res.status}`);
  }
  return res.text();
}
