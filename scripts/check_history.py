"""Offline, value-free signature sweep of reachable Git objects and UI bundles."""

import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

RULES = {
    "key_block": rb"-----BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-----",
    "cloud_key": rb"(?:AKIA|ASIA)[A-Z0-9]{16}|AIza[\w-]{35}",
    "provider": rb"(?<![\w-])(?:ghp_|github_pat_|sk-(?:proj-)?)[\w-]{32,}",
    "credential_assignment": rb"""(?i)(?:password|secret|api_key)\s*[:=]\s*['"][^'"\s$]{12,}['"]""",
}


def sweep():
    findings = Counter()
    checked = Counter()
    patterns = {name: re.compile(value) for name, value in RULES.items()}

    def inspect(group, data):
        if b"\0" in data[:8192]:
            checked["binary"] += 1
        checked[group] += 1
        for name, pattern in patterns.items():
            # Exact historic TOTP unit vector and GitHub example placeholder only.
            examples = {
                "188ffe9a9c35886a2e732c9739bee8c58d1339a7e35c9495171c74cf8dca61ae",  # pragma: allowlist secret (SHA-256 of public fixture)
                "ef8d9a4e72d9df03e6786cdeaed8be34af0d3a2c2cb3d47756dc84a242749a0e",  # pragma: allowlist secret (SHA-256 of public fixture)
            }
            if any(hashlib.sha256(m[0]).hexdigest() not in examples for m in pattern.finditer(data)):
                findings[group + "." + name] += 1

    objects = subprocess.check_output(["git", "rev-list", "--objects", "--all"])
    with subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as git:
        for row in objects.splitlines():
            git.stdin.write(row.split()[0] + b"\n")
            git.stdin.flush()
            _, kind, size = git.stdout.readline().split()
            data = git.stdout.read(int(size))
            git.stdout.read(1)
            if kind in (b"blob", b"commit", b"tag"):
                inspect("history", data)
        git.stdin.close()
        if git.wait():
            raise RuntimeError("Incomplete object scan")
    for file in Path("frontend/.next").rglob("*"):
        if file.is_file() and file.name != "lock" and "cache" not in file.parts and not file.is_symlink():
            inspect("bundle", file.read_bytes())
    print(json.dumps({"checked": checked, "candidate_counts": findings}))
    if findings or (Path("frontend/.next/BUILD_ID").exists() and not checked["bundle"]):
        raise SystemExit(1)


if __name__ == "__main__":
    sweep()
