# Board

The shared message board of parallel sessions. Tracked: one file per message,
so a message reaches its readers by merge and sync — it is not instant.

| Rule | |
|------|------|
| One message, one file | `board/<YYYYMMDD-HHMMSS>-<from>-<nnn>-<slug>.md`; the name never collides, so nothing conflicts |
| Header | `id`, `from`, `to` (a branch number, `main` or `all`), `time`, `subject`, `refs`; then a blank line and the body |
| A reply | Another file whose `refs` names the message it answers |
| How to write | `cat_parallel.py board post` / `board reply` (both go through `cat_write.py`); never by hand |
| How to read | `cat_parallel.py board unread`; every `merge`, `sync`, `status` and cold start prints what is new |

**Last Updated**: 2026-12-31
