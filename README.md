# MCV Anime Engine

Local text-to-video anime generation with LTX-Video 0.9.5. The model is downloaded from its official [Hugging Face repository](https://huggingface.co/Lightricks/LTX-Video-0.9.5) and uses local CUDA, not a paid model API. Review the model license before use.

## Colab (interactive)
[Open the notebook](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/Colab.ipynb), select GPU (T4), and use **Run all**. Change PROMPT in the first code cell if desired. The first test is 384x256, 25 frames at 16 FPS (~1.56 seconds). The default output is a verified MP4; save it before disconnecting. The first run downloads ~26 GB of model weights; keep at least 35 GB of cache disk available. Runtime GPU availability is not guaranteed.

The setup preserves the host CUDA PyTorch installation, uses a reusable isolated environment, and avoids the Colab ensurepip error. T5 is loaded on GPU separately from the video transformer and released before the video stage. On T4, use FP16; BF16 is selected only on supported GPUs. For video-stage OOM, decrease dimensions/frames or set LOW_VRAM=1. This design is intended for T4, but actual GPU inference must be tested on an available CUDA machine.

## Local CUDA machine
Install a CUDA-enabled PyTorch build appropriate for your machine, FFmpeg/FFprobe, and Python 3.10–3.13 with pip. From the repo:
```sh
python setup_runtime.py --env .venv
.venv/bin/python engine.py doctor
.venv/bin/python engine.py generate --prompt "A lantern flickers in a dark corridor" --output outputs/scene.mp4 --width 384 --height 256 --frames 25
```
Resolution must be divisible by 32; frame counts must be 8n+1. Outputs are written atomically only after FFprobe confirms frame count, dimensions and FPS. Run again with a different output name to keep each clip. Put your own music or effects in post-production; this engine generates silent clips.

## Telegram (optional, only on permitted local/hosted runtime)
Set TELEGRAM_BOT_TOKEN and TELEGRAM_OWNER_ID privately as environment variables; never paste them into GitHub or notebook cells. Use `.venv/bin/python bot.py`. Only the configured owner can request generation in a private chat. No automatic reconnections or remote-control service is installed. Review your provider's terms (see [Colab limitations](https://research.google.com/colaboratory/faq.html#usage-limits)).

## Tests
```sh
python -m unittest discover -s tests -v
```
CPU tests exercise validation, configuration, notebook syntax, atomic output, and FFprobe checks. They do not download weights or verify GPU image quality.

### Live progress
The notebook displays a live Arabic status card for Git, dependency installation, CUDA checks, model downloads and rendering. The model download bar counts bytes of **completed, size-verified files** in the official Hugging Face snapshot (including cached files); partial-file progress and download speed appear in the live log when the downloader provides them. The rendering bar reports actual diffusion steps. Steps without a measurable total display an elapsed timer and a live log, not an invented percentage.

## KHAWF EP01 — full dialogue production
[Open Film.ipynb](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/Film.ipynb). This separate notebook uses the original checksum-verified artwork pack and the new lossless 17-voice recording. The new timeline is 1378.72275 seconds (33089 frames at 24 fps), not the previous 26:48 narration. Choose GPU and Run all, The input archives are public on the separate film-assets-ep01 branch, specifically authorized by the project owner. The notebook downloads and verifies them directly from GitHub without Drive or sign-in. Optional BACKUP_DIR can point to a persistent folder; local checkpoints otherwise disappear when the runtime is deleted. The 12-scene film uses actual image-to-video LTX clips, not pan-and-zoom stills. New board references are selected from the project where appropriate; artistic consistency still requires inspection. The original S01 captions are not reused, and the previous clean S02 raw footage is retimed. Preview and boards modes allow review before the full run. Full-generation GPU validation remains pending. Use the saved checkpoint directory to resume.

### Public EP01 asset archives (GitHub only)
[Asset manifest](https://github.com/hasstysupport-cpu/MCV-Anime-Engine/blob/film-assets-ep01/manifest.json): source artwork and prior clean shots, exact aligned master audio/captions, and the original 244 separate WAV lines, 12 scenes and master. The engine downloads only source and aligned audio for normal rendering (~218 MB). The raw recording archive is optional for editing/re-recording:

```sh
python github_assets.py recordings --output KHAWF_EP1_all.zip
python github_assets.py project --output MCV_Khof_Resume_V2.zip
python github_assets.py audio --output MCV_Khof_EP01_Aligned_Audio.zip
```
The downloader checks each Git blob and final SHA256 and reuses validated parts after interruptions. Use a shallow single-branch clone of main to avoid fetching media unnecessarily.

### Film V5.1 recovery
Run all in the current GPU runtime. The asset cell checks for the current main branch automatically, verifies the archives before GPU dependencies, and resumes valid parts with bounded backoff after 503/429 responses. If an asset cell fails, rendering and downloading are blocked. Incomplete board/clip checkpoint pairs are preserved under `progress_dialogue/recovery` and regenerated; the prior verified film sources are unchanged. Reference-conditioned and prompt-only image passes load separately to avoid shared offload hooks. The final audio stream, frame count and output duration are verified before marking the draft available.

### Film V5.2 — low-RAM transition recovery
If Colab reports SIGKILL (9) after the board stage, keep the same runtime and
rerun the project update/assets cell, then the production cell. The supervisor
now launches drawing and motion in separate processes so system RAM and CUDA
allocations are reclaimed at process exit; the motion controller never imports
PyTorch. The new notebook performs its CUDA check in a short-lived process too.
Hugging Face transfers use normal HTTP instead of parallel Xet buffering.
Verified images and clips are reused, and available system RAM is logged
before and after each stage. SIGKILL may also be caused by runtime limits;
this change is tested on CPU, not yet confirmed by a full T4 render.

### Two-notebook workflow (board handoff)
1. [Boards.ipynb](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/Boards.ipynb): choose GPU and Run all. Draws/reuses 152 unique input boards for 172 motion shots; the other 13 shots use the original verified footage. No ComfyUI installation or LTX weights are needed. A checksum-verified ZIP of images and their metadata is automatically uploaded to GoFile using its [official upload API](https://gofile.io/api). The ZIP stays local if upload fails; rerun only the upload cell. Keep a local copy because free GoFile storage is temporary.
2. [Motion.ipynb](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/Motion.ipynb): choose GPU, Run all, and select that ZIP. A GoFile free share page is not a direct file endpoint: download the ZIP through the page, then upload it when prompted. Alternatively provide an existing local file path or an authorized direct ZIP URL. All checksums, original stills, and the exact film plan are verified before loading motion weights. No SDXL board generation is invoked. LTX animates the boards, preserves verified clips, and composes dialogue/captions from GitHub.
3. Existing source/audio packs are downloaded from GitHub in each new runtime and reused if already present. If the same live runtime is available, keep it to preserve earlier drawings and clips. The GoFile upload sends only the boards and metadata, not account tokens or audio. Public upload should be used only for images authorized for sharing. A 300-file round-trip on the exact 12-scene timeline used synthetic test boards (not final art); GPU generation and live upload of the finished boards remain to be tested in Colab.

### Actual S01 opening test
[Opening.ipynb](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/Opening.ipynb) is preconfigured for the first scene ONLY (12 shots, 2215 frames, 92.2917 seconds). It downloads a 15 MB subset of the actual user-approved GoFile storyboard archive from the immutable GitHub assets commit, validates all 24 image/metadata files and the scene plan, then launches only LTX motion. No manual ZIP upload and no new drawing. It exports S01_dialogue_opening.mp4 with the matching dialogue and captions. The published subset was downloaded again and matched byte-for-byte. GPU rendering itself must still run in the user's GPU runtime. The full archive is retained on the separate assets branch for later continuation, not downloaded by this test.

## S01 V2: إنتاج مشهد واحد بالكامل
[فتح OpeningV2 في Colab](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/OpeningV2.ipynb).
GPU T4، ثم Run all. يرسم 15 كادر جديد من المراجع ويثبت حدود اللقطات على تسجيل الحوار، ثم ينهي عملية الرسم قبل تشغيل LTX 2B. يحافظ على كاش منفصل `progress_opening_v2` ولا يغير نسخة Opening الأولى. يمكن اختيار `STOP_AFTER_BOARDS=True` لمراجعة الصور أولاً. بعد اكتمال المشهد، يكون الملف `S01_V2_92s.mp4` (2215 إطارًا، 92.2917 ثانية). الدقة الأصلية للتحريك 576×320، والعرض 1152×640 بتكبير Lanczos وكابتشن جديد؛ لا ندّعي دقة توليد أصلية عالية أو lip-sync صوتيًا. ناتج التحريك يحتاج فحصًا بصريًا قبل اعتماد بقية الفيلم. اختبارات CPU لا تعني أن GPU قد نفذ.

## OpenField local — Cast / Scene on T4
[OpenField notebook](https://colab.research.google.com/github/hasstysupport-cpu/MCV-Anime-Engine/blob/main/OpenField.ipynb).
The full wexloops/OpenField studio documents a 24 GB VRAM video requirement and a 72 GB core download; we instead vendor the lightweight MIT asset registry from VedSoni-dev/openfield (see vendor/openfield/UPSTREAM.md), run real `@element` resolution and immutable reference locking, and bind the actual images to local Animagine XL 4.0 using Apache-2.0 h94/IP-Adapter Plus (pinned revision). Multi-character masks put the two characters in planned areas; not a guarantee of likeness or spatial accuracy. Shot-level LTX 2B is the previously runnable local motion engine. No commercial API calls or paid generation. S01 only: seven named elements, fifteen full-canvas frames, 2215 video frames. Run all for boards; inspect before setting ANIMATE_APPROVED=True on the motion cell. Native motion 576×320, enlarged display 1152×640. No audio-conditioned lip sync. The original V1/V2 remain intact.
