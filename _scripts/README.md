# _scripts - Framework-Level Scripts

Hard constraint validation scripts for deterministic LLM output validation.

## Design Philosophy

```
┌─────────────────────────────────────────────────┐
│                    LLM Layer                    │
│   (Soft constraints: prompt rules, may be       │
│    violated due to randomness)                  │
└────────────────────┬────────────────────────────┘
                     │ calls
                     ▼
┌─────────────────────────────────────────────────┐
│                  Script Layer                   │
│   (Hard constraints: Python scripts,            │
│    deterministic execution)                     │
│   - Validate output format                      │
│   - Check required fields                       │
│   - Return errors for LLM to retry              │
└─────────────────────────────────────────────────┘
```

- **Soft Constraints (LLM Layer)**: Guide LLM behavior through prompt rules
- **Hard Constraints (Script Layer)**: Validate output through deterministic scripts

## Script Index

| Script | Purpose | Key Flags |
|--------|---------|-----------|
| `validate_topic_tree.py` | Topic tree validation and update | `update --stdin` |
| `cleanup_ai_workspace.py` | Safe workspace file deletion | `--dry-run`, `--older-than`, `--pattern` |
| `tts_speak.py` | Text-to-speech (macOS only) | `--check`, `--list-voices` |
| `preflight_check.py` | Session initialization check | (no flags) |
| `persona_output.py` | Load persona for output | `--check` |
| `phase_marker.py` | Output canonical phase markers for workflow validation | `<phase> <done>`, `--help` |
| `role_identity/*.py` | Role declaration | (no flags) |
| `cat_write.py` | Single write gateway to shared state (notes, topic round, plan status, branch topic file, board message) | `notes --append`, `topic-round`, `branch-topic --branch Pn`, `board-post`, `board-reply` |
| `cat_doctor.py` | Health check: five checks (form, version, ignore policy, layout, install layer) | `--json`, `--fleet ROOT...` |
| `cat_smoke.py` | Fixed set of tasks on a throwaway workspace: do the core paths work on this version? | (run from the product tree) |
| `cat_parallel.py` | Parallel sessions: one git worktree per session | `start --name`, `status`, `merge`, `sync`, `adopt`, `board post\|reply\|unread`, `close` |
| `cat_memory.py` | Agent memory: one memory per file, four classes, generated index | `new`, `show`, `find`, `supersede`, `promote`, `index`, `audit` |

## Usage Examples

### Topic Tree Update (One-Step)

```bash
echo '{"action": "add_topic", "topic_id": "A", "topic_name": "New Topic"}' | \
  python cursor-agent-team/_scripts/validate_topic_tree.py update --stdin
```

### Workspace Cleanup

```bash
# Preview files older than 7 days
python cursor-agent-team/_scripts/cleanup_ai_workspace.py --older-than 7 --dry-run

# Delete by pattern
python cursor-agent-team/_scripts/cleanup_ai_workspace.py --pattern "*.bak"
```

### TTS Check

```bash
# Check if TTS is available
python cursor-agent-team/_scripts/tts_speak.py --check

# List available Chinese voices
python cursor-agent-team/_scripts/tts_speak.py --list-voices
```

### Session Initialization

```bash
python cursor-agent-team/_scripts/preflight_check.py
```

### Phase Marker (workflow validation)

After completing and reviewing a phase, call the script to output the canonical marker line (used by discuss/crew/writer/prompt_engineer/spec_translator workflows):

```bash
# Phase passed review
python cursor-agent-team/_scripts/phase_marker.py 0 true   # stdout: [Phase 0 DONE], exit 0

# Phase not passed
python cursor-agent-team/_scripts/phase_marker.py 2 false  # stdout: [Phase 2 NOT DONE], exit 1

# Usage and format
python cursor-agent-team/_scripts/phase_marker.py --help   # print to stderr, no marker line
```

## Detailed Documentation

For detailed parameters and options, run `--help` on any script:

```bash
python cursor-agent-team/_scripts/validate_topic_tree.py --help
python cursor-agent-team/_scripts/cleanup_ai_workspace.py --help
python cursor-agent-team/_scripts/tts_speak.py --help
python cursor-agent-team/_scripts/phase_marker.py --help
```

## Version History

- **v3.0.0** (2026-12-31): Added cat_memory.py (agent memory); `memory` joined the gateway
- **v2.7.0** (2026-12-31): Added cat_parallel.py (parallel sessions: one worktree per session) and listed cat_write.py; branch-topic, board-post and board-reply joined the gateway
- **v2.1.0** (2026-02-28): Added phase_marker.py for workflow phase marker output (PLAN-BU-001)
- **v2.0.0** (2026-02-03): Major refactoring - simplified documentation, removed deprecated content
- **v1.5.0** (2026-02-01): Translated to English
- **v1.4.0** (2026-02-01): Added cleanup_ai_workspace.py
- **v1.3.0** (2026-02-01): Added TTS environment check
- **v1.2.0** (2026-02-01): Added tts_speak.py
- **v1.0.0** (2026-01-31): Initial version
