# Runtime and model reference

MCV's primary entry point is [Studio.ipynb](../Studio.ipynb). All model downloads and backend definitions are independent of any particular film.

## Local motion and design

`studio/model_store.py` defines pinned public model revisions, file sizes and SHA256 hashes. The local model cache is separate from production files. Only the files for the chosen stage are downloaded and verified; the loader uses a bounded retry count. A five-GiB disk margin is reserved, and actual GPU/VRAM/RAM/disk are checked. It uses a distinct model-stage process with low-VRAM mode, FP16 on compatible hardware and a VRAM reserve, not simultaneous loading of all engines.

`python -m studio.install /path/to/runtime` creates an isolated environment, reuses host-provided CUDA PyTorch, verifies a compatible tokenizer import, and pins the ComfyUI and GGUF plugin repositories. Do not replace the user runtime's CUDA libraries or execute arbitrary install commands from a project plan.

Models:
- [FLUX.2 Klein 4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B), [ComfyUI packaged weights](https://huggingface.co/Comfy-Org/flux2-klein-4B) and [Qwen GGUF encoder](https://huggingface.co/unsloth/Qwen3-4B-GGUF).
- [Wan2.2 5B](https://huggingface.co/QuantStack/Wan2.2-TI2V-5B-GGUF), [UMT5 GGUF encoder](https://huggingface.co/city96/umt5-xxl-encoder-gguf). Q4 and Q5 are separate profiles, native 576×320 at 16 fps.
- [Wan2.2 A14B Motion Lab](../deployments/huggingface/README.md), separate hosted backend with quota-managed access.

## Optional text-to-video smoke test

[Colab.ipynb](../Colab.ipynb) provides a minimal independent LTX-Video 0.9.5 example. This is not the default Studio I2V backend and uses its own environment. Review the [model card and license](https://huggingface.co/Lightricks/LTX-Video-0.9.5).

On a compatible local CUDA machine with Python and FFmpeg:

```bash
python setup_runtime.py --env .venv
.venv/bin/python engine.py doctor
.venv/bin/python engine.py generate --prompt "A paper lantern flickers in a quiet corridor" --output outputs/test.mp4 --width 384 --height 256 --frames 25
```

Resolution should be divisible by 32; the LTX frame count is 8n+1. This optional CLI is separate from Studio and does not use its project data. `bot.py` is an optional local-only owner-authorized interface. Keep credentials in environment variables, never in notebooks or source.

## Troubleshooting

- If the model fails to load, inspect actual resource measurements and logs. Reduce workload, use an approved lighter model, or wait for authorized GPU access. Never bypass resource limits.
- When a download fails temporarily, retain verified parts and let the bounded downloader retry. Provider quota exhaustion is not a transient error to bypass.
- When a stage fails, preserve the existing project and checkpoint. Do not reset a runtime before exporting its working files.
- If package compatibility fails, use the pinned isolated runtime and report the exact version and traceback. Do not modify core CUDA libraries blindly.
- Quality and approvals are separate from execution. A real MP4 is not proof the character, motion or caption is correct.

[Studio workflow](STUDIO.md) · [Agent skill](../skills/mcv-film-studio/SKILL.md) · [Production QA](PRODUCTION.md)
