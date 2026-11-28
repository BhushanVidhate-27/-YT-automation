"""GPU worker submitted as a private Kaggle script by kaggle_motion."""
import base64
import io
from pathlib import Path
import subprocess
import sys


def generate(jobs, portrait=False):
    print("Worker: installing pinned dependencies", flush=True)
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-q", "diffusers==0.35.2",
         "transformers>=4.48,<5", "accelerate>=1.2,<2", "sentencepiece", "imageio-ffmpeg"],
        check=True, timeout=900,
    )
    import torch
    from diffusers import LTXImageToVideoPipeline
    from diffusers.utils import export_to_video
    from PIL import Image

    if not torch.cuda.is_available():
        raise RuntimeError("Kaggle did not allocate a CUDA GPU")
    print("Worker: GPU", torch.cuda.get_device_name(0), flush=True)
    print("Worker: downloading/loading LTX-Video", flush=True)
    pipe = LTXImageToVideoPipeline.from_pretrained(
        "Lightricks/LTX-Video", torch_dtype=torch.float16,
    )
    pipe.enable_model_cpu_offload()
    if hasattr(pipe.vae, "enable_tiling"):
        pipe.vae.enable_tiling()
    print("Worker: model loaded", flush=True)
    for scene, encoded, prompt in jobs:
        print("Worker: generating scene", scene, flush=True)
        with Image.open(io.BytesIO(base64.b64decode(encoded))) as image:
            frames = pipe(
                image=image.convert("RGB"), prompt=prompt,
                negative_prompt="text, logos, flickering, warping, abrupt cuts",
                width=288 if portrait else 512, height=512 if portrait else 288, frame_rate=16, num_frames=81,
                num_inference_steps=24, guidance_scale=3.0,
                generator=torch.Generator(device="cpu").manual_seed(42 + scene),
            ).frames[0]
        export_to_video(frames, str(Path("/kaggle/working") / f"motion-{scene}.mp4"), fps=16)
        print("Worker: exported scene", scene, flush=True)
