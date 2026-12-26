# Next Studio: resource-aware experiment
Two independent notebooks, with a shared pinned native engine. Neither overwrites old results.

- NextDesign: 16 production identity candidates with 4 turnarounds, 6 expressions, 4 hand studies. A separate verified archive per completed character, plus one combined archive. User-supplied single crop optional, not the entire sheet. Models and individual panel signatures are checked. Visual review is mandatory.
- NextMotion: a new silent, original wide shot (or user-provided single landscape frame), Q4_K_M then Q5_K_M with the same seed, prompt, size, 49 frames at 16fps, 20 steps. Verify exact decoded frame count, decode without errors, no selected blank frames; record wall time and sampled resource peaks. No artificial interpolation or upscaling in the comparison.
- SSD/cache: approximately 5.6GB model files for design; approximately 12.3GB for motion comparison. SHA256 and exact weight revisions in studio_next.py; builds/archives require additional storage. RAM/VRAM budgets apply to managed buffers and are not hard limits on overall process memory. Free RAM guard terminates a job before sustained low availability where possible; Linux OOM can still kill a process. Each generation exits before the next begins.
- The notebook compiles the pinned native CUDA source for the actual GPU architecture, with two build workers and CUTLASS-specific kernels disabled. T4 has FP16 capability; no assumption of hardware BF16/FP8. Building CUDA can be slow; do not assume a free Colab runtime lasts for all 224 generations. No paid API or runtime-limit bypass.
- Original references come from existing project files, without downloading new dialogue; the generated design images/short comparison can be exported to a public GoFile link. No original audio is uploaded.
- Checkpoints persist within the same runtime; download individual ZIPs before a runtime is removed. No automatic persistence of ephemeral Colab files is implied.
- Future optional postprocessing after the model comparison: [Real-ESRGAN animevideov3](https://github.com/xinntao/Real-ESRGAN) and [RIFE](https://github.com/hzwer/Practical-RIFE), never across shot cuts. Not enabled in the raw pilot.

## Primary sources
- [FLUX.2 Klein 4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B), Apache 2.0 base; [quantized checkpoint](https://huggingface.co/moonbox-dev/FLUX.2-klein-4B-GGUF); [Qwen3 GGUF](https://huggingface.co/unsloth/Qwen3-4B-GGUF) and [FLUX VAE](https://huggingface.co/Comfy-Org/flux2-klein-4B).
- [Wan2.2](https://github.com/Wan-Video/Wan2.2) and [5B GGUF with matching VAE](https://huggingface.co/QuantStack/Wan2.2-TI2V-5B-GGUF), Apache 2.0; [text encoder](https://huggingface.co/city96/umt5-xxl-encoder-gguf).
- [Pinned native engine, FLUX](https://github.com/leejet/stable-diffusion.cpp/blob/0d314ccedb0f4c05f18da657f0955bdf84e03c80/docs/models/flux2.md), [Wan](https://github.com/leejet/stable-diffusion.cpp/blob/0d314ccedb0f4c05f18da657f0955bdf84e03c80/docs/models/wan.md), [backend residency](https://github.com/leejet/stable-diffusion.cpp/blob/0d314ccedb0f4c05f18da657f0955bdf84e03c80/docs/guides/backend.md). Follow model and source licenses.
- [Independent character-sheet workflow reference](https://github.com/AlessandroFazenda/comfyui-agent-skills/tree/main/skills/character-sheet) informs single-panel approach; no code copied.

## Validation status
CPU orchestration tests use generated synthetic images, actual FFmpeg encoding and ffprobe decoding, checksum invalidation and checkpoint resume. They are not GPU or visual quality tests. CUDA compilation and actual FLUX/Wan inference on a T4 have not yet been executed. Review the results before approving or rendering longer sequences.
