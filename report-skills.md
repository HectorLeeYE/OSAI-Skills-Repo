---
name: pentest-report-writer
description: >-
  Writes technical penetration testing and security assessment reports in Pandoc
  Markdown for compilation with noraj/OSCP-Exam-Report-Template-Markdown (Eisvogel),
  strictly matching Hector's exact writing voice, step-by-step logical cadence, and
  rigorous dual-evidence (code + screenshot) presentation style.
---

# Technical Penetration Testing Report Skill (OSCP / Eisvogel Markdown)

Follow this workflow, writing voice, and evidence standard whenever drafting, formatting, or editing a technical security assessment, CTF/lab writeup, or penetration testing report. The output Markdown compiles to PDF via [noraj/OSCP-Exam-Report-Template-Markdown](https://github.com/noraj/OSCP-Exam-Report-Template-Markdown) (`osert.rb` / Pandoc + Eisvogel LaTeX template).

---

## 1. Hard Formatting Rules (Non-Negotiable)

### Rule A: Standard 7-Bit ASCII Characters Only
LaTeX / Pandoc templates can fail or render corrupted glyphs when non-standard Unicode characters appear in Markdown or code blocks. Keep the entire `.md` file strictly within printable 7-bit ASCII (`0x20` to `0x7E`) plus standard newlines (`\n`).

Always replace non-standard characters as follows:
- Smart or curly quotes -> straight ASCII quotes (`"` and `'`)
- En-dash or em-dash -> standard hyphen (`-`) or double hyphen (`--`)
- Unicode arrows -> ASCII arrows (`->`, `<-`, `=>`)
- Mathematical / comparison symbols -> ASCII equivalents (`<=`, `>=`, `!=`, `*`, `^`, `~`)
- Ellipsis character -> three ASCII periods (`...`)
- Non-breaking spaces (`U+00A0`), zero-width spaces, emojis, or box-drawing characters -> standard ASCII spaces or clean Markdown tables (leave terminal ASCII/box tables inside screenshots rather than pasting non-ASCII glyphs)

### Rule B: Mandatory Empty Line Before and After Every Image
Every Markdown image MUST sit on its own standalone line, flush-left (column 0, never indented), with at least one completely empty line immediately above it AND at least one completely empty line immediately below it:

```markdown
![1-Upload Interface](img/web01/1-upload.png)

3) Hovering over the `.txt` file, we observed that the download URL was `http://challenge.vpsec.io:61294/download.php?file=6accb2c3901c2_test.txt`

![2-Download File](img/web01/2-download.png)
```

Never place text, list items, headings, or code fences on the line immediately above or below an image without an empty line in between:
- **Why**: Pandoc's `implicit_figures` extension only converts `![Caption](path)` into a numbered figure (`Figure X.Y: Caption`) when the image is an isolated paragraph surrounded by empty lines.
- **Inside numbered steps (`1)`, `2)`, `3)`)**: Do NOT indent images or multi-line code blocks inside list items. End the step text, leave an empty line, place the code block and/or image flush-left (each separated by an empty line), leave an empty line, and continue with the next explicit step number (`3)`, `4)`, ...). Pandoc's `fancy_lists` + `startnum` preserves the step numbers automatically.

### Rule C: Eisvogel / `noraj` YAML Frontmatter & Heading Rules
Start the Markdown file with this YAML frontmatter block:

```yaml
---
title: "<Assessment Name> Report"
author: "<author-email-or-id>"
date: "YYYY-MM-DD"
subject: "Penetration Testing Report"
keywords: ["Penetration Testing", "Security Assessment"]
subtitle: "<Assessment Name> Report"
lang: "en"
titlepage: true
titlepage-color: "1E90FF"
titlepage-text-color: "FFFFFF"
titlepage-rule-color: "FFFFFF"
titlepage-rule-height: 2
book: true
classoption: "oneside"
code-block-font-size: "\\scriptsize"
---
```

Heading rules for `book: true`:
- Do **not** manually number headings (write `# High-Level Summary`, not `# 2 High-Level Summary`); Pandoc numbers `#`, `##`, `###`, `####`, and `#####` automatically.
- Top-level `#` headings are chapters and start on a new page automatically.
- Wrap long lines in fenced code blocks (~95-100 chars) where practical so lines do not overflow PDF page margins.

---

## 2. Author Writing Style & Voice Guidelines

Match this exact voice and prose style throughout the report:

### A. Voice, Perspective & Spelling
- **First-person plural `"we"`**: Always write walkthroughs and recommendations as `"we"` / `"our"` (`"we observed"`, `"we registered"`, `"we can therefore..."`, `"Our implementation in Python is pasted as reference."`, `"We recommend patching..."`). Use the author's first name in third person only in the opening paragraph of `# High-Level Summary` (`"<Author> was tasked with performing an internal penetration test towards..."`).
- **Matter-of-fact, zero-fluff engineering prose**: Every sentence must do concrete work -- state an action taken, an observation made, a technical constraint, a root-cause mechanism, or what a result proves. Avoid dramatic storytelling, filler adjectives, rhetorical questions, or conversational hedging.
- **British / International English spelling in technical prose**: Prefer `sanitise` / `sanitised` / `sanitisation`, `categorised`, `prioritised`, `deserialisation`, `parameterised` / `parameterisation`, `normalise`, `analyser`, `defence` (while retaining standard technical API/header spellings such as `Authorization` or OffSec template phrasing in Chapter 1).
- **Use `(for example ...)` instead of `e.g.`**: In explanations and remediation steps, write out `(for example, a database ID)`, `(for example .jpg, .jpeg, .png)`, `(for example Frida or JNITrace)`, `(for example Argon2id, scrypt or bcrypt)` rather than Latin abbreviations (`e.g.`, `etc.`).
- **Inline code formatting**: Put all credentials (`Hector:Password123`), filenames (`upload.php`), paths (`/etc/passwd`), HTTP endpoints (`POST /users/add`), query parameters (`?user_id=5`), cookie attributes (`HttpOnly`, `SameSite=Lax`), OS users (`www-data`, `ctf`, `root`), hex addresses/bytes (`0x5032c`, `0x00`), and flags (`VANTAGEPOINT{...}`) in backticks. Bold GUI navigation paths using ASCII arrows (e.g., `Via **Window -> Functions**`, `**References -> Show References to Address**`).

### B. Characteristic Step Openers & Logical Transitions
Number every walkthrough using closing-parenthesis numbering (`1)`, `2)`, `3)`...) and connect steps using explicit cause-and-effect transitions:
- **Initial action / entry**:
  - `"Upon visit of the webapp, we created and logged into an account with <user>:<pass>."`
  - `"After accessing the <app description>, we registered an account with the credentials <user>:<pass> and entered."`
  - `"We performed a directory brute-force using <tool> with the following command, enumerating out the presence <path>."`
  - `"At the login endpoint at <URL>, we observed that..."`
- **Connecting observations to next steps**:
  - `"Via examination of the source code, we observe that the vulnerability of the <endpoint> lies in..."`
  - `"Via addition of the <flag> to the <tool> command in <step N>, we can enumerate..."`
  - `"With reference to Step <X> and Step <Y>, we can perform..."`
  - `"With reference to <endpoint/function>, there is a flaw implementation-wise."`
  - `"Therefore, with the information from Step <X>, we can create a PoC to..."`
  - `"Therefore, with this deterministic oracle, we used the provided wordlist to enumerate out..."`
  - `"We can therefore, in the browser, access the uploaded file and append our commands with the following."`
  - `"Upon execution, we can retrieve..."` / `"Upon refreshing the browser page, we observed that..."`
- **Concluding flag retrieval**:
  - `"With a bit of enumeration, we can read the flag with the following."`
  - `"Allowing us to obtain <FLAG>."` / `"This allows us to get the flag <FLAG>."` / `"This gives us the contents of the flag: <FLAG>"`

### C. Explaining Constraints, Bypasses & Security Assumptions
- **State constraints as explicit bullet lists before showing a non-trivial payload**:
  When a naive payload fails (WAF block, character length limit, `HttpOnly` cookie, no outbound network access from an admin bot, unquoted HTML attribute), state the exact constraints in bullets before presenting the final working payload:
  ```markdown
  5) Our final working payload is below. It has two constraints:

  - The payload sits inside an unquoted `onerror=` attribute, so a literal space would end the attribute and break the JavaScript. `/**/` (an empty JavaScript comment) was used in place of the spaces in `new XMLHttpRequest()`.
  - Requests to our external webhook did not arrive, which suggests the admin's bot cannot make outbound requests. So instead of sending the data out, the script reads `/post/1` and copies its contents into a new **public** post, created with the admin's own session, which we can then read.
  ```
- **Call out broken security assumptions**:
  In both walkthroughs and `Vulnerability Explanation` blocks, explicitly name the flawed assumption the developer made (for example: `"The design relied on the assumption that attackers could not read upload.php (see W1-1)."` or `"The security assumption made was that since the app always sends {\"admin\":false} and the key is hidden, users would be unable to send anything else."`).
- **Mention ROE & Tool Provenance**:
  - When running fuzzers or password sprays (`ffuf`, `hydra`), explicitly note rate-limiting flags used to respect Rules of Engagement (`"taking consideration to slow down rate of requests in line with ROE"`).
  - When introducing third-party analysis tools or public PoCs (`jadx`, `Ghidra`, `webcrack`, GitHub CVE PoCs, Snyk/GitHub advisories), include the exact plain URL for reproducibility (`"A copy of Ghidra can be obtained at https://github.com/NationalSecurityAgency/ghidra."`).

---

## 3. Evidence-Showing Methodology (Strict Reproducibility Standard)

Every claim in the report must be backed by **verifiable, reproducible evidence** so a reader or grader can replay every step without guessing.

### A. Pre-Writing Screenshot Inspection
1. **Read every screenshot image first** via `read_file` before writing. Never infer a screenshot's contents from its filename alone.
2. **Transcribe exact values** from screenshots (ports, tokens, cookies, file hashes, hex offsets, user IDs, error strings, and flags) so fenced code blocks and prose match the screenshots byte-for-byte.
3. **Note visual highlights**: If a screenshot contains red highlight boxes pointing out specific lines of code, headers, or UI fields, reference them explicitly (`"The relevant snippet is pasted below as reference, and has been indicated in the image."`).

### B. Always Announcement-Lead Every Code Block and Screenshot
Never drop an unintroduced code block or screenshot into the flow. End the preceding prose sentence with an explicit pointer to the evidence that follows:
- **In-browser URL / GET payload**: `"The exact in-browser request is included below, along with the contents of /etc/passwd."`
- **CLI command**: `"We proceeded with a password spray using the following command."`
- **Burp Suite capture**: `"The burpsuite request in full is included below, along with an image."` / `"Attached below is the Burp Repeater request of a benign login in Repeater."` / `"The burp request has been attached for reference."` / `"The authentication request in burp has been attached below as evidence."`
- **Source code snippet**: `"The relevant snippet is pasted below as reference."`
- **Custom PoC script**: `"Our implementation in Python is pasted as reference."`
- **Partial screenshot + full text**: `"A snippet is included in the screenshot, and the entirety is included as reference."` / `"The output is included in the screenshot. For ease of explanation in following steps, the deobfuscated output is pasted as is below."`
- **Reference tables**: `"Our table for renaming is also listed for reference."` / `"They are listed below for reference."` / `"The comparison is included below for reference."`

### C. Dual Evidence Pattern (Copy-Pasteable Text + Visual Screenshot)
Whenever an action involves a URL payload, CLI command, raw HTTP/Burp request, or exploit script, provide **both**:
1. The **exact text in a fenced code block** (so a grader can copy-paste without retyping from an image, and nothing is cut off).
2. The **screenshot** immediately below (separated by an empty line) proving the real execution and response.
3. The **plaintext result or flag** stated in prose below the screenshot (for example: `"This gives us usernames: admin, user, alterwind."` or `"Allowing us to obtain VANTAGEPOINT{...}."`).

Standard cadence inside a step:

```markdown
8) We can therefore, in the browser, access the uploaded file and append our commands with the following. We first used `id` to confirm our PoC. The output of `id` is `www-data`, which is expected given that the current application is a web application, indicating that the PoC is working.

```text
http://challenge.vpsec.io:61294/uploads/6accbe43209d2_2224.php?cmd=id
```

![7-Contents of ID](img/web01/7-id.png)

9) With a bit of enumeration, we can read the flag with the following.

```text
http://challenge.vpsec.io:61294/uploads/6accbe43209d2_2224.php?cmd=../readflag
```

Allowing us to obtain `VANTAGEPOINT{c78d336318debf9ae08ce0eb881a695d}`.

![8-Flag Contents](img/web01/8-flag.png)
```

### D. Baseline ("Benign") vs. Modified ("Malicious") Side-by-Side Proof
For logic, auth, redirect, and access-control flaws, always show the **benign baseline first**, then the **tampered request/state**, then the **resulting impact**:
- **Login / Error Oracles**: Screenshot the error for a non-existent username (`Invalid Username or Password!`), then screenshot the error for a valid username with a wrong password (`Wrong Password!`) before running `ffuf` / `hydra`.
- **Open Redirect**: Show the Burp Repeater Request/Response for a normal login (`?redir=/` -> `Location: /`), followed by the modified request (`?redir=evil.com` -> `Location: evil.com`).
- **Broken Access Control / Mass Assignment**: Show the benign Burp Request/Response first (for example, an admin adding a user, or a normal profile update), then show the modified Burp Request/Response (swapping in a low-privileged user's session cookie, or inserting an extra `role=administrator` form field), followed by a browser screenshot confirming the unauthorized state change (and re-login confirmation if session claims depend on it).
- **Cookie Forgery / Public Rendering Proof via Incognito**: When proving forged session tokens (JWT) or unauthenticated rendering of stored payloads (SSTI on `/contact-us`), show a clean **incognito browser session** first (proving no prior privileged session exists), show setting the forged cookie in DevTools Storage (if applicable), and screenshot the refreshed incognito page showing admin access or rendered output.
- **Custom Crypto / Forgery Round-Trip Check**: Before sending a forged encrypted payload to a target server, show encrypting the known benign message (for example `{"admin":false}`), encrypting the forged message (`{"admin":true}`), and decrypting the forged ciphertext locally to prove the script round-trips cleanly.

### E. Graduated PoC Escalation Ladder (Never Skip Intermediate Rungs)
Show each stage of exploitation with its own command/payload and screenshot rather than jumping straight to the final flag:
1. **Harmless PoC Confirmation**:
   - **RCE**: Run `id` or `whoami` first, screenshot the output, and state what user the service runs as (`www-data`, `ctf`, `root`) and whether that matches expectations.
   - **XSS**: Trigger a simple `<img src=x onerror=alert('XSS');>` or `<img src=x onerror=alert(1)>` first and screenshot the alert dialog before building the cookie-stealing or CSRF/XHR payload.
   - **SSTI**: Inject wrapped arithmetic such as `TEST<%= 7*7 %>END` (using `TEST...END` markers so output boundaries stand out clearly in the page) and screenshot `TEST49END` before executing OS commands.
   - **SQL Injection**: Show (1) `sqlmap` confirming the parameter is injectable (boolean/time/UNION), (2) `--dbs` enumerating database names, and (3) `-D <db> --dump` with screenshots of the dumped tables (`users`, `posts`, etc.).
2. **Adaptation / Bypass (if blocked)**: Show the failed attempt (such as a WAF `403` screenshot), explain the root constraint, and show both the code and screenshot of the adapted bypass.
3. **Directory / Environment Enumeration**: Run `ls -la /` (or app directory listing) to locate flag files, binaries, or application source code, with screenshot proof.
4. **Objective / Flag Retrieval & Post-Exploitation Impact**: Retrieve the flag (`cat /flag...` or `../readflag`) with screenshot + backticked plaintext flag. Where relevant, demonstrate real-world post-exploitation impact beyond the CTF flag (for example exfiltrating `/root/.profile` as `root`, reading application source code to uncover secondary vulnerabilities, or running `hashid` + `hashcat` against dumped database hashes -- and honestly reporting if offline cracking did not succeed within the wordlist).

### F. Reverse Engineering & Deobfuscation Evidence Standard
When documenting client-side obfuscation, APKs, or native binaries (`jadx`, `Ghidra`, `PyGhidra`):
1. **Record artifact metadata & exact tool settings**: Show `md5sum` and `unzip -l` for archives/APKs. In Ghidra, state the detected format/architecture (`ELF`, `AARCH64:LE:64:v8A`) and any non-default import options (such as setting Image Base to `0` so Ghidra addresses match file offsets, or leaving the DWARF analyser enabled).
2. **Bridge raw screenshots with clean Markdown mapping tables**:
   - JS deobfuscation: Include an `Original | Renamed to` table mapping hex identifiers (`_0x47a34e` -> `AES_IV`) followed by the renamed code.
   - Binary symbol / library attribution: Prove third-party obfuscation libraries (such as `obfuscate.h`) by comparing `Library's <header> | Recovered from <binary> | Where in Ghidra` rather than assuming from a filename alone.
   - Cross-references & control-flow flattening: Tabulate `Address | Function`, `Address | N | Plaintext`, `adrp address | String | In function`, and `State | Block | What it does` (explaining details like signed/unsigned hex display in the decompiler or `N` vs `N - 1` null-terminator lengths).
3. **Manual 1-byte sanity check**: When reversing a cipher/XOR routine, show a 1-byte manual calculation in prose against the decompiler byte dump (for example `0x5c ^ 0x27 = 0x7b`, `'{'`) before running a bulk recovery script.

### G. Screenshot Caption Naming Convention
- **Single-path target**: `![1-Upload Interface](...)`, `![2-Download File](...)`, `![3-Contents of /etc/passwd](...)`, ..., `![8-Flag Contents](...)`.
- **Multi-stage / multi-vector target**: Prefix captions by stage/branch letter so figures stay organized across vectors:
  - Stage 1 branches (`A`, `B`, `C`, `D`): `![A1-No Such user Exists](...)`, `![B2- Cracking JWT](...)`, `![C1- XSS standard Payload](...)`, `![D1- Benign Redirect](...)`.
  - Stage 2 branches (`AA`, `AB`, `AC`, `AD`): `![AA1- Creating proper admin token](...)`, `![AB1- Benign Add User](...)`, `![AC1- Benign Profile update](...)`, `![AD1- Authenticated as low-level user](...)`.

---

## 4. Complete Document Blueprint

Structure every report into these 4 chapters:

### Chapter 1: `# <Assessment Name> Report`
- `## Introduction`
  > The <Assessment Name> Report contains all efforts that were conducted in order to pass the <Assessment>. This report will be graded from a standpoint of correctness and fullness to all aspects of the assessment. The purpose of this report is to ensure that the student has a full understanding of penetration testing methodologies as well as the technical knowledge to meet the required qualifications.
  *(Adapt `"student"` / `"pass the Technical Assessment"` if writing for a client or academic module.)*
- `## Objective`
  > The objective of this assessment is to perform an internal penetration test against the <Target> network. The student is tasked with following methodical approach in obtaining access to the objective goals.

### Chapter 2: `# High-Level Summary`
- **Executive Narrative (2 paragraphs + system bullet list)**:
  - Paragraph 1: `<Author> was tasked with performing an internal penetration test towards <Target> network. An internal penetration test is a dedicated attack against internally connected systems. The focus of this test is to perform attacks, similar to those of a hacker and attempt to infiltrate <Target> network. <Author>'s overall objective was to evaluate the network, identify systems, and exploit flaws while reporting the findings back to <Target>.`
  - Paragraph 2: High-level findings overview noting the primary root-cause theme (for example security misconfigurations arising from invalid security assumptions), stating whether all targets were compromised, giving the target base URL/scope, and listing each system with a concise parenthetical attack-chain summary:
    - `- <SystemName> (<Initial vector/flaw>, <intermediate pivot/bypass>, leading to <final impact/privilege>)`
- `## Summary of Findings`
  - Scoring paragraph:
    > All findings are scored using the CVSS v3.1 base metrics (https://www.first.org/cvss/calculator/3.1). Severity ratings follow the CVSS v3.1 qualitative scale: None (0.0), Low (0.1-3.9), Medium (4.0-6.9), High (7.0-8.9) and Critical (9.0-10.0). Each finding is categorised by its CWE and its OWASP Top 10 (2021) category.
  - 6-column Markdown table:
    `| ID | System | Finding | Category (CWE / OWASP 2021) | CVSS | Rating |`
    Use target-prefixed IDs (`W1-1`, `W1-2`, `W2-1`, `M1-1`, `PT-A`, `PT-B`, ...).
  - Unscored observations note below table (when applicable):
    `Observations that were identified but not exploited, and are therefore not scored, are listed at the end of the relevant section.`
- `## Recommendations`
  - Concise remediation paragraph recommending patching prioritised by the CVSS ratings in the Summary of Findings -- explicitly citing all `Critical` finding IDs first and `High` finding IDs second -- and advising an ongoing regular patch program.

### Chapter 3: `# Methodologies`
- Opening paragraph introducing the testing approach and system-by-system breakout.
- `## Information Gathering`: Scope identification (or stating that no information gathering was required due to the predefined scope of the assessment).
- `## Penetration`:
  - Summary sentence: `The penetration testing portions of the assessment focus heavily on gaining access to a variety of systems. During this penetration test, we were able to successfully gain access to **<X>** out of the **<Y>** systems.`
  - **Standalone targets**: `### <TargetID>: <TargetName>` (for example `### Web01: SharedCloudy`) containing the `1)`, `2)`... numbered walkthrough and inline Finding blocks.
  - **Multi-stage pentest targets**: `### <TargetID>` broken into `#### Initial Access`, `#### Admin Stage`, `#### System Stage` -> `##### A: <Vector Name>`, `##### B: <Vector Name>`, followed by:
    - `#### Observations (not exploited)`: Bulleted unexploited weaknesses noted from source/recon.
    - `#### Overall Evaluation of Penetration Testing Challenge`: Synthesizes a realistic end-to-end breach chain (`1. Initial access (unauthenticated)` -> `2. Administrator access` -> `3. Code execution as root`), parallel attack paths, and the most urgent fixes.

### Inline Finding Block Template (Placed Immediately After Each Vulnerability's Proof)
Insert this exact block right after the step where a vulnerability's exploitation concludes (even if further steps in the same target chain into a second vulnerability):

```markdown
**Finding <ID>: <Descriptive Vulnerability Title> (CWE-<NNN>)**

**Vulnerability Explanation:** <Direct explanation of the root cause naming exact files, endpoints, parameters, and functions, plus the broken design assumption or link to earlier findings.>

**Potential Impact:** <Who can trigger it (unauthenticated visitor, registered user, low-privileged user, administrator) and the concrete impact on data, accounts, or host/network control.>

**Vulnerability Fix:** 1) <Primary root-cause fix in code/logic, citing concrete functions/APIs with "(for example ...)".> 2) <Secondary validation or defence-in-depth measure.> 3) <Operational or architectural hardening such as running as a low-privileged user, adding CSP, or rotating secrets.>

**Severity:** <Score> <Rating> (CVSS:3.1/AV:<X>/AC:<X>/PR:<X>/UI:<X>/S:<X>/C:<X>/I:<X>/A:<X>)
```

Special inline cases:
- **Same vulnerability reused in a later stage** (do not double-score):
  `**Vulnerability Explanation, Fix and Severity:** This is the same vulnerability as Finding <ID> (<Title>), scored once at <Score> <Rating> (CVSS:3.1/...). See <ID> for the explanation, impact and recommended fixes.`
- **ROE-limited follow-up note**:
  `**Addendum:** Although not performed, an unauthenticated attacker could also... This was not tested because of the rate limits in the Rules of Engagement.`
- **Unexploited weakness at the end of a standalone target**:
  `**Observation (not exploited):** <Description and fix.> This was not tested and is therefore not scored.`

### Chapter 4: `# Appendix` (When Large Source Files or Multi-Route Dumps Exist)
- `## Appendix A: Relevant Routes from <path> (<SystemName>)`
  - Cleanly formatted excerpts of only the relevant routes/functions, with concise inline `//` comments tying each flaw to its Finding ID (`(PT-A)`, `(PT-C)`, `(PT-J)`).
- `## Appendix B: Raw Output of <path>`
  - Brief note explaining how the raw output was obtained and wrapped (for example wrapped at 100 characters to fit the page), followed by the complete unmodified dump in a fenced code block.

---

## 5. Pre-Delivery Verification Checklist

Before completing any report task, run these checks on the generated `.md` file:

1. **Zero Non-ASCII Characters**:
   - PowerShell:
     ```powershell
     Select-String -Path .\report.md -Pattern '[^\x00-\x7F]'
     ```
   - Must return empty (0 matches).

2. **Empty Line Before and After Every Image (and Flush-Left Placement)**:
   - Python:
     ```python
     lines = open("report.md", encoding="utf-8").read().splitlines()
     for i, line in enumerate(lines):
         if line.lstrip().startswith("!["):
             assert line == line.lstrip(), f"Line {i+1}: Image must not be indented"
             assert i > 0 and lines[i - 1].strip() == "", f"Line {i+1}: Missing empty line BEFORE image"
             assert i + 1 < len(lines) and lines[i + 1].strip() == "", f"Line {i+1}: Missing empty line AFTER image"
     ```

3. **Evidence & Finding Consistency**:
   - Every command, URL payload, Burp request, and PoC script shown in a screenshot also appears as copy-pasteable text (or has its full reference script pasted below), and every flag screenshot has its exact `FLAG{...}` string in inline backticks.
   - Every image file path referenced in `![...](path)` exists on disk.
   - Every Finding ID in `Summary of Findings` matches an inline `**Finding <ID>: ...**` block in `Methodologies` with identical CVSS vector/score, qualitative rating, and CWE.
