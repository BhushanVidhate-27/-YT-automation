"""GPU worker submitted as a private Kaggle script by kaggle_motion."""
import base64
import io
from pathlib import Path
import subprocess
import sys
import os
import tempfile
import urllib.request
import venv


def generate(jobs, portrait=False):
    # Keep Kaggle's CUDA-enabled torch, but never modify its system Python.
    if os.environ.get("MOTION_ISOLATED_ENV") != "1":
        print("Worker: base Python", sys.version.split()[0], flush=True)
        import torch
        if not torch.cuda.is_available():
            raise RuntimeError("Kaggle did not allocate a CUDA GPU")
        print("Worker: GPU", torch.cuda.get_device_name(0), flush=True)
        for url, label in (("https://pypi.org/simple/diffusers/", "PyPI"),
                           ("https://huggingface.co/api/models/Lightricks/LTX-Video", "Hugging Face")):
            try:
                with urllib.request.urlopen(url, timeout=25) as response:
                    print("Worker: network", label, response.status, flush=True)
            except Exception as exc:
                raise RuntimeError("Worker: cannot reach " + label + "; verify Kaggle internet access: " + str(exc)[:300]) from None
        with tempfile.TemporaryDirectory(prefix="ltx-env-") as directory:
            envdir = Path(directory) / "venv"
            print("Worker: creating isolated venv with system CUDA packages", flush=True)
            venv.EnvBuilder(system_site_packages=True, with_pip=False).create(envdir)
            python = str(envdir / "bin" / "python")
            print("Worker: installing pinned dependencies", flush=True)
            command = [sys.executable, "-m", "pip", "--python", python, "install", "--disable-pip-version-check",
                       "--retries", "2", "--timeout", "30", "--only-binary=:all:",
                       "diffusers==0.35.2", "transformers>=4.48,<5", "accelerate>=1.2,<2",
                       "sentencepiece>=0.2.1", "imageio-ffmpeg"]
            result = subprocess.run(command, capture_output=True, text=True, timeout=900)
            if result.returncode:
                print("Worker: pip stdout tail:\n" + result.stdout[-5000:], flush=True)
                print("Worker: pip stderr tail:\n" + result.stderr[-9000:], flush=True)
                raise RuntimeError("Worker: isolated pip installation failed with exit " + str(result.returncode))
            print("Worker: dependencies installed", flush=True)
            env = dict(os.environ, MOTION_ISOLATED_ENV="1")
            subprocess.run([python, str(Path(__file__).resolve())], check=True, env=env)
        return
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
