
import os, json, urllib.request, urllib.error, time, threading, sys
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

state_path = os.path.join(BASE, "issues_created.json")
state = json.load(open(state_path)) if os.path.exists(state_path) else []
created_indices = {s.get("index") for s in state if "number" in s}
all_specs = json.load(open(os.path.join(BASE, "issue_specs.json")))
todo = [i for i in range(len(all_specs)) if i not in created_indices]
print("pending:", len(todo), flush=True)

lock = threading.Lock()
last_req = [0.0]
def paced_create(idx):
    with lock:
        dt = time.time() - last_req[0]
        if dt < 1.1:
            time.sleep(1.1 - dt)
        last_req[0] = time.time()
    spec = all_specs[idx]
    payload = {"title": spec["title"], "body": spec["body"], "labels": spec["labels"], "state": spec["state"]}
    st, body = gh("POST", f"/repos/{OWNER}/{REPO}/issues", payload)
    if st == 201:
        d = json.loads(body)
        return {"index": idx, "number": d["number"], "title": d["title"], "state": d["state"],
                "labels": [l["name"] for l in d.get("labels", [])], "created_at": d["created_at"], "node_id": d["node_id"]}
    return {"index": idx, "error": st, "body": body[:150]}

N = int(sys.argv[1]) if len(sys.argv) > 1 else 60
ok = []
blocked = False
done = 0
with ThreadPoolExecutor(max_workers=2) as ex:
    futs = {ex.submit(paced_create, i): i for i in todo[:N]}
    for fut in as_completed(futs):
        res = fut.result()
        done += 1
        if "error" in res:
            if res["error"] == 403:
                blocked = True
        else:
            ok.append(res)
        if done % 10 == 0:
            with open(state_path, "w") as f:
                json.dump(state + ok, f)
            print(f"...{done}/{N}", flush=True)

state.extend(ok)
with open(state_path, "w") as f:
    json.dump(state, f)
print(f"created_now={len(ok)} total_created={len(state)} blocked={blocked}", flush=True)
