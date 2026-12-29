"""An MCP server that lets Claude read the tables but never change them.  python -m lakehouse.server"""
import json
import os
from pathlib import Path

import duckdb
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

LIMIT = 50


def connect(root):
    """Loads the tables into memory, then switches off all access to files and the network."""
    con = duckdb.connect()
    for p in sorted((Path(root) / "tables").glob("*")):
        con.execute(f"create table {p.name} as select * from read_parquet('{p}/*.parquet')")
    con.execute("set enable_external_access = false")
    con.execute("set lock_configuration = true")
    return con


def build(root):
    server = MCPServer("lakehouse")

    def ask(sql):
        con = connect(root)                                # a new copy each time, so nothing can leak between calls
        try:
            if [s.type for s in con.extract_statements(sql)] != [duckdb.StatementType.SELECT]:
                raise ToolError("Send one SELECT statement")
            r = con.execute(sql)
            cols, rows = [d[0] for d in r.description], r.fetchmany(LIMIT + 1)
        except duckdb.Error as e:
            raise ToolError(str(e).split("\n")[0]) from None
        finally:
            con.close()
        return json.dumps({"columns": cols, "rows": rows[:LIMIT], "more": len(rows) > LIMIT}, default=str)

    @server.tool()
    def list_tables() -> str:
        """Tables, their columns and row counts. Start here."""
        con = connect(root)
        names = [n for n, in con.execute("select table_name from information_schema.tables order by 1").fetchall()]
        return json.dumps({n: {"rows": con.execute(f"select count(*) from {n}").fetchone()[0],
                               "columns": {c[0]: c[1] for c in con.execute(f"describe {n}").fetchall()}} for n in names})

    @server.tool()
    def query(sql: str) -> str:
        """Run one read-only SELECT. Returns at most 50 rows, so summarize in SQL."""
        return ask(sql)

    @server.tool()
    def last_runs(n: int = 5) -> str:
        """Row counts, rejected rows and problems from the latest pipeline runs, newest first."""
        p = Path(root) / "runs.jsonl"
        lines = p.read_text().splitlines() if p.exists() else []
        return json.dumps([json.loads(x) for x in lines[::-1][:max(1, min(n, 20))]])

    return server


if __name__ == "__main__":
    build(os.getenv("DATA_ROOT", "data")).run()
