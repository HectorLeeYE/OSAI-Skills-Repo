import type { ComponentType } from "react";
import {
  Container,
  Cpu,
  Database,
  GitBranch,
  Globe,
  Layers,
  MessageSquareCode,
  Network,
  PlugZap,
  Server,
  Shield,
  ShieldAlert,
  Terminal,
  Waypoints,
} from "lucide-react";

export interface NodeTypeMeta {
  value: string;
  label: string;
  category: "OSAI AI" | "Pentest";
  Icon: ComponentType<{ className?: string; "aria-hidden"?: boolean }>;
}

export const NODE_TYPES: NodeTypeMeta[] = [
  { value: "kali", label: "Kali Linux (Attacker)", category: "Pentest", Icon: Terminal },
  { value: "ai_webui", label: "AI WebUI / Chatbot", category: "OSAI AI", Icon: MessageSquareCode },
  { value: "llm_inference", label: "LLM / Inference (Ollama/vLLM)", category: "OSAI AI", Icon: Cpu },
  { value: "rag_vector_db", label: "RAG / Vector DB", category: "OSAI AI", Icon: Layers },
  { value: "mcp_server", label: "MCP Server / Tool Host", category: "OSAI AI", Icon: PlugZap },
  { value: "multi_agent_hub", label: "Multi-Agent / A2A Hub", category: "OSAI AI", Icon: Network },
  { value: "supply_chain", label: "GitLab / ML Supply Chain", category: "OSAI AI", Icon: GitBranch },
  { value: "k8s_gpu", label: "K8s / GPU Node", category: "OSAI AI", Icon: Container },
  { value: "pivot_tunnel", label: "Pivot / Tunnel", category: "Pentest", Icon: Waypoints },
  { value: "firewall", label: "Firewall / Router", category: "Pentest", Icon: ShieldAlert },
  { value: "linux_server", label: "Linux Server", category: "Pentest", Icon: Server },
  { value: "windows_ad", label: "Windows / AD DC", category: "Pentest", Icon: Shield },
  { value: "database", label: "Database", category: "Pentest", Icon: Database },
  { value: "web_app", label: "Web App", category: "Pentest", Icon: Globe },
];

export function getNodeTypeMeta(nodeType: string): NodeTypeMeta {
  return (
    NODE_TYPES.find((t) => t.value === nodeType) ||
    NODE_TYPES.find((t) => t.value === "linux_server")!
  );
}
