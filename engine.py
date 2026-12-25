"""Local LTX anime generation. No paid inference API."""
import argparse
import gc
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

MODEL_ID = "Lightricks/LTX-Video-0.9.5"
NEGATIVE = "worst quality, inconsistent motion, blurry, jittery, distorted, watermark, text"


def validate(prompt, width, height, frames, steps, fps, seed):
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("Enter a non-empty English scene prompt.")
    if width < 256 or height < 256 or width > 768 or height > 768 or width % 32 or height % 32:
        raise ValueError("Dimensions must be multiples of 32 between 256 and 768.")
    if not 9 <= frames <= 97 or (frames - 1) % 8:
        raise ValueError("Frames must be 8n+1, between 9 and 97.")
    if not 1 <= steps <= 60 or not 1 <= fps <= 60:
        raise ValueError("Invalid steps or frame rate.")
    if not 0 <= seed < 2**63:
        raise ValueError("Seed must be nonnegative and below 2**63.")


def doctor():
    import torch
    import psutil
    import diffusers
    import transformers
    from diffusers import LTXPipeline
    from transformers import T5EncoderModel
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise RuntimeError("Install ffmpeg and ffprobe before generating.")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU required. Select T4 GPU in Colab or use your own CUDA machine.")
    props = torch.cuda.get_device_properties(0)
    result = dict(gpu=props.name, vram_gib=round(props.total_memory / 2**30, 2),
                  ram_available_gib=round(psutil.virtual_memory().available / 2**30, 2),
                  disk_free_gib=round(shutil.disk_usage(Path.home()).free / 2**30, 2),
                  torch=torch.__version__, diffusers=diffusers.__version__,
                  transformers=transformers.__version__)
    print(json.dumps(result, indent=2), flush=True)
    return result


def cleanup(torch):
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def verify_video(path, width, height, frames, fps):
    result = subprocess.check_output([
        "ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,nb_read_frames,r_frame_rate",
        "-of", "json", str(path)], text=True)
    stream = json.loads(result)["streams"][0]
    if (stream["width"], stream["height"], int(stream["nb_read_frames"])) != (width, height, frames):
        raise RuntimeError(f"Unexpected video dimensions or frame count: {stream}")
    num, den = map(int, stream["r_frame_rate"].split("/"))
    if num != fps * den:
        raise RuntimeError(f"Unexpected frame rate: {stream['r_frame_rate']}")
    return stream


class Engine:
    def __init__(self, model_id=None):
        # Dependencies are imported only at runtime; validation/tests can run on CPU.
        import torch
        self.torch = torch
        self.model_id = model_id or os.getenv("MODEL_ID", MODEL_ID)
        doctor()

    def _encode(self, prompt):
        """Load T5 without the video model, then release it before rendering."""
        from transformers import T5EncoderModel, T5Tokenizer
        torch = self.torch
        dtype = torch.bfloat16 if torch.cuda.get_device_capability(0)[0] >= 8 else torch.float16
        tokenizer = T5Tokenizer.from_pretrained(self.model_id, subfolder="tokenizer")
        print("MCV_STATUS تحميل مشفّر النص T5 على GPU", flush=True)
        encoder = None
        try:
            encoder = T5EncoderModel.from_pretrained(
                self.model_id, subfolder="text_encoder", dtype=dtype,
                low_cpu_mem_usage=True, device_map={"": 0},
                use_safetensors=True).eval()
            print("MCV_STATUS تحويل الوصف إلى تمثيل رقمي", flush=True)
            tokens = tokenizer([prompt, NEGATIVE], padding="max_length", max_length=128,
                               truncation=True, return_tensors="pt")
            mask = tokens.attention_mask.bool().cpu()
            # The pinned Diffusers LTX pipeline encodes padded IDs and passes masks to DiT.
            with torch.inference_mode():
                embeds = encoder(tokens.input_ids.to("cuda:0"))[0].to(device="cpu", dtype=dtype)
            if not torch.isfinite(embeds).all():
                raise RuntimeError("Text encoder produced non-finite embeddings on this GPU.")
            return dict(prompt_embeds=embeds[:1], negative_prompt_embeds=embeds[1:],
                        prompt_attention_mask=mask[:1], negative_prompt_attention_mask=mask[1:])
        finally:
            del encoder
            cleanup(torch)

    def _render(self, args, width, height, frames, steps, fps, seed):
        from diffusers import (LTXPipeline, LTXVideoTransformer3DModel,
                               AutoencoderKLLTXVideo, FlowMatchEulerDiscreteScheduler)
        torch = self.torch
        dtype = torch.bfloat16 if torch.cuda.get_device_capability(0)[0] >= 8 else torch.float16
        pipe = transformer = vae = None
        print("MCV_STATUS تحميل موديل الفيديو بعد تحرير T5", flush=True)
        try:
            transformer = LTXVideoTransformer3DModel.from_pretrained(
                self.model_id, subfolder="transformer", torch_dtype=dtype,
                low_cpu_mem_usage=True, use_safetensors=True)
            vae = AutoencoderKLLTXVideo.from_pretrained(
                self.model_id, subfolder="vae", torch_dtype=dtype,
                low_cpu_mem_usage=True, use_safetensors=True)
            scheduler = FlowMatchEulerDiscreteScheduler.from_pretrained(
                self.model_id, subfolder="scheduler")
            pipe = LTXPipeline(scheduler=scheduler, vae=vae, text_encoder=None,
                               tokenizer=None, transformer=transformer)
            if os.getenv("LOW_VRAM", "0") == "1":
                pipe.enable_sequential_cpu_offload()
            else:
                pipe.enable_model_cpu_offload()
            pipe.vae.enable_tiling()
            pipe.set_progress_bar_config(disable=False)
            # Inputs are precomputed; move them explicitly because encode_prompt
            # does not move caller-supplied tensors in Diffusers 0.36.
            args = {k: v.to("cuda:0") for k, v in args.items()}
            print("MCV_STATUS توليد حركة الفيديو", flush=True)
            def step_done(pipeline, step_index, timestep, callback_kwargs):
                completed = step_index + 1
                print("MCV_PROGRESS " + json.dumps({
                    "done": completed, "total": steps,
                    "detail": f"{completed}/{steps} diffusion steps"
                }), flush=True)
                if completed == steps:
                    print("MCV_STATUS فك ترميز الإطارات", flush=True)
                return callback_kwargs
            with torch.inference_mode():
                return pipe(**args, width=width, height=height, num_frames=frames,
                            frame_rate=fps, num_inference_steps=steps, guidance_scale=3.0,
                            generator=torch.Generator(device="cpu").manual_seed(seed),
                            callback_on_step_end=step_done).frames[0]
        finally:
            del pipe, transformer, vae
            cleanup(torch)

    def generate(self, prompt, output, seed=42, *, width=512, height=320,
                 frames=49, steps=25, fps=16):
        validate(prompt, width, height, frames, steps, fps, seed)
        from diffusers.utils import export_to_video
        output = Path(output).expanduser().resolve()
        if output.suffix.lower() != ".mp4":
            raise ValueError("Output must end in .mp4.")
        output.parent.mkdir(parents=True, exist_ok=True)
        temp = None
        torch = self.torch
        try:
            args = self._encode("Hand-drawn 2D anime, cinematic composition, " + prompt.strip())
            video = self._render(args, width, height, frames, steps, fps, seed)
            print("MCV_STATUS تصدير الفيديو والتحقق من MP4", flush=True)
            with tempfile.NamedTemporaryFile(dir=output.parent, suffix=".mp4", delete=False) as f:
                temp = Path(f.name)
            # Explicit macro block size avoids silently resizing to another resolution.
            export_to_video(video, str(temp), fps=fps, macro_block_size=1)
            verify_video(temp, width, height, frames, fps)
            os.replace(temp, output)
            print(f"VERIFIED VIDEO: {output} ({frames} frames at {fps} fps)", flush=True)
            return str(output)
        except torch.cuda.OutOfMemoryError as exc:
            raise RuntimeError("GPU memory exhausted. Retry with 384x256, 25 frames or LOW_VRAM=1.") from exc
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)
            cleanup(torch)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="Check dependencies and CUDA without downloading models")
    gen = sub.add_parser("generate")
    gen.add_argument("--prompt", required=True)
    gen.add_argument("--output", default="outputs/anime.mp4")
    for key, val in dict(seed=42, width=512, height=320, frames=49, steps=25, fps=16).items():
        gen.add_argument("--" + key, type=int, default=val)
    args = vars(parser.parse_args(argv))
    if args.pop("command") == "doctor":
        doctor()
    else:
        validate(args["prompt"], args["width"], args["height"], args["frames"],
                 args["steps"], args["fps"], args["seed"])
        Engine().generate(**args)


if __name__ == "__main__":
    main()
