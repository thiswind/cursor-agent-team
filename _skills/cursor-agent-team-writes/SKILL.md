---
name: cursor-agent-team-writes
description: "All writes to shared ai_workspace state (topic tree, notes append, plan checkboxes, plans INDEX, branch topic files, board messages) go through the single write gateway cat_write.py — never direct Write/Edit. Invoke when: update the topic tree / add a round; append a note; check off plan items; rebuild plans INDEX; write a branch topic file / post or reply on the board (parallel sessions); any write intent targeting ai_workspace state files."
---

# CAT Operation Skill — State-layer Writes (single gateway)

One gateway, four operations, zero direct writes. The gateway serializes concurrent sessions (flock queue), validates per target (topic tree goes through validate_topic_tree), lands atomically (temp + os.replace), and journals every attempt (JSONL under ai_workspace/temp/cat_write_journal/). Direct Write/Edit on state files is the #1 discipline violation this skill exists to prevent.

## The scripts (single source of truth)

| Command | What it does |
|---|---|
| `python cursor-agent-team/_scripts/cat_write.py` | the gateway: notes --append [--branch Pn] / topic-read FILE [--branch Pn] / topic-round FILE --base BASE / plan-status / index-rebuild / branch-topic / board-post / board-reply / journal / lock-wait-report / memory (since 3.0.0) |

## Rules (hard)

- State-layer files are NEVER written with Write/Edit tools — always via cat_write.py
- Read a new draft with topic-read and keep its base before editing. topic-round checks --base under lock and validates R1-R6. On conflict read a new draft and reapply only your changes. Never refresh just the base, even with --force
- Lock wait is journaled; check lock-wait-report if sessions feel slow
- Parallel sessions: file-boundary split + gateway serialization = safe
- For a branch, read with topic-read FILE --branch Pn and write with branch-topic FILE --branch Pn --base BASE. Notes default to your own branch. Request shared plan changes on the board via board-post or board-reply
- Since 3.0.0 the gateway also lands the agent memory (memory/ files and the generated index) through its memory operation; call it through cat_memory.py, never by hand

## References

- RFC-CONCURRENCY-001 (workshop plans/) — design & rulings
- AGENTS-GUIDE.md sec.0 (the six habits and their gate lines)

---
<!-- Generated from commands.yaml by _scripts/build_commands.py — do not edit by hand. Edit commands.yaml and regenerate. -->

**Version**: v1.2.1 (Updated: 2026-12-31)

**Version History**:
- v1.1.0 (CAT v2.7.0, 2026-12-31): three operations for parallel sessions — branch-topic (a branch topic file: same validator plus the prefix rule R7), board-post and board-reply (one file per message on the shared board)
- v1.2.1 (CAT v3.0.0, 2026-12-31): notes --branch Pn lands a parallel branch's own closing record under branches/<Pn>/notes/, so the memory gate's line never changes a main-line file
- v1.2.0 (CAT v3.0.0, 2026-12-31): memory operation — one checked transaction (exclusive creates, checked replaces) that cat_memory.py uses for memory files and the generated index
- v1.0.0 (2026-09-08): gateway core (global flock, journal, topic-round via validator, notes/plan-status/index-rebuild)
