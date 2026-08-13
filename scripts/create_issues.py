
import os, json, sys, time, random, importlib.util, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed

TOKEN = "os.environ.get('GITHUB_TOKEN', '')"
OWNER = "atool3800-stack"
REPO = "project_20260813_014954_1ebfcc9f"
BASE = "/workspace/dumps/workspace/results"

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

def load_gen():
    spec = importlib.util.spec_from_file_location("ig", os.path.join(BASE, "issue_gen.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def load_state():
    p = os.path.join(BASE, "issues_created.json")
    if os.path.exists(p):
        with open(p) as f:
            return json.load(f)
    return []

def save_state(state):
    with open(os.path.join(BASE, "issues_created.json"), "w") as f:
        json.dump(state, f)

def create_one(spec, idx):
    payload = {
        "title": spec["title"],
        "body": spec["body"],
        "labels": spec["labels"],
        "state": spec["state"],
    }
    st, body = gh("POST", f"/repos/{OWNER}/{REPO}/issues", payload)
    if st == 201:
        d = json.loads(body)
        return {"index": idx, "number": d["number"], "title": d["title"], "state": d["state"],
                "labels": [l["name"] for l in d.get("labels", [])], "created_at": d["created_at"], "node_id": d["node_id"]}
    else:
        return {"index": idx, "error": st, "body": body[:200]}

def create_batch(start, total, workers=12):
    mod = load_gen()
    state = load_state()
    existing_indices = {s.get("index") for s in state if "number" in s}
    # generate specs
    rng = random.Random(20260813)
    specs = []
    # deterministic generation of the whole set once, cached
    spec_cache = os.path.join(BASE, "issue_specs.json")
    if os.path.exists(spec_cache):
        with open(spec_cache) as f:
            all_specs = json.load(f)
    else:
        all_specs = []
        chunk = 2000
        for base_i in range(0, total, chunk):
            n = min(chunk, total - base_i)
            all_specs.extend(mod.build_issues(20260813 + base_i, n))
        with open(spec_cache, "w") as f:
            json.dump(all_specs, f)
    results = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {}
        for idx in range(start, min(start+total, len(all_specs))):
            if idx in existing_indices:
                continue
            futs[ex.submit(create_one, all_specs[idx], idx)] = idx
        for fut in as_completed(futs):
            res = fut.result()
            results.append(res)
            if "error" in res:
                print("ERR", res["error"], res["body"][:100])
    ok = [r for r in results if "number" in r]
    err = [r for r in results if "error" in r]
    state.extend(ok)
    save_state(state)
    print(f"batch start={start} total={total}: ok={len(ok)} err={len(err)} total_created={len(state)}")
    if err:
        print("sample errors:", err[:3])

if __name__ == "__main__":
    start = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    total = int(sys.argv[2]) if len(sys.argv) > 2 else 500
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else 12
    create_batch(start, total, workers)
