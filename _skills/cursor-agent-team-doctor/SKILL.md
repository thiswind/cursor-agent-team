---
name: cursor-agent-team-doctor
description: "Machine-run the six cold-start checks — deployment form, version, effective Git tracking, layout consistency, install layer and round-close rule via cat_doctor.py. --fleet audits multiple host repos read-only. After an upgrade, run cat_smoke.py too: a fixed set of tasks that exercise the write gateway, the closing protocol and the return verifier on a throwaway workspace (the script prints its own count; documents do not carry a number). Invoke when: cold start in a CAT host repo; check CAT health; after install/upgrade verification; fleet audit across host repos; did the upgrade break the core paths; is the installed layer (skills/rules/commands) behind the product tree."
---

# CAT Operation Skill — CAT Health Check (cold start & upgrades)

The self-check of AGENTS-GUIDE sec.5.2 as one command. The ignore check reports whether the state layer is actually tracked — catching both legacy ignore-all remnants and fresh installs where nothing was added yet. The six checks answer "is CAT installed correctly here?". They do not answer "do the core paths still work on this version?" — that is the smoke set's question, and the two are run at the same moment.

## The scripts (single source of truth)

| Command | What it does |
|---|---|
| `python cursor-agent-team/_scripts/cat_doctor.py` | form/version/ignore/layout/install/roundclose checks; --fleet HOST ROOTS...; --json |
| `python cursor-agent-team/_scripts/cat_smoke.py` | A fixed set of tasks on a throwaway workspace (real host layout, a copy of _scripts/, plus installed-layer copies of the scripts under test): closing protocol both paths, write gateway positive and negative, the write gateway and the return verifier called from the INSTALLED copy, topic-tree validator, dispatch-return verifier, phase markers, real ai_workspace/ untouched; no model calls, a few seconds; exit 1 on any failure. The script prints the count; documents do not carry a number |

## Rules (hard)

- Run at cold start; trust its output over memory
- critical items (unknown form, irregular layout, untracked state layer, stale install layer) block work until resolved or acknowledged
- install layer stale means the skills/rules/commands under .<host>/ were copied from an older product tree: run that host's installer again, then doctor again
- After an upgrade, before the first real task: doctor, then cat_smoke.py. A red smoke check means the core paths are broken on this version — report it with the failing line; do not work around the gateway by hand
- The smoke set builds its own sandbox and never touches the real ai_workspace/. If it reports that it did, that is the finding
- Run the product tree's cat_smoke.py (`python3 cursor-agent-team/_scripts/cat_smoke.py`) from any directory, as the table above says. The copy installed under the skill's scripts/ exits 2 from there: it finds the real workspace by its own location, and beside the skills there is none

## References

- AGENTS-GUIDE.md sec.5 (deployment topologies)
- docs/DEPLOYMENT.md (v0.24.0; moved from the repository root to docs/ in CAT v2.5.11)

---
<!-- Generated from commands.yaml by _scripts/build_commands.py — do not edit by hand. Edit commands.yaml and regenerate. -->

**Version**: v1.3.0 (Updated: 2026-12-31)

**Version History**:
- v1.3.0 (CAT v3.0.0, 2026-12-31): two shapes only, plain directory and git submodule; a directory that is neither is form=unknown (critical). Fifth check renamed orphans to layout
- v1.2.0 (CAT v2.5.1, 2026-12-08): fifth check, install layer — issue #12, second case. The four checks read the product tree only, so a host could carry v2.x in cursor-agent-team/ and a copy of an older release under .<host>/ and pass. The fifth compares every install record with the product tree file by file; stale is critical.
- v1.1.0 (CAT v2.5.1, 2026-12-08): cat_smoke.py added — issue #12. The doctor passed while the closing protocol's --note and --tree-file paths had failed on argparse since v0.24.0; nothing exercised the real invocation path. Twelve fixed tasks, positive and negative, run on a throwaway host.
- v1.0.0 (2026-09-08): four checks + --fleet
