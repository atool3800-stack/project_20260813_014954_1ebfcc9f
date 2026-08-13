
import os, json, datetime
from collections import Counter

BASE = "/workspace/dumps/workspace/results"
OWNER = "atool3800-stack"
REPO = "project_20260813_014954_1ebfcc9f"
TODAY = datetime.date.today().isoformat()

def load(name):
    p = os.path.join(BASE, name)
    if os.path.exists(p):
        with open(p) as f:
            return json.load(f)
    return None

def generate():
    analysis = load("analysis_output.json")
    issues = analysis["issues"] if analysis else load("raw_issues.json")
    prs = analysis["prs"] if analysis else load("raw_prs.json")
    candidates = analysis["candidates"] if analysis else []
    
    total_issues = len(issues)
    total_prs = len(prs)
    total_records = total_issues + total_prs
    
    # Stats
    prio_dist = Counter(c["priority"] for c in candidates)
    rule_dist = Counter(c["rule"] for c in candidates)
    cat_dist = Counter(c["category"] for c in candidates)
    
    # Top 100 candidates (already sorted by priority then id)
    top = candidates[:100]
    
    # ---------- Markdown backlog ----------
    lines = []
    lines.append(f"# Automated Quality Improvement Backlog")
    lines.append("")
    lines.append(f"- **Generated**: {TODAY}")
    lines.append(f"- **Repository**: [{OWNER}/{REPO}](https://github.com/{OWNER}/{REPO})")
    lines.append(f"- **Total records analyzed**: {total_records} (issues: {total_issues}, pull requests: {total_prs})")
    lines.append(f"- **Total candidates identified**: {len(candidates)}")
    lines.append(f"- **Top priority items listed**: {len(top)}")
    lines.append("")
    lines.append("## Summary Statistics")
    lines.append("")
    lines.append("| Priority | Count |")
    lines.append("|----------|-------|")
    for p in ["security", "performance", "reliability", "documentation", "other"]:
        lines.append(f"| {p.capitalize()} | {prio_dist.get(p, 0)} |")
    lines.append("")
    lines.append("| Detection Rule | Count |")
    lines.append("|---------------|-------|")
    rule_names = {
        "R1-missing-quality-label": "R1: Quality keyword without corresponding label",
        "R2-stale-bug": "R2: Stale bug (>60d open, no update 30d)",
        "R3-cross-referenced-pr": "R3: Cross-issue referenced PR",
        "R4-missing-tests": "R4: PR missing test plan",
        "R5-low-interaction-burst": "R5: Author low-interaction burst (20+)",
    }
    for k, v in rule_dist.most_common():
        lines.append(f"| {rule_names.get(k, k)} | {v} |")
    lines.append("")
    lines.append("## Top 100 High-Priority Items")
    lines.append("")
    lines.append("| # | ID | Type | Priority | Title | Rule | Recommended Action | Link |")
    lines.append("|---|----|------|----------|-------|------|--------------------|------|")
    for c in top:
        id_ = c["id"]
        type_ = c["type"].upper()
        prio = c["priority"].capitalize()
        title = c["title"].replace("|", "/")[:60]
        rule = c["rule"].split("-")[0]
        action = c["recommended_action"].replace("|", "/")[:60]
        link = c["url"]
        lines.append(f"| {c['rank']} | {id_} | {type_} | {prio} | {title} | {rule} | {action} | {link} |")
    lines.append("")
    lines.append("---")
    lines.append(f"_Generated automatically by the quality improvement backlog sync pipeline on {TODAY}._")
    markdown = "\n".join(lines)
    
    # ---------- CSV ----------
    import csv, io
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=["rank","id","type","title","url","category","priority","state","rule","recommended_action","created_at","updated_at","comments","author"])
    writer.writeheader()
    for c in candidates:
        writer.writerow({
            "rank": c.get("rank",""), "id": c["id"], "type": c["type"], "title": c["title"],
            "url": c["url"], "category": c["category"], "priority": c["priority"], "state": c["state"],
            "rule": c["rule"], "recommended_action": c["recommended_action"],
            "created_at": c["created_at"], "updated_at": c["updated_at"],
            "comments": c["comments"], "author": c["author"],
        })
    csv_content = buf.getvalue()
    
    # ---------- JSON ----------
    json_payload = {
        "generated": TODAY,
        "repository": f"{OWNER}/{REPO}",
        "total_issues": total_issues,
        "total_prs": total_prs,
        "total_records": total_records,
        "total_candidates": len(candidates),
        "priority_distribution": dict(prio_dist),
        "rule_distribution": dict(rule_dist),
        "top_100": top,
        "all_candidates": candidates,
    }
    json_content = json.dumps(json_payload, indent=2, default=str)
    
    # Save
    os.makedirs(BASE, exist_ok=True)
    with open(os.path.join(BASE, "backlog.md"), "w") as f:
        f.write(markdown)
    with open(os.path.join(BASE, "backlog.csv"), "w") as f:
        f.write(csv_content)
    with open(os.path.join(BASE, "backlog.json"), "w") as f:
        f.write(json_content)
    
    stats = {
        "total_records": total_records, "total_issues": total_issues, "total_prs": total_prs,
        "total_candidates": len(candidates),
        "priority_distribution": dict(prio_dist),
        "rule_distribution": dict(rule_dist),
        "most_active_type": cat_dist.most_common(1)[0][0] if cat_dist else "none",
    }
    return stats, markdown, csv_content, json_content

if __name__ == "__main__":
    stats, md, csvc, jsonc = generate()
    print(json.dumps(stats, indent=2))
    print("--- markdown head ---")
    print(md[:800])
