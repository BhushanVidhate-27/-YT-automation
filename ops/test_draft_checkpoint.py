import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys
import types
spec=importlib.util.spec_from_file_location("draft_checkpoint",Path(__file__).with_name("draft_checkpoint.py"))
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class FakeDrive:
    def __init__(self):self.items={};self.n=0
    def make(self,parent,name,data):
        self.n+=1
        key=str(self.n)
        self.items[key]=(parent,name,data)
        return key
    def list(self,svc,parent,name=None):
        return [{"id":k,"name":n} for k,(p,n,d) in self.items.items() if p==parent and (name is None or name==n)]
    def folder(self,svc,parent,name):
        rows=self.list(svc,parent,name)
        return rows[0]["id"] if rows else self.make(parent,name,None)
    def upload(self,svc,parent,path):
        return {"drive_id":self.make(parent,Path(path).name,Path(path).read_bytes())}
    def download(self,svc,key,path):Path(path).write_bytes(self.items[key][2])
    def read(self,svc,key):return json.loads(self.items[key][2])
    def update(self,svc,key,record):
        p,n,_=self.items[key];self.items[key]=(p,n,json.dumps(record).encode())
    def module(self):
        return types.SimpleNamespace(create_folder=self.folder,list_children=self.list,upload_file=self.upload,download_media=self.download,download_json=self.read,update_manifest=self.update)

class CheckpointTests(unittest.TestCase):
    def test_resume_and_complete(self):
        drive=FakeDrive()
        with tempfile.TemporaryDirectory() as td,patch.dict(sys.modules,{"drive_handoff":drive.module()}):
            a=m.Checkpoint(None,"root","es","123",Path(td)/"a")
            a.restore()
            (a.out/"scene_000.jpg").write_bytes(b"approved")
            (a.out/"scene_cache.json").write_text('{"pending_requests":{"1":"same prompt"}}')
            a.save("quota_exhausted",paused_day="2026-12-01")
            first=a.record["files"]["scene_000.jpg"]["drive_id"]
            b=m.Checkpoint(None,"root","es","456",Path(td)/"b")
            self.assertTrue(b.resumed)
            self.assertEqual(b.episode,"123")
            b.restore()
            self.assertEqual((b.out/"scene_000.jpg").read_bytes(),b"approved")
            (b.out/"scene_001.jpg").write_bytes(b"new")
            b.save("next_scene")
            self.assertEqual(b.record["files"]["scene_000.jpg"]["drive_id"],first)
            b.save("done","complete")
            c=m.Checkpoint(None,"root","es","789",Path(td)/"c")
            self.assertFalse(c.resumed)
            self.assertEqual(c.episode,"789")
    def test_bad_checksum_fails_closed(self):
        drive=FakeDrive()
        with tempfile.TemporaryDirectory() as td,patch.dict(sys.modules,{"drive_handoff":drive.module()}):
            a=m.Checkpoint(None,"root","hs","123",Path(td)/"a")
            a.restore();(a.out/"scene.jpg").write_bytes(b"approved");a.save("partial")
            key=a.record["files"]["scene.jpg"]["drive_id"]
            p,n,_=drive.items[key];drive.items[key]=(p,n,b"tampered")
            b=m.Checkpoint(None,"root","hs","456",Path(td)/"b")
            with self.assertRaises(RuntimeError):b.restore()
    def test_path_escape(self):
        for name in ("../secret","/etc/passwd","a/../../b"):
            with self.assertRaises(ValueError):m.safe_path(Path("short_output"),name)
    def test_review_hold_does_not_reuse(self):
        drive=FakeDrive()
        with tempfile.TemporaryDirectory() as td,patch.dict(sys.modules,{"drive_handoff":drive.module()}):
            a=m.Checkpoint(None,"root","es","123",Path(td)/"a")
            a.restore();(a.out/"scene.jpg").write_bytes(b"held");a.save("ReviewRequired","review_required")
            b=m.Checkpoint(None,"root","es","456",Path(td)/"b")
            self.assertFalse(b.resumed)
            self.assertEqual(a.record["status"],"review_required")
