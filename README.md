<div align="center">

<img src="docs/artwork/hero.svg" alt="MCV Anime Engine — from concept to cinema" width="100%">

# MCV Anime Engine

**An experimental, GPU-local production pipeline for cinematic 2D anime.**<br>
Named characters, consistent references, storyboard review, generated motion, and final assembly.

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/OpenField.ipynb)
[![GitHub repository](https://img.shields.io/badge/GitHub-Source-181717?style=for-the-badge&logo=github)](https://github.com/hasstysupport-cpu/MCV-Anime-Engine)
[![Documentation](https://img.shields.io/badge/Docs-Read%20the%20guide-3C78AE?style=for-the-badge&logo=readthedocs&logoColor=white)](docs/ENGINE-REFERENCE.md)

[![Python](https://img.shields.io/badge/Python-3.10–3.13-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![CUDA](https://img.shields.io/badge/CUDA-T4%20target-76B900?style=flat-square&logo=nvidia&logoColor=white)](https://developer.nvidia.com/cuda-zone)
[![PyTorch](https://img.shields.io/badge/PyTorch-local-EE4C2C?style=flat-square&logo=pytorch&logoColor=white)](https://pytorch.org/)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-export-007808?style=flat-square&logo=ffmpeg&logoColor=white)](https://ffmpeg.org/)
[![Status](https://img.shields.io/badge/Status-Experimental-F2B36F?style=flat-square)](#-project-status)

[English](#-quick-start) · [العربية](#-ابدأ-بالعربي) · [Reference](docs/ENGINE-REFERENCE.md) · [Report a problem](https://github.com/hasstysupport-cpu/MCV-Anime-Engine/issues/new)

</div>

---

## 🎬 ابدأ من هنا

<div dir="rtl">

**MCV Anime Engine** مشروع تجريبي لإنتاج مشاهد أنمي ثنائية الأبعاد: تصميم الشخصيات، مراجعة الكادرات، تحريك اللقطات، ثم تجميع الفيديو والصوت.

- 🎨 [تصميم ومراجعة الشخصيات](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/NextReview.ipynb)
- 🖼️ [إنشاء الكادرات على OpenField](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/OpenField.ipynb)
- 🎥 [تحريك صورة معتمدة](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/NextApprovedMotion.ipynb)
- 📖 [دليل التشغيل والتفاصيل](docs/ENGINE-REFERENCE.md)

المشروع قيد التطوير؛ بعض مسارات التشغيل لم تُختبر بالكامل على GPU، والنتائج تحتاج مراجعة بصرية. توفّر GPU على Colab غير مضمون.

</div>

---

## ✦ What is MCV?

MCV Studio builds a practical workflow for creating animated films with locally executed AI models, instead of relying on a paid generation API. It is designed around **individual shots**, not a single long generation: design reusable characters and environments, inspect the storyboard, animate approved images, and assemble video with dialogue and captions.

> **Preview release:** this is a working research and development project, not a finished film studio or a guarantee of production-quality animation.

## 🎬 Production pipeline

<img src="docs/artwork/workflow.svg" alt="Four production stages: locked named elements, storyboard review, image-to-video animation, final dialogue and captions" width="100%">

| Capability | Implementation |
| :--- | :--- |
| 🎭 Character and scene identity | OpenField element registry, named references, immutable reference hashes |
| 🖼️ Storyboard generation | Animagine XL 4.0 + IP-Adapter Plus, including regional masks |
| 🎥 Motion | Local LTX-Video image-to-video per shot |
| 🎙️ Sound and captions | Provided dialogue, aligned timeline, FFmpeg assembly |
| 🧠 Resource management | Sequential workers, model offload, measured RAM and GPU memory |
| 💾 Recovery | Atomic images, hash-verified checkpoints, bounded retries after interruptions |

Brand artwork above illustrates the workflow; it is not an example of benchmarked model output.

## 🚀 Quick start

### 1. Select a notebook

| Notebook | Use it for |
| :--- | :--- |
| [**Quick S01 — character-first trial** ↗](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/QuickS01.ipynb) | Experimental character references, storyboards and shot motion; GPU validation pending; approximately 19 GB of model downloads. |
| [**ImageGen S01 Motion — 15 ready boards** ↗](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/69628c1422a59fc3c20fa6a731341234f6f609cf/ImageGenMotion.ipynb) | Animate 15 verified images fetched automatically by URL with Wan 2.2; first-shot test by default; full 92-second option; GPU validation pending. |
| [**Next Review — 4 panels** ↗](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/NextReview.ipynb) | Preview HERO and AMMAR front + three-quarter views before full cast generation; pinned runtime |
| [**Next Approved Motion** ↗](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/NextApprovedMotion.ipynb) | Animate one user-selected landscape still, no FLUX download; pinned runtime |
| [**Next Design — FLUX.2** ↗](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/NextDesign.ipynb) | **Experimental:** GGUF character sheets, 16 cast, verified ZIP and GoFile; no GPU validation yet |
| [**Next Motion — Wan 2.2** ↗](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/NextMotion.ipynb) | **Experimental:** same-shot Q4/Q5 comparison, local GGUF, RAM/GPU/disk measurements |
| [**Design Studio** ↗](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/DesignStudio.ipynb) | Character model sheets: 4 views, 6 expressions, 4 hand studies; optional environment concepts and GoFile ZIP |
| [**OpenField** ↗](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/OpenField.ipynb) | **Recommended:** 7 named elements, 15 storyboards, 92-second opening |
| [**Boards** ↗](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/Boards.ipynb) | Image-only production and verified ZIP handoff |
| [**Motion** ↗](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/Motion.ipynb) | Animate an existing storyboard pack |
| [**Colab** ↗](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/Colab.ipynb) | Minimal text-to-video test |
| [**Film** ↗](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/Film.ipynb) | Experimental full-episode workflow; full GPU validation pending |

<details>
<summary><b>🎞️ Quick S01 — trial details</b></summary>

### Quick S01 · Character-first cinematic trial

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/QuickS01.ipynb)

Separate FLUX.2 Klein 4B reference design and Wan 2.2 TI2V 5B GGUF motion on ComfyUI; no native CUDA build. The default run produces twelve character panels (Khawf and Ammar), fifteen storyboards, and 2,215 frames (92.292 seconds) with the existing aligned dialogue and subtitles. The 37 short native motion segments are independently checkpointed; long shots continue from their previous displayed final frame. Q4 is the default; Q5 is optional. GPU availability, quality, and actual peak memory remain unverified. Inspect footage before publication. Approximate model download: 19 GB. The Colab SSD is ephemeral, so download checkpoints before disconnecting. Model and engine versions are pinned in the notebook. GoFile upload is optional and contains only the finished video and generated review sheets.

</details>

### 2. Generate and review

1. Choose a GPU runtime in Colab, preferably a T4-class GPU or better.
2. Open **OpenField** and run the cells.
3. Inspect the generated reference sheet and storyboards. Reject flawed frames before motion.
4. Set `ANIMATE_APPROVED = True` in the motion cell to animate approved shots.
5. Download the MP4 and keep a copy of the checkpoints before disconnecting.

If an image worker stops, rerun the drawing cell in the **same runtime**. It updates the repository and resumes only missing or invalid images. Each image worker exits before the next starts. If Google ends the session, make sure assets and checkpoints are saved outside that temporary runtime.

<details>
<summary><b>💻 Local CLI (minimal text-to-video test)</b></summary>

Install an appropriate CUDA-enabled PyTorch build and FFmpeg/FFprobe. Then:

```bash
git clone --depth 1 --single-branch https://github.com/hasstysupport-cpu/MCV-Anime-Engine.git
cd MCV-Anime-Engine
python setup_runtime.py --env .venv
.venv/bin/python engine.py doctor
.venv/bin/python engine.py generate --prompt "A lantern flickers in a dark corridor" --output outputs/scene.mp4 --width 384 --height 256 --frames 25
```

Use dimensions divisible by 32 and frame counts of 8n+1. See the [complete CLI and runtime guide](docs/ENGINE-REFERENCE.md).

</details>

## 🌙 ابدأ بالعربي

<div dir="rtl">

محرك MCV يساعدك على إنتاج الأنمي بالتدريج، من رسم الشخصيات والأماكن إلى التحريك والمونتاج، باستخدام نماذج محلية دون API توليد مدفوع.

1. افتح [دفتر OpenField على Colab](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/OpenField.ipynb).
2. اختر GPU ثم شغّل الخلايا؛ اترك المحرك يرسم المراجع والكادرات.
3. راجع الشخصيات والأماكن قبل التحريك.
4. فعّل `ANIMATE_APPROVED = True` بعد الاعتماد.
5. حمّل النتيجة واحفظ المراحل المكتملة.

**لو حصل خطأ:** ما تعملش Reset للجلسة؛ أعد تشغيل خلية الرسم أولًا. ابعت سجل الخطأ كاملًا لو استمر. توفر GPU المجاني على Colab يعتمد على حسابك والوقت وسياسات الخدمة.

</div>

## 🧪 Project status

| Component | State |
| :--- | :--- |
| Registry and checkpoint logic | CPU tests executed |
| IP-Adapter attention | CPU test reproduced and fixed original scale error |
| OpenField first reference | GPU diffusion completed in a user T4 run |
| 92-second OpenField scene | In progress; visual approval and motion validation pending |
| Full film pipeline | Experimental; end-to-end GPU validation pending |

The opening workflow targets 24 fps, native motion at 576 × 320 and a 1152 × 640 delivery export; scaling is not native high-resolution generation. Audio-conditioned lip sync is not implemented. Character consistency still needs visual review.

## ⚙️ Stack & acknowledgments

- [Animagine XL 4.0](https://huggingface.co/cagliostrolab/animagine-xl-4.0) · 2D art generation
- [IP-Adapter](https://github.com/tencent-ailab/IP-Adapter) · visual references via [h94 weights](https://huggingface.co/h94/IP-Adapter)
- [OpenField](https://github.com/VedSoni-dev/openfield) · vendored MIT element registry ([attribution](vendor/openfield/UPSTREAM.md)); not the full commercial or hosted suite
- [LTX-Video](https://github.com/Lightricks/LTX-Video) · local image-to-video motion
- [ComfyUI](https://github.com/comfyanonymous/ComfyUI) · local motion runtime
- [Diffusers](https://github.com/huggingface/diffusers) · SDXL inference
- [FFmpeg](https://ffmpeg.org/) · composition and verification

## 📚 Resources & development

- [Full technical reference](docs/ENGINE-REFERENCE.md) — previous versions, recovery, local CLI and data checks.
- [Film asset manifest](https://github.com/hasstysupport-cpu/MCV-Anime-Engine/blob/film-assets-ep01/manifest.json) — separate media branch; not needed for a minimal inference test.
- [Tests](tests/) — run `python -m unittest discover -s tests -v`. CPU checks do not certify film quality or GPU stability.
- [Issues & feedback](https://github.com/hasstysupport-cpu/MCV-Anime-Engine/issues) — report notebook revision, hardware, stage and error log.
- [Change history](https://github.com/hasstysupport-cpu/MCV-Anime-Engine/commits/main/) — source and documentation updates.

Review each upstream model license and the rights of any story, audio or artwork before distributing output. The vendor license applies to the vendored component, not automatically to all project code or footage.

---

<div align="center">

<img src="docs/artwork/logo.svg" alt="MCV Studio logo" width="80">

**MCV STUDIO**<br>
*Designed for creators. Built one shot at a time.*

[Open the studio notebook](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/OpenField.ipynb) · [View source](https://github.com/hasstysupport-cpu/MCV-Anime-Engine) · [Give feedback](https://github.com/hasstysupport-cpu/MCV-Anime-Engine/issues)

</div>
