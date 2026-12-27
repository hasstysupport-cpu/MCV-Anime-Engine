"""MCV Anime Engine: single-shot image-to-video educational demo."""
import math
import tempfile
import time
from pathlib import Path

import gradio as gr
import spaces
import torch
from PIL import ImageOps
from diffusers import WanImageToVideoPipeline, WanTransformer3DModel
from diffusers.utils import export_to_video
from torchao.quantization import Int8WeightOnlyConfig, Float8DynamicActivationFloat8WeightConfig, quantize_

BASE = 'Wan-AI/Wan2.2-I2V-A14B-Diffusers'
BF16_WEIGHTS = 'cbensimon/Wan2.2-I2V-A14B-bf16-Diffusers'
COMPILED = 'cbensimon/WanTransformer3DModel-sm120-cu130-raa'
LORA_REPO = 'Kijai/WanVideo_comfy'
LORA_FILE = 'Lightx2v/lightx2v_I2V_14B_480p_cfg_step_distill_rank128_bf16.safetensors'
FPS = 16
NEGATIVE = 'face morphing, changing hairstyle or costume, irregular eyes, deformed hands, inconsistent line art, duplicated limbs, jitter, temporal flicker, warped background, text, watermark, 3D render'


def load_engine():
    print('MCV | loading dual Wan A14B experts', flush=True)
    kw = dict(torch_dtype=torch.bfloat16, device_map='cuda')
    experts = {name: WanTransformer3DModel.from_pretrained(BF16_WEIGHTS, subfolder=name, **kw)
               for name in ('transformer', 'transformer_2')}
    engine = WanImageToVideoPipeline.from_pretrained(BASE, torch_dtype=torch.bfloat16, **experts).to('cuda')
    print('MCV | applying Lightning acceleration', flush=True)
    for name, component, strength in [('motion_high', 'transformer', 3.0), ('motion_low', 'transformer_2', 1.0)]:
        kwargs = {'load_into_transformer_2': True} if component == 'transformer_2' else {}
        engine.load_lora_weights(LORA_REPO, weight_name=LORA_FILE, adapter_name=name, **kwargs)
        engine.set_adapters([name], adapter_weights=[1.0])
        engine.fuse_lora(adapter_names=[name], lora_scale=strength, components=[component])
    engine.unload_lora_weights()
    print('MCV | FP8 experts, int8 encoder and AOT kernels', flush=True)
    quantize_(engine.text_encoder, Int8WeightOnlyConfig())
    for expert in (engine.transformer, engine.transformer_2):
        quantize_(expert, Float8DynamicActivationFloat8WeightConfig())
        spaces.aoti_load(module=expert, repo_id=COMPILED)
    print('MCV | engine initialized', flush=True)
    return engine


ENGINE = load_engine()


def frames_for(seconds):
    return 1 + 4 * max(2, min(20, math.ceil(float(seconds) * FPS / 4)))


def estimate(image, prompt, negative, seconds, seed, steps):
    # This is a maximum requested allocation, not a fake progress meter.
    return min(110, 15 + int(steps) * math.ceil(3 + 9 * frames_for(seconds) / 81))


@spaces.GPU(duration=estimate)
@torch.inference_mode()
def animate(image, prompt, negative, seconds, seed, steps):
    if image is None or not prompt.strip():
        raise gr.Error('Upload a reference image and describe one motion beat.')
    t0 = time.monotonic()
    image = ImageOps.fit(image.convert('RGB'), (832, 480), centering=(0.5, 0.5))
    count = frames_for(seconds)
    result = ENGINE(image=image, prompt=prompt, negative_prompt=negative, width=832, height=480,
                    num_frames=count, num_inference_steps=int(steps), guidance_scale=1.0,
                    guidance_scale_2=1.0, generator=torch.Generator('cuda').manual_seed(int(seed)))
    frames = result.frames[0]
    if len(frames) != count:
        raise gr.Error(f'Expected {count} frames; model returned {len(frames)}.')
    target = Path(tempfile.mkdtemp(prefix='mcv_')) / f'wan_{int(seed)}_{count}f.mp4'
    export_to_video(frames, str(target), fps=FPS)
    if not target.exists() or target.stat().st_size == 0:
        raise gr.Error('Video output could not be verified.')
    return str(target), f'{count} frames • {FPS} fps • {832}×{480} • seed {int(seed)} • {time.monotonic()-t0:.1f}s elapsed'


with gr.Blocks(title='MCV Anime Engine') as demo:
    gr.Markdown('''# MCV Anime Engine | 🎬 2D Motion Lab
    **Wan 2.2 A14B** · image-to-video · FP8 + Lightning · ZeroGPU

    Upload your own single cinematic keyframe, describe one concrete movement, and save the clip before moving to the next shot. Free quotas and queue availability are managed by Hugging Face. This demo includes no copyrighted story or film assets.''')
    with gr.Row():
        with gr.Column():
            image = gr.Image(type='pil', label='Reference frame / الكادر المرجعي')
            prompt = gr.Textbox(lines=4, label='Motion direction / حركة اللقطة', placeholder='Character blinks; subtle breathing; camera holds steady.')
            seconds = gr.Slider(0.5, 5.0, value=2.5, step=0.25, label='Duration in seconds')
            with gr.Accordion('Advanced controls', open=False):
                negative = gr.Textbox(value=NEGATIVE, lines=3, label='Negative prompt')
                seed = gr.Number(value=42, precision=0, minimum=0, maximum=2147483647, label='Seed')
                steps = gr.Slider(4, 8, value=6, step=1, label='Diffusion steps')
            start = gr.Button('Animate shot / حرّك اللقطة', variant='primary')
        with gr.Column():
            output = gr.Video(label='Generated motion')
            status = gr.Textbox(label='Observed result', interactive=False)
    start.click(animate, [image, prompt, negative, seconds, seed, steps], [output, status], concurrency_limit=1)
    gr.Markdown('Model sources: [Wan-AI](https://huggingface.co/Wan-AI/Wan2.2-I2V-A14B-Diffusers), [Lightning LoRA](https://huggingface.co/Kijai/WanVideo_comfy), [HF AOT kernels](https://huggingface.co/cbensimon/WanTransformer3DModel-sm120-cu130-raa). Configuration tested upstream in [the HF Wan demo](https://huggingface.co/spaces/zerogpu-aoti/wan2-2-fp8da-aoti-faster). Project: [MCV GitHub](https://github.com/hasstysupport-cpu/MCV-Anime-Engine).')

if __name__ == '__main__':
    demo.queue(default_concurrency_limit=1, max_size=10).launch()
