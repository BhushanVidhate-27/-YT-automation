"""Private Kaggle image inference worker. No API keys or external billing."""
import base64
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.request
import venv

MODELS={"klein":"black-forest-labs/FLUX.2-klein-4B","zimage":"Tongyi-MAI/Z-Image-Turbo"}

def generate(jobs, model, width, height):
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("Kaggle did not allocate a CUDA GPU")
    print("GPU:",torch.cuda.get_device_name(0),"VRAM GiB",round(torch.cuda.get_device_properties(0).total_memory/2**30,1),flush=True)
    if os.environ.get("IMAGE_ISOLATED_ENV")!="1":
        for url in ("https://pypi.org/simple/diffusers/","https://huggingface.co/api/models/"+MODELS[model]):
            try:
                with urllib.request.urlopen(url,timeout=25) as response:
                    print("Network probe:",response.status,flush=True)
            except Exception as exc:
                raise RuntimeError("Kaggle model/dependency network unavailable: "+type(exc).__name__) from None
        with tempfile.TemporaryDirectory(prefix="image-env-") as tmp:
            directory=Path(tmp)/"venv"
            # Kaggle Python 3.13 may lack working ensurepip. Use base pip to install into the isolated interpreter.
            venv.EnvBuilder(system_site_packages=True,with_pip=False).create(directory)
            python=str(directory/"bin"/"python")
            result=subprocess.run([sys.executable,"-m","pip","--python",python,"install","--disable-pip-version-check","--only-binary=:all:","--retries","2","--timeout","30","diffusers>=0.37,<1","transformers>=4.57,<5","accelerate>=1.2,<2","sentencepiece>=0.2.1","protobuf"],capture_output=True,text=True,timeout=900)
            if result.returncode:
                print(result.stderr[-5000:],flush=True)
                raise RuntimeError("Kaggle image dependency installation failed")
            subprocess.run([python,str(Path(__file__).resolve())],check=True,env=dict(os.environ,IMAGE_ISOLATED_ENV="1"))
        return
    from PIL import Image
    dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    if model=="klein":
        from diffusers import Flux2KleinPipeline
        cls=Flux2KleinPipeline
    elif model=="zimage":
        from diffusers import ZImagePipeline
        cls=ZImagePipeline
    else:
        raise ValueError("Unknown image model")
    start=time.monotonic()
    pipe=cls.from_pretrained(MODELS[model],torch_dtype=dtype)
    pipe.enable_model_cpu_offload()
    if hasattr(pipe.vae,"enable_tiling"):pipe.vae.enable_tiling()
    print("Model loaded in",round(time.monotonic()-start,2),"seconds; dtype",dtype,flush=True)
    output=Path("/kaggle/working")
    results=[]
    for job in jobs:
        start=time.monotonic()
        torch.cuda.reset_peak_memory_stats()
        refs=[]
        for raw in job.get("refs",[]):
            with Image.open(io.BytesIO(base64.b64decode(raw))) as image:
                im=image.convert("RGB")
                im.thumbnail((768,768))
                refs.append(im)
        if refs and model!="klein":
            raise ValueError("Reference images cannot be ignored")
        options={"prompt":job["prompt"],"width":width,"height":height,"num_inference_steps":4 if model=="klein" else 9,"guidance_scale":1.0 if model=="klein" else 0.0,"generator":torch.Generator("cpu").manual_seed(job["seed"])}
        if refs:options["image"]=refs
        with torch.inference_mode():
            image=pipe(**options).images[0].convert("RGB")
        if image.size!=(width,height):raise RuntimeError("Unexpected image dimensions")
        name=job["id"]+".png"
        image.save(output/name)
        row={"id":job["id"],"file":name,"seconds":round(time.monotonic()-start,2),"peak_gib":round(torch.cuda.max_memory_allocated()/2**30,2),"width":width,"height":height,"model":MODELS[model]}
        results.append(row)
        print("Generated",json.dumps(row),flush=True)
        (output/"image-results.json").write_text(json.dumps(results,indent=2))
    print("Kaggle image batch completed",len(results),flush=True)
