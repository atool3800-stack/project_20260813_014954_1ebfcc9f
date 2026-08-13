
import os, json, re, datetime, sys
from collections import Counter, defaultdict

BASE = "/workspace/dumps/workspace/results"
OWNER = "atool3800-stack"
REPO = "project_20260813_014954_1ebfcc9f"

def load(name):
    p = os.path.join(BASE, name)
    if os.path.exists(p):
        with open(p) as f:
            return json.load(f)
    return []

# ---------- Keyword categories ----------
KEYWORD_RULES = {
    "security": ["security", "vulnerability", "cve", "xss", "injection", "auth bypass",
                 "unauthorized", "data breach", "privilege escalation", "csrf", "ssrf",
                 "exploit", "hardcoded credential", "deserialization", "open redirect"],
    "performance": ["performance", "slow", "latency", "throughput", "cpu", "memory bloat",
                    "high ram", "response time", "n+1", "bottleneck", "regression"],
    "reliability": ["bug", "error", "crash", "memory leak", "deadlock", "race condition",
                    "timeout", "exception", "fail", "corruption", "broken", "intermittent"],
    "documentation": ["documentation", "docs missing", "missing documentation", "missing docs",
                      "unclear", "no documentation", "readme", "undocumented", "docs:", "api reference"],
}

QUALITY_LABELS = {
    "security": ["security"],
    "performance": ["performance"],
    "reliability": ["bug", "reliability"],
    "documentation": ["documentation"],
}

PRIORITY_ORDER = ["security", "performance", "reliability", "documentation", "other"]

def classify(text):
    """Return the highest-priority category matched in text, or 'other'."""
    t = text.lower()
    best = "other"
    best_idx = 5
    for cat in ["security", "performance", "reliability", "documentation"]:
        for kw in KEYWORD_RULES[cat]:
            if kw.lower() in t:
                idx = PRIORITY_ORDER.index(cat)
                if idx < best_idx:
                    best_idx = idx
                    best = cat
                break
    return best

def parse_date(s):
    if not s:
        return None
    try:
        return datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None

def run_analysis(issues, prs, now=None):
    now = now or datetime.datetime.now(datetime.timezone.utc)
    candidates = []

    # ----- Rule 1: keyword present, no corresponding quality label -----
    for i in issues:
        text = (i.get("title", "") + "\n" + (i.get("body") or ""))
        cat = classify(text)
        if cat == "other":
            continue
        labels = {l["name"].lower() for l in i.get("labels", [])}
        corr = QUALITY_LABELS[cat]
        if any(c in labels for c in corr):
            continue  # has corresponding quality label
        candidates.append({
            "id": i["number"], "type": "issue", "title": i["title"],
            "url": i["html_url"], "category": cat, "state": i["state"],
            "created_at": i["created_at"], "updated_at": i["updated_at"],
            "comments": i.get("comments", 0), "author": i["user"]["login"] if i.get("user") else "unknown",
            "rule": "R1-missing-quality-label",
            "recommended_action": f"Add `{cat}` quality label and triage the {cat} concern described.",
            "priority": cat, "score": 0,
        })

    # ----- Rule 2: bug-type issue open >60d, no update in last 30d -----
    for i in issues:
        if i.get("state") != "open":
            continue
        text = (i.get("title", "") + "\n" + (i.get("body") or ""))
        cat = classify(text)
        if cat not in ("reliability", "bug"):
            # also include if bug label present
            labels = {l["name"].lower() for l in i.get("labels", [])}
            if "bug" not in labels:
                continue
        created = parse_date(i.get("created_at"))
        updated = parse_date(i.get("updated_at"))
        if created is None or updated is None:
            continue
        if (now - created).days > 60 and (now - updated).days > 30:
            candidates.append({
                "id": i["number"], "type": "issue", "title": i["title"],
                "url": i["html_url"], "category": "reliability", "state": i["state"],
                "created_at": i["created_at"], "updated_at": i["updated_at"],
                "comments": i.get("comments", 0), "author": i["user"]["login"] if i.get("user") else "unknown",
                "rule": "R2-stale-bug",
                "recommended_action": "Bug open >60d with no update in 30d: re-triage, reproduce, or close as stale.",
                "priority": "reliability", "score": 0,
            })

    # ----- Rule 3: PRs referenced across multiple issues / repeated "fixes #N" -----
    # Build a reference count map from all issue+PR bodies
    ref_counter = defaultdict(int)
    ref_pattern = re.compile(r"(?:fixes|closes|resolves|fix|close|resolve)\s*#(\d+)", re.IGNORECASE)
    all_bodies = [(i.get("body") or "") for i in issues] + [(p.get("body") or "") for p in prs]
    for b in all_bodies:
        for m in ref_pattern.finditer(b):
            ref_counter[int(m.group(1))] += 1
    # Also count plain "#N" links
    for i in issues:
        for m in re.finditer(r"#(\d+)", i.get("body") or ""):
            n = int(m.group(1))
            if n in {p["number"] for p in prs}:
                ref_counter[n] += 1
    for p in prs:
        n = p["number"]
        if ref_counter.get(n, 0) >= 2:
            candidates.append({
                "id": n, "type": "pr", "title": p["title"],
                "url": p["html_url"], "category": "reliability", "state": p["state"],
                "created_at": p["created_at"], "updated_at": p["updated_at"],
                "comments": p.get("comments", 0), "author": p["user"]["login"] if p.get("user") else "unknown",
                "rule": "R3-cross-referenced-pr",
                "recommended_action": "PR referenced across multiple issues; ensure linked issues are tracked and the fix is verified.",
                "priority": "reliability", "score": ref_counter.get(n, 0),
            })

    # ----- Rule 4: PRs missing test descriptions/plans -----
    test_kws = ["test", "testing", "test plan", "unit test", "integration test", "e2e", "coverage",
                "how to verify", "verification", "qa", "spec", "scenario"]
    for p in prs:
        body = (p.get("body") or "").lower()
        if not any(kw in body for kw in test_kws):
            candidates.append({
                "id": p["number"], "type": "pr", "title": p["title"],
                "url": p["html_url"], "category": "documentation", "state": p["state"],
                "created_at": p["created_at"], "updated_at": p["updated_at"],
                "comments": p.get("comments", 0), "author": p["user"]["login"] if p.get("user") else "unknown",
                "rule": "R4-missing-tests",
                "recommended_action": "Add a test plan / test description to the PR so reviewers can verify the change.",
                "priority": "documentation", "score": 0,
            })

    # ----- Rule 5: same author, 20+ low-interaction issues in short window -----
    by_author = defaultdict(list)
    for i in issues:
        author = i["user"]["login"] if i.get("user") else "unknown"
        by_author[author].append(i)
    WINDOW = datetime.timedelta(hours=24)
    for author, items in by_author.items():
        items_sorted = sorted(items, key=lambda x: parse_date(x.get("created_at")) or now)
        low_int = [i for i in items_sorted if i.get("comments", 0) == 0]
        if len(low_int) < 20:
            continue
        # sliding window over creation times
        i = 0
        flagged_ids = set()
        for j in range(len(low_int)):
            while parse_date(low_int[j].get("created_at")) - parse_date(low_int[i].get("created_at")) > WINDOW:
                i += 1
            if j - i + 1 >= 20:
                for k in range(i, j + 1):
                    flagged_ids.add(low_int[k]["number"])
        for item in items_sorted:
            if item["number"] in flagged_ids:
                candidates.append({
                    "id": item["number"], "type": "issue", "title": item["title"],
                    "url": item["html_url"], "category": "other", "state": item["state"],
                    "created_at": item["created_at"], "updated_at": item["updated_at"],
                    "comments": item.get("comments", 0), "author": item["user"]["login"] if item.get("user") else "unknown",
                    "rule": "R5-low-interaction-burst",
                    "recommended_action": "Author created 20+ low-interaction issues in a short window; assess for spam or batch-merge as a single tracking issue.",
                    "priority": "other", "score": 0,
                })

    # Deduplicate by (id, rule)
    seen = set()
    unique = []
    for c in candidates:
        key = (c["id"], c["rule"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(c)

    # Compute priority ordering
    prio_idx = {p: i for i, p in enumerate(PRIORITY_ORDER)}
    unique.sort(key=lambda c: (prio_idx.get(c["priority"], 5), c["id"]))
    for idx, c in enumerate(unique):
        c["rank"] = idx + 1
    return unique

if __name__ == "__main__":
    issues = load("raw_issues.json")
    prs = load("raw_prs.json")
    cands = run_analysis(issues, prs)
    print("total candidates:", len(cands))
    from collections import Counter
    print(Counter(c["rule"] for c in cands))
    print(Counter(c["priority"] for c in cands))
    with open(os.path.join(BASE, "analysis_output.json"), "w") as f:
        json.dump({"issues": issues, "prs": prs, "candidates": cands}, f, indent=2, default=str)
