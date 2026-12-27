# Work with MCV Anime Engine

Read [MCP connection](docs/MCP.md), [style library](docs/STYLES.md), [the MCV production skill](skills/mcv-film-studio/SKILL.md) and [the studio guide](docs/STUDIO.md) before changing a film. This project is a reusable, declarative 2D film pipeline, not one fixed story. Do not assume the example cast or story is the user's.

- Treat `project.json` as data. An agent decides the cast, style, scene design, prompts, shot timing, seed, and a supported backend after measuring resources. Never evaluate arbitrary code from a project file.
- Start with `python -m studio.cli --project <directory> preflight`. List models with `catalog`. Only install required compatible, pinned backends. Leave unrelated engines and previous project files untouched.
- Always keep proposals separate from approved references and footage. Require actual visual review before calling `approve` or `accept`. Start with one short shot and do not run a large batch until the user approves the style and GPU/cost scope.
- Do not bypass GPU quotas, CAPTCHA, or provider rules. Never put secrets, model weights, private assets or recordings into public commits. Do not automatically upload or publish.
- Report only measured facts. Save checkpoints locally after every stage. Use the existing download checks and Python tests, and test the actual user entry point when possible.
- Keep the general-purpose notebook entry points compatible. Prior production-specific notebooks are archived and must not be imported by main. The local Qwen planner is optional; MCP host permissions must be explicit. Hosted A14B is a manual authorized handoff unless a verified supported integration is added; no claimed autonomous agent or external API unless actually configured and tested.
