# License and third-party notices

## MCV original code

The original software and documentation in this repository's general-purpose main branch are provided under the [MIT License](LICENSE). Copyright notices and license text must be retained when redistributing covered source. The MIT grant does **not** include third-party model weights, vendor code, user-provided assets, recordings, source stories, generated clips whose rights are not secured, services, or earlier production-specific archives. It does not guarantee intellectual-property rights in a model's generated output.

## Model sources and terms

The model cards below report the following license labels (checked December 2026). Review the linked actual license and any upstream weight, usage or attribution restrictions before download, modification or distribution. Free access does not imply unrestricted commercial rights.

| Model | Stated license / scope |
| :--- | :--- |
| [FLUX.2 Klein 4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B) and [Comfy package](https://huggingface.co/Comfy-Org/flux2-klein-4B) | Apache-2.0 model-card label |
| [Qwen3 4B GGUF](https://huggingface.co/unsloth/Qwen3-4B-GGUF) | Apache-2.0 model-card label |
| [Qwen2.5 1.5B Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) | Apache-2.0 model-card label |
| [SDXL base 1.0](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0) | CreativeML Open RAIL++-M; usage restrictions apply |
| [Animagine XL 4.0](https://huggingface.co/cagliostrolab/animagine-xl-4.0) | CreativeML Open RAIL++-M; usage restrictions apply |
| [IP-Adapter](https://huggingface.co/h94/IP-Adapter) | Apache-2.0 model-card label; check underlying components |
| [Wan2.2 5B GGUF](https://huggingface.co/QuantStack/Wan2.2-TI2V-5B-GGUF) and [Wan2.2 A14B](https://huggingface.co/Wan-AI/Wan2.2-I2V-A14B-Diffusers) | Apache-2.0 model-card labels |
| [UMT5 encoder GGUF](https://huggingface.co/city96/umt5-xxl-encoder-gguf) | Apache-2.0 model-card label |
| [LTX-Video 0.9.5](https://huggingface.co/Lightricks/LTX-Video-0.9.5) | Custom/other model-card license; review exact terms |
| [Wan Lightning weights](https://huggingface.co/Kijai/WanVideo_comfy), [BF16 expert conversion](https://huggingface.co/cbensimon/Wan2.2-I2V-A14B-bf16-Diffusers) and [compiled kernels](https://huggingface.co/cbensimon/WanTransformer3DModel-sm120-cu130-raa) | Separate upstream artifacts; no MCV license grant. Verify each artifact's actual terms before redistribution. |

MCV downloads selected weights from their upstream repositories when an authorized user requests execution. No model weights are bundled in the main source.

## Software dependencies

- [OpenField vendored registry license](vendor/openfield/LICENSE) and [attribution](vendor/openfield/UPSTREAM.md)
- [ComfyUI license](https://github.com/Comfy-Org/ComfyUI/blob/master/LICENSE), [ComfyUI-GGUF](https://github.com/city96/ComfyUI-GGUF), [Diffusers](https://github.com/huggingface/diffusers/blob/main/LICENSE), [MCP SDK](https://github.com/modelcontextprotocol/python-sdk/blob/main/LICENSE)
- [FFmpeg legal and licensing information](https://ffmpeg.org/legal.html), [PyTorch license](https://github.com/pytorch/pytorch/blob/main/LICENSE)

Dependencies retain their own licenses. The project does not claim affiliation with ChatGPT, OpenAI, Google Colab, Hugging Face or model creators. Provider free-tier rules remain separate from software licensing.
