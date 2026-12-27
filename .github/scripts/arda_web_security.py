#!/usr/bin/env python3
"""Read-only publication security gate. Does not print matched secret values."""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parents[2]
TEXT_EXT = {".html", ".js", ".css", ".py", ".yml", ".yaml", ".json", ".md", ".txt", ".xml", ".svg"}
PRIVATE_EXT = {".udf", ".doc", ".docx", ".xls", ".xlsx", ".pdf", ".zip", ".7z", ".rar", ".pem", ".key", ".p12", ".pfx", ".db", ".sqlite", ".sqlite3", ".sql", ".bak"}
SECRET_PATTERNS = {
    "private key": r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----",
    "GitHub token": r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{35,})\b",
    "AWS access key": r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
    "Google API key": r"\bAIza[A-Za-z0-9_-]{35}\b",
    "OpenAI key": r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{32,}\b",
    "Slack token": r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b",
}
SECRET_PATTERNS = {key: re.compile(value) for key, value in SECRET_PATTERNS.items()}
UNSAFE_JS = re.compile(r"\b(?:eval|Function)\s*\(|\bdocument\s*\.\s*write(?:ln)?\s*\(|\.(?:innerHTML|outerHTML)\s*=|\.insertAdjacentHTML\s*\(")
ACTION = re.compile(r"^\s*-?\s*uses:\s*([^\s#]+)", re.M)


class Markup(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.issues = set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script" and a.get("src"):
            src = a["src"].strip().lower()
            if src.startswith(("http:", "https:", "//", "data:", "javascript:")):
                self.issues.add("nonlocal script")
        if tag in {"script", "iframe", "img", "link", "form", "source", "video", "audio"}:
            for k in ("src", "href", "action", "poster"):
                if (a.get(k) or "").strip().lower().startswith("http://"):
                    self.issues.add("unencrypted active resource")
        if tag == "input" and (a.get("type") or "").lower() in {"file", "password"}:
            self.issues.add("sensitive input on public static site")
        if tag == "form" and (a.get("method") or "").lower() == "post":
            self.issues.add("POST form on public static site")
        if any((a.get(k) or "").lstrip().lower().startswith("javascript:") for k in ("href", "src", "action")):
            self.issues.add("executable URL")


def tracked_paths():
    if (ROOT / ".git").exists():
        output = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
        return [ROOT / p.decode("utf-8", "surrogateescape") for p in output.split(b"\0") if p]
    return [p for p in ROOT.rglob("*") if p.is_file()]


def audit():
    issues = []
    texts = pages = 0
    paths = tracked_paths()
    for p in paths:
        rel = p.relative_to(ROOT).as_posix()
        if p.is_symlink():
            issues.append(("symlink in public repo", None))
            continue
        if p.suffix.lower() in PRIVATE_EXT or p.name.lower() == ".env" or p.name.lower().startswith(".env."):
            issues.append(("potential private file in public repo", None))
            continue
        if p.suffix.lower() not in TEXT_EXT:
            continue
        try:
            s = p.read_text(encoding="utf-8-sig")
        except (UnicodeError, OSError):
            issues.append(("cannot read tracked text", rel))
            continue
        texts += 1
        for label, pattern in SECRET_PATTERNS.items():
            if pattern.search(s):
                issues.append(("possible " + label + " (value suppressed)", None))
        if p.suffix.lower() == ".html":
            pages += 1
            parser = Markup()
            parser.feed(s)
            issues.extend((label, rel) for label in sorted(parser.issues))
        if rel.startswith("assets/js/") and UNSAFE_JS.search(s):
            issues.append(("unsafe JavaScript sink; review needed", rel))
        if rel.startswith(".github/workflows/") and p.suffix.lower() in {".yml", ".yaml"}:
            if not re.search(r"(?m)^permissions:\s*\n\s+contents:\s*read\s*$", s):
                issues.append(("workflow lacks explicit read-only default", rel))
            if re.search(r"(?m)^\s+\w+:\s*write\s*(?:#.*)?$", s):
                issues.append(("workflow requests write access; review required", rel))
            for action in ACTION.findall(s):
                if not re.fullmatch(r"actions/(?:checkout|setup-python|upload-artifact)@[0-9a-f]{40}", action):
                    issues.append(("unapproved or mutable action reference", rel))
            if "pull_request_target:" in s:
                issues.append(("privileged pull-request trigger", rel))
    print(f"Checked {len(paths)} tracked files, {texts} text files, {pages} HTML pages.")
    for label, path in issues:
        print(f"FAIL: {label}" + (f" [{path}]" if path else " [location suppressed]"))
    print(f"Security gate: {len(issues)} findings.")
    return bool(issues)


def self_test():
    assert SECRET_PATTERNS["GitHub token"].search("gh" + "p_" + "A" * 36)
    assert SECRET_PATTERNS["private key"].search("-----BEGIN " + "PRIVATE KEY-----")
    assert not SECRET_PATTERNS["GitHub token"].search("example-token")
    p = Markup()
    p.feed('<script src="https://example.invalid/code.js"></script><input type="password">')
    assert p.issues == {"nonlocal script", "sensitive input on public static site"}
    p = Markup()
    p.feed('<script src="assets/js/main.js"></script><a href="https://example.invalid/">link</a>')
    assert not p.issues
    assert UNSAFE_JS.search("node." + "innerHTML = value")
    print("Security gate self-tests passed.")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test()
    sys.exit(audit())
