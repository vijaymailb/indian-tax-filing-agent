#!/usr/bin/env python3
"""PreToolUse guard: keep PAN, Aadhaar, IBAN and account numbers inside private/ and out of git and the network.
Exit code 2 blocks the tool call and shows stderr to Claude."""
import json
import os
import re
import sys

PAN = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
AADHAAR = re.compile(r"(?<![\d.,])\d{4}[ -]\d{4}[ -]\d{4}(?![\d.,])|(?<![\d.,])\d{12}(?![\d.,])")
IBAN = re.compile(r"\bDE\d{2}(?:\s?\d{4}){4}\s?\d{2}\b", re.I)
NETWORK = re.compile(r"\b(curl|wget|scp|sftp|rsync|nc|ncat|ftp)\b")


def block(msg):
    print(msg, file=sys.stderr)
    sys.exit(2)


def has_pii(text):
    return bool(text) and bool(PAN.search(text) or AADHAAR.search(text) or IBAN.search(text))


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        sys.exit(0)  # never break the session on bad input
    tool = data.get("tool_name", "")
    inp = data.get("tool_input", {}) or {}
    proj = os.path.abspath(os.environ.get("CLAUDE_PROJECT_DIR", os.getcwd()))
    private = os.path.join(proj, "private") + os.sep

    if tool in ("Write", "Edit", "MultiEdit"):
        path = os.path.abspath(inp.get("file_path", ""))
        texts = [inp.get("content"), inp.get("new_string")]
        texts += [e.get("new_string") for e in inp.get("edits", []) or [] if isinstance(e, dict)]
        if not path.startswith(private) and any(has_pii(t) for t in texts):
            block("Blocked: content looks like a PAN, Aadhaar or IBAN. Personal data may only be written under private/.")

    if tool == "Bash":
        cmd = inp.get("command", "")
        if re.search(r"\bgit\s+(add|commit|stash)\b", cmd) and "private/" in cmd:
            block("Blocked: never stage files from private/.")
        if "private/" in cmd and NETWORK.search(cmd):
            block("Blocked: private/ data must not be sent over the network.")
        if has_pii(cmd) and "private/" not in cmd:
            block("Blocked: command contains something that looks like a PAN, Aadhaar or IBAN.")
    sys.exit(0)


if __name__ == "__main__":
    main()
