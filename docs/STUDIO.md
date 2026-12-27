# MCV Studio · Agent-ready film production

[Open Studio.ipynb in Colab](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/Studio.ipynb) · [Installable agent skill](../skills/mcv-film-studio/SKILL.md) · [Example project](../examples/studio/project.json)

**Any original or authorized story.** The user (or an external agent) fills a declarative film plan inside Colab. The notebook provides themed controls, model dropdowns, progress, review gates, file downloads and recovery. No planning LLM/API is secretly called. The existing agent writes the JSON or may explicitly run the optional Qwen local draft planner. The [MCP server](MCP.md) provides a real agent tool interface.

## Agent tool and schema

Use [project.schema.json](../examples/studio/project.schema.json) for plans and [agent_tools.json](../studio/agent_tools.json) for explicit CLI argument contracts. To install the portable skill, copy the [skill folder](../skills/mcv-film-studio/) into your agent's supported skills directory; read the instructions and point it at the local repository. No credentials or automatic model/API purchases. Add new backends via a reviewed adapter and catalogue change, not by placing a shell command or unknown URL in JSON.

## Style and screenplay

Browse the [12 original named style cards](STYLES.md). Set a style ID and add your descriptions. Use `screenplay` to export the agent-authored screenplay and dialogue CSV. For a small optional local draft, install the planner profile and select the notebook's explicit Qwen draft button. Review the draft JSON before applying. A human/external agent can produce longer scripts without this model.

## Model selection
- FLUX.2 Klein 4B: local image generation with character reference conditioning (experimental on T4).
- Animagine XL 4.0 / SDXL Base 1.0: optional pinned Diffusers image backends with one reference via IP-Adapter; install the `sdxl` profile. Actual new GPU inference still needs testing.
- Import: artwork supplied by a creator or an authorized image service, no image weights required.
- Wan2.2 5B Q4/Q5: local I2V, choose quantization after measuring resources and test a shot. Native 576×320/16fps, delivery 1280×720/24fps.
- HF A14B: [Motion Lab](https://huggingface.co/spaces/mmmbfr/MCV-Anime-Engine), manual handoff only; GPU grant and quota not guaranteed. External: import a clip from a renderer you are authorized to use.

## Run commands
From repo root, create a project directory containing project.json plus any referenced assets. Use exact relative paths. The sample is an original one-shot story; customize freely.

```bash
python -m studio.cli --project projects/my-film preflight
# only when local GPU generation selected:
python -m studio.install /content/mcv-studio-runtime
# use the isolated runtime interpreter to generate:
# /content/mcv-studio-runtime/venv/bin/python -m studio.cli ...
python -m studio.cli --project projects/my-film screenplay
python -m studio.cli --project projects/my-film design
# inspect review/design_*.jpg, then only after explicit approval:
python -m studio.cli --project projects/my-film approve design
python -m studio.cli --project projects/my-film boards
# inspect review/boards_*.jpg:
python -m studio.cli --project projects/my-film approve boards
python -m studio.cli --project projects/my-film motion --limit 1
# inspect an actual generated clip, then:
python -m studio.cli --project projects/my-film accept S001 path/to/approved.mp4
python -m studio.cli --project projects/my-film status
python -m studio.cli --project projects/my-film assemble
# optional, if the project contains an aligned SRT:
python -m studio.cli --project projects/my-film share
python -m studio.cli --project projects/my-film checkpoint
```

Use the same paths after reconnect. A checkpoint ZIP contains your project, input media referenced by the project, reviewed boards, draft/accepted clips and outputs; it stays local until you choose to download or share. Restore into an empty project:
```bash
python -m studio.cli --project projects/recovered restore checkpoint.zip
```

The agent may write any valid plan; the runner does not execute arbitrary shell commands from that plan. It validates model IDs, IDs and cut boundaries, image paths/checksums, review signatures and exact assembly frames. A changed visual plan invalidates review. Local FLUX uses at most two references per shot. SDXL uses a single reference; keep identity details concise and import composed boards for multi-character staging. One local runtime invokes one model stage at a time; no paid APIs. The GPU path is experimental; actual inference in this new generic interface is not yet verified. CPU tests exercise real image import, review gates, video import and FFmpeg assembly.
