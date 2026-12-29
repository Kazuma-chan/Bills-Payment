"""Reads and writes the bills ledger: a GitHub repo if configured, else a local file."""
import base64
import csv
import io
import os
from decimal import Decimal
from pathlib import Path

import requests

FIELDS = ["date", "type", "category", "amount", "note"]
PATH = "data/bills.csv"
LOCAL = Path(__file__).parent / PATH


def _github():
    repo, token = os.getenv("GITHUB_REPO"), os.getenv("GITHUB_TOKEN")
    if bool(repo) != bool(token):
        raise RuntimeError("Set both GITHUB_REPO and GITHUB_TOKEN, or neither.")
    if not repo:
        return None
    url = f"https://api.github.com/repos/{repo}/contents/{PATH}"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    return url, headers, os.getenv("GITHUB_BRANCH", "main")


def load():
    """Return (rows, sha). sha is None for local files."""
    gh = _github()
    if gh:
        url, headers, branch = gh
        r = requests.get(url, headers=headers, params={"ref": branch}, timeout=20)
        r.raise_for_status()
        text = base64.b64decode(r.json()["content"]).decode("utf-8-sig")
        sha = r.json()["sha"]
    else:
        text, sha = LOCAL.read_text(encoding="utf-8-sig"), None
    return list(csv.DictReader(io.StringIO(text))), sha


def save(rows, sha, message):
    out = io.StringIO()
    writer = csv.DictWriter(out, FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    gh = _github()
    if not gh:
        tmp = LOCAL.with_suffix(".tmp")
        tmp.write_text(out.getvalue(), encoding="utf-8")
        tmp.replace(LOCAL)
        return
    url, headers, branch = gh
    body = {"message": message, "branch": branch, "sha": sha,
            "content": base64.b64encode(out.getvalue().encode()).decode()}
    requests.put(url, headers=headers, json=body, timeout=20).raise_for_status()


def balance(rows, until="9999-99"):
    """Income minus expenses for all months up to and including `until` (YYYY-MM)."""
    total = Decimal(0)
    for r in rows:
        if r["date"][:7] <= until:
            amount = Decimal(r["amount"])
            total += amount if r["type"] == "income" else -amount
    return total
