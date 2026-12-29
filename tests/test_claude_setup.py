"""The Claude Code setup is code too, so it is tested like code."""
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest
from mcp import Client

from lakehouse.server import build

ROOT = Path(__file__).parent.parent


def hook(name, event, root=ROOT):
    return subprocess.run([sys.executable, str(ROOT / ".claude/hooks" / name)], input=json.dumps(event), capture_output=True, text=True,
                          env={**os.environ, "CLAUDE_PROJECT_DIR": str(root)})


def blocked(tool, **given):
    out = hook("guard.py", {"tool_name": tool, "tool_input": given}).stdout
    return bool(out) and json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.mark.parametrize("c", ["databricks sql 'DROP TABLE gold_car_day'", "rm -rf data", "rm -r ./data/tables", "psql -c \"delete from gold_car_day\"",
                               "git push origin main --force", "echo x > data/landing/a.jsonl", "truncate table t"])
def test_guard_blocks(c):
    assert blocked("Bash", command=c)


@pytest.mark.parametrize("c", ["python -m pytest -q", "ls data", "git push origin main", "git push --force-with-lease", "delete from t where id = 1", "rm -r build", "python -m pipeline.run data"])
def test_guard_lets_normal_work_through(c):
    assert not blocked("Bash", command=c)


def test_guard_protects_raw_data_even_through_odd_paths():
    assert blocked("Write", file_path=str(ROOT / "data/landing/x.jsonl"))
    assert blocked("Edit", file_path=str(ROOT / "pipeline/../data/tables/bronze_messages/p.parquet"))
    assert not blocked("Edit", file_path=str(ROOT / "pipeline/run.py"))


def test_edit_that_breaks_the_pipeline_is_handed_back(tmp_path):
    for d in ("pipeline", "tests"):
        shutil.copytree(ROOT / d, tmp_path / d, ignore=shutil.ignore_patterns("__pycache__"))
    f = tmp_path / "pipeline/run.py"
    event = {"tool_name": "Edit", "tool_input": {"file_path": str(f)}}
    f.write_text(f.read_text().replace("between(0, 100)", "between(0, 1000)"))
    r = hook("test_after_edit.py", event, tmp_path)
    assert r.returncode == 2 and "Fix this" in r.stderr
    assert hook("test_after_edit.py", {"tool_input": {"file_path": str(tmp_path / "README.md")}}, tmp_path).returncode == 0


@pytest.fixture
def data(tmp_path):
    (tmp_path / "tables/gold_car_day").mkdir(parents=True)
    duckdb.execute(f"copy (select 'A' as car_id, range as day from range(60)) to '{tmp_path}/tables/gold_car_day/p.parquet'")
    (tmp_path / "secret.csv").write_text("a\n1\n")
    return tmp_path


def ask(root, tool, **given):
    async def go():
        async with Client(build(root)) as c:
            r = await c.call_tool(tool, given)
            return r.is_error, r.content[0].text
    return asyncio.run(go())


def test_server_reads_and_caps_rows(data):
    assert json.loads(ask(data, "list_tables")[1])["gold_car_day"]["rows"] == 60
    r = json.loads(ask(data, "query", sql="select * from gold_car_day")[1])
    assert len(r["rows"]) == 50 and r["more"]


@pytest.mark.parametrize("sql", ["drop table gold_car_day", "select 1; drop table gold_car_day", "select * from read_csv('{root}/secret.csv')",
                                 "copy gold_car_day to '{root}/x.csv'", "set enable_external_access = true", "select * from nope"])
def test_server_refuses_anything_else(data, sql):
    assert ask(data, "query", sql=sql.format(root=data))[0]
    assert not (data / "x.csv").exists()


def test_every_tool_named_in_the_setup_exists(data):
    async def go():
        async with Client(build(data)) as c:
            return {t.name for t in (await c.list_tools()).tools}
    names = asyncio.run(go())
    text = "".join(p.read_text() for p in (ROOT / ".claude").rglob("*.md"))
    assert set(re.findall(r"mcp__lakehouse__(\w+)", text)) <= names
    assert "lakehouse" in json.loads((ROOT / ".mcp.json").read_text())["mcpServers"]
    s = json.loads((ROOT / ".claude/settings.json").read_text())
    for group in s["hooks"].values():
        for h in group[0]["hooks"]:
            assert (ROOT / re.search(r"\.claude/\S+\.py", h["command"])[0]).exists()
