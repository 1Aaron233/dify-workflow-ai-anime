#!/usr/bin/env python3
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import List, Optional


HOST = os.getenv("MEDIA_SERVICE_HOST", "0.0.0.0")
PORT = int(os.getenv("MEDIA_SERVICE_PORT", "8000"))

BASE_DIR = Path(os.getenv("MEDIA_OUTPUT_DIR", str(Path.cwd() / "media_output"))).resolve()
BASE_DIR.mkdir(parents=True, exist_ok=True)

DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "")
DASHSCOPE_BASE_URL = os.getenv("DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com")

ALIYUN_IMAGE_MODEL = os.getenv("ALIYUN_IMAGE_MODEL", "wan2.7-image")
ALIYUN_IMAGE_SIZE = os.getenv("ALIYUN_IMAGE_SIZE", "1280*720")
ALIYUN_IMAGE_WATERMARK = os.getenv("ALIYUN_IMAGE_WATERMARK", "false").lower() == "true"

ALIYUN_TTS_MODEL = os.getenv("ALIYUN_TTS_MODEL", "cosyvoice-v2")
ALIYUN_TTS_VOICE = os.getenv("ALIYUN_TTS_VOICE", "longxiaochun_v2")
ALIYUN_TTS_FORMAT = os.getenv("ALIYUN_TTS_FORMAT", "wav")
ALIYUN_TTS_SAMPLE_RATE = int(os.getenv("ALIYUN_TTS_SAMPLE_RATE", "22050"))


def log(message: str) -> None:
    print(f"[aliyun_media_service] {message}", flush=True)


def json_response(handler: BaseHTTPRequestHandler, status: int, payload: dict) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def read_request_json(handler: BaseHTTPRequestHandler) -> dict:
    content_length = int(handler.headers.get("Content-Length", "0"))
    raw = handler.rfile.read(content_length) if content_length else b"{}"
    log(f"received raw request bytes: {content_length}")
    return json.loads(raw.decode("utf-8"))


def normalize_project(payload: dict) -> dict:
    project = payload.get("project", {})
    if isinstance(project, str):
        project = json.loads(project)
    if not isinstance(project, dict):
        raise ValueError("project 必须是对象或 JSON 字符串")
    return project


def ensure_api_key() -> None:
    if not DASHSCOPE_API_KEY:
        raise RuntimeError("缺少 DASHSCOPE_API_KEY 环境变量")


def post_json(url: str, data: dict, headers: Optional[dict] = None) -> dict:
    encoded = json.dumps(data, ensure_ascii=False).encode("utf-8")
    request_headers = {"Content-Type": "application/json"}
    if headers:
        request_headers.update(headers)
    log(f"POST upstream url={url}")
    req = urllib.request.Request(url, data=encoded, headers=request_headers, method="POST")
    with urllib.request.urlopen(req, timeout=600) as resp:
        body = resp.read().decode("utf-8")
        log(f"upstream response status={resp.status} url={url}")
        return json.loads(body)


def download_file(url: str, target: Path) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    log(f"downloading file url={url} -> {target}")
    with urllib.request.urlopen(url, timeout=600) as resp, open(target, "wb") as f:
        shutil.copyfileobj(resp, f)
    log(f"downloaded file -> {target}")
    return target


def project_dir(project: dict) -> Path:
    pid = project.get("project_id") or "unknown_project"
    safe = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in pid)
    path = BASE_DIR / safe
    path.mkdir(parents=True, exist_ok=True)
    return path


def call_aliyun_image(prompt: str) -> dict:
    ensure_api_key()
    url = f"{DASHSCOPE_BASE_URL}/api/v1/services/aigc/multimodal-generation/generation"
    headers = {"Authorization": f"Bearer {DASHSCOPE_API_KEY}"}
    data = {
        "model": ALIYUN_IMAGE_MODEL,
        "input": {
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"text": prompt}
                    ],
                }
            ]
        },
        "parameters": {
            "size": ALIYUN_IMAGE_SIZE,
            "n": 1,
            "watermark": ALIYUN_IMAGE_WATERMARK,
        },
    }
    return post_json(url, data, headers)


def call_aliyun_tts(text: str, rate: float) -> dict:
    ensure_api_key()
    url = f"{DASHSCOPE_BASE_URL}/api/v1/services/audio/tts/SpeechSynthesizer"
    headers = {"Authorization": f"Bearer {DASHSCOPE_API_KEY}"}
    data = {
        "model": ALIYUN_TTS_MODEL,
        "input": {
            "text": text,
            "voice": ALIYUN_TTS_VOICE,
            "format": ALIYUN_TTS_FORMAT,
            "sample_rate": ALIYUN_TTS_SAMPLE_RATE,
            "rate": rate,
        },
    }
    return post_json(url, data, headers)


def build_image_prompt(scene: dict) -> str:
    parts = [
        scene.get("image_prompt", ""),
        scene.get("character_lock", ""),
        scene.get("composition_notes", ""),
    ]
    return "\n".join(part for part in parts if part).strip()


def build_tts_text(scene: dict) -> str:
    narration = (scene.get("narration") or "").strip()
    dialogue = (scene.get("dialogue") or "").strip()
    subtitle = (scene.get("subtitle_text") or "").strip()
    return narration or dialogue or subtitle


def generate_images(project: dict) -> dict:
    scenes = project.get("enriched_scenes") or []
    out_dir = project_dir(project) / "images"
    out_dir.mkdir(parents=True, exist_ok=True)
    log(f"generate_images start project_id={project.get('project_id')} scenes={len(scenes)} out_dir={out_dir}")

    for index, scene in enumerate(scenes, start=1):
        prompt = build_image_prompt(scene)
        if not prompt:
            log(f"generate_images skip shot_id={scene.get('shot_id')} reason=no prompt")
            continue
        log(f"generate_images shot {index}/{len(scenes)} shot_id={scene.get('shot_id')} prompt_len={len(prompt)}")
        rsp = call_aliyun_image(prompt)
        content = (
            rsp.get("output", {})
            .get("choices", [{}])[0]
            .get("message", {})
            .get("content", [])
        )
        image_url = ""
        for item in content:
            if item.get("type") == "image" and item.get("image"):
                image_url = item["image"]
                break
        if not image_url:
            raise RuntimeError(f"镜头 {scene.get('shot_id')} 没拿到图像 URL: {rsp}")
        ext = ".png"
        local_path = out_dir / f"{scene.get('shot_id', f'scene_{index:02d}')}{ext}"
        download_file(image_url, local_path)
        scene["image_url"] = image_url
        scene["image_local_path"] = str(local_path)
        log(f"generate_images done shot_id={scene.get('shot_id')} image_local_path={local_path}")

    log(f"generate_images finished project_id={project.get('project_id')}")
    return project


def generate_tts(project: dict) -> dict:
    scenes = project.get("enriched_scenes") or []
    out_dir = project_dir(project) / "audio"
    out_dir.mkdir(parents=True, exist_ok=True)
    log(f"generate_tts start project_id={project.get('project_id')} scenes={len(scenes)} out_dir={out_dir}")

    for index, scene in enumerate(scenes, start=1):
        text = build_tts_text(scene)
        if not text:
            log(f"generate_tts skip shot_id={scene.get('shot_id')} reason=no text")
            continue
        rate = float(scene.get("speech_rate") or 1.0)
        log(f"generate_tts shot {index}/{len(scenes)} shot_id={scene.get('shot_id')} text_len={len(text)} rate={rate}")
        rsp = call_aliyun_tts(text, rate)
        audio = rsp.get("output", {}).get("audio", {}) or {}
        audio_url = audio.get("url", "")
        if not audio_url:
            raise RuntimeError(f"镜头 {scene.get('shot_id')} 没拿到音频 URL: {rsp}")
        ext = f".{ALIYUN_TTS_FORMAT}"
        local_path = out_dir / f"{scene.get('shot_id', f'scene_{index:02d}')}{ext}"
        download_file(audio_url, local_path)
        scene["audio_url"] = audio_url
        scene["audio_local_path"] = str(local_path)
        log(f"generate_tts done shot_id={scene.get('shot_id')} audio_local_path={local_path}")

    log(f"generate_tts finished project_id={project.get('project_id')}")
    return project


def ffmpeg_exists() -> bool:
    return shutil.which("ffmpeg") is not None


def run_ffmpeg(args: List[str]) -> None:
    log(f"running ffmpeg: {' '.join(args)}")
    proc = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "ffmpeg 执行失败")
    log("ffmpeg finished successfully")


def render_video(project: dict) -> dict:
    if not ffmpeg_exists():
        raise RuntimeError("本机未找到 ffmpeg，无法本地合成视频")

    scenes = project.get("enriched_scenes") or []
    work_dir = project_dir(project)
    segments_dir = work_dir / "segments"
    segments_dir.mkdir(parents=True, exist_ok=True)
    log(f"render_video start project_id={project.get('project_id')} scenes={len(scenes)} work_dir={work_dir}")

    segment_paths: List[Path] = []
    for index, scene in enumerate(scenes, start=1):
        image_path = scene.get("image_local_path")
        audio_path = scene.get("audio_local_path")
        duration = float(scene.get("duration_sec") or 5)
        shot_id = scene.get("shot_id", f"scene_{index:02d}")
        if not image_path or not audio_path:
            log(f"render_video skip shot_id={shot_id} reason=missing image/audio")
            continue
        segment_path = segments_dir / f"{shot_id}.mp4"
        log(f"render_video building segment shot_id={shot_id} duration={duration}")
        run_ffmpeg([
            "ffmpeg", "-y",
            "-loop", "1",
            "-i", image_path,
            "-i", audio_path,
            "-c:v", "libx264",
            "-t", str(duration),
            "-shortest",
            "-pix_fmt", "yuv420p",
            "-vf", "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2",
            "-c:a", "aac",
            str(segment_path),
        ])
        segment_paths.append(segment_path)
        log(f"render_video segment done shot_id={shot_id} segment_path={segment_path}")

    if not segment_paths:
        raise RuntimeError("没有可合成的片段，请先完成图片和音频生成")

    concat_file = work_dir / "concat.txt"
    concat_file.write_text(
        "\n".join(f"file '{path.as_posix()}'" for path in segment_paths),
        encoding="utf-8",
    )

    final_path = work_dir / f"{project.get('project_id', 'output')}.mp4"
    run_ffmpeg([
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(concat_file),
        "-c", "copy",
        str(final_path),
    ])

    project["video_local_path"] = str(final_path)
    log(f"render_video finished project_id={project.get('project_id')} final_path={final_path}")
    return project


class Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        started_at = time.time()
        try:
            path = urllib.parse.urlparse(self.path).path
            log(f"request start method=POST path={path} client={self.client_address}")
            payload = read_request_json(self)
            project_preview = payload.get("project")
            if isinstance(project_preview, str):
                try:
                    project_preview = json.loads(project_preview)
                except Exception:
                    project_preview = {}
            project_id = project_preview.get("project_id") if isinstance(project_preview, dict) else None
            scene_count = len(project_preview.get("enriched_scenes", [])) if isinstance(project_preview, dict) and isinstance(project_preview.get("enriched_scenes"), list) else None
            log(f"request parsed path={path} project_id={project_id} scene_count={scene_count}")

            if path == "/api/generate-images":
                project = normalize_project(payload)
                project = generate_images(project)
                json_response(self, 200, {
                    "ok": True,
                    "project": project,
                    "image_count": len(project.get("enriched_scenes", [])),
                })
                log(f"request done path={path} status=200 elapsed={time.time() - started_at:.2f}s")
                return

            if path == "/api/generate-tts":
                project = normalize_project(payload)
                project = generate_tts(project)
                json_response(self, 200, {
                    "ok": True,
                    "project": project,
                    "audio_count": len(project.get("enriched_scenes", [])),
                })
                log(f"request done path={path} status=200 elapsed={time.time() - started_at:.2f}s")
                return

            if path == "/api/render-video":
                project = normalize_project(payload)
                project = render_video(project)
                json_response(self, 200, {
                    "ok": True,
                    "project_id": project.get("project_id"),
                    "video_local_path": project.get("video_local_path"),
                })
                log(f"request done path={path} status=200 elapsed={time.time() - started_at:.2f}s")
                return

            json_response(self, 404, {"ok": False, "error": f"未知路径: {path}"})
            log(f"request done path={path} status=404 elapsed={time.time() - started_at:.2f}s")
            return
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="ignore")
            log(f"request failed path={getattr(self, 'path', '')} upstream_http_error={e.code} detail={detail[:1000]}")
            json_response(self, 502, {"ok": False, "error": f"上游 HTTPError: {e.code}", "detail": detail})
            return
        except Exception as e:
            log(f"request failed path={getattr(self, 'path', '')} error={e}")
            log(traceback.format_exc())
            json_response(self, 500, {"ok": False, "error": str(e)})
            return

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("[aliyun_media_service] " + (fmt % args) + "\n")


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    log(f"aliyun media service listening on http://{HOST}:{PORT}")
    log(f"output dir: {BASE_DIR}")
    log(f"aliyun image model={ALIYUN_IMAGE_MODEL} tts model={ALIYUN_TTS_MODEL} tts voice={ALIYUN_TTS_VOICE}")
    server.serve_forever()


if __name__ == "__main__":
    main()
