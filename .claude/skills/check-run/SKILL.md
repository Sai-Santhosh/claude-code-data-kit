---
name: check-run
description: Run the pipeline and explain in plain English whether the data can be trusted. Use after a load or when a number looks wrong.
allowed-tools: Bash(python -m pipeline.run *), mcp__lakehouse__last_runs, mcp__lakehouse__query, mcp__lakehouse__list_tables
---

1. Run `python -m pipeline.run data`.
2. Compare it with earlier runs using `last_runs`. Look for a change of more than 10% in any row count, or a reject reason that is new or has doubled.
3. If something moved, find the cause with `query` before suggesting a fix. Check whether it is one car, one day or everything.

Answer for someone who does not write code:

- **Can we use it?** Yes, no, or yes except for...
- **What changed**, with numbers.
- **What to do next**, and who needs to do it.

Never change the pipeline while using this skill.
