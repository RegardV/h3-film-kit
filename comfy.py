"""Tiny client for a running ComfyUI: upload images, queue an API graph, wait, download the outputs.

COMFY_URL (default http://127.0.0.1:8188) points at your ComfyUI. Start ComfyUI yourself before running the tools.
"""
import json, mimetypes, os, sys, time, urllib.parse, urllib.request, uuid

URL = os.environ.get("COMFY_URL", "http://127.0.0.1:8188").rstrip("/")


def _req(path, data=None, headers=None):
    req = urllib.request.Request(URL + path, data=data, headers=headers or {})
    try:
        return urllib.request.urlopen(req, timeout=60).read()
    except urllib.error.HTTPError as e:  # ComfyUI explains a rejected graph in the body
        sys.exit(f"ComfyUI said {e.code}: {e.read().decode()[:3000]}")
    except urllib.error.URLError as e:
        sys.exit(f"cannot reach ComfyUI at {URL} ({e.reason}). Start it, or set COMFY_URL.")


def upload(path):
    """Upload a local image to ComfyUI's input folder; returns the name to use in LoadImage."""
    b = uuid.uuid4().hex
    name = f"h3kit_{b[:8]}_{os.path.basename(path)}"
    body = (f"--{b}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{name}\"\r\n"
            f"Content-Type: {mimetypes.guess_type(path)[0] or 'application/octet-stream'}\r\n\r\n").encode() \
        + open(path, "rb").read() + f"\r\n--{b}\r\nContent-Disposition: form-data; name=\"overwrite\"\r\n\r\ntrue\r\n--{b}--\r\n".encode()
    return json.loads(_req("/upload/image", body, {"Content-Type": f"multipart/form-data; boundary={b}"}))["name"]


def run(graph, what="", tag="h3kit"):
    """Queue graph, wait for it, return ComfyUI's outputs dict."""
    t0 = time.time()
    pid = json.loads(_req("/prompt", json.dumps({"prompt": graph, "client_id": uuid.uuid4().hex}).encode(),
                          {"Content-Type": "application/json"}))["prompt_id"]
    print(f"[{tag}] queued {what}", flush=True)
    while pid not in (hist := json.loads(_req(f"/history/{pid}"))):
        time.sleep(3)
    st = hist[pid]["status"]
    print(f"[{tag}] {st.get('status_str')} in {time.time() - t0:.0f}s", flush=True)
    if not st.get("completed"):
        sys.exit("\n".join(str(m) for m in st.get("messages", []))[-3000:])
    return hist[pid]["outputs"]


def fetch(outputs, out, kinds=("videos", "images", "gifs")):
    """Download the first saved output file of the given kinds to `out`. Returns True if one was found."""
    for node in outputs.values():
        for k in kinds:
            for f in node.get(k, []):
                if f.get("type", "output") == "output":
                    q = urllib.parse.urlencode({"filename": f["filename"], "subfolder": f.get("subfolder", ""), "type": "output"})
                    open(out, "wb").write(_req(f"/view?{q}"))
                    return True
    return False
