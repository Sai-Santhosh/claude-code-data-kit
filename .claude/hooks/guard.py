#!/usr/bin/env python3
"""PreToolUse: stops Claude from changing raw data or running destructive commands. A rule in CLAUDE.md is advice; this is a lock."""
import json
import os
import re
import sys

RAW = ("data/landing", "data/tables/bronze_messages")
RULES = [
    (r"\b(drop|truncate)\s+(table|schema|database|catalog|view)\b", "Dropping or truncating tables needs a person"),
    (r"\bdelete\s+from\s+[\w.`\"]+\s*(;|[\"']|$)", "DELETE without WHERE would empty the table"),
    (r"\bgit\s+push\b.*(--force(?!-with-lease)|\s-f\b)", "Force pushing can erase a teammate's work"),
    (r"\b(rm|mv|truncate|shred)\b[^|;&]*\bdata\b", "Data folders are not deleted or moved by Claude"),
    (r">\s*\S*data/(landing|tables)", "Raw data and tables are only written by the pipeline"),
]


def reason(event, root):
    tool, given = event.get("tool_name"), event.get("tool_input", {})
    if tool in ("Edit", "Write"):
        path = os.path.relpath(os.path.realpath(os.path.join(root, given.get("file_path", ""))), os.path.realpath(root))
        if any(path == r or path.startswith(r + "/") for r in RAW):
            return "Raw data is never edited. Fix the problem in the silver step instead"
    if tool == "Bash":
        return next((why for rule, why in RULES if re.search(rule, given.get("command", ""), re.I)), None)


if __name__ == "__main__":
    e = json.load(sys.stdin)
    why = reason(e, os.environ.get("CLAUDE_PROJECT_DIR") or e.get("cwd", "."))
    if why:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": why}}))
