#!/usr/bin/env python3
"""Photoreal stills for references and first frames, on your ComfyUI.

  h3still.py --engine h3   "idea" OUT.png [--size 1664x928] [--seed 42] [--ref IMG ...]
  h3still.py --engine jugg "idea" OUT.png [--size 1024x1536]

h3   = MiniMax H3 Image. Without --ref an in-graph LLM (the H3 Image prompt enhancer) expands the idea first.
       With --ref the idea goes straight in and the pictures are <Picture 1>, <Picture 2>... (object refs only).
jugg = Juggernaut Z (Z-Image), good for a clean character sheet to use as a reference later.
"""
import argparse, json, os, sys
import comfy

HERE = os.path.dirname(os.path.abspath(__file__))
WF = {"h3": f"{HERE}/workflows/minimax_h3_image_ref_api.json", "jugg": f"{HERE}/workflows/juggernaut_z_h3_ref_api.json"}
SIZE_NODE = {"h3": "MiniMaxH3ImageConditioning", "jugg": "EmptySD3LatentImage"}
IDEA = {"h3": "13", "jugg": "12"}  # the idea text box in each graph


def graph(engine, idea, w, h, seed, refs=()):
    g = json.load(open(WF[engine]))
    if refs:
        if engine != "h3":
            sys.exit("--ref needs --engine h3")
        for k in ("11", "12", "13", "14", "15", "16", "17", "18", "19", "20"):  # drop the prompt enhancer
            del g[k]
        g["4"]["inputs"]["prompt"] = idea
        for n, name in enumerate(refs, 1):
            g[f"ref{n}"] = {"class_type": "LoadImage", "inputs": {"image": name}}
            g["4"]["inputs"][f"images.image_{n}"] = [f"ref{n}", 0]
        g["6"]["inputs"]["seed"] = seed
        g["4"]["inputs"].update(width=w, height=h)
        return g
    by = lambda cls: [n for n in g.values() if n["class_type"] == cls]
    (size,), (ks,) = by(SIZE_NODE[engine]), by("KSampler")
    size["inputs"].update(width=w, height=h)
    ks["inputs"]["seed"] = seed
    g[IDEA[engine]]["inputs"]["value"] = idea
    for n in by("TextGenerateV2"):
        n["inputs"]["sampling_mode.seed"] = seed
    return g


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", choices=list(WF), required=True)
    ap.add_argument("idea"); ap.add_argument("out")
    ap.add_argument("--size", default="1024x1536"); ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--ref", action="append", default=[])
    a = ap.parse_args()
    w, h = map(int, a.size.split("x"))
    if w % 16 or h % 16:
        sys.exit("--size must be multiples of 16")
    out = comfy.run(graph(a.engine, a.idea, w, h, a.seed, [comfy.upload(r) for r in a.ref]), f"{a.engine} {a.size} seed {a.seed}", "h3still")
    texts = [t for o in out.values() for t in o.get("text", [])]
    if texts:  # the expanded prompt, for the record
        open(os.path.splitext(a.out)[0] + ".txt", "w").write("\n\n".join(texts) + "\n")
    if not comfy.fetch(out, a.out, ("images",)):
        sys.exit("ComfyUI finished but saved no image")
    print(f"[h3still] -> {a.out}")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        for e in WF:
            g = graph(e, "test idea", 1024, 1536, 7)
            assert g[IDEA[e]]["inputs"]["value"] == "test idea"
        g = graph("h3", "edit <Picture 1>", 1664, 928, 7, ["x.png"])
        assert g["4"]["inputs"]["images.image_1"] == ["ref1", 0] and "15" not in g
        assert all(v[0] in g for n in g.values() for v in n["inputs"].values() if isinstance(v, list)), "dangling link"
        print("self-check ok; run with --help for usage")
    else:
        main()
