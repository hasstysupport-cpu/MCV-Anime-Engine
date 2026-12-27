<div align="center">
  <img src="docs/artwork/hero.svg" alt="MCV Studio · From concept to cinema" width="100%">
  <h1>MCV Anime Engine</h1>
  <p><strong>AI-assisted 2D film production, one shot at a time.</strong></p>

[![Launch Studio](https://img.shields.io/badge/OPEN%20STUDIO-Colab-F9AB00?style=for-the-badge&logo=googlecolab&logoColor=white)](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/Studio.ipynb)
[![Motion Lab](https://img.shields.io/badge/MOTION%20LAB-Hugging%20Face-FFD21E?style=for-the-badge&logo=huggingface&logoColor=black)](https://huggingface.co/spaces/mmmbfr/MCV-Anime-Engine)
[![Agent Skill](https://img.shields.io/badge/AGENT%20SKILL-READ%20NOW-805AD5?style=for-the-badge)](skills/mcv-film-studio/SKILL.md)

[![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)](https://python.org/)
[![ComfyUI](https://img.shields.io/badge/ComfyUI-Pinned-2E3440)](https://github.com/Comfy-Org/ComfyUI)
[![GPU](https://img.shields.io/badge/CUDA-Local-76B900?logo=nvidia&logoColor=white)](https://developer.nvidia.com/cuda-zone)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-Assembly-007808?logo=ffmpeg)](https://ffmpeg.org/)
[![Status](https://img.shields.io/badge/Status-Experimental-F2B36F)](docs/STATUS.md)

[Quick start](#quick-start) · [العربية](#ابدأ-بالعربي) · [Agent integration](#agent-integration) · [Documentation](#documentation)

</div>

---

## Studio at a glance

MCV is a reusable film-production toolkit for creators and AI agents. Bring **your own original or authorized story, characters, references and audio**. The engine has no built-in cast, screenplay or film asset dependency.

| 🎭 Pre-production | 🎬 Production | 🎞️ Post-production |
| :--- | :--- | :--- |
| Story and shot plan | Approved image to video | Exact frame-based editing |
| Character turnarounds | Local or hosted model handoff | Optional aligned dialogue and SRT |
| Reference and storyboard review | Resource-aware sequential stages | Verified checkpoint and export |

<img src="docs/artwork/workflow.svg" alt="Reference designs, storyboard review, animation, final assembly" width="100%">

*The visual artwork illustrates the workflow; it is not a model-quality benchmark.*

## Quick start

1. **[Open Studio.ipynb](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/Studio.ipynb)** and choose a project name. Run first in safe preflight mode; no model download starts by default.
2. Write or import the film plan in the **Agent workspace**. Select your image and video backend, seed, individual shot prompts and exact durations.
3. Select **design**, review characters and locations, then approve. Select **boards**, review the composition and approve.
4. Select **motion** to generate one test shot or prepare the external renderer handoff. Watch the clip and explicitly accept it.
5. Repeat missing shots, assemble and download a checkpoint ZIP before disconnecting.

> **Compute notice:** local GPU generation in the new Studio interface is experimental. Hugging Face availability is subject to provider quotas. No paid generation API, subscription purchase or automatic public upload is required. See [real verification status](docs/STATUS.md).

## Model menu

| Backend | Purpose | Execution |
| :--- | :--- | :--- |
| FLUX.2 Klein 4B | Reference conditioning and storyboard art | Local GPU |
| Import | Existing artwork and character sheets | CPU / supplied assets |
| Wan 2.2 5B Q4 / Q5 | Image-to-video, one controlled motion beat | Local GPU |
| Wan 2.2 A14B | Single-shot Motion Lab | Authorized Hugging Face access |
| External | Import visually reviewed animated clips | Supplied video |

Native motion resolution and frame rate vary by backend. Delivery scaling and 24 fps assembly are not native high-resolution generation. No audio-conditioned lip sync is claimed.

## Agent integration

The agent prepares a **declarative project manifest**, not arbitrary executable code. It can choose models, define cast and locations, construct individual prompts and frame boundaries, call the supported stage tools, and save the results.

- [AGENTS.md](AGENTS.md): project-wide agent rules
- [SKILL.md](skills/mcv-film-studio/SKILL.md): portable production skill
- [Agent tool contract](studio/agent_tools.json): supported CLI actions and approvals
- [Project schema](examples/studio/project.schema.json) and [sample](examples/studio/project.json): original, replaceable project data

The Studio provides an editable JSON slot and a callable command interface. It does **not** bundle or silently invoke an autonomous planning LLM. Install new providers only through reviewed adapters.

<details>
<summary><b>Local CLI and test commands</b></summary>

Install Python and FFmpeg/FFprobe, then:

```bash
git clone --depth 1 --single-branch --branch main https://github.com/hasstysupport-cpu/MCV-Anime-Engine.git
cd MCV-Anime-Engine
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
python -m studio.cli --project examples/studio preflight
```

Generation needs an explicitly authorized compatible GPU. Follow the [runtime installation and workflow](docs/STUDIO.md).

</details>

## ابدأ بالعربي

<div dir="rtl">

**MCV Studio محرك عام لصناعة الأنمي، مش فيلم أو قصة محددة.** افتح [الدفتر](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/Studio.ipynb) واكتب فكرتك أو خلّي الـAgent يجهز الخطة. صمّم الشخصيات والأماكن، راجع الكادرات، وبعدها جرّب كل لقطة لوحدها. احفظ شغلك واستكمله من نفس النقطة.

الشاشات بتعرض موارد الجهاز والمراحل المكتملة واللقطات المعتمدة فقط. لو مفيش GPU، تقدر تستورد الصور والفيديوهات وتعمل المونتاج على CPU. اقرأ [دليل الاستوديو](docs/STUDIO.md) و[تعليمات الـAgent](skills/mcv-film-studio/SKILL.md).

</div>

## Documentation

| 📁 Resource | What's inside |
| :--- | :--- |
| [Studio guide](docs/STUDIO.md) | Installation, model choices and project lifecycle |
| [Production guide](docs/PRODUCTION.md) | Camera/identity continuity, review and shot assembly |
| [Model & runtime reference](docs/ENGINE-REFERENCE.md) | Sources, resource controls and troubleshooting |
| [Notebooks](notebooks/README.md) | Supported general-purpose launchers |
| [Hosted deployment](deployments/huggingface/README.md) | Motion Lab source and runtime constraints |
| [Status](docs/STATUS.md) | Verification, limitations and roadmap |
| [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) | Development, test and safety guidance |

## Credits and model sources

[FLUX.2 Klein](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B) · [Wan2.2](https://github.com/Wan-Video/Wan2.2) · [ComfyUI](https://github.com/Comfy-Org/ComfyUI) · [ComfyUI-GGUF](https://github.com/city96/ComfyUI-GGUF) · [Diffusers](https://github.com/huggingface/diffusers) · [FFmpeg](https://ffmpeg.org/) · [OpenField registry attribution](vendor/openfield/UPSTREAM.md)

Models, vendor code and assets have independent licenses. This project does not confer rights to third-party media or model weights. Use original or appropriately licensed work.

---

<div align="center">
<img src="docs/artwork/logo.svg" alt="MCV Studio logo" width="84">

**MCV STUDIO**<br>Designed for creators. Built one shot at a time.

[Report a bug](https://github.com/hasstysupport-cpu/MCV-Anime-Engine/issues/new/choose) · [Roadmap](docs/STATUS.md)
</div>
