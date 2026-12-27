# Verification and roadmap

## What's available

| Component | State |
| :--- | :--- |
| Local MCP server | Actual stdio discovery and tool calls tested; local only. |
| Style library and screenplay export | 12 original named directions, local export tested. |
| Optional local Qwen planner and SDXL/Animagine backends | Installed-code/preflight design; actual weight download and inference not verified. |
| Original CPU starter | End-to-end import, 60-frame audio/caption assembly, burned-caption share copy and fresh-folder checkpoint restore verified. No GPU neural animation claimed. |
| General Studio plan and model catalogue | Implemented |
| Asset import and reference/board review gates | CPU tested |
| Per-shot checkpoints, integrity checks, assembly and restoration | CPU tested, including real FFmpeg encoding/decoding |
| Agent contract and notebook interface | Notebook Python cells compile; real Colab UI and new GPU end-to-end execution not yet verified |
| Local FLUX and Wan 5B adapters | Pinned, experimental; require an authorized GPU pilot |
| Hosted Motion Lab | Runtime initialization verified; GPU generation blocked by provider quota |
| GPU sponsorship | [Application pending](https://huggingface.co/spaces/mmmbfr/MCV-Anime-Engine/discussions/1). No dedicated paid hardware enabled. |

This repository is a toolkit, not a completed film or benchmark dataset. No story is embedded in the public production workflow.

## Roadmap

1. Run actual one-shot tests on each supported GPU profile; record model revision, memory, time and sample quality.
2. Compare image identity consistency and motion models on an original or authorized reference, with fixed seeds and conditions.
3. Test optional interpolation/upscaling independently, never across a cut.
4. Improve long-project orchestration, optional approved post-processing, and reproducible original example scenes.
5. Review captions, dialogue synchronization and visual continuity before publication.

Provider quotas, GPU grants and future hardware performance are not guaranteed. Report measured facts, not estimated results as completed work.
