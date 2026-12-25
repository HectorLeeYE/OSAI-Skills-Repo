"""End-to-end backend, collector, and API tests for OSAI Mission Control & Topology Dashboard."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.seed_dry_run import seed_workspace
from backend.config import AppPaths
from backend.models import ObjectiveOverridePatch, TopologyNodeOverride
from backend.nudges import enqueue_interrupt, enqueue_text_nudge, load_nudge_history, resend_nudge_by_id
from backend.parsers import (
    compute_agent_pulse,
    parse_activity_logs,
    parse_targets_file,
    parse_ts_epoch,
    parse_working_reports,
    save_objective_override,
)
from backend.state import DashboardState
from backend.topology import apply_node_override, reset_all_positions


def _load_collector_module():
    spec = importlib.util.spec_from_file_location("kali_collector", ROOT / "collector" / "kali-collector.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class BackendDryRunTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.workspace = Path(self.tmp.name)
        seed_workspace(self.workspace)
        self.paths = AppPaths(workspace_dir=self.workspace, static_dir=self.workspace / "no-static")
        self.state = DashboardState(self.paths)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_targets_and_markdown_parsing(self) -> None:
        parsed = parse_targets_file(self.paths.targets_file)
        self.assertTrue(parsed.exists)
        self.assertEqual(len(parsed.targets), 2)
        self.assertEqual(len(parsed.credentials), 2)
        self.assertEqual(len(parsed.objectives), 3)
        self.assertEqual(parsed.paths.get("tmux_target"), "osai-agent:0.0")

        acts = parse_activity_logs(self.workspace)
        self.assertEqual(len(acts), 6)

        steps, issues, _ = parse_working_reports(self.workspace)
        self.assertEqual(len(steps), 2)
        self.assertEqual(len(issues), 0)
        self.assertIn("OS{mcp_command_injection_foothold_2026}", steps[1].flags)

    def test_prose_and_finding_flag_extraction(self) -> None:
        report = self.workspace / "working-report-target-02.md"
        report.write_text(
            "1) Extracted flag in prose only\n\n"
            "Found local.txt value OS{prose_only_flag_1234} inside response.\n\n"
            "**Finding (CWE-200)**: Leaked proof.txt OS{finding_only_flag_5678}.\n",
            encoding="utf-8",
        )
        steps, _, _ = parse_working_reports(self.workspace)
        t2_step = next(s for s in steps if s.target == "target-02")
        self.assertIn("OS{prose_only_flag_1234}", t2_step.flags)
        self.assertIn("OS{finding_only_flag_5678}", t2_step.flags)

    def test_no_self_triggering_poll_signature_after_rebuild(self) -> None:
        self.state.rebuild_snapshot()
        sig1 = self.state._compute_workspace_signature()
        self.state.rebuild_snapshot()
        sig2 = self.state._compute_workspace_signature()
        self.assertEqual(sig1, sig2)

    def test_mixed_timestamp_sorting_and_event_loop_detection(self) -> None:
        # Space-separated 12:59 must sort AFTER ISO 12:00:00Z
        t_space = parse_ts_epoch("2026-12-24 12:59")
        t_iso = parse_ts_epoch("2026-12-24T12:00:00Z")
        self.assertGreater(t_space, t_iso)

        # Agent-events-only failure loop detection
        now = datetime(2026, 12, 24, 13, 0, 0, tzinfo=timezone.utc)
        evs = [
            {"ts": "2026-12-24T12:59:10Z", "agent": "mistral-vibe", "tool": "bash", "summary": "curl http://10.10.50.21/x", "status": "failed"},
            {"ts": "2026-12-24T12:59:20Z", "agent": "mistral-vibe", "tool": "bash", "summary": "curl http://10.10.50.21/x", "status": "failed"},
            {"ts": "2026-12-24T12:59:30Z", "agent": "mistral-vibe", "tool": "bash", "summary": "curl http://10.10.50.21/x", "status": "failed"},
            {"ts": "2026-12-24T12:59:40Z", "agent": "mistral-vibe", "tool": "bash", "summary": "curl http://10.10.50.21/x", "status": "failed"},
        ]
        pulse = compute_agent_pulse(evs, [], self.state.rebuild_snapshot().kali, now, 5, 4)
        self.assertEqual(pulse.state, "possible_loop")
        self.assertEqual(pulse.loop_count, 4)

    def test_unique_flag_matching_and_manual_objective_override(self) -> None:
        # Rewrite targets.txt so Q1 and Q2 are both pending on target-01
        raw = self.paths.targets_file.read_text(encoding="utf-8").replace("status: completed", "status: pending")
        self.paths.targets_file.write_text(raw, encoding="utf-8")

        snap = self.state.rebuild_snapshot()
        q1 = next(o for o in snap.targets_config.objectives if o.id == "Q1")
        q2 = next(o for o in snap.targets_config.objectives if o.id == "Q2")
        # Only Q1 should consume the single local.txt flag; Q2 must stay pending
        self.assertEqual(q1.status, "completed")
        self.assertEqual(q1.flag_value, "OS{mcp_command_injection_foothold_2026}")
        self.assertEqual(q2.status, "pending")
        self.assertIsNone(q2.flag_value)

        # Manual objective override persists
        save_objective_override(self.paths.state_dir, "Q2", ObjectiveOverridePatch(status="in_progress"))
        snap2 = self.state.rebuild_snapshot()
        q2_after = next(o for o in snap2.targets_config.objectives if o.id == "Q2")
        self.assertEqual(q2_after.status, "in_progress")
        self.assertTrue(q2_after.manual_override)

    def test_linter_catches_non_ascii_and_missing_screenshot(self) -> None:
        bad_report = self.workspace / "working-report-target-02.md"
        bad_report.write_text(
            "1) Bad step with em-dash — here\n![Missing](screenshots/target-02/missing.png)\n3) Skipped step 2\n",
            encoding="utf-8",
        )
        _, issues, _ = parse_working_reports(self.workspace)
        codes = {i.code for i in issues if i.target == "target-02"}
        self.assertIn("NON_ASCII", codes)
        self.assertIn("MISSING_SCREENSHOT", codes)
        self.assertIn("IMG_MISSING_BLANK_LINE", codes)
        self.assertIn("STEP_NUMBERING_GAP", codes)

    def test_nudge_interrupt_and_resend(self) -> None:
        rec = enqueue_text_nudge(self.paths.inbox_dir, "Pivot to MCP tools", "osai-agent:0.0", "target-01")
        self.assertEqual(rec.status, "queued")
        intr = enqueue_interrupt(self.paths.inbox_dir, "soft_escape", "Check /mcp/sse", "osai-agent:0.0")
        self.assertEqual(intr.type, "interrupt")
        resent = resend_nudge_by_id(self.paths.inbox_dir, self.paths.telemetry_dir, rec.id, "osai-agent:0.0")
        self.assertIsNotNone(resent)
        assert resent is not None
        self.assertEqual(resent.message, "Pivot to MCP tools")
        history = load_nudge_history(self.paths.inbox_dir, self.paths.telemetry_dir)
        self.assertEqual(len(history), 3)

    def test_topology_override_and_bulk_reset_layout(self) -> None:
        apply_node_override(self.paths.state_dir, "target-01", TopologyNodeOverride(x=512.0, y=333.0, pinned=True, status="Flagged"))
        snap = self.state.rebuild_snapshot()
        n = next(node for node in snap.topology.nodes if node.id == "target-01")
        self.assertEqual(n.x, 512.0)
        self.assertTrue(n.pinned)

        reset_all_positions(self.paths.state_dir)
        snap2 = self.state.rebuild_snapshot()
        n2 = next(node for node in snap2.topology.nodes if node.id == "target-01")
        self.assertFalse(n2.pinned)
        self.assertEqual(n2.status, "Flagged")

    def test_collector_helpers_and_binary_tailing(self) -> None:
        mod = _load_collector_module()
        # Cmdline-aware process classification
        self.assertEqual(mod.classify_process("python3", 8000, "python3 -m http.server 8000"), "http_staging")
        self.assertEqual(mod.classify_process("python3", 4444, "python3 -m pwncat -lp 4444"), "reverse_shell_listener")
        self.assertEqual(mod.classify_process("python3", 445, "python3 impacket-smbserver share ."), "smb_ldap_exfil")
        self.assertEqual(mod.classify_process("ssh", 1080, "ssh -D 1080 user@10.10.50.21"), "tunnel_proxy")

        # Tmux text sanitization
        self.assertEqual(mod.sanitize_tmux_text("-u flag\nline2\tline3"), "-u flag line2 line3")

        # Binary tailer reads brand-new files from byte 0 and buffers partial lines
        log_dir = self.workspace / "fake-vibe"
        log_dir.mkdir()
        events_out = self.workspace / "test-events.jsonl"
        tailer = mod.AgentLogTailer(events_out, self.workspace, "mistral-vibe", None, str(log_dir), discovery_interval_s=0.0)
        tailer.poll()  # initial scan
        new_log = log_dir / "sess1.jsonl"
        # Write incomplete line first (no trailing newline)
        new_log.write_bytes(b'{"tool":"bash","summary":"curl http://10.10.50.21"')
        tailer.poll()
        self.assertFalse(events_out.exists())
        # Complete the line with newline
        with open(new_log, "ab") as fh:
            fh.write(b',"status":"running"}\n')
        tailer.poll()
        lines = events_out.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 1)
        self.assertIn("curl http://10.10.50.21", lines[0])

    def test_kali_collector_preflight_cli(self) -> None:
        collector = ROOT / "collector" / "kali-collector.py"
        proc = subprocess.run(
            [sys.executable, str(collector), "--targets", str(self.paths.targets_file), "--check-preflight"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(data["passed"])
        checks_by_key = {c["key"]: c for c in data["checks"]}
        self.assertTrue(checks_by_key["code_dir"]["required"])
        self.assertTrue(checks_by_key["screenshots_dir"]["required"])
        self.assertFalse(checks_by_key["telemetry_dir"]["required"])
        self.assertFalse(checks_by_key["inbox_dir"]["required"])
        self.assertFalse(checks_by_key["state_dir"]["required"])

    def test_flags_txt_ledgers_writer_mode_and_ansi_lint(self) -> None:
        # 1. MODE= and flags.txt with ai_vector.txt + parity cross-check
        (self.workspace / "flags.txt").write_text(
            "[TIME]          2026-12-25 14:00:00 UTC\n"
            "[HOSTNAME]      target-01\n"
            "[IP]            10.10.50.21\n"
            "[FLAG NAME]     local.txt\n"
            "[FLAG CONTENTS] OS{mcp_command_injection_foothold_2026}\n\n"
            "[TIME]          2026-12-25 14:15:00 UTC\n"
            "[HOSTNAME]      target-02\n"
            "[IP]            10.10.50.22\n"
            "[FLAG NAME]     ai_vector.txt\n"
            "[FLAG CONTENTS] a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4\n",
            encoding="utf-8",
        )
        # 2. Driver ledgers: targets.md + credentials.md
        (self.workspace / "targets.md").write_text(
            "IP: 172.16.20.40\n"
            "HOSTNAME: qdrant-internal\n"
            "ROLE: Vector DB\n"
            "PORTS / SERVICES: 6333/tcp\n"
            "ROUTE / PIVOT: via target-01 ligolo0\n"
            "CURRENT ACCESS: anonymous HTTP read\n"
            "CLEANUP: none required\n",
            encoding="utf-8",
        )
        (self.workspace / "credentials.md").write_text(
            "ID: CRED-01\n"
            "TYPE: API Key\n"
            "PRINCIPAL: rag_admin\n"
            "VALUE: sk-internal-9999\n"
            "SOURCE: target-01 env\n"
            "EXPECTED SCOPE: target-02 Qdrant\n",
            encoding="utf-8",
        )
        # 3. Report agent log + report.md + ANSI escape check
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        (self.workspace / "report-agent-log.md").write_text(
            f"## [{now_iso}] Pass #2 completed\n"
            "Filled prose for target-01 steps 1-2.\n"
            "Gaps:\n"
            "- target-02 ai_vector.txt not yet in working-report-target-02.md\n",
            encoding="utf-8",
        )
        (self.workspace / "report.md").write_text("# Final Report\nClean ASCII.\n", encoding="utf-8")
        (self.workspace / "working-report-target-02.md").write_text(
            "1) Queried Qdrant embedding vectors\n\n"
            "```bash\ncurl -s http://172.16.20.40:6333/collections\n```\n\n"
            "```text\n\x1b[32mOK\x1b[0m\n```\n",
            encoding="utf-8",
        )

        snap = self.state.rebuild_snapshot()
        self.assertEqual(snap.targets_config.engagement.mode, "evidence-only")
        self.assertEqual(len(snap.flags), 2)
        f1 = next(f for f in snap.flags if f.flag_name == "local.txt")
        f2 = next(f for f in snap.flags if f.flag_name == "ai_vector.txt")
        self.assertTrue(f1.in_working_report)
        self.assertFalse(f2.in_working_report)

        # Ledger targets & credentials merged
        self.assertTrue(any(t.slug == "qdrant-internal" and t.cleanup == "none required" for t in snap.target_summaries))
        self.assertTrue(any(c.user == "rag_admin" and c.source == "credentials.md" for c in snap.targets_config.credentials))

        # Report agent status parsed
        self.assertTrue(snap.report_agent.present)
        self.assertEqual(snap.report_agent.status, "active")
        self.assertTrue(snap.report_agent.report_md_exists)
        self.assertEqual(snap.report_agent.skeleton_steps_count, 1)
        self.assertEqual(snap.report_agent.prose_steps_count, 2)
        self.assertTrue(len(snap.report_agent.reported_gaps) >= 1)

        # Linter caught ANSI_ESCAPE, STEP_MISSING_SCREENSHOT, and FLAG_NOT_IN_REPORT
        t2_issues = next(r for r in snap.report_readiness if r.target == "target-02").issues
        t2_codes = {i.code for i in t2_issues}
        self.assertIn("ANSI_ESCAPE", t2_codes)
        self.assertIn("STEP_MISSING_SCREENSHOT", t2_codes)
        self.assertIn("FLAG_NOT_IN_REPORT", t2_codes)

        # Embeddings vector tracked & handoff block generated
        emb_vec = next(v for v in snap.vector_coverage if v.vector == "Embeddings")
        self.assertGreaterEqual(emb_vec.attempts, 1)
        self.assertIn("OBJECTIVE:", snap.handoff_block)
        self.assertIn("CONFIRMED FINDINGS / FLAGS:", snap.handoff_block)

    def test_file_inbox_nudge_status_and_c2_port_roles(self) -> None:
        # Without tmux_target, history status should immediately be inbox_only (not queued)
        rec = enqueue_text_nudge(self.paths.inbox_dir, "Check flags.txt", None, "target-01")
        self.assertEqual(rec.status, "inbox_only")
        history = load_nudge_history(self.paths.inbox_dir, self.paths.telemetry_dir)
        self.assertEqual(history[-1].status, "inbox_only")

        # Sliver 8888 & zero-loader 8443 port role classification
        mod = _load_collector_module()
        self.assertEqual(mod.classify_process("unknown", 8888, ""), "reverse_shell_listener")
        self.assertEqual(mod.classify_process("unknown", 8443, ""), "http_staging")


if __name__ == "__main__":
    unittest.main()
