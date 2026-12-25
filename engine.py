import os
import torch
from diffusers import LTXPipeline
from diffusers.utils import export_to_video

class Engine:
    def __init__(self):
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA GPU required")
        self.pipe = LTXPipeline.from_pretrained(
            os.getenv("MODEL_ID", "Lightricks/LTX-Video-0.9.5"),
            torch_dtype=torch.float16, low_cpu_mem_usage=True)
        if os.getenv("LOW_VRAM") == "1":
            self.pipe.enable_sequential_cpu_offload()
        else:
            self.pipe.enable_model_cpu_offload()
        self.pipe.vae.enable_tiling()

    @torch.inference_mode()
    def generate(self, prompt, output, seed=42):
        frames = self.pipe(
            prompt="Hand-drawn 2D anime, cinematic composition, " + prompt,
            negative_prompt="blurry, distorted, watermark, text",
            width=512, height=320, num_frames=49,
            num_inference_steps=25, guidance_scale=3.0,
            generator=torch.Generator(device="cpu").manual_seed(seed)
        ).frames[0]
        export_to_video(frames, output, fps=16)
        return output
