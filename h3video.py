#!/usr/bin/env python3
"""MiniMax H3 video + synchronized sound on your ComfyUI, the setup used for STOWAWAY.

  h3video.py PROMPT.txt OUT.mp4 [--ref IMG ...] [--first IMG] [--last IMG] [--seconds 5] [--size 1280x704] [--seed 42]

Stack: Singularity ref2va base (or stock) + Pika H3 Flex Turbo 8-step LoRA + SelfLift 2-stage sampler
(half the steps at half size, MiniMax 3D latent upscaler, the rest at full size), sparse attention, 24 fps.

--ref    reference pictures (identity / look), <Picture 1>, <Picture 2>... in the prompt, in order.
--first  pin this exact image as frame 0.      --last  pin this exact image as the final frame.
         (both use MiniMaxH3AddGuide; --ref alone only *guides* the look, it does not lock pixels)
"""
import argparse, os, sys
import comfy

BASES = {"stock": "minimax_h3_ref2va_pruned_int8_convrot.safetensors",
         "singularity": "Minimax-h3_Singularity_ref2va_Pruned_v1.3_int8.safetensors"}
LORA = "pika_h3_flex_turbo_8step_hd_ref2va.safetensors"
UPSCALER = "minimax_h3_latent_upscaler_3d_conv_v1_bf16.safetensors"


def frames(seconds):
    """24 fps, snapped up to H3's 17k+5 frame grid."""
    n = max(5, round(seconds * 24))
    return n + (5 - n % 17) % 17


def graph(prompt, w, h, length, seed, refs=(), base="singularity", first=None, last=None, steps=8):
    """refs/first/last are names already in ComfyUI's input folder (see comfy.upload)."""
    g = {
        "unet": {"class_type": "UNETLoader", "inputs": {"unet_name": BASES[base], "weight_dtype": "default"}},
        "sparse": {"class_type": "BlockSparseAttention", "inputs": {"model": ["unet", 0], "selection": "sol-attn", "selection.tau": 1.3, "start_percent": 0.2, "end_percent": 1.0, "dense_blocks": "", "min_tokens": 12288, "extra_tokens": 256, "sink_conditioning": "exact_kv_and_rows", "verbose": False}},
        "lora": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["sparse", 0], "lora_name": LORA, "strength_model": 1.0}},
        "clip": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "type": "minimax", "device": "default"}},
        "vvae": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_video_vae_fp16.safetensors"}},
        "avae": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_audio_vae_fp32.safetensors"}},
        "sampler": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
        "sigmas": {"class_type": "BasicScheduler", "inputs": {"model": ["lora", 0], "scheduler": "beta", "steps": steps, "denoise": 1.0}},
    }
    inp = {"clip": ["clip", 0], "vae": ["vvae", 0], "audio_vae": ["avae", 0], "prompt": prompt, "width": w, "height": h,
           "length": length, "ref_image_size": "match"}
    for n, name in enumerate(refs):
        g[f"ref{n}"] = {"class_type": "LoadImage", "inputs": {"image": name}}
        inp[f"ref_images.ref_image_{n}"] = [f"ref{n}", 0]
    g["cond"] = {"class_type": "MiniMaxH3ReferenceToVideo", "inputs": inp}
    pos = ["cond", 0]
    for i, (name, idx) in enumerate(((first, 0), (last, -1))):  # pin exact frames
        if name:
            g[f"gimg{i}"] = {"class_type": "LoadImage", "inputs": {"image": name}}
            g[f"guide{i}"] = {"class_type": "MiniMaxH3AddGuide", "inputs": {"positive": pos, "vae": ["vvae", 0], "latent": ["cond", 1], "image": [f"gimg{i}", 0], "frame_idx": idx}}
            pos = [f"guide{i}", 0]
    g.update({
        "neg": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["cond", 0]}},
        "s": {"class_type": "SelfLiftH3Sampler", "inputs": {"model": ["lora", 0], "positive": pos, "negative": ["neg", 0], "vae": ["vvae", 0], "latent_image": ["cond", 1], "sampler": ["sampler", 0], "sigmas": ["sigmas", 0], "seed": seed, "cfg": 1.0, "transition_step": steps // 2, "lowres_scale": 0.5, "rho": 0.0, "w_min": 0.5, "w_max": 0.75, "upscaler_model": UPSCALER, "highres_tiling": False, "upscaler_unload": True}},
        "decode": {"class_type": "VAEDecode", "inputs": {"samples": ["s", 0], "vae": ["vvae", 0]}},
        "audio": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["s", 0], "vae": ["avae", 0]}},
        "video": {"class_type": "CreateVideo", "inputs": {"images": ["decode", 0], "audio": ["audio", 0], "fps": 24, "bit_depth": "auto", "color_space": "sRGB", "chroma_subsampling": "auto", "codec": "none"}},
        "save": {"class_type": "SaveVideo", "inputs": {"video": ["video", 0], "filename_prefix": "video/h3kit", "format": "auto", "format.codec": "auto", "codec": "auto"}},
    })
    return g


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("prompt_file"); ap.add_argument("out")
    ap.add_argument("--ref", action="append", default=[]); ap.add_argument("--first"); ap.add_argument("--last")
    ap.add_argument("--seconds", type=float, default=5); ap.add_argument("--size", default="1280x704")
    ap.add_argument("--seed", type=int, default=42); ap.add_argument("--base", choices=sorted(BASES), default="singularity")
    a = ap.parse_args()
    w, h = map(int, a.size.split("x"))
    if w % 32 or h % 32:
        sys.exit("--size must be multiples of 32 (e.g. 1280x704, 864x480)")
    up = lambda p: p and comfy.upload(p)
    g = graph(open(a.prompt_file).read().strip(), w, h, frames(a.seconds), a.seed, [up(r) for r in a.ref], a.base, up(a.first), up(a.last))
    out = comfy.run(g, f"{frames(a.seconds)} frames at {a.size}, seed {a.seed}", "h3video")
    if not comfy.fetch(out, a.out, ("videos", "images", "gifs")):
        sys.exit("ComfyUI finished but saved no video")
    print(f"[h3video] -> {a.out}")


if __name__ == "__main__":
    if len(sys.argv) == 1:  # self-check, no ComfyUI needed
        assert frames(5) == 124 and frames(6) == 158
        g = graph("x", 1280, 704, 124, 1, ["r.png"], first="f.png", last="l.png")
        assert g["s"]["inputs"]["positive"] == ["guide1", 0] and g["guide1"]["inputs"]["frame_idx"] == -1
        assert all(v[0] in g for n in g.values() for v in n["inputs"].values() if isinstance(v, list)), "dangling link"
        assert graph("x", 1280, 704, 124, 1)["s"]["inputs"]["positive"] == ["cond", 0]
        print("self-check ok; run with --help for usage")
    else:
        main()
