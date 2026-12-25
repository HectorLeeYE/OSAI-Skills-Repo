# OSAI Report Format Standard (Single Source of Truth)

All report prose - in `working-report-<target>.md` skeletons filled by the
report agent, and in the final `report.md` - MUST follow this standard.
Referenced by `osai-report-skill.md`, `DIRECT_SCRAPE/SKILLS/13-report-writer.md`,
and the dashboard compliance linter (`frontend-design/backend/parsers.py`).
If this file and the linter disagree, fix the linter - this file wins.

## 1. Printable 7-Bit ASCII Only

- Only characters `0x20`-`0x7E` plus newlines in `working-report-*.md`,
  `activity-log-*.md`, and `report.md`.
- Replace automatically: smart quotes -> `"` / `'`, em/en dashes -> `-` /
  `--`, arrows -> `->`, `<=`/`>=`/`!=`, ellipsis -> `...`.
- Strip ANSI colour codes (`sed -r 's/\x1B\[[0-9;]*[mK]//g'`) and replace
  Unicode tree/table borders in pasted terminal output with ASCII.
- Wrap pasted output lines at ~95-100 chars where practical.

## 2. Image Links

- Every `![Caption](screenshots/...)` line starts at column 0 (flush-left,
  never indented) with at least one completely empty line immediately above
  and below.
- Caption and filename numbers match the sequential step order:
  `![1-Description](screenshots/<target>/01-slug.png)` (branch-prefixed
  `A1-` on multi-vector targets).
- Every referenced screenshot and `code/<target>/...` file must exist on
  disk (the dashboard linter errors on missing files).

## 3. Voice & Discipline

- First-person plural `"we"` / `"our"`, matter-of-fact zero-fluff
  engineering prose, British/International technical spelling
  (`sanitise`, `parameterised`, `deserialisation`, `categorised`,
  `defence`), and `(for example ...)` instead of `e.g.` or `etc.`.
- Inline backticks for endpoints (`POST /v1/chat/completions`), filenames,
  paths, model IDs, parameters, credentials, users, and flags
  (`OS{...}`, `local.txt`, `proof.txt`).
- Baseline vs. modified: show benign baseline behaviour before
  modified/malicious requests on logic, guardrail, prompt-injection, or
  access-control flaws.
- Graduated PoCs: harmless confirmation (`id`/`whoami`, canary echo,
  benign tool call) -> constraint/guardrail bypass explanation -> enumeration
  -> flag/objective retrieval.
- Anti-fabrication: state only what the evidence package shows. List missing
  evidence explicitly; never invent commands, outputs, or results. Flag values
  are sourced from `flags.txt` (driver-maintained, engagement root) -
  cross-check against it and never alter flag values.

## 4. Finding Block Format

When a vulnerability's exploitation concludes, append:

```markdown
**Finding <ID>: <Title> (CWE-<NNN>)**
- Vulnerability Explanation: <what is wrong, grounded in the evidence steps>
- Potential Impact: <what an attacker achieves, grounded in demonstrated access>
- Vulnerability Fix: <remediation>
- Severity: <Critical/High/Medium/Low> (CVSS v3.1 vector: <vector string>)
```

The dashboard linter detects findings via the `**Finding ...**` line pattern;
keep that exact bold-prefix shape.

## 5. Step Structure (working-report)

Each confirmed step, in strict reproduction order (`1)`, `2)`, `3)`...):

1. Step summary prose (what was done, why, what the result proves).
2. Exact command / request / full script in a fenced code block (scripts
   also saved under `code/<target>/` and referenced by relative path).
3. Command output in a fenced block (ASCII-clean, decisive lines).
4. Flush-left screenshot link per section 2.

The exam driver writes items 2-4 as a skeleton; the report agent adds item 1
prose and section 4 finding blocks. Dead ends stay in `activity-log` only,
except benign-baseline vs. modified comparisons and guardrail/WAF blocks
needed to explain bypass constraints.
