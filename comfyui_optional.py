"""Optional self-hosted ComfyUI generative provider (SDXL/FLUX/etc).

Requires a separately running GPU-backed ComfyUI API and an API-format JSON
workflow; never launched on standard CPU-only GitHub Actions runners.
Supports image output from SaveImage nodes. Video pipelines can use the
same queue workflow API, but automatic video-clip integration is not shipped.
"""
import copy
import io
import json
import os
import time
from pathlib import Path

import requests
from PIL import Image
import production_standards as standards


def inject_prompt(workflow,prompt,seed):
    """Replace explicit placeholders inside caller-supplied API-format workflow."""
    text=json.dumps(workflow)
    if "__DOCUMENTARY_PROMPT__" not in text:
        raise ValueError("ComfyUI workflow has no __DOCUMENTARY_PROMPT__ placeholder")
    return json.loads(text.replace("__DOCUMENTARY_PROMPT__",prompt.replace("\\","\\\\")
                           .replace('"','\\"').replace("\n"," "))
                      .replace("__DOCUMENTARY_SEED__",str(int(seed))))


def generate_image(prompt,index,destination):
    # Same style contract used by Cloudflare, independent of the provider.
    if standards.STYLE_BLOCK not in prompt:
        prompt=standards.STYLE_BLOCK+" "+prompt
    base=os.getenv("COMFYUI_URL","").rstrip("/")
    preset=os.getenv("COMFYUI_WORKFLOW_JSON","")
    if not base or not preset:
        raise RuntimeError("ComfyUI requires COMFYUI_URL and COMFYUI_WORKFLOW_JSON")
    if not base.startswith("https://") and not base.startswith("http://127.0.0.1:"):
        raise RuntimeError("Use a secured HTTPS ComfyUI server or localhost")
    workflow=json.loads(Path(preset).read_text(encoding="utf-8"))
    payload={"prompt":inject_prompt(workflow,prompt,index*16587+1337)}
    headers={}
    if os.getenv("COMFYUI_API_TOKEN"):
        headers["Authorization"]="Bearer "+os.environ["COMFYUI_API_TOKEN"]
    response=requests.post(base+"/prompt",json=payload,headers=headers,timeout=30)
    response.raise_for_status()
    prompt_id=response.json().get("prompt_id")
    if not prompt_id:raise RuntimeError("ComfyUI did not enqueue the workflow")
    deadline=time.monotonic()+int(os.getenv("COMFYUI_TIMEOUT_SECONDS","300"))
    while time.monotonic()<deadline:
        reply=requests.get(base+"/history/"+prompt_id,headers=headers,timeout=25)
        reply.raise_for_status()
        item=reply.json().get(prompt_id,{})
        outputs=item.get("outputs",{})
        for node in outputs.values():
            for entry in node.get("images",[]):
                q={"filename":entry["filename"],
                   "subfolder":entry.get("subfolder",""),
                   "type":entry.get("type","output")}
                result=requests.get(base+"/view",params=q,headers=headers,timeout=45)
                result.raise_for_status()
                if len(result.content)>18*1024*1024:raise ValueError("ComfyUI image too large")
                with Image.open(io.BytesIO(result.content)) as im:
                    if min(im.size)<256:raise ValueError("ComfyUI image too small")
                    Path(destination).parent.mkdir(parents=True,exist_ok=True)
                    im.convert("RGB").save(destination,quality=90)
                standards.validate_source_image(destination)
                return Path(destination)
        if item.get("status",{}).get("completed") and not outputs:
            raise RuntimeError("ComfyUI job completed without image output")
        time.sleep(3)
    raise TimeoutError("ComfyUI generation exceeded timeout")
