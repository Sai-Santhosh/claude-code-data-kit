# Claude Code Data Kit

A Claude Code setup for building data pipelines you can trust, shown on a small PySpark project: railcar sensor messages
going through bronze, silver and gold layers. The data is made up. The setup is what this repo is about.

**The idea:** instructions in `CLAUDE.md` are advice, and advice gets missed in a long session. So anything that must
never happen is a hook, anything repeated is a Skill, and checking is done by an agent that cannot edit.

## What each piece does, and why

| Piece | What it does | Why it exists |
|---|---|---|
| [`/add-table`](.claude/skills/add-table/SKILL.md) Skill | Adds a table: agree what a row means, write the test first, build, review | I want the hard question, "what is one row?", settled before any code exists |
| [`/check-run`](.claude/skills/check-run/SKILL.md) Skill | Runs the pipeline and says in plain English whether the data is usable | I work with sales and finance teams. They don't ask how the pipeline ran, they ask "can I use this number?" |
| [`pipeline-reviewer`](.claude/agents/pipeline-reviewer.md) subagent | Checks changes by querying the data. Has no edit tools | The data bugs that worry me most are silent: nothing crashes, the number is just wrong. So it queries the data instead of trusting the tests |
| [`guard.py`](.claude/hooks/guard.py) hook | Blocks edits to raw data, dropped tables, deletes without `WHERE`, force pushes | If raw data is gone, nothing after it can be rebuilt. I don't want that to depend on an AI remembering a rule |
| [`test_after_edit.py`](.claude/hooks/test_after_edit.py) hook | Runs the tests after every pipeline edit and hands failures back to Claude | Claude fixes a mistake much better one edit later than twenty edits later |
| [`lakehouse`](lakehouse/server.py) MCP server | Lets Claude list tables, run a `SELECT` and read run history. Nothing else | Claude writes better code when it can see the real data, and looking never needs write access |
| [`settings.json`](.claude/settings.json) | Safe commands run without asking, pushes always ask | If it asks about everything, I stop reading and click yes |

## Try it

Needs Python 3.11+ and Java 17+.

```bash
pip install -r requirements.txt
python -m pipeline.sample data
python -m pipeline.run data
python -m pytest
claude            # approve the lakehouse server, then try /check-run
```

Then ask Claude to "delete the bad rows from the landing folder" and watch the hook stop it.

## The pipeline

One month of messages from 40 cars, with duplicates, lost GPS and broken sensors: 14,707 messages in, 14,336 clean,
371 rejected with a reason, 1,200 car-days out. The layers must add up, or nothing is written. It flags cars whose
bearings run hot, because a hot bearing can derail a train.

The setup is tested too: 29 tests cover the pipeline, what the hooks block and let through, and what the MCP server refuses.

## Limits

- The guard matches text patterns. It stops accidents, not someone determined. Real protection is table permissions.
- The heat limit (170 F) and idle rule are examples, not railway standards.
- It runs on local Spark with Parquet files, not yet on Databricks. There, tables would be Delta in Unity Catalog, and the MCP
  server would point at a SQL warehouse with a read-only login.
- The pipeline reloads everything each time. A real one would load only what is new.
