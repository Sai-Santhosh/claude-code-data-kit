#!/usr/bin/env python3
"""PostToolUse: after an edit to the pipeline, run its tests. Exit code 2 hands the failure straight back to Claude."""
import json
import os
import subprocess
import sys

root = os.environ.get("CLAUDE_PROJECT_DIR", ".")
path = os.path.relpath(json.load(sys.stdin).get("tool_input", {}).get("file_path", root), root)
if path.startswith("pipeline/") and path.endswith(".py"):
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "tests/test_pipeline.py"], cwd=root, capture_output=True, text=True)
    if r.returncode:
        print(f"Tests fail after editing {path}. Fix this before going on.\n" + r.stdout[-2500:], file=sys.stderr)
        sys.exit(2)
