#!/usr/bin/env python3
"""Звук говорящего ролика: чистка, плотность, музыка, громкость под соцсети. Видео копируется без перекодирования.

  PY audio.py IN.mov -o 02_audio.mov [--denoise light|medium|strong|off] [--no-compress]
              [--music track.mp3 --music-lufs -26] [--lufs -14] [--tp -1.5]
  PY audio.py IN.mov --measure        — только измерить громкость

Цепочка голоса: highpass 80 Гц → afftdn (шумоподавление по спектру) → мягкий компрессор → [+ музыка] →
двухпроходный loudnorm до -14 LUFS (как ждут Reels/TikTok/Shorts) с пиком не выше -1.5 dBTP.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
from vstudio import media  # noqa: E402

DENOISE = {
    "off": "",
    "light": "afftdn=nr=8:nf=-50:tn=1",
    "medium": "afftdn=nr=14:nf=-45:tn=1",
    "strong": "afftdn=nr=22:nf=-40:tn=1",
}
COMPRESS = "acompressor=threshold=-21dB:ratio=2.5:attack=8:release=160:makeup=2:knee=4"


def voice_chain(a):
    parts = ["highpass=f=80"]
    if DENOISE[a.denoise]:
        parts.append(DENOISE[a.denoise])
    if not a.no_compress:
        parts.append(COMPRESS)
    return ",".join(parts)


def graph(a, dur, loudnorm):
    """Возвращает filter_complex и число аудиовходов."""
    v = f"[0:a]aresample=48000,{voice_chain(a)}[voice]"
    if not a.music:
        return f"{v};[voice]{loudnorm}[out]"
    fade_st = max(0.0, dur - a.music_fade)
    m = (f"[1:a]aresample=48000,loudnorm=I={a.music_lufs}:TP=-3:LRA=7,atrim=0:{dur:.3f},"
         f"afade=t=in:d=0.6,afade=t=out:st={fade_st:.3f}:d={a.music_fade}[mus]")
    return f"{v};{m};[voice][mus]amix=inputs=2:duration=first:normalize=0[mix];[mix]{loudnorm}[out]"


def inputs(a):
    cmd = ["-i", a.input]
    if a.music:
        cmd += ["-stream_loop", "-1", "-i", a.music]
    return cmd


def measure(a, dur, chain_out=True):
    ln = f"loudnorm=I={a.lufs}:TP={a.tp}:LRA=11:print_format=json"
    fc = graph(a, dur, ln) if chain_out else f"[0:a]{ln}[out]"
    r = media.run(["ffmpeg", "-hide_banner", "-nostats", *inputs(a), "-filter_complex", fc,
                   "-map", "[out]", "-f", "null", "-"], "ffmpeg loudnorm (замер)")
    m = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr)
    if not m:
        media.die("не удалось прочитать замер loudnorm")
    return json.loads(m[-1])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--denoise", choices=list(DENOISE), default="light")
    ap.add_argument("--no-compress", action="store_true")
    ap.add_argument("--music", type=Path, help="фоновый трек (зациклится, если короче ролика)")
    ap.add_argument("--music-lufs", type=float, default=-26.0, help="громкость музыки под голосом")
    ap.add_argument("--music-fade", type=float, default=2.0, help="затухание музыки в конце, с")
    ap.add_argument("--lufs", type=float, default=-14.0)
    ap.add_argument("--tp", type=float, default=-1.5, help="максимальный истинный пик, dBTP")
    ap.add_argument("--measure", action="store_true", help="только измерить исходник")
    a = ap.parse_args()

    info = media.probe(a.input)
    if not info["has_audio"]:
        media.die("в файле нет звука")
    if a.measure:
        m = measure(a, info["dur"], chain_out=False)
        print(f"громкость {m['input_i']} LUFS, пик {m['input_tp']} dBTP, динамика LRA {m['input_lra']}, "
              f"порог шума {m['input_thresh']}")
        return

    out = a.out or a.input.with_name(a.input.stem + "_audio.mov")
    if out.suffix.lower() != ".mov":
        media.die("выход должен быть .mov (звук хранится без потерь, PCM)")
    m = measure(a, info["dur"])
    ln = (f"loudnorm=I={a.lufs}:TP={a.tp}:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}"
          f":measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}"
          f":linear=true,aresample=48000")
    media.run(["ffmpeg", "-v", "error", "-y", *inputs(a), "-filter_complex", graph(a, info["dur"], ln),
               "-map", "0:v", "-map", "[out]", "-c:v", "copy", "-c:a", "pcm_s24le", "-ar", "48000",
               "-t", f"{info['dur']:.3f}", out], "ffmpeg audio")
    after = measure(argparse.Namespace(**{**vars(a), "input": out, "music": None}), info["dur"], chain_out=False)
    print(f"до обработки: {m['input_i']} LUFS → после: {after['input_i']} LUFS, пик {after['input_tp']} dBTP")
    print(f"OK: {out}")


if __name__ == "__main__":
    main()
