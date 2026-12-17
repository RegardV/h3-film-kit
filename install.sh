#!/usr/bin/env bash
# H3 Film Kit installer: adds the SelfLift custom node and downloads the models into a standard ComfyUI.
#   COMFYUI_DIR=~/ComfyUI ./install.sh            # video models (default)
#   ./install.sh --stills                        # + stills models (MiniMax H3 Image, Juggernaut Z)
#   ./install.sh --stock                         # + the stock H3 ref2va base (instead of / next to Singularity)
# Safe to re-run: existing files are skipped, partial downloads resume.
set -euo pipefail
C="${COMFYUI_DIR:-$HOME/ComfyUI}"
M="$C/models"
H=https://huggingface.co
[ -f "$C/main.py" ] || { echo "No ComfyUI at $C. Install ComfyUI v0.46.0 or newer, or set COMFYUI_DIR."; exit 1; }

get() {  # get SUBDIR URL [NAME]
  local dir="$M/$1" name="${3:-$(basename "$2")}"
  mkdir -p "$dir"
  if [ -s "$dir/$name" ] && [ ! -e "$dir/$name.aria2" ]; then echo "have  $1/$name"; return; fi
  echo "get   $1/$name"
  if command -v aria2c >/dev/null; then aria2c -c -x 8 -s 8 --console-log-level=warn -d "$dir" -o "$name" "$2"
  else curl -fL -C - -o "$dir/$name" "$2"; fi
}

if [ ! -d "$C/custom_nodes/comfyui-SelfLift" ]; then
  git clone https://github.com/facok/comfyui-SelfLift "$C/custom_nodes/comfyui-SelfLift"
else echo "have  custom_nodes/comfyui-SelfLift"; fi

# video + sound (h3video.py)
get diffusion_models      $H/WarmBloodAban/Minimax-h3_Singularity/resolve/main/Minimax-h3_Singularity_ref2va_Pruned_v1.3_int8.safetensors
get loras                 $H/Pika-Labs/Pika-H3-Flex-Turbo-LoRA/resolve/main/pika_h3_flex_turbo_8step_hd_ref2va.safetensors
get text_encoders         $H/Comfy-Org/MiniMax-H3/resolve/main/text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors
get vae                   $H/Comfy-Org/MiniMax-H3/resolve/main/vae/minimax_h3_video_vae_fp16.safetensors
get vae                   $H/Comfy-Org/MiniMax-H3/resolve/main/vae/minimax_h3_audio_vae_fp32.safetensors
get latent_upscale_models $H/LBH-123-AI/Minimax_h3_latent_Upscaler/resolve/main/minimax_h3_latent_upscaler_3d_conv_v1/minimax_h3_latent_upscaler_3d_conv_v1_bf16.safetensors

for a in "$@"; do case "$a" in
  --stock)
    get diffusion_models $H/Comfy-Org/MiniMax-H3/resolve/main/diffusion_models/minimax_h3_ref2va_pruned_int8_convrot.safetensors ;;
  --stills)
    get diffusion_models $H/Comfy-Org/MiniMax-H3-Image/resolve/main/diffusion_models/minimax_h3_image_pruned_int8_convrot.safetensors
    get vae              $H/Comfy-Org/MiniMax-H3-Image/resolve/main/vae/minimax_h3_image_vae_fp16.safetensors
    get text_encoders    $H/Comfy-Org/MiniMax-H3-Image/resolve/main/text_encoders/qwen3.8_27b_minimax_h3_image_pe_w4a8_gptq.safetensors
    get diffusion_models $H/RunDiffusion/Juggernaut-Z-Image/resolve/main/Juggernaut_Z_V1_by_RunDiffusion.safetensors
    get text_encoders    $H/Comfy-Org/Z-Image/resolve/main/split_files/text_encoders/qwen_3_4b.safetensors
    get vae              $H/Comfy-Org/Z-Image/resolve/main/split_files/vae/ae.safetensors zimage_ae.safetensors ;;
  *) echo "unknown option $a"; exit 1 ;;
esac; done

echo "Done. Restart ComfyUI, then: python3 h3video.py examples/stowaway/final-shot.prompt.txt test.mp4 --ref examples/stowaway/final-shot.first.png --first examples/stowaway/final-shot.first.png --seconds 7"
