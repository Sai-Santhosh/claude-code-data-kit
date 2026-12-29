---
name: add-table
description: Add a new silver or gold table to the pipeline. Use when someone asks for a new dataset, metric table or feature table.
argument-hint: [table name and what it should answer]
---

Add this table: $ARGUMENTS

1. Say back in one sentence what one row means and what the key is. If either is unclear, ask before writing code.
2. Look at the source tables with the `lakehouse` tools: columns, row counts, empty values.
3. Write the test first, in `tests/test_pipeline.py`, with a few hand-made rows and answers you worked out by hand. Include one awkward case (a tie, an empty value or a duplicate).
4. Write the function in `pipeline/run.py`, next to the others. It takes DataFrames and returns one. No reading or writing files inside it.
5. Add the table to `CONTRACT` and to `run()`.
6. Run the tests, then the pipeline.
7. Ask the `pipeline-reviewer` subagent to check the result, and fix what it finds.

Finish with the table's row count, its key, and one example row.
