import base64, hashlib, subprocess
from pathlib import Path
from drive_handoff import drive_client, download_media

p=Path("reference.mp4")
download_media(drive_client(),"1gNrpVF_TY0JR3k9XM0IBPtznLyzeJuQU",p)
if hashlib.sha256(p.read_bytes()).hexdigest()!="f774a7b5c8a259adae895ba1579d0f29e34434998a6a12b27906d7911b8fa8b9":
    raise RuntimeError("Wrong reference")
subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-i",str(p),"-vf","fps=1/4,scale=120:214,tile=4x2","-frames:v","1","-q:v","5","reference-contact.jpg"],check=True)
print("REFERENCE_STILLS="+base64.b64encode(Path("reference-contact.jpg").read_bytes()).decode(),flush=True)
