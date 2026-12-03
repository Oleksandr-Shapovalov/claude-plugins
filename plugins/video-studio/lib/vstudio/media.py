"""ffprobe/ffmpeg-обёртки, общие для всех скиллов плагина."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

HOP_S = 0.01  # шаг энергетической кривой: 10 мс


def die(msg: str):
    sys.exit(f"ОШИБКА: {msg}")


def need_ffmpeg():
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        die("нет ffmpeg/ffprobe в PATH (brew install ffmpeg)")


def run(cmd: list, what: str = "ffmpeg") -> subprocess.CompletedProcess:
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode:
        die(f"{what} упал:\n{r.stderr[-1500:]}")
    return r


def probe(video: Path) -> dict:
    """Размер с учётом поворота (iPhone пишет вертикаль как 1920x1080 + rotation), fps, длительность, цвет."""
    need_ffmpeg()
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)],
                       capture_output=True, text=True)
    if r.returncode:
        die(f"ffprobe не открыл {video}: {r.stderr[-400:]}")
    j = json.loads(r.stdout)
    vs = next((s for s in j["streams"] if s["codec_type"] == "video"), None)
    if vs is None:
        die(f"в {video} нет видеодорожки")
    a = next((s for s in j["streams"] if s["codec_type"] == "audio"), None)
    w, h = int(vs["width"]), int(vs["height"])
    rot = 0
    for sd in vs.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(sd["rotation"])
    rot = int(vs.get("tags", {}).get("rotate", rot))
    if abs(rot) % 180 == 90:
        w, h = h, w

    def ratio(s):
        n, d = (s or "0/1").split("/")
        return float(n) / float(d) if float(d) else 0.0

    fps_str = vs.get("avg_frame_rate", "30/1")
    fps = ratio(fps_str)
    if not 10 <= fps <= 120:
        fps_str = vs.get("r_frame_rate", "30/1")
        fps = ratio(fps_str)
    # Округляем «почти 30» (29.98 у iPhone) до ровного значения, чтобы сетка кадров была стабильной
    for std, s in ((24, "24"), (25, "25"), (30, "30"), (50, "50"), (60, "60")):
        if abs(fps - std) < 0.1:
            fps, fps_str = float(std), s
    if abs(fps - 29.97) < 0.02:
        fps_str = "30000/1001"
    return {
        "w": w, "h": h, "fps": fps, "fps_str": fps_str,
        "dur": float(vs.get("duration") or j["format"]["duration"]),
        "vcodec": vs.get("codec_name"), "pix_fmt": vs.get("pix_fmt"),
        "bit_rate": int(vs.get("bit_rate") or 0),
        "color_transfer": vs.get("color_transfer"), "color_primaries": vs.get("color_primaries"),
        "color_space": vs.get("color_space"),
        "hdr": vs.get("color_transfer") in ("arib-std-b67", "smpte2084"),
        "has_audio": a is not None,
        "audio_sr": int(a["sample_rate"]) if a else 0, "audio_ch": int(a.get("channels", 0)) if a else 0,
    }


def color_args(info: dict) -> list:
    """Явно помечаем цвет как SDR Rec.709 — иначе плееры и соцсети иногда «угадывают» и выцветает."""
    return ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]


def decode_audio(video: Path, sr: int = 16000, ch: int = 1) -> np.ndarray:
    """float32, shape (n,) для моно или (n, ch)."""
    need_ffmpeg()
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vn", "-ac", str(ch), "-ar", str(sr),
                        "-f", "f32le", "-"], capture_output=True)
    if r.returncode or not r.stdout:
        die(f"ffmpeg не смог достать звук из {video}:\n{r.stderr.decode()[-600:]}")
    a = np.frombuffer(r.stdout, dtype=np.float32).copy()
    return a if ch == 1 else a.reshape(-1, ch)


def frame_db(audio: np.ndarray, sr: int = 16000, win_s: float = 0.03) -> np.ndarray:
    """Громкость в dBFS с шагом 10 мс (индекс i = время i*0.01 с)."""
    hop, win = int(sr * HOP_S), int(sr * win_s)
    n = max(1, (len(audio) - win) // hop + 1)
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    frames = audio[np.clip(idx, 0, len(audio) - 1)]
    rms = np.sqrt((frames ** 2).mean(axis=1) + 1e-12)
    return 20 * np.log10(rms + 1e-12)


def write_wav(path: Path, audio: np.ndarray, sr: int):
    """float32 (n, ch) -> 24-bit WAV через ffmpeg."""
    a = audio if audio.ndim == 2 else audio[:, None]
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", str(a.shape[1]),
                        "-i", "-", "-c:a", "pcm_s24le", str(path)],
                       input=np.ascontiguousarray(a, dtype=np.float32).tobytes(), capture_output=True)
    if r.returncode:
        die(f"не записал {path}: {r.stderr.decode()[-400:]}")


def frames_sheet(images: list, out: Path, width: int = 360):
    """Склеивает картинки в одну полосу — агенту дешевле посмотреть одну картинку, чем N."""
    if not images:
        return None
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for p in images:
        cmd += ["-i", str(p)]
    n = len(images)
    chains = "".join(f"[{i}:v]scale={width}:-2[s{i}];" for i in range(n))
    stack = "".join(f"[s{i}]" for i in range(n)) + (f"hstack={n}" if n > 1 else "null")
    cmd += ["-filter_complex", chains + stack, str(out)]
    run(cmd, "ffmpeg sheet")
    return out
