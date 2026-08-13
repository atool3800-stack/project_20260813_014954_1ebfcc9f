
import os, json, random, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed

TOKEN = "os.environ.get('GITHUB_TOKEN', '')"
OWNER = "atool3800-stack"
REPO = "project_20260813_014954_1ebfcc9f"
STATE_FILE = "/workspace/dumps/workspace/results/issue_gen_state.json"

def gh(method, path, body=None, token=TOKEN, timeout=60):
    url = "https://api.github.com" + path
    req = urllib.request.Request(url, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, data=data, timeout=timeout) as resp:
            return resp.status, resp.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()
    except Exception as e:
        return -1, str(e)

# ---------- Data model ----------
ISSUE_TEMPLATES = []

# Helper to build templates
security_titles = [
    "XSS vulnerability in {comp}",
    "SQL injection in {comp}",
    "Security: authentication bypass in {comp}",
    "CVE-2026-xxxx: privilege escalation in {comp}",
    "Security: sensitive data exposed via {comp}",
    "Open redirect vulnerability in {comp}",
    "CSRF protection missing in {comp}",
    "Security: insecure deserialization in {comp}",
    "SSRF in {comp}",
    "Security: hardcoded credentials in {comp}",
]
performance_titles = [
    "Performance: slow response time in {comp}",
    "High CPU usage in {comp}",
    "Performance regression: latency spike in {comp}",
    "Memory bloat / high RAM usage in {comp}",
    "Performance: N+1 query problem in {comp}",
    "Slow page load in {comp}",
    "Performance: throughput degradation in {comp}",
    "Inefficient indexing causing slow queries in {comp}",
]
bug_titles = [
    "Bug: crash on startup in {comp}",
    "Memory leak in {comp}",
    "Error: NullPointerException in {comp}",
    "Bug: race condition in {comp}",
    "Error: 500 on /api/{comp}",
    "Crash when uploading large file in {comp}",
    "Bug: data corruption in {comp}",
    "Deadlock in {comp}",
    "Bug: wrong output for edge case in {comp}",
    "Error: timeout in {comp}",
    "Bug: intermittent failure in {comp}",
    "Exception: IndexOutOfBounds in {comp}",
]
doc_titles = [
    "Documentation: missing docs for {comp}",
    "Docs missing: no README for {comp}",
    "Documentation: unclear setup guide for {comp}",
    "Missing documentation for {comp} API",
    "Docs: outdated examples for {comp}",
    "No documentation for {comp} config options",
    "Documentation: API reference incomplete for {comp}",
]
feature_titles = [
    "Feature: add {comp} support",
    "Enhancement: improve {comp} UX",
    "Feature: configurable {comp}",
    "Request: better error messages in {comp}",
]
other_titles = [
    "Question: how to use {comp}?",
    "General feedback on {comp}",
    "Refactor: clean up {comp}",
    "Investigate: flaky test in {comp}",
]

comps_frontend = ["Button component", "Modal", "Router", "State store", "Form validation", "Virtual list", "DatePicker", "Grid layout", "Theme system", "i18n loader"]
comps_backend = ["auth-service", "payment-api", "user-service", "message-queue", "search-indexer", "file-storage", "notification-service", "cache-layer", "database-migrator", "rate-limiter"]
comps_cloud = ["k8s-controller", "load-balancer", "ingress-gateway", "autoscaler", "storage-volume", "service-mesh", "serverless-runtime", "config-manager", "observability-agent", "network-policy"]

def build_issues(seed, count):
    rng = random.Random(seed)
    issues = []
    categories = ["security"]*15 + ["performance"]*15 + ["bug"]*35 + ["docs"]*15 + ["feature"]*10 + ["other"]*10
    comp_pool = comps_frontend + comps_backend + comps_cloud
    for i in range(count):
        cat = rng.choice(categories)
        comp = rng.choice(comp_pool)
        domain = "frontend" if comp in comps_frontend else ("backend" if comp in comps_backend else "cloud")
        if cat == "security":
            title = rng.choice(security_titles).format(comp=comp)
        elif cat == "performance":
            title = rng.choice(performance_titles).format(comp=comp)
        elif cat == "bug":
            title = rng.choice(bug_titles).format(comp=comp)
        elif cat == "docs":
            title = rng.choice(doc_titles).format(comp=comp)
        elif cat == "feature":
            title = rng.choice(feature_titles).format(comp=comp)
        else:
            title = rng.choice(other_titles).format(comp=comp)
        body = build_body(rng, cat, comp, domain, title)
        labels = build_labels(rng, cat)
        state = "closed" if rng.random() < 0.28 else "open"
        issues.append({"title": title, "body": body, "labels": labels, "state": state, "category": cat})
    return issues

def build_body(rng, cat, comp, domain, title):
    kw = {
        "security": ["security", "vulnerability", "exploit", "CVE", "unauthorized access", "data breach", "XSS", "injection"],
        "performance": ["performance", "latency", "slow", "CPU", "memory usage", "throughput", "response time"],
        "bug": ["bug", "error", "crash", "memory leak", "exception", "fails", "broken"],
        "docs": ["documentation", "docs", "missing", "unclear", "guide", "README", "API reference"],
        "feature": ["feature", "request", "enhancement", "add", "support"],
        "other": ["question", "feedback", "refactor", "investigate"],
    }[cat]
    kws = rng.sample(kw, k=min(3, len(kw)))
    comp_ref = f"`{comp}`"
    body = f"""## Summary

This issue relates to **{comp_ref}** ({domain}).

### Description

We observed the following: {'; '.join(kws)}. The component {comp_ref} exhibits behaviour consistent with a {cat} concern.

### Steps to reproduce

1. Deploy/run {comp_ref} in a standard environment
2. Trigger the scenario described above
3. Observe the failure

### Impact

- **Category**: {cat}
- **Domain**: {domain}
- **Priority**: {rng.choice(['P0','P1','P2','P3'])}

### Environment

- Component: {comp_ref}
- Version: {rng.choice(['1.2.3','1.3.0','2.0.1','2.1.0','3.0.0'])}
- Platform: {rng.choice(['Linux','macOS','Windows','Kubernetes','Docker'])}

### Additional context

- Logs: available on request
- Related: #{rng.randint(1, 300)}
"""
    return body

QUALITY_LABELS = {
    "security": "security",
    "performance": "performance",
    "bug": "bug",
    "docs": "documentation",
}

def build_labels(rng, cat):
    # 50% of the time assign the "corresponding" quality label; otherwise assign nothing or a wrong label
    label_map = {
        "security": ["security", "bug", "needs-triage"],
        "performance": ["performance", "bug", "needs-triage"],
        "bug": ["bug", "needs-triage", "bug", "enhancement"],
        "docs": ["documentation", "needs-triage", "good-first-issue"],
        "feature": ["enhancement", "feature-request"],
        "other": ["question", "needs-triage"],
    }
    if rng.random() < 0.45:
        # has the corresponding quality label -> NOT candidate for rule 1
        return [label_map[cat][0]]
    else:
        # no corresponding quality label
        opts = [l for l in label_map[cat] if l != label_map[cat][0]] or []
        if rng.random() < 0.5:
            return []
        return [rng.choice(opts)] if opts else []

if __name__ == "__main__":
    print("module loaded")
