# reference/ - legacy tool notes (superseded)

**STATUS (2026-12-25): legacy.** The canonical exam skill versions of these
documents now live in `collection/`:

- `sliver-usage.md` -> `collection/c2-sliver.md` (minimal Sliver C2).
- `zero-loader-usage.md` -> `collection/payload-zero-loader.md` (zero-loader
  packer + Sliver workflow across the two machines).

This folder is kept as legacy reference only. **Precedence**: for C2 and
payload-packing commands, `collection/` wins over this folder, which wins over
command examples inside `DIRECT_SCRAPE/SKILLS/` technique skills (full
hierarchy: `collection/README.md`). Do not mix pipelines (staging ports,
protocols, and build hosts differ).

---

## Operator notes (NOT agent instructions - ignore when loaded as a skill)

1) Just put commands I use with results in here, then get the AI to make into skills and suggest any changes that are needed
2) Include both Windows and Kali ones, remember to state prerequisites + output
3) Upload workflow for enumeration of credentials, tools to run etc
4) Can agent interpret bloodhound just like that?
5) Get it to use sliver for c2- test the creation of payloads and then just follow
