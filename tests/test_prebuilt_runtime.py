"""Offline checks that the expensive media dependencies are built, not reinstalled."""
import unittest
from pathlib import Path


class PrebuiltVideoRuntimeTests(unittest.TestCase):
    def test_docker_image_pins_cpu_only_prerequisites(self):
        docker=Path("Dockerfile.runtime").read_text(encoding="utf-8")
        self.assertIn("FROM python:3.11-bookworm",docker)
        self.assertIn("node:22-bookworm-slim",docker)
        for package in ("ffmpeg","espeak-ng","fonts-noto-core","torch==2.8.0",
                        "requirements.txt","kaggle==2.2.5"):
            self.assertIn(package,docker)
        self.assertIn("https://download.pytorch.org/whl/cpu",docker)

    def test_image_build_publishes_after_main_merge(self):
        workflow=Path(".github/workflows/runtime-image.yml").read_text()
        self.assertIn("branches: [main]",workflow)
        self.assertIn("docker/build-push-action@v6",workflow)
        self.assertIn("ghcr.io/bhushanvidhate-27/yt-automation-runtime:py311-v1",workflow)
        self.assertIn("packages: write",workflow)
        self.assertIn("github.event_name != 'pull_request'",workflow)

    def test_production_and_preview_use_prebuilt_image(self):
        for name in ("daily-documentary.yml","documentary.yml"):
            text=Path(".github/workflows",name).read_text()
            self.assertIn("ghcr.io/bhushanvidhate-27/yt-automation-runtime:py311-v1",text)
            self.assertIn("packages: read",text)
            self.assertIn("Wait for prebuilt runtime image",text)
            self.assertIn("docker pull ghcr.io/bhushanvidhate-27/yt-automation-runtime:py311-v1",text)
            self.assertIn("needs: runtime-ready",text)
            self.assertNotIn("sudo apt-get",text)
            self.assertNotIn("setup-node@v4",text)
            # Provider-check job may still install just requests; the
            # expensive generate steps must not reinstall requirements.
            self.assertNotIn("pip install -r requirements.txt",text)

    def test_manual_trial_keeps_existing_private_handoff(self):
        production=Path(".github/workflows/daily-documentary.yml").read_text()
        uploader=Path(".github/workflows/drive-to-youtube.yml").read_text()
        self.assertIn("  workflow_dispatch:\n  schedule:",production)
        self.assertNotIn("    inputs:",production)
        self.assertIn("TRIAL_UPLOAD:",production)
        self.assertIn("entertainment_autopilot.py",production)
        self.assertIn("python drive_handoff.py",production)
        self.assertIn("ENABLE_PRIVATE_UPLOAD:",uploader)
        self.assertIn("ONLY_PRODUCTION_ID:",uploader)
        self.assertIn("upload_private:",uploader)


if __name__=="__main__":
    unittest.main()
