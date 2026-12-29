# Railcar telematics pipeline

PySpark, three layers: bronze (as received), silver (clean), gold (one row per car per day). All of it is in `pipeline/run.py`.

- Raw data is never changed. Fix problems in silver.
- No row disappears. A row that fails a rule goes to `silver_rejected` with a reason.
- Every table has an entry in `CONTRACT`: its key and required columns.
- Use the `lakehouse` MCP tools to look at data. Do not write one-off scripts for it.
- When you report a number, show the query it came from.

Run: `python -m pipeline.run data`. Test: `python -m pytest`.
