import tempfile
from pathlib import Path
from unittest.mock import Mock
from ops.stage_dec03_long_private import stage

channel = "UC" + "a"*22
vid = "a"*11
with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    for lang, language in (("en", "english"), ("hi", "hindi")):
        movie = root / f"documentary_{lang}.mp4"
        with movie.open("wb") as handle:
            handle.truncate(1000000)
        (root / f"captions_{lang}.srt").write_text("caption")
        (root / "render_report.json").write_text('{"topic":"History","video_' + lang + '":"' + movie.name + '"}')
        (root / "quality_report.json").write_text('{"' + language + '":true}')
        marker = f"YT-AUTO-EPISODE:long-preview-47056052098:{lang}"
        yt = Mock()
        yt.channels().list().execute.return_value = {"items":[{"id":channel}]}
        status = {"privacyStatus":"private","uploadStatus":"processed"}
        yt.videos().list().execute.return_value = {"items":[
            {"id":vid,"snippet":{"channelId":channel,"description":marker},"status":status}
        ]}
        upload = Mock(return_value=vid)
        assert stage(root, lang, channel, yt, Mock(return_value={}), upload) == (vid, "processed")
        assert upload.call_args.kwargs == {"privacy":"private"}
        assert upload.call_args.args[1] == movie
        assert stage(root, lang, channel, yt, Mock(return_value={marker:vid}), upload) == (vid, "processed")
        assert upload.call_count == 1
        yt.channels().list().execute.return_value = {"items":[{"id":"different"}]}
        try:
            stage(root, lang, channel, yt, Mock(return_value={}), upload)
        except RuntimeError:
            pass
        else:
            raise AssertionError("Accepted wrong YouTube channel")
        assert upload.call_count == 1
