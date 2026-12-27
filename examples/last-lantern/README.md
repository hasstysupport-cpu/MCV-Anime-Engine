# The Last Lantern · CPU starter

A small original 2.5-second educational import/assembly demonstration: one 60-frame shot at 24 fps, with an AI-generated original character reference, room reference and storyboard, a locally animated lantern and distant beacon, one synthetic English dialogue test line, and timed captions. **This is not neural image-to-video and contains no lip sync.** It verifies the real MCV review, clip acceptance, audio/caption export and recovery workflow without a GPU.

From the repository root:

```bash
python -m studio.starter --project projects/last-lantern-test
```

This creates a **new empty** project from the canonical `examples/studio/project.json` and the bundled original assets. The starter only approves the explicitly shipped and visually reviewed test content, not any user-generated footage. Existing project directories are not overwritten. Outputs are in `exports/final.mp4` (selectable SRT), `exports/share.mp4` (burned captions), and `checkpoint.zip`. To restore in another runtime:

```bash
python -m studio.cli --project projects/last-lantern-restored restore projects/last-lantern-test/checkpoint.zip
python -m studio.cli --project projects/last-lantern-restored status
```

The AI-generated reference assets are original to this example and provided for educational reuse. The synthetic voice WAV is generated from the original line "What was that light?" using FFmpeg/libflite RMS voice; it is a technical dialogue fixture, not a professional voice actor. No music or third-party story assets. Captions cover the measured voice activity (0.372–1.529 s) with a small reading margin. For a real film, supply authorized voice recordings and manually review lip sync/timing.

The starter is designed for normal FFmpeg with libass and libx264, Python 3, and Pillow. The companion Colab notebook uses no GPU by default. More elaborate generative motion requires a separate compatible-GPU test in Studio.
