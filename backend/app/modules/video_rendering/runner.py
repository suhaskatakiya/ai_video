"""Real Remotion + FFmpeg render runner with configurable binary discovery."""

import hashlib
import json
import logging
import shutil
import subprocess
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi import Depends

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class VideoProbeResult:
    width: int
    height: int
    duration_seconds: float
    video_codec: str
    audio_codec: str | None
    pixel_format: str | None


@dataclass(frozen=True)
class RenderExecutionResult:
    output_path: Path
    width: int
    height: int
    duration_seconds: float
    file_size: int
    sha256_checksum: str
    video_codec: str
    audio_codec: str | None


class RenderExecutionError(Exception):
    """Sanitized rendering failure mapped onto render_jobs.error_code/error_message."""

    def __init__(self, code: str, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


def default_video_engine_dir(settings: Settings) -> Path:
    if settings.video_engine_dir.strip():
        return Path(settings.video_engine_dir.strip()).resolve()
    # backend/app/modules/video_rendering/runner.py -> repo root -> video-engine/
    return Path(__file__).resolve().parents[4] / "video-engine"


def _find_compositor_binary(engine_dir: Path, name: str) -> str | None:
    exe_names = [f"{name}.exe", name]
    pnpm_dir = engine_dir / "node_modules" / ".pnpm"
    if pnpm_dir.exists():
        for exe_name in exe_names:
            for match in pnpm_dir.glob(f"@remotion+compositor-*/**/{exe_name}"):
                if match.is_file():
                    return str(match)
    direct = engine_dir / "node_modules"
    if direct.exists():
        for exe_name in exe_names:
            for match in direct.glob(f"@remotion/compositor-*/{exe_name}"):
                if match.is_file():
                    return str(match)
    return None


def find_ffmpeg_binary(settings: Settings) -> str | None:
    configured = settings.ffmpeg_path.strip()
    if configured:
        path = Path(configured)
        if path.is_file():
            return str(path)
        found = shutil.which(configured)
        if found:
            return found
    return _find_compositor_binary(default_video_engine_dir(settings), "ffmpeg")


def find_ffprobe_binary(settings: Settings) -> str | None:
    configured = settings.ffprobe_path.strip()
    if configured:
        path = Path(configured)
        if path.is_file():
            return str(path)
        found = shutil.which(configured)
        if found:
            return found
    return _find_compositor_binary(default_video_engine_dir(settings), "ffprobe")


def find_browser_executable(settings: Settings) -> str | None:
    configured = settings.video_engine_browser_executable.strip()
    if configured and Path(configured).is_file():
        return configured
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/usr/bin/google-chrome",
    ]
    for candidate in candidates:
        if Path(candidate).is_file():
            return candidate
    return None


def compute_file_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def probe_video_metadata(video_path: Path, *, settings: Settings) -> VideoProbeResult:
    """Inspect real MP4 metadata using FFprobe."""
    ffprobe_bin = find_ffprobe_binary(settings)
    if not ffprobe_bin:
        raise RenderExecutionError("ffprobe_unavailable", "FFprobe executable was not found.")
    try:
        proc = subprocess.run(
            [
                ffprobe_bin,
                "-v",
                "quiet",
                "-print_format",
                "json",
                "-show_format",
                "-show_streams",
                str(video_path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except Exception as exc:
        raise RenderExecutionError("ffprobe_failed", f"FFprobe failed: {exc}") from exc

    if proc.returncode != 0:
        raise RenderExecutionError("ffprobe_invalid_media", "FFprobe could not parse output media.")

    data = json.loads(proc.stdout or "{}")
    streams = data.get("streams") or []
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not video_stream:
        raise RenderExecutionError("ffprobe_no_video_stream", "Rendered MP4 has no video stream.")

    duration_raw = (
        data.get("format", {}).get("duration") or video_stream.get("duration") or "0"
    )
    duration = float(duration_raw)
    if duration <= 0:
        raise RenderExecutionError("ffprobe_invalid_duration", "Video duration is zero or invalid.")

    return VideoProbeResult(
        width=int(video_stream.get("width") or 0),
        height=int(video_stream.get("height") or 0),
        duration_seconds=round(duration, 3),
        video_codec=str(video_stream.get("codec_name") or ""),
        audio_codec=str(audio_stream.get("codec_name")) if audio_stream else None,
        pixel_format=str(video_stream.get("pix_fmt")) if video_stream.get("pix_fmt") else None,
    )


class VideoRenderRunner(ABC):
    """Contract executing a validated render manifest to an MP4 file."""

    @abstractmethod
    def render(
        self,
        *,
        manifest: dict[str, Any],
        source_video_path: Path,
        output_video_path: Path,
        work_dir: Path,
        on_progress: Callable[[int], None] | None = None,
    ) -> RenderExecutionResult: ...


class RemotionRenderRunner(VideoRenderRunner):
    """Production runner invoking `video-engine/src/render.ts` via Node + tsx + FFprobe."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def render(
        self,
        *,
        manifest: dict[str, Any],
        source_video_path: Path,
        output_video_path: Path,
        work_dir: Path,
        on_progress: Callable[[int], None] | None = None,
    ) -> RenderExecutionResult:
        engine_dir = default_video_engine_dir(self._settings)
        tsx_cli = engine_dir / "node_modules" / "tsx" / "dist" / "cli.mjs"
        render_script = engine_dir / "src" / "render.ts"
        if not tsx_cli.is_file() or not render_script.is_file():
            raise RenderExecutionError(
                "video_engine_not_installed",
                "Remotion video-engine dependencies are not installed.",
            )

        manifest_payload = json.loads(json.dumps(manifest))
        manifest_payload["sourceDemo"]["videoSrc"] = str(source_video_path.resolve())
        manifest_path = work_dir / "manifest.json"
        manifest_path.write_text(json.dumps(manifest_payload), encoding="utf-8")

        bundle_cache = engine_dir / "out" / "bundle"
        cmd = [
            self._settings.video_engine_node_path,
            str(tsx_cli),
            str(render_script),
            "--manifest",
            str(manifest_path),
            "--output",
            str(output_video_path),
            "--bundle-dir",
            str(bundle_cache),
        ]
        browser = find_browser_executable(self._settings)
        if browser:
            cmd.extend(["--browser-executable", browser])

        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(engine_dir),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            )
            assert proc.stdout is not None
            for line in proc.stdout:
                line = line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                    if event.get("type") == "progress" and on_progress is not None:
                        pct = int(event.get("percent", 0))
                        on_progress(max(0, min(99, pct)))
                except json.JSONDecodeError:
                    continue

            stderr_out = proc.stderr.read() if proc.stderr else ""
            exit_code = proc.wait(timeout=self._settings.render_timeout_seconds)
        except subprocess.TimeoutExpired as exc:
            proc.kill()
            raise RenderExecutionError(
                "render_timeout",
                "Video render exceeded configured timeout.",
                retryable=True,
            ) from exc
        except OSError as exc:
            raise RenderExecutionError(
                "render_process_error",
                "Failed to launch Remotion renderer process.",
                retryable=True,
            ) from exc

        if exit_code != 0 or not output_video_path.is_file():
            safe_msg = (stderr_out or "Remotion rendering failed.").strip()[-500:]
            raise RenderExecutionError("remotion_render_failed", safe_msg, retryable=True)

        probe = probe_video_metadata(output_video_path, settings=self._settings)
        file_size = output_video_path.stat().st_size
        checksum = compute_file_sha256(output_video_path)

        return RenderExecutionResult(
            output_path=output_video_path,
            width=probe.width,
            height=probe.height,
            duration_seconds=probe.duration_seconds,
            file_size=file_size,
            sha256_checksum=checksum,
            video_codec=probe.video_codec,
            audio_codec=probe.audio_codec,
        )


def get_render_runner(settings: Settings = Depends(get_settings)) -> VideoRenderRunner:
    return RemotionRenderRunner(settings)
