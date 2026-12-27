# Connect an AI Agent · Model Context Protocol

MCV provides a **real local stdio MCP server**, built with the [official Python MCP SDK](https://github.com/modelcontextprotocol/python-sdk). It exposes style and model discovery, project authoring, resource preflight, pinned-runtime installation, optional local screenplay drafting, boards, animation, human approval, verified exports, burned-caption phone preview and checkpoint recovery. This is a local agent integration, not a public unprotected GPU endpoint.

## Install

```bash
git clone --depth 1 --single-branch --branch main https://github.com/hasstysupport-cpu/MCV-Anime-Engine.git
cd MCV-Anime-Engine
python -m venv .venv-mcp
.venv-mcp/bin/pip install -r requirements-mcp.txt
```

For GPU work use a compatible CUDA Python environment (as in Colab), FFmpeg, and the pinned `studio.install` profiles. The MCP server itself does not need GPU or model weights to list tools, author plans or export a screenplay.

## Connect

Configure any MCP-compatible agent host that supports **local stdio**. Adapt [example config](../examples/mcp_config.example.json) to the actual absolute paths, then start the host. Keep the default model-download and GPU permission switches at zero until the project owner authorizes the compute. No key or paid inference provider is required by this server.

Tools include `list_styles`, `list_models`, `write_plan`, `read_project`, `preflight`, `install_runtime`, `draft_story`, `run_stage`, `approve_stage`, `accept_clip` and `restore_checkpoint`.

The agent should read [AGENTS.md](../AGENTS.md), [MCV Skill](../skills/mcv-film-studio/SKILL.md) and [project schema](../examples/studio/project.schema.json), plan an original/authorized film, then call tools one at a time. Approval must refer to actual human-reviewed footage, not a file's existence.

## Google Colab

Use [Studio.ipynb](../Studio.ipynb) for the interactive Colab workflow. The Agent workspace accepts the same JSON plan that MCP writes. If your agent host runs in the **same authorized Colab runtime** and supports stdio, point its executable/cwd to that Colab checkout and use a writable project folder there. An MCP client on another machine cannot normally address a Colab subprocess directly; use the JSON/ZIP handoff or a legitimate connected environment. No tunnels, hidden server exposure, quota circumvention or account rotation. This is not a claim of a native ChatGPT integration or official affiliation.

## Permissions

- `MCV_PROJECTS_ROOT` is the explicit workspace. Project IDs are restricted, relative asset paths stay within the project, and arbitrary shell commands are not accepted.
- `MCV_RUNTIME_ROOT` is the local runtime/model cache.
- `MCV_ALLOW_LOCAL_MODELS=1` enables explicitly authorized local model installs and inference. GPU calls additionally require `MCV_ALLOW_GPU=1`.
- The tool does not spend money, publish, or upload project assets. Logs and checkpoints remain local. Do not run as a privileged user or expose publicly.
- The optional Qwen pilot produces an **unreviewed** draft, not a guaranteed valid full-film script. Correct any invalid JSON before applying. An existing ChatGPT/Codex/other agent can author the project directly without downloading a planning model.

## Validation

The MCP test opens a genuine stdio session, initializes the protocol, lists the tools, calls style discovery, writes a sample plan, runs resource preflight and exports a screenplay, and verifies forbidden paths/GPU calls are rejected without authorization. CPU tests do not certify GPU generation.
