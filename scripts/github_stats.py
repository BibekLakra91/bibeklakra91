"""Live GitHub numbers for the stats section. Stdlib only.

Uses GH_TOKEN / GITHUB_TOKEN when set (the Action passes its built-in token);
without one it still works, within GitHub's 60 requests/hour anonymous limit.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://api.github.com"


def _token() -> str | None:
    return os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")


def _get(url: str, data: bytes | None = None) -> tuple[int, bytes]:
    req = urllib.request.Request(url, data=data, headers={
        "User-Agent": "profile-card-builder",
        "Accept": "application/vnd.github+json",
    })
    if _token() and url.startswith(API):
        req.add_header("Authorization", f"Bearer {_token()}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, r.read()


def _json(url: str):
    return json.loads(_get(url)[1])


def contributions_last_year(login: str) -> int:
    if _token():
        q = {"query": "query($u:String!){user(login:$u){contributionsCollection"
                      "{contributionCalendar{totalContributions}}}}",
             "variables": {"u": login}}
        out = json.loads(_get(f"{API}/graphql", json.dumps(q).encode())[1])
        return out["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    # no token: read the number off the public contribution graph
    page = " ".join(_get(f"https://github.com/users/{login}/contributions")[1].decode().split())
    m = re.search(r"([\d,]+)\s+contributions?\s+in the last year", page)
    if not m:
        raise RuntimeError("could not read the contribution count; set GH_TOKEN")
    return int(m.group(1).replace(",", ""))


def lines_of_code(login: str, repos: list[dict], cache_file: Path) -> tuple[int, int]:
    """Additions/deletions authored by `login` across their own (non-fork) repos.

    GitHub computes these per repo in the background and answers 202 until
    ready, so results are cached per repo and only refreshed after a push.
    """
    cache = json.loads(cache_file.read_text()) if cache_file.exists() else {}
    added = deleted = 0
    missing = []
    for repo in repos:
        name, pushed = repo["full_name"], repo["pushed_at"]
        hit = cache.get(name)
        if hit and hit["pushed_at"] == pushed:
            added, deleted = added + hit["a"], deleted + hit["d"]
            continue
        result = None
        for attempt in range(10):
            try:
                status, body = _get(f"{API}/repos/{name}/stats/contributors")
            except urllib.error.HTTPError as e:
                if e.code in (404, 409, 451):  # gone, empty or blocked: counts as 0
                    result = {"pushed_at": pushed, "a": 0, "d": 0}
                    break
                _save(cache_file, cache)
                raise RuntimeError(f"{name}: HTTP {e.code} (rate limited? set GH_TOKEN)") from e
            if status == 200:
                a = d = 0
                for c in json.loads(body or b"[]") or []:
                    if (c.get("author") or {}).get("login", "").lower() == login.lower():
                        a += sum(w["a"] for w in c["weeks"])
                        d += sum(w["d"] for w in c["weeks"])
                result = {"pushed_at": pushed, "a": a, "d": d}
                break
            if status == 204:  # empty repo
                result = {"pushed_at": pushed, "a": 0, "d": 0}
                break
            time.sleep(min(2 + attempt * 2, 10))  # 202: still computing
        if result is None:
            result = hit  # still computing: keep the previous number if we have one
        if result is None:
            missing.append(name)
            continue
        cache[name] = result
        added, deleted = added + result["a"], deleted + result["d"]
    _save(cache_file, cache)
    if missing:  # never publish an undercount
        raise RuntimeError("GitHub is still computing lines of code for "
                           f"{', '.join(missing)}; run again in a minute")
    return added, deleted


def _save(cache_file: Path, cache: dict) -> None:
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(json.dumps(cache, indent=1, sort_keys=True) + "\n")


def fetch(login: str, want: set[str], cache_file: Path) -> dict:
    user = _json(f"{API}/users/{login}")
    repos, page = [], 1
    while True:
        batch = _json(f"{API}/users/{login}/repos?per_page=100&type=owner&page={page}")
        repos += batch
        if len(batch) < 100:
            break
        page += 1
    own = [r for r in repos if not r["fork"]]
    out = {
        "login": user["login"],
        "avatar_url": user["avatar_url"],
        "created": dt.date.fromisoformat(user["created_at"][:10]),
        "repos": user["public_repos"],
        "stars": sum(r["stargazers_count"] for r in own),
        "followers": user["followers"],
    }
    if "contributions" in want:
        out["contributions"] = contributions_last_year(login)
    if "loc" in want:
        out["loc_added"], out["loc_deleted"] = lines_of_code(login, own, cache_file)
    return out
