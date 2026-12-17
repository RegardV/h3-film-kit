# H3 Film Kit

Make short films with picture **and synchronized sound** on one home GPU, using MiniMax H3 in ComfyUI.

This kit is the exact pipeline used to make **STOWAWAY**, a 2:46 sci-fi short in which every shot, every line of
dialogue and every sound effect was generated locally. It gives you three small command-line tools on top of a
standard ComfyUI install:

| Tool | What it does |
|---|---|
| `h3still.py` | Photoreal stills: character / object reference sheets and the first frame of each shot |
| `h3prompt.py` | Looks at a first frame and writes the full structured H3 shot prompt (subjects, lens, light, action beat by beat, dialogue, soundscape) with a local vision LLM |
| `h3video.py` | Renders the shot: video + sound in one pass, 1280x704, 24 fps, with optional **pinned first and last frames** for continuity |

[![STOWAWAY contact sheet](examples/stowaway/film_contact_sheet.jpg)](examples/stowaway/STOWAWAY_480p.mp4)

**Watch the film:** [examples/stowaway/STOWAWAY_480p.mp4](examples/stowaway/STOWAWAY_480p.mp4) (480p, 9 MB)

---

## Contents

1. [What was made with it](#what-was-made-with-it)
2. [Requirements](#requirements)
3. [Install](#install)
4. [The tools](#the-tools)
5. [How STOWAWAY was made, step by step](#how-stowaway-was-made-step-by-step)
6. [Worked examples](#worked-examples)
7. [What we learned](#what-we-learned)
8. [Troubleshooting](#troubleshooting)
9. [Models, credits and licences](#models-credits-and-licences)

---

## What was made with it

**STOWAWAY** (2:46). A pilot lands on an uncharted jungle world, gets a warning from orbit, and escapes with a
creature clinging to the hull. He shakes it off. Then the ship's computer speaks: *"Sir... we have a stowaway."*

| | | | | |
|---|---|---|---|---|
| ![](examples/stowaway/frames/t003.jpg) | ![](examples/stowaway/frames/t022.jpg) | ![](examples/stowaway/frames/t040.jpg) | ![](examples/stowaway/frames/t052.jpg) | ![](examples/stowaway/frames/t070.jpg) |
| ![](examples/stowaway/frames/t086.jpg) | ![](examples/stowaway/frames/t097.jpg) | ![](examples/stowaway/frames/t104.jpg) | ![](examples/stowaway/frames/t113.jpg) | ![](examples/stowaway/frames/t124.jpg) |

**By the numbers**

| | |
|---|---|
| Shots in the final film | 19, plus title and credits |
| Video takes rendered and kept | 29 (about 1 in 3 shots needed a retake) |
| Reference images | 20 (pilot, ship, weapon, officer, control room) |
| Scene stills drawn as first frames | 27, about half rejected |
| Render time per clip | about 8 to 10 minutes (5 to 10 s clip, 1280x704) |
| Total GPU time | roughly 9 to 10 hours, video and stills |
| Hardware | 1x RTX 3090 24 GB, 62 GB RAM, Linux |
| Music | 5 cues from Suno; edit in Kdenlive |

Everything in the picture and the sound of each shot (engines, footsteps, the knock on the hull, every line of
dialogue and the radio voices) came out of H3 itself. Only the score was added in the edit.

---

## Requirements

- **GPU:** NVIDIA with 24 GB VRAM (tested on an RTX 3090). Smaller cards: lower `--size` (for example `864x480`).
- **RAM:** 64 GB recommended. The stills models peak around 45 GB of system RAM.
- **Disk:** about 47 GB for the video models, about 60 GB more for the stills models (`--stills`), 20 GB for `--stock`.
- **ComfyUI v0.46.0 or newer.** The H3 nodes used here (`MiniMaxH3ReferenceToVideo`, `MiniMaxH3AddGuide`,
  `BlockSparseAttention`, `MiniMaxH3ImageConditioning`, `TextGenerateV2`) are part of core ComfyUI.
- **One custom node:** [comfyui-SelfLift](https://github.com/facok/comfyui-SelfLift) (the installer adds it).
- **Python 3.10+** for the tools. They use only the standard library (plus `pyyaml` if you use `h3prompt.py --props`).
- **For `h3prompt.py`:** any OpenAI-compatible chat endpoint serving a **vision** model
  (llama.cpp / llama-swap, vLLM, LM Studio, Ollama's `/v1`, ...). STOWAWAY used Qwen4 35B locally.
- Optional: `aria2c` for faster, resumable downloads; `ffmpeg` for the continuity trick below.

---

## Install

```bash
git clone https://github.com/RegardV/h3-film-kit
cd h3-film-kit

# 1. custom node + video models into your ComfyUI (default ~/ComfyUI)
COMFYUI_DIR=~/ComfyUI ./install.sh

# 2. optional: stills models too (MiniMax H3 Image + Juggernaut Z)
COMFYUI_DIR=~/ComfyUI ./install.sh --stills

# 3. optional: the stock H3 ref2va base as well (use with --base stock)
COMFYUI_DIR=~/ComfyUI ./install.sh --stock
```

The installer is safe to re-run: files you already have are skipped and partial downloads resume.

Then **restart ComfyUI** and run the tools from this folder. By default they talk to ComfyUI at
`http://127.0.0.1:8188`; point them elsewhere with `COMFY_URL`:

```bash
export COMFY_URL=http://127.0.0.1:8188
python3 h3video.py   # with no arguments: runs a self-check, needs no GPU
```

**Where the models go** (standard ComfyUI folders):

| Folder | File | Source |
|---|---|---|
| `models/diffusion_models` | `Minimax-h3_Singularity_ref2va_Pruned_v1.3_int8.safetensors` | [WarmBloodAban/Minimax-h3_Singularity](https://huggingface.co/WarmBloodAban/Minimax-h3_Singularity) |
| `models/loras` | `pika_h3_flex_turbo_8step_hd_ref2va.safetensors` | [Pika-Labs/Pika-H3-Flex-Turbo-LoRA](https://huggingface.co/Pika-Labs/Pika-H3-Flex-Turbo-LoRA) |
| `models/text_encoders` | `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |
| `models/vae` | `minimax_h3_video_vae_fp16.safetensors`, `minimax_h3_audio_vae_fp32.safetensors` | [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |
| `models/latent_upscale_models` | `minimax_h3_latent_upscaler_3d_conv_v1_bf16.safetensors` | [LBH-123-AI/Minimax_h3_latent_Upscaler](https://huggingface.co/LBH-123-AI/Minimax_h3_latent_Upscaler) |
| `models/diffusion_models` (`--stock`) | `minimax_h3_ref2va_pruned_int8_convrot.safetensors` | [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |
| `models/diffusion_models` (`--stills`) | `minimax_h3_image_pruned_int8_convrot.safetensors` | [Comfy-Org/MiniMax-H3-Image](https://huggingface.co/Comfy-Org/MiniMax-H3-Image) |
| `models/vae` (`--stills`) | `minimax_h3_image_vae_fp16.safetensors` | [Comfy-Org/MiniMax-H3-Image](https://huggingface.co/Comfy-Org/MiniMax-H3-Image) |
| `models/text_encoders` (`--stills`) | `qwen3.8_27b_minimax_h3_image_pe_w4a8_gptq.safetensors` | [Comfy-Org/MiniMax-H3-Image](https://huggingface.co/Comfy-Org/MiniMax-H3-Image) |
| `models/diffusion_models` (`--stills`) | `Juggernaut_Z_V1_by_RunDiffusion.safetensors` | [RunDiffusion/Juggernaut-Z-Image](https://huggingface.co/RunDiffusion/Juggernaut-Z-Image) |
| `models/text_encoders` (`--stills`) | `qwen_3_4b.safetensors` | [Comfy-Org/Z-Image](https://huggingface.co/Comfy-Org/Z-Image) |
| `models/vae` (`--stills`) | `zimage_ae.safetensors` (saved from `ae.safetensors`) | [Comfy-Org/Z-Image](https://huggingface.co/Comfy-Org/Z-Image) |

The `workflows/` folder also holds the graphs in ComfyUI API format, if you prefer to load them in the UI.

---

## The tools

### `h3still.py`: reference sheets and first frames

```bash
# a clean character sheet with Juggernaut Z (no references)
python3 h3still.py --engine jugg "man in his late 30s, olive flight suit, black chest harness, full body, \
  facing camera, plain grey studio background, photoreal" pilot-front.png --size 1024x1536

# a scene first frame with MiniMax H3 Image, built from object references
python3 h3still.py --engine h3 --seed 42 --size 1664x928 \
  --ref refs/pilot-front.jpg --ref refs/ship-side.jpg --ref refs/weapon.jpg \
  "The pilot from <Picture 1> stands in front of the ship from <Picture 2> ... Shot on a full-frame camera, \
  natural muted colours, soft contrast, not CGI, not an illustration, no text." shot05-first.png
```

- `--engine h3` without `--ref`: H3 Image's own prompt enhancer (an LLM inside the graph) expands your idea first
  and saves its expanded prompt next to the image as `.txt`.
- `--engine h3` with `--ref`: your text goes straight in; the pictures are `<Picture 1>`, `<Picture 2>`, ... in order.
- Sizes must be multiples of 16. `1664x928` downsizes cleanly to the video's `1280x704`.

### `h3prompt.py`: shot prompt from the first frame

```bash
export H3PROMPT_URL=http://127.0.0.1:8000/v1/chat/completions   # any OpenAI-compatible endpoint
export H3PROMPT_MODEL=qwen4-35b                                  # a vision model
# export H3PROMPT_KEY=...                                        # only if your endpoint needs a key

python3 h3prompt.py "He freezes, then the onboard computer says: \"Sir... we have a stowaway.\" \
  He slowly raises the gun toward the corner." \
  --ref first.png --first-frame --seconds 7 --aspect 16:9 --out shot.prompt.txt
```

The LLM looks at the image and writes H3's full structured format: `subject_definitions`, `summary`,
`retention_analysis`, `detailed_description` (lens, light in kelvin, action beat by beat, dialogue in `<d>` tags),
`overall_soundscape` and `non_diegetic_music`. The tool checks the result (missing sections, wrong end time,
motion-damping words like "slowly") and asks the LLM to fix problems, up to three tries.

Options: `--image` (exact first frame, no references), `--ref` (repeatable), `--first-frame` (the first `--ref` is
the exact first frame), `--music` (allow a score in the clip; default is none, the score goes on in the edit),
`--lang` (dialogue language), `--seconds`, `--aspect`.

### `h3video.py`: the render

```bash
python3 h3video.py shot.prompt.txt shot.mp4 \
  --ref first.png --first first.png [--last end.png] \
  --seconds 7 --size 1280x704 --seed 42
```

| Option | Meaning |
|---|---|
| `--ref IMG` | Reference picture (identity, look). Repeatable; `<Picture 1>`, `<Picture 2>`... in the prompt |
| `--first IMG` | Pin this exact image as frame 0 |
| `--last IMG` | Pin this exact image as the final frame |
| `--seconds` | Clip length; snapped up to H3's frame grid (5 s gives 124 frames, about 5.2 s) |
| `--size` | Multiples of 32. `1280x704` (16:9) as in the film; `864x480` for smaller cards |
| `--seed` | Same seed and similar prompt gives similar timing. Change the seed to change timing |
| `--base` | `singularity` (default, used for the film) or `stock` |

**The stack:** Singularity ref2va base, Pika H3 Flex Turbo 8-step LoRA, block-sparse attention, and the SelfLift
two-stage sampler: half the steps at half size, MiniMax's 3D latent upscaler, the rest at full size.

**`--ref` vs `--first`:** a reference only *guides* the look ("make it look like this"). `--first`/`--last`
*pin* the exact pixels via `MiniMaxH3AddGuide`. For any shot that must continue from the previous one, pass the
frame as both `--ref` and `--first`. See the [anchor test](#3-pinned-first-and-last-frames-the-anchor-test).

---

## How STOWAWAY was made, step by step

1. **Story in beats.** About 19 beats, each a single shot of 4 to 10 seconds: landing, door, walkout, "we're not
   alone", the sweep, the knock on the hull, the warning from orbit, the run, takeoff, the creature, the drop,
   the release, relief, the sting, the stowaway line.
2. **Reference sheets first.** Before any scene: the pilot from front, back and 45 degrees, the ship from side
   and back, the weapon, the officer, the control room (`h3still.py`). These are the only images ever passed as
   references. A generated scene is never edited or reused as a reference.

   | | | | |
   |---|---|---|---|
   | ![](examples/stowaway/refs/pilot-front.jpg) | ![](examples/stowaway/refs/pilot-45deg.jpg) | ![](examples/stowaway/refs/pilot-back.jpg) | ![](examples/stowaway/refs/weapon.jpg) |
   | ![](examples/stowaway/refs/ship-side.jpg) | ![](examples/stowaway/refs/ship-back.jpg) | ![](examples/stowaway/refs/officer.jpg) | ![](examples/stowaway/refs/controlroom.jpg) |

3. **A first frame per shot.** `h3still.py --engine h3 --ref ...` with only object references, the place
   described in words, the light described physically, and always ending with the photo block:
   *"Shot on a full-frame camera, natural muted colours, soft contrast, not CGI, not an illustration, no text."*
   Each frame was checked before any video was rendered.
4. **The prompt model writes the shot.** `h3prompt.py --ref FIRST --first-frame` turns a one-paragraph idea into
   the structured prompt. When it hallucinated (landing skids the ship doesn't have, a ramp hinged at the top),
   it was **re-run with the fact stated in the idea**, never patched by hand.
5. **Render** with `h3video.py`, then look at a contact sheet (2 frames per second) before accepting:
   ```bash
   ffmpeg -i shot.mp4 -vf "fps=2,scale=320:-1,tile=4x4" -frames:v 1 shot_sheet.jpg
   ```
6. **Continuity inside one location.** Each shot in the cargo hold starts from the previous clip's last frame:
   ```bash
   ffmpeg -sseof -0.05 -i previous.mp4 -frames:v 1 -update 1 next.first.png
   python3 h3video.py next.prompt.txt next.mp4 --ref next.first.png --first next.first.png ...
   ```
7. **Edit.** All clips onto one timeline in Kdenlive, five Suno cues under it (arrival, dread, escape, relief,
   credits), the title over the landing shot, rolling credits at the end.

---

## Worked examples

### 1. The final shot (prompt in, shot out)

- First frame: [`final-shot.first.png`](examples/stowaway/final-shot.first.png) (the last frame of the previous clip)
- Idea given to `h3prompt.py`:
  > One continuous medium shot in the cargo hold, continuing exactly from the first frame, the camera holds still
  > with a very slow push in toward the pilot. The room, the warm amber corner lamps and the brown bolted door stay
  > exactly the same, and he keeps the same short compact boxy black bullpup gun from the first frame. He stays
  > frozen, staring toward the corner of the hold, afraid. After one second of silence the onboard computer speaks
  > from the hold speakers in a calm, slightly electronic female voice: "Sir... we have a stowaway. Biological life
  > form detected in the lower front hull." On the word stowaway his eyes widen and he slowly raises the gun toward
  > the corner, breathing hard, not speaking. He holds there, still, to the end.
- Prompt it wrote: [`final-shot.prompt.txt`](examples/stowaway/final-shot.prompt.txt)
- Result (7 s, seed 7): [`final-shot.mp4`](examples/stowaway/final-shot.mp4)

Try it yourself after installing:

```bash
python3 h3video.py examples/stowaway/final-shot.prompt.txt test.mp4 \
  --ref examples/stowaway/final-shot.first.png --first examples/stowaway/final-shot.first.png \
  --seconds 7 --seed 7
```

### 2. The knock on the hull (fixing timing with the seed)

![hull knock first frame](examples/stowaway/hull-knock.first.jpg)

The pilot faces camera with the ship behind him; a heavy knock comes from inside the hull and he spins around.
It took four versions, and each one taught something:

| Take | Problem | Fix |
|---|---|---|
| v1, seed 42 | He turned a full beat late, like a delayed reaction, and said nothing | Add an exclamation. He faces away from camera, so no lip sync is needed |
| v2, seed 42 | Still turning late: the seed, not the words, sets the timing | **Seed 7**, with the knock written at 0.3 s |
| v3, seed 7 | The turn landed on the sound, but the knock read as an explosion inside the ship | "an outside thud, no flash, the light never gets brighter" |
| v4, seed 7 | Accepted | Same, with his line in a softer voice |

Final prompt: [`hull-knock.prompt.txt`](examples/stowaway/hull-knock.prompt.txt), contact sheet:
[`hull-knock.sheet.jpg`](examples/stowaway/hull-knock.sheet.jpg)

### 3. Pinned first and last frames (the anchor test)

The drop shot, seed 42, rendered twice with the **same prompt and seed**:

| Before: `--ref` only | After: `--ref` + `--first` + `--last` |
|---|---|
| ![](examples/stowaway/anchor-test/before_ref-only_seed42.jpg) | ![](examples/stowaway/anchor-test/after_anchored_seed42.jpg) |
| Amber hold turns to grey metal halfway, the bullpup becomes a long rifle | Stays in the amber hold, ends exactly on the pinned frame |

![pinned vs result](examples/stowaway/anchor-test/pinned-vs-result.jpg)

*Left column: the pinned frames. Right column: what the render produced. Top: start. Bottom: end.*

What anchors do **not** fix: on a violent jolt the gun still smears for a few frames mid-clip, and the timing of
events inside the shot is still decided by the seed.

---

## What we learned

- **Nothing that should move goes in the first frame.** Birds or a flashing beacon in the first frame freeze in
  place. Let moving things enter during the shot.
- **The seed sets the timing.** Same seed, changed prompt: similar pacing. A late reaction is fixed by changing the
  seed, not the words.
- **Let the vision LLM write the prompt.** Hand-written prompts drifted more. Correct its mistakes by stating the
  fact in the idea and re-running it.
- **Pin continuity shots with `--first`.** `--ref` alone keeps identity, but lets the room and props drift.
- **H3 widens tight crops and slows runners down.** Ask for "tight" and "fast" explicitly, and check the sheet.
- **A hidden big thing reads best as its own over-the-shoulder shot**, not as something in the background.
- **Dialogue comes with the picture.** Off-screen voices (radio, the ship's computer) work well; write who speaks,
  how, and from where. When the speaker faces away, you need no lip sync.
- **Loudness varies a lot between clips** (about -28 to -11 LUFS). Level dialogue in the edit, then put the score
  about 5 dB under it.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `cannot reach ComfyUI` | Start ComfyUI first, or set `COMFY_URL` |
| `ComfyUI said 400 ... value not in list` | A model file is missing or misnamed: re-run `install.sh` and restart ComfyUI |
| `SelfLiftH3Sampler` unknown | `custom_nodes/comfyui-SelfLift` missing, or ComfyUI not restarted |
| `MiniMaxH3AddGuide` / `BlockSparseAttention` unknown | Update ComfyUI to v0.46.0 or newer |
| Out of GPU memory | Lower `--size` (`864x480`) or `--seconds` |
| The whole terminal gets killed during stills (Linux) | `systemd-oomd` killed your session for memory pressure. Start ComfyUI in its own scope: `systemd-run --user --scope python main.py`, so only ComfyUI can be killed |
| `h3prompt.py` returns an empty reply | The model spent its budget thinking; use a non-reasoning setting or a bigger `max_tokens` |
| A clip drifts in a continuity chain | Add `--first` (and `--last` if you know the end), or change the seed |

---

## Models, credits and licences

**The code in this repository** is released under the MIT licence (see `LICENSE`).

**The models are not**, and each has its own licence. Read them before you use the output, especially commercially:

- **MiniMax H3** and **MiniMax H3 Image**: [MiniMaxAI/MiniMax-H3](https://huggingface.co/MiniMaxAI/MiniMax-H3),
  [licence](https://huggingface.co/MiniMaxAI/MiniMax-H3-Image/blob/main/LICENSE). At the time of writing the H3
  licence **excludes use in the EU, the UK, South Korea and the USA**. Check the current terms for your region.
- **Singularity** fine-tune by WarmBloodAban, **Pika H3 Flex Turbo LoRA** by Pika Labs, **latent upscaler** by
  LBH-123-AI, **Juggernaut Z** by RunDiffusion, **Z-Image** by Comfy-Org: see each model page.
- **comfyui-SelfLift** by facok.
- The structured prompt format follows MiniMax's official H3 prompt-writing guide.

**STOWAWAY:** written and directed by Regard Vermeulen. Music by Suno. Edited in Kdenlive.
The example media in `examples/stowaway/` are from the film and are included to show what the kit produces.
