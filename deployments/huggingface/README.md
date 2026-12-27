# Hugging Face · Wan 2.2 Motion Lab

This directory mirrors the **original MCV Space application source** published at [revision 6904eb3](https://huggingface.co/spaces/mmmbfr/MCV-Anime-Engine/tree/6904eb361c3f7a99d908f286f87d2b54a4aa8893). The existing live deployment is [MCV Anime Engine](https://huggingface.co/spaces/mmmbfr/MCV-Anime-Engine).

- `app.py`: Gradio image-to-video UI, Wan 2.2 A14B dual experts, FP8 + distilled Lightning LoRA, 832×480 at 16 fps.
- `requirements.txt`: Space runtime dependencies, separate from the local T4 engine.
- Single shot (0.5–5 seconds), concurrency one. Download approved outputs from the UI and use [shotpack](../../docs/PRODUCTION.md) for local verification and assembly.

## Deployment and limits

The live ZeroGPU Space successfully loaded both experts and initialized the model; a first inference request on that specific Space was stopped by the provider's run quota. Successful upstream demo clips are not evidence that the MCV Space has rendered a clip. [Community GPU request #1](https://huggingface.co/spaces/mmmbfr/MCV-Anime-Engine/discussions/1) is pending; no sponsored GPU has been confirmed.

The copy here is the known deployed source, not a fresh deployment. It requires the Gradio Spaces runtime and its `spaces.GPU` decorator. The compiled kernels target Blackwell SM120 with CUDA 13; they are **not** suitable for Tesla T4 or arbitrary dedicated hardware unchanged. If the grant is approved, identify the awarded GPU first, adjust precision/compilation to its supported architecture, and check a one-shot test before queuing anything longer. Do not enable paid hardware without the owner's authorization. Do not attempt to bypass quotas.

To reproduce on an eligible ZeroGPU Space, review model terms, copy the two runtime files to the Space root using the standard Space editor, and use approved compatible hardware. Do not place assets, keys or access tokens in the files. There is no automatic deployment in this repository.

See [Hugging Face ZeroGPU docs](https://huggingface.co/docs/hub/spaces-zerogpu), [Wan2.2 upstream](https://github.com/Wan-Video/Wan2.2), and [project status](../../docs/STATUS.md).
