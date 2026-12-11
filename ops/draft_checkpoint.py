"""Durable per-language draft recovery. No generation or publication."""
import hashlib
import json
import os
import re
import shutil
import tempfile
from pathlib import Path, PurePosixPath

MAX_FILE=512*1024*1024
MAX_TOTAL=2*1024*1024*1024
MAX_FILES=2000

def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()

def safe_path(root,name):
    p=PurePosixPath(name)
    if not name or not p.parts or p.is_absolute() or ".." in p.parts or "\\" in name or str(p)!=name:
        raise ValueError("Unsafe checkpoint path")
    target=root.joinpath(*p.parts)
    cur=target
    while True:
        if cur.is_symlink():
            raise ValueError("Symlink in checkpoint")
        if cur==root:
            break
        cur=cur.parent
    return target

def validate_manifest(record,code,episode):
    if record.get("version")!=1 or record.get("code")!=code or record.get("episode")!=episode:
        raise ValueError("Wrong recovery episode")
    if record.get("status") not in ("active","complete","review_required"):
        raise ValueError("Invalid checkpoint status")
    files=record.get("files")
    if not isinstance(files,dict) or len(files)>MAX_FILES:raise ValueError("Invalid recovery file list")
    total=0
    for name,item in files.items():
        safe_path(Path("short_output"),name)
        if not isinstance(item,dict) or not re.fullmatch(r"[0-9a-f]{64}",str(item.get("sha256",""))) or not isinstance(item.get("drive_id"),str) or not item["drive_id"]:
            raise ValueError("Invalid recovery file descriptor")
        size=item.get("size")
        if type(size) is not int or not 0<size<=MAX_FILE:raise ValueError("Invalid recovery file size")
        total+=size
    if total>MAX_TOTAL:raise ValueError("Recovery exceeds size limit")
    return record

class Checkpoint:
    def __init__(self,service,root,code,run_id,out=Path("short_output")):
        from drive_handoff import create_folder
        self.service=service
        self.root=root
        self.code=code
        self.run_id=str(run_id)
        self.out=Path(out)
        self.parent=create_folder(service,root,"Unfinished ancient life" if os.getenv("ANCIENT_HUMAN_LIFE_TOPIC_MODE")=="true" else "Unfinished")
        self.pointer_name="ACTIVE-"+code.upper()+".json"
        pointer=self.read(self.parent,self.pointer_name)
        self.resumed=False
        if pointer:
            episode=pointer.get("episode")
            if pointer.get("code")!=code or not isinstance(episode,str) or not re.fullmatch(r"[0-9]+",episode):
                raise ValueError("Invalid active draft pointer")
            folder=pointer.get("folder")
            if not isinstance(folder,str) or not folder:raise ValueError("Invalid active folder")
            record=self.read(folder,"CHECKPOINT.json")
            if record is None:raise RuntimeError("Active checkpoint missing")
            validate_manifest(record,code,episode)
            if record["status"]=="active":
                self.episode,self.folder,self.record=episode,folder,record
                self.resumed=True
                return
        if not re.fullmatch(r"[0-9]+",self.run_id):raise ValueError("Invalid run ID")
        self.episode=self.run_id
        self.folder=create_folder(service,self.parent,code.upper()+"-"+self.episode)
        self.record={"version":1,"code":code,"episode":self.episode,"status":"active","files":{},"reason":"created","last_run":self.run_id}
        old=self.read(self.folder,"CHECKPOINT.json")
        if old is not None:
            self.record=validate_manifest(old,code,self.episode)
            if self.record["status"]!="active":raise RuntimeError("Episode already closed")
            self.resumed=True
        else:self.write(self.folder,"CHECKPOINT.json",self.record)
        self.write(self.parent,self.pointer_name,{"code":code,"episode":self.episode,"folder":self.folder})

    def read(self,folder,name):
        from drive_handoff import list_children,download_json
        rows=list_children(self.service,folder,name)
        if len(rows)>1:raise RuntimeError("Duplicate recovery manifest")
        return download_json(self.service,rows[0]["id"]) if rows else None

    def write(self,folder,name,value):
        from drive_handoff import list_children,download_json,update_manifest,upload_file
        rows=list_children(self.service,folder,name)
        if len(rows)>1:raise RuntimeError("Duplicate recovery manifest")
        if rows:
            fid=rows[0]["id"]
            update_manifest(self.service,fid,value)
        else:
            with tempfile.TemporaryDirectory() as td:
                p=Path(td)/name
                p.write_text(json.dumps(value,ensure_ascii=False))
                fid=upload_file(self.service,folder,p)["drive_id"]
        if download_json(self.service,fid)!=value:raise RuntimeError("Checkpoint manifest write not verified")

    def restore(self):
        from drive_handoff import download_media
        validate_manifest(self.record,self.code,self.episode)
        if self.out.exists() and any(self.out.iterdir()):
            raise RuntimeError("Recovery requires a clean work directory")
        self.out.mkdir(parents=True,exist_ok=True)
        for name,item in self.record["files"].items():
            path=safe_path(self.out,name)
            path.parent.mkdir(parents=True,exist_ok=True)
            tmp=path.with_name(path.name+".restore-tmp")
            download_media(self.service,item["drive_id"],tmp)
            if tmp.stat().st_size!=item["size"] or digest(tmp)!=item["sha256"]:
                tmp.unlink(missing_ok=True)
                raise RuntimeError("Recovery asset checksum mismatch")
            tmp.replace(path)
        print("RECOVERY_RESTORED="+str(len(self.record["files"]))+" episode="+self.episode,flush=True)

    def save(self,reason,status="active",paused_day=None,*,failure=None):
        from drive_handoff import upload_file,download_media
        old=self.record["files"]
        files={}
        total=0
        if self.out.exists():
            for p in sorted(self.out.rglob("*")):
                if p.is_symlink():raise ValueError("Unexpected checkpoint symlink")
                if not p.is_file() or p.name.endswith((".tmp",".restore-tmp")) or not p.stat().st_size:continue
                name=p.relative_to(self.out).as_posix()
                safe_path(self.out,name)
                size=p.stat().st_size
                total+=size
                if size>MAX_FILE or total>MAX_TOTAL or len(files)>=MAX_FILES:raise RuntimeError("Checkpoint size limit exceeded")
                sha=digest(p)
                prev=old.get(name)
                if prev and prev["sha256"]==sha and prev["size"]==size:
                    files[name]=prev
                    continue
                with tempfile.TemporaryDirectory() as td:
                    blob=Path(td)/(sha+".bin")
                    shutil.copyfile(p,blob)
                    item=upload_file(self.service,self.folder,blob)
                    check=Path(td)/"verify.bin"
                    download_media(self.service,item["drive_id"],check)
                    if check.stat().st_size!=size or digest(check)!=sha:raise RuntimeError("Checkpoint upload checksum mismatch")
                files[name]={"sha256":sha,"size":size,"drive_id":item["drive_id"]}
        record={"version":1,"code":self.code,"episode":self.episode,"status":status,"files":files,"reason":reason,"last_run":self.run_id,"paused_day":paused_day,"failure":failure if failure is not None else self.record.get("failure")}
        validate_manifest(record,self.code,self.episode)
        self.write(self.folder,"CHECKPOINT.json",record)
        self.record=record
        print("CHECKPOINT_"+status.upper()+"="+str(len(files))+" https://drive.google.com/drive/folders/"+self.folder,flush=True)

def review_ready(out,code,episode):
    p=Path(out)/"manual_release_review.json"
    if not p.is_file():return False
    try:
        report=json.loads(p.read_text())
        lang={"es":"en","hs":"hi"}[code]
        if report.get("passed") is not True or report.get("run_id")!=episode or report.get("code")!=code:return False
        return all(digest(Path(out)/name)==report[key] for name,key in ((f"short_{lang}.mp4","video_sha256"),(f"captions_{lang}.srt","caption_sha256"),(f"thumbnail_{lang}.jpg","thumbnail_sha256"),("manual_image_review.json","image_review_sha256")))
    except (OSError,ValueError,KeyError):return False
