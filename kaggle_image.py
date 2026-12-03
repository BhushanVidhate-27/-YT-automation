"""Asynchronous private Kaggle image jobs. Never sleep waiting for a GPU."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from PIL import Image

class RetryLater(RuntimeError):
    """A transient provider interruption; retry the same workflow after an hour."""

def deferred(reason):
    print("RETRY_LATER: "+reason,flush=True)
    raise RetryLater(reason)

def transient(reason):
    return bool(re.search(r"HTTP[ :]+(?:429|500|502|503|504|524)\b|quota|rate.limit|neurons|request budget reached|resource.exhausted|connection failed|temporarily unavailable|timed out",str(reason),re.I))

def enabled():
    return os.getenv("MANUAL_FULL_PIPELINE")=="true" and os.getenv("KAGGLE_IMAGE_BACKUP")=="true" and os.getenv("LEGACY_TEST")!="true"

def _cli(args, config, timeout=90):
    env={k:os.environ[k] for k in ("PATH","HOME","KAGGLE_API_TOKEN") if k in os.environ}
    env["KAGGLE_CONFIG_DIR"]=str(config)
    try:
        return subprocess.run(["kaggle","kernels",*args],env=env,capture_output=True,text=True,timeout=timeout)
    except (OSError,subprocess.TimeoutExpired):
        deferred("Kaggle CLI temporarily unreachable")

def _status(kernel, config):
    result=_cli(["status",kernel],config)
    detail=(result.stdout+" "+result.stderr).lower()
    if result.returncode:
        if re.search(r"\b404\b|not found|does not exist",detail):return "missing"
        if re.search(r"\b(401|403)\b",detail) and "kernels.get" not in detail:raise RuntimeError("Kaggle credentials or notebook access denied")
        print("Kaggle status diagnostic:",_sanitize(detail),flush=True)
        slug=kernel.split("/",1)[1]
        listing=_cli(["list","--mine","--search",slug],config)
        if listing.returncode==0:
            if slug not in listing.stdout.lower():return "missing"
            deferred("Existing Kaggle notebook status unavailable")
        print("Kaggle list diagnostic:",_sanitize(listing.stdout+" "+listing.stderr),flush=True)
        deferred("Kaggle status and notebook listing unavailable")
    for word in ("complete","completed","error","failed","cancelack","cancelled","canceled","queued","running"):
        if re.search(r"\b"+word+r"\b",detail):return word
    deferred("Unrecognized Kaggle status")

def _sanitize(value):
    for key in ("KAGGLE_API_TOKEN",):
        secret=os.getenv(key,"")
        if secret:value=value.replace(secret,"[redacted]")
    return "\n".join(s[:400] for s in value.splitlines() if len(s)<2000)[-5000:]

def batch(jobs,model,orientation,scope, *, smoke=False):
    if model not in ("klein","zimage"):raise ValueError("Unknown model")
    owner=os.getenv("KAGGLE_NOTEBOOK_OWNER","")
    if not re.fullmatch(r"[a-z0-9_]+",owner) or not os.getenv("KAGGLE_API_TOKEN"):
        raise RuntimeError("Kaggle image credentials missing")
    if not jobs or len(jobs)>120:raise ValueError("Invalid image batch size")
    if any(not re.fullmatch(r"[a-z0-9-]+",j["id"]) for j in jobs):raise ValueError("Invalid image job id")
    if len({j["id"] for j in jobs})!=len(jobs):raise ValueError("Duplicate image job id")
    if orientation not in ("portrait","landscape"):raise ValueError("Invalid image orientation")
    if model!="klein" and any(j.get("refs") for j in jobs):raise ValueError("Text-only image model cannot preserve reference conditioning")
    width,height=(576,1024) if orientation=="portrait" else (1024,576)
    # Stable name for each immutable request. A retry never pushes a duplicate queued job.
    identity=hashlib.sha256(json.dumps([model,width,height,scope,jobs],sort_keys=True).encode()).hexdigest()[:20]
    slug="yt-img-"+identity
    kernel=owner+"/"+slug
    print("Kaggle image notebook: https://www.kaggle.com/code/"+kernel,flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        config=root/"config";config.mkdir()
        status=_status(kernel,config)
        print("Kaggle image status:",status,flush=True)
        if status in ("queued","running"):deferred("Kaggle image job "+status)
        if status in ("error","failed","cancelack","cancelled","canceled"):
            result=_cli(["logs",kernel],config)
            print("Kaggle diagnostics:",_sanitize(result.stdout+" "+result.stderr),flush=True)
            # Only retry explicit infrastructure faults. OOM, dependency and code bugs require correction.
            logs=(result.stdout+" "+result.stderr).lower()
            transient=any(s in logs for s in ("did not allocate a cuda gpu","network unavailable","temporary failure","failed to resolve","connection timed out","too many requests"))
            if not transient:
                # Recover a terminal failed legacy environment once, not a queued job.
                if "ensurepip" in logs and "image-env-v2" not in scope:
                    return batch(jobs,model,orientation,scope+"-image-env-v2",smoke=smoke)
                raise RuntimeError("Kaggle image worker failed; inspect notebook diagnostics")
            if int(os.getenv("GITHUB_RUN_ATTEMPT","1"))>=4:raise RuntimeError("Kaggle image infrastructure retry cap reached")
            status="missing"
        if status=="missing":
            code=root/"worker.py"
            code.write_text(Path(__file__).with_name("kaggle_image_worker.py").read_text()+"\nif __name__=='__main__':\n    generate("+repr(jobs)+","+repr(model)+","+str(width)+","+str(height)+")\n",encoding="utf-8")
            (root/"kernel-metadata.json").write_text(json.dumps({"id":kernel,"title":slug,"code_file":"worker.py","language":"python","kernel_type":"script","is_private":True,"enable_gpu":True,"enable_internet":True}))
            result=_cli(["push","-p",str(root),"--accelerator","NvidiaTeslaT4","--timeout","7200"],config)
            if result.returncode:
                detail=_sanitize(result.stdout+" "+result.stderr)
                print("Kaggle submit diagnostic:",detail,flush=True)
                if re.search(r"\b(401|403)\b",detail):raise RuntimeError("Kaggle submit access denied")
                if re.search(r"\b400\b",detail) and not re.search(r"quota|gpu|limit|capacity",detail,re.I):raise RuntimeError("Kaggle rejected notebook configuration")
                deferred("Kaggle submit temporarily blocked or ambiguous; check same notebook next attempt")
            deferred("Kaggle GPU batch submitted; wait outside GitHub")
        if status not in ("complete","completed"):deferred("Kaggle output not ready")
        download=root/"download";download.mkdir()
        result=_cli(["output",kernel,"-p",str(download),"--file-pattern",r"(image-results\.json|[a-z0-9-]+\.png)$"],config,timeout=180)
        if result.returncode:deferred("Kaggle output retrieval unavailable")
        report=download/"image-results.json"
        if not report.is_file():raise RuntimeError("Kaggle output manifest missing")
        rows=json.loads(report.read_text())
        if not isinstance(rows,list) or len(rows)!=len(jobs) or {row["id"] for row in rows}!={j["id"] for j in jobs}:raise RuntimeError("Kaggle output set incomplete")
        outputs={}
        for j in jobs:
            path=download/(j["id"]+".png")
            with Image.open(path) as verified:
                verified.verify()
            with Image.open(path) as image:
                if image.size!=(width,height):raise RuntimeError("Kaggle image dimensions incorrect")
                im=image.convert("RGB");buf=io.BytesIO();im.save(buf,format="PNG")
                outputs[j["id"]]=buf.getvalue()
        print("Kaggle image results:",json.dumps(rows),flush=True)
        return outputs,rows

_smoke_ok=set()

def ensure_smoke(model):
    if model not in _smoke_ok:
        smoke(model)
        _smoke_ok.add(model)

def _reference_job(prompt,refs):
    return {"id":"reference","prompt":prompt[:6000],
            "refs":[base64.b64encode(raw).decode("ascii") for mime,raw in refs],"seed":42}

def _reference_marker(prompt,refs,orientation):
    directory=os.getenv("SHORTS_GPU_RECOVERY_DIR","")
    if not directory:return None
    identity=hashlib.sha256(json.dumps([orientation,_reference_job(prompt,refs)],sort_keys=True).encode()).hexdigest()
    return Path(directory)/(identity+".pending")

def reference_pending(prompt,refs,orientation):
    marker=_reference_marker(prompt,refs,orientation)
    return marker is not None and marker.is_file()

def reference_image(prompt,refs,orientation):
    marker=_reference_marker(prompt,refs,orientation)
    if marker is not None:
        marker.parent.mkdir(parents=True,exist_ok=True)
        marker.touch()
    ensure_smoke("klein")
    # Use the fixed environment namespace directly for Shorts requests. Legacy
    # ensurepip notebooks are terminal; v2 has already passed the GPU smoke test.
    # Keep old scope for callers outside the Shorts recovery contract.
    scope="short-reference-v1-image-env-v2" if marker is not None else "short-reference-v1"
    images,_=batch([_reference_job(prompt,refs)],"klein",orientation,scope)
    # Leave the marker until the episode's cached assets are retired: if the
    # runner stops after download, the exact result can be fetched again.
    return images["reference"]

def smoke(model):
    prompt="Original illustrated ancient history educational art: thin ink outlines, expressive stick figure in simple brown clothing carrying a clay jar, ancient stone aqueduct in background, warm parchment, uncluttered, no letters or watermark."
    refs=[]
    if model=="klein":
        from PIL import ImageDraw
        im=Image.new("RGB",(384,384),"#f4e3c3")
        draw=ImageDraw.Draw(im);draw.ellipse((155,60,225,130),outline="black",width=5);draw.line([(190,130),(190,250)],fill="black",width=6);draw.line([(140,175),(190,145),(240,175)],fill="black",width=6);draw.line([(160,310),(190,250),(220,310)],fill="black",width=6)
        b=io.BytesIO();im.save(b,format="PNG");refs=[base64.b64encode(b.getvalue()).decode("ascii")]
    jobs=[{"id":"sample-"+str(i),"prompt":prompt+(" Wide full-body composition." if i==0 else " Different pose and camera angle."),"refs":refs,"seed":42+i} for i in range(2)]
    images,rows=batch(jobs,model,"landscape","smoke-v1",smoke=True)
    root=Path("kaggle-image-smoke");root.mkdir(exist_ok=True)
    for name,raw in images.items():(root/(name+".png")).write_bytes(raw)
    (root/"benchmark.json").write_text(json.dumps(rows,indent=2))
    print("Kaggle image smoke: generation and dimension check passed; human visual review still required",flush=True)

if __name__=="__main__":
    import sys
    smoke(sys.argv[1])
