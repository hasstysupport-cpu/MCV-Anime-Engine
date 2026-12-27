<div align="center">
<img src="docs/artwork/hero.svg" alt="MCV Anime Engine — from concept to cinema" width="100%">

# MCV Anime Engine

**Character-first cinematic 2D animation — one shot at a time.**<br>
Design · Storyboard · Animate · Review · Assemble

[![Motion Lab](https://img.shields.io/badge/Hugging%20Face-Motion%20Lab-FFD21E?style=for-the-badge&logo=huggingface&logoColor=black)](https://huggingface.co/spaces/mmmbfr/MCV-Anime-Engine)
[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/Studio.ipynb)
[![Docs](https://img.shields.io/badge/Docs-Production%20guide-3C78AE?style=for-the-badge)](docs/PRODUCTION.md)

[![Status](https://img.shields.io/badge/Status-Experimental-F2B36F?style=flat-square)](docs/STATUS.md)
[![PyTorch](https://img.shields.io/badge/PyTorch-Local-EE4C2C?style=flat-square&logo=pytorch)](https://pytorch.org/)
[![CUDA](https://img.shields.io/badge/CUDA-GPU-76B900?style=flat-square&logo=nvidia)](https://developer.nvidia.com/cuda-zone)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-CPU%20editor-007808?style=flat-square&logo=ffmpeg)](https://ffmpeg.org/)

[Notebook library](notebooks/README.md) · [العربية](#-ابدأ-بالعربي) · [Current status](docs/STATUS.md) · [Contribute](CONTRIBUTING.md)

</div>

---

## ✦ NEW: MCV Studio • Agent-ready workbench

[![Open Studio in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/Studio.ipynb)

**One reusable studio for any original or authorized film.** Editable project JSON for an agent or human, model menus, resource preflight, separate image/motion stages, verified review gates, CPU assembly and checkpoint recovery.

[Studio guide](docs/STUDIO.md) · [Agent skill](skills/mcv-film-studio/SKILL.md) · [Agent instructions](AGENTS.md) · [Original sample project](examples/studio/project.json)

No bundled planning LLM or paid API: the agent supplies the plan. Local model generation is experimental in this new interface; CPU paths are tested.

## 🚀 Start here

MCV is an experimental educational workflow for creating cinematic anime from approved original or licensed character references. It combines local inference and an optional hosted Space; no paid generation API is required by the code. GPU access is subject to each provider's availability and terms.

| Stage | Launch | Purpose |
| :--- | :--- | :--- |
| **01 · Design** | [NextReview ↗](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/NextReview.ipynb) | Review four panels before creating character sheets. |
| **02 · Storyboard** | [Boards ↗](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/Boards.ipynb) | Produce reference frames and preserve a checked board archive. |
| **03 · Animate** | [HF Motion Lab ↗](https://huggingface.co/spaces/mmmbfr/MCV-Anime-Engine) | Wan 2.2 A14B · one approved image and motion prompt. Quota applies. |
| **04 · Local alternative** | [NextApprovedMotion ↗](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/NextApprovedMotion.ipynb) | Experimental Wan 5B GGUF Q4/Q5 comparison, not equivalent to A14B. |
| **05 · Review & assemble** | [Shotpack tool](docs/PRODUCTION.md) | Verify files, accept individual clips, track progress and assemble on CPU. |

> **GPU status:** the MCV Space initialized successfully, but its first generation was blocked by its ZeroGPU run quota. The [sponsored GPU application](https://huggingface.co/spaces/mmmbfr/MCV-Anime-Engine/discussions/1) is pending. No paid GPU enabled. View [verified milestones and remaining work](docs/STATUS.md).

## 🎬 Production workflow

<img src="docs/artwork/workflow.svg" alt="Design, storyboard review, image-to-video motion, dialogue and captions" width="100%">

1. Lock character sheets, clothing, palettes and identity references.
2. Plan individual cameras, actions and exact frame boundaries; approve every board.
3. Animate **one movement beat per shot** and inspect the result before accepting it.
4. Checkpoint approved motion with cryptographic hashes; resume only missing shots.
5. Assemble, synchronize dialogue and captions, and visually review the entire draft.

Brand artwork is illustrative, not a model benchmark. No audio-conditioned lip sync, guaranteed character consistency, or completed film is claimed.

## 🗂️ Project map

| Location | Contents |
| :--- | :--- |
| [notebooks/](notebooks/README.md) | All launch notebooks organized by stage and purpose. Original root paths preserved for compatibility. |
| [deployments/huggingface/](deployments/huggingface/) | Source and runtime requirements for the live A14B Space, deployment constraints. |
| [studio/](studio/) | Reusable film plan, stage router, model catalogue, pinned installation and generic ComfyUI adapter. |
| [skills/](skills/) | Agent skill and workflow rules. |
| [tools/](tools/) | Reusable CPU utilities: shot manifest, checkpoint and assembly. |
| [examples/](examples/) | Portable shot manifest specification. |
| [docs/](docs/) | [Production guide](docs/PRODUCTION.md), [legacy runtime](docs/ENGINE-REFERENCE.md), [next studio](docs/NEXT-STUDIO.md), [status](docs/STATUS.md). |
| [tests/](tests/) | CPU regression tests and synthetic FFmpeg verification. |
| [vendor/openfield/](vendor/openfield/) | Vendored lightweight element registry and its upstream license. |
| Root notebooks & scripts | Existing local pipelines and stable entry points; no old notebook moved or removed. |

## 🌙 ابدأ بالعربي

<div dir="rtl">

محرك MCV لإنتاج الأنمي ثنائي الأبعاد من مراجع ثابتة. ابدأ بتصميم الشخصيات، وراجع الكادرات قبل التحريك. استخدم [دفتر مراجعة الشخصيات](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/NextReview.ipynb)، وبعد الاعتماد افتح [محرك التحريك على Hugging Face](https://huggingface.co/spaces/mmmbfr/MCV-Anime-Engine).

**ما تشغّلش الفيلم كله مرة واحدة.** حرّك لقطة واحدة وراجع الوجه والحركة، واحفظها قبل اللي بعدها. [دليل الإنتاج وحفظ التقدم](docs/PRODUCTION.md) فيه أوامر فحص الكادرات وتجميع اللقطات من غير GPU. دفتر Colab القديم موجود ضمن [مكتبة الدفاتر](notebooks/README.md). توفر GPU المجاني مش مضمون، وطلب المنحة لسه تحت المراجعة.

</div>

## 🧪 Local CPU checks

Install FFmpeg/FFprobe and Python, then:

```bash
git clone --depth 1 --single-branch https://github.com/hasstysupport-cpu/MCV-Anime-Engine.git
cd MCV-Anime-Engine
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
```

CPU tests prove software behavior, not generated anime quality or GPU stability. For installation, model downloads, low-RAM recovery and original local CLI see the [engine reference](docs/ENGINE-REFERENCE.md).

## ⚙️ Stack & acknowledgments

- [Wan2.2](https://github.com/Wan-Video/Wan2.2) · [A14B weights](https://huggingface.co/Wan-AI/Wan2.2-I2V-A14B-Diffusers) · [Lightning adapter](https://huggingface.co/Kijai/WanVideo_comfy)
- [FLUX.2 Klein 4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B) · [Animagine XL 4.0](https://huggingface.co/cagliostrolab/animagine-xl-4.0)
- [IP-Adapter](https://github.com/tencent-ailab/IP-Adapter) · [OpenField element registry attribution](vendor/openfield/UPSTREAM.md)
- [LTX-Video](https://github.com/Lightricks/LTX-Video) · [ComfyUI](https://github.com/comfyanonymous/ComfyUI) · [Diffusers](https://github.com/huggingface/diffusers)
- [FFmpeg](https://ffmpeg.org/) · generation-independent assembly and verification

Model, vendor and data licenses are separate; check all relevant rights before distributing footage. The legacy media branch is documented in the [runtime reference](docs/ENGINE-REFERENCE.md), and is not needed for the public Motion Lab.

---

<div align="center">
<img src="docs/artwork/logo.svg" alt="MCV Studio logo" width="80">

**MCV STUDIO** · Designed for creators. Built one shot at a time.

[Report a bug](https://github.com/hasstysupport-cpu/MCV-Anime-Engine/issues/new/choose) · [Roadmap](docs/STATUS.md) · [Security](SECURITY.md)
</div>
