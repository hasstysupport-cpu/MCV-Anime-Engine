# MCV Anime Engine

Local text-to-video anime generation with LTX-Video 0.9.5. The model is downloaded from its official [Hugging Face repository](https://huggingface.co/Lightricks/LTX-Video-0.9.5) and uses local CUDA, not a paid model API. Review the model license before use.

## Colab (interactive)
[Open the notebook](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/Colab.ipynb), select GPU (T4), and use **Run all**. Change PROMPT in the first code cell if desired. The first test is 384x256, 25 frames at 16 FPS (~1.56 seconds). The default output is a verified MP4; save it before disconnecting. The first run downloads ~26 GB of model weights; keep at least 35 GB of cache disk available. Runtime GPU availability is not guaranteed.

The setup preserves the host CUDA PyTorch installation, uses a reusable isolated environment, and avoids the Colab ensurepip error. T5 is loaded on GPU separately from the video transformer and released before the video stage. On T4, use FP16; BF16 is selected only on supported GPUs. For video-stage OOM, decrease dimensions/frames or set LOW_VRAM=1. This design is intended for T4, but actual GPU inference must be tested on an available CUDA machine.

## Local CUDA machine
Install a CUDA-enabled PyTorch build appropriate for your machine, FFmpeg/FFprobe, and Python 3.10–3.13 with pip. From the repo:
```sh
python setup_runtime.py --env .venv
.venv/bin/python engine.py doctor
.venv/bin/python engine.py generate --prompt "A lantern flickers in a dark corridor" --output outputs/scene.mp4 --width 384 --height 256 --frames 25
```
Resolution must be divisible by 32; frame counts must be 8n+1. Outputs are written atomically only after FFprobe confirms frame count, dimensions and FPS. Run again with a different output name to keep each clip. Put your own music or effects in post-production; this engine generates silent clips.

## Telegram (optional, only on permitted local/hosted runtime)
Set TELEGRAM_BOT_TOKEN and TELEGRAM_OWNER_ID privately as environment variables; never paste them into GitHub or notebook cells. Use `.venv/bin/python bot.py`. Only the configured owner can request generation in a private chat. No automatic reconnections or remote-control service is installed. Review your provider's terms (see [Colab limitations](https://research.google.com/colaboratory/faq.html#usage-limits)).

## Tests
```sh
python -m unittest discover -s tests -v
```
CPU tests exercise validation, configuration, notebook syntax, atomic output, and FFprobe checks. They do not download weights or verify GPU image quality.

### Live progress
The notebook displays a live Arabic status card for Git, dependency installation, CUDA checks, model downloads and rendering. The model download bar counts bytes of **completed, size-verified files** in the official Hugging Face snapshot (including cached files); partial-file progress and download speed appear in the live log when the downloader provides them. The rendering bar reports actual diffusion steps. Steps without a measurable total display an elapsed timer and a live log, not an invented percentage.
