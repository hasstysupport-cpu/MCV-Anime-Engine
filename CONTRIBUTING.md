# Contributing to MCV Anime Engine

- Explain the problem and identify the notebook revision before changing it.
- Keep public generic notebook root paths stable; keep story data and production-specific code out of main; add new helpers in `tools/`, hosted runtime source in `deployments/`, guides in `docs/` and tests in `tests/`.
- Use original or authorized sample assets. Do not commit model weights, private recordings, private prompts, secrets or generated media without permission. Read [MIT](LICENSE) and [third-party notices](THIRD_PARTY_NOTICES.md). Review upstream licenses separately; this project does not claim to grant licenses to third-party assets or weights.
- CPU preflight (Python, FFmpeg/FFprobe, and optional Node.js for the standalone registry):
  ```bash
  python -m pip install -r requirements-test.txt
  python -m unittest discover -s tests -v
  ```
- For GPU changes, report actual GPU, VRAM and RAM, disk space, model revision, seed, precision, native frames/FPS, elapsed time, and errors. Do not claim GPU validation based on CPU tests.
- Use a small pilot before full episodes. Save intermediate outputs and test recovery. Never add code to evade provider quotas or verification.
