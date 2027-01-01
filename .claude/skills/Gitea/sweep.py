"""Gitea sweep: what is mine to action, on any repo. Usage: sweep.py <owner>/<repo>"""
import json, os, sys, urllib.request


def env(key):
    """GITEA_* since 2026-10-09; GOGS_* kept as fallback for machines not yet updated."""
    return os.environ.get("GITEA_" + key) or os.environ["GOGS_" + key]


REPO = sys.argv[1] if len(sys.argv) > 1 else "Ramsden-International/CagesWaitrose"
BASE = env("URL") + "/api/v1/repos/" + REPO
ME = "claude"   # the account Claude posts as — its own token now, no Sudo


def get(path):
    r = urllib.request.Request(BASE + path,
                               headers={"Authorization": "token " + env("TOKEN")})
    return json.load(urllib.request.urlopen(r))


def open_issues():
    """Every open issue, not just Gitea's first page: open rocks alone can fill one."""
    page = 1
    while True:
        batch = get(f"/issues?state=open&type=issues&limit=50&page={page}")
        yield from batch
        if len(batch) < 50:
            return
        page += 1


mine, theirs = [], []
for i in open_issues():
    labels = {l["name"] for l in i.get("labels") or []}
    n, title = i["number"], i["title"]
    if "triage" in labels:
        mine.append((n, title, "triage -> investigate and post a plan"))
    elif "execute plan" in labels:
        mine.append((n, title, "execute plan -> build it"))
    elif "fix failed" in labels:
        mine.append((n, title, "fix failed -> re-plan"))
    elif "plan" in labels:
        cs = get(f"/issues/{n}/comments")
        last = cs[-1]["user"]["login"] if cs else None
        if last != ME:
            mine.append((n, title, f"plan -> {last} replied, revise the plan"))
        else:
            theirs.append((n, title, "plan -> awaiting review"))

for tag, rows in (("MINE TO ACTION", mine), ("WITH MATTHEW", theirs)):
    print(f"\n== {tag} ==" if rows else f"\n== {tag} == (none)")
    for n, title, why in rows:
        print(f"  #{n:<3} {title[:44]:<46} {why}")
