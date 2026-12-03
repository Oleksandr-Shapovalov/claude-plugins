#!/usr/bin/env python3
"""Режет одну запись голоса на фразы сценария и готовит voice/voice.json для сборки.

Использование:
    .venv/bin/python scripts/split_voice.py <запись.ogg|m4a|mp3|wav> <папка_проекта> [--cuts 2.68,7.54,...] [--tempo 1.0]

Фразы берутся из scenario.json в порядке: intro.voice, stops[].voice, outro.voice (пустые пропускаются).
Как режет: считает слоги в тексте и слоговые пики в записи, затем динамическим программированием
выбирает N-1 провалов громкости, которые лучше всего совпадают с границами фраз по счёту слогов.
Работает и когда человек читает почти без пауз.

Выход (в <проект>/voice/):
    voice.json          - для build.py: [{dur, env, b64}] (null для пустых фраз)
    phrases/NN.wav      - нарезанные фразы, чтобы послушать
    cuts.json           - времена разрезов и уверенность; разрез можно поправить через --cuts

Зависимости ставит scripts/setup.sh в .venv скилла: numpy, scipy, soundfile, imageio-ffmpeg.
"""
import argparse
import base64
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import numpy as np
    import soundfile as sf
    from scipy.signal import butter, sosfiltfilt, find_peaks
except ImportError:
    sys.exit("Нет зависимостей. Запусти один раз: bash scripts/setup.sh, затем вызывай через .venv/bin/python")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate import syllables  # noqa: E402

SR = 44100
STEP = 0.005  # шаг анализа, с


def ffmpeg_exe() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        sys.exit("Нет ffmpeg. Запусти bash scripts/setup.sh (поставит imageio-ffmpeg в .venv)")


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"ffmpeg упал: {' '.join(cmd[:6])}...\n{r.stderr[-800:]}")


def load(path: Path, tmp: Path):
    ff = ffmpeg_exe()
    raw, proc = tmp / "raw.wav", tmp / "proc.wav"
    run([ff, "-y", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), str(raw)])
    # чистка: срез гула, мягкая компрессия, выравнивание громкости
    run([ff, "-y", "-v", "error", "-i", str(raw), "-af",
         "highpass=f=80,acompressor=threshold=-20dB:ratio=2.5:attack=5:release=80,loudnorm=I=-15:TP=-1.5:LRA=9",
         "-ar", str(SR), "-ac", "1", str(proc)])
    x, _ = sf.read(raw)
    xp, _ = sf.read(proc)
    n = min(len(x), len(xp))
    return x[:n], xp[:n]


def envelope_db(x):
    sos = butter(4, [300, 2500], "bandpass", fs=SR, output="sos")
    y = sosfiltfilt(sos, x)
    hop = int(SR * STEP)
    m = len(y) // hop
    e = np.sqrt(np.mean(y[: m * hop].reshape(m, hop) ** 2, axis=1))
    db = 20 * np.log10(e + 1e-9)
    w = np.hanning(9)
    return np.convolve(db, w / w.sum(), "same")


def choose_cuts(s, counts):
    """Возвращает (cuts_sec, confidence[], peaks_count)."""
    pk, _ = find_peaks(s, distance=int(.09 / STEP), prominence=3, height=np.percentile(s, 40))
    P, N = len(pk), len(counts)
    if P < N * 2:
        sys.exit(f"В записи найдено слишком мало слогов ({P}) для {N} фраз. Это точно нужная запись?")
    total = sum(counts)
    scale = P / total
    cum = np.cumsum(counts)[:-1]
    pred = cum * scale                              # ожидаемый номер пика после границы
    # кандидаты: провал между пиками j и j+1
    vmin, vpos, span, quiet = np.zeros(P - 1), np.zeros(P - 1, int), np.zeros(P - 1), np.zeros(P - 1)
    for j in range(P - 1):
        seg = s[pk[j]:pk[j + 1]]
        k = int(np.argmin(seg))
        vmin[j], vpos[j], span[j] = seg[k], pk[j] + k, (pk[j + 1] - pk[j]) * STEP
        quiet[j] = np.sum(seg < seg[k] + 6) * STEP     # длина тихого участка = пауза
    floor = vmin.min()

    def cost(k, j):
        # близость к ожидаемой границе по слогам + глубина провала + длина паузы
        return .35 * ((j + 1) - pred[k]) ** 2 + .12 * (vmin[j] - floor) - 6 * quiet[j]

    K = N - 1
    INF = 1e18
    dp = np.full((K, P - 1), INF)
    back = np.zeros((K, P - 1), int)
    mingap = [max(1, int(.4 * c * scale)) for c in counts]
    for j in range(P - 1):
        if j + 1 >= mingap[0]:
            dp[0, j] = cost(0, j)
    for k in range(1, K):
        best, arg = INF, -1
        for j in range(P - 1):
            i = j - mingap[k]
            if i >= 0 and dp[k - 1, i] < best:
                best, arg = dp[k - 1, i], i
            if arg >= 0:
                dp[k, j] = best + cost(k, j)
                back[k, j] = arg
    # хвост: после последней границы должно остаться место под последнюю фразу
    tail = [j for j in range(P - 1) if (P - 1 - j) >= mingap[-1]]
    j = min(tail, key=lambda j: dp[K - 1, j])
    chosen = [0] * K
    for k in range(K - 1, -1, -1):
        chosen[k] = j
        j = back[k, j]
    # уверенность: насколько выбранный кандидат лучше соседних вариантов той же границы
    conf = []
    for k, j in enumerate(chosen):
        lo = chosen[k - 1] + 1 if k else 0
        hi = chosen[k + 1] - 1 if k < K - 1 else P - 2
        alts = [cost(k, i) for i in range(lo, hi + 1) if i != j]
        margin = (min(alts) - cost(k, j)) if alts else 9
        conf.append("high" if margin > .8 else "medium" if margin > .3 else "low")
    return [vpos[j] * STEP for j in chosen], conf, P


def speech_bounds(s, dur):
    thr = np.percentile(s, 15) + 8
    vox = np.where(s > thr)[0]
    return max(0, vox[0] * STEP - .05), min(dur, vox[-1] * STEP + .12), thr


def encode(seg_wav: Path, out_base: Path):
    ff = ffmpeg_exe()
    mp3 = out_base.with_suffix(".mp3")
    r = subprocess.run([ff, "-y", "-v", "error", "-i", str(seg_wav), "-b:a", "112k", str(mp3)], capture_output=True)
    if r.returncode == 0:
        return mp3
    m4a = out_base.with_suffix(".m4a")
    run([ff, "-y", "-v", "error", "-i", str(seg_wav), "-c:a", "aac", "-b:a", "128k", str(m4a)])
    return m4a


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("recording")
    ap.add_argument("project")
    ap.add_argument("--cuts", help="ручные времена разрезов в секундах через запятую (N-1 штук)")
    ap.add_argument("--tempo", type=float, default=1.0, help="ускорить/замедлить речь без смены тона, напр. 1.08")
    a = ap.parse_args()
    project = Path(a.project).resolve()
    scn = json.loads((project / "scenario.json").read_text(encoding="utf-8"))
    texts = [scn.get("intro", {}).get("voice", "")] + [s.get("voice", "") for s in scn["stops"]] + [scn.get("outro", {}).get("voice", "")]
    active = [i for i, t in enumerate(texts) if t and t.strip()]
    counts = [max(1, syllables(texts[i])) for i in active]

    out = project / "voice"
    (out / "phrases").mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        x, xp = load(Path(a.recording).resolve(), tmp)
        dur = len(x) / SR
        s = envelope_db(x)
        start, end, thr = speech_bounds(s, dur)
        if a.cuts:
            cuts = [float(v) for v in a.cuts.split(",")]
            if len(cuts) != len(active) - 1:
                sys.exit(f"--cuts: нужно {len(active) - 1} значений, дано {len(cuts)}")
            conf, P = ["manual"] * len(cuts), None
        else:
            cuts, conf, P = choose_cuts(s, counts)
        bounds = [start] + cuts + [end]

        voice = [None] * len(texts)
        report = []
        ff = ffmpeg_exe()
        for n_, i in enumerate(active):
            a0, b0 = bounds[n_], bounds[n_ + 1]
            ia, ib = int(a0 / STEP), int(b0 / STEP)
            v = np.where(s[ia:ib] > thr)[0]
            if len(v):
                a0 = max(a0, (ia + v[0]) * STEP - .04)
                b0 = min(b0, (ia + v[-1]) * STEP + .09)
            z = xp[int(a0 * SR):int(b0 * SR)].copy()
            f = int(SR * .012)
            z[:f] *= np.linspace(0, 1, f)
            z[-f:] *= np.linspace(1, 0, f)
            seg = tmp / f"seg{i}.wav"
            sf.write(seg, z, SR)
            if a.tempo != 1.0:
                seg2 = tmp / f"seg{i}t.wav"
                run([ff, "-y", "-v", "error", "-i", str(seg), "-af", f"atempo={a.tempo}", str(seg2)])
                seg = seg2
            final = out / "phrases" / f"{i:02d}.wav"
            shutil.copy(seg, final)
            enc = encode(seg, tmp / f"enc{i}")
            dec = tmp / f"dec{i}.wav"
            run([ff, "-y", "-v", "error", "-i", str(enc), "-ac", "1", "-ar", str(SR), str(dec)])
            q, _ = sf.read(dec)
            h = SR // 30
            m = len(q) // h
            env = np.sqrt(np.mean(q[: m * h].reshape(m, h) ** 2, axis=1))
            env = np.clip(env / (np.percentile(env, 95) + 1e-9), 0, 1)
            voice[i] = {"dur": round(len(q) / SR, 3), "env": [round(float(e), 2) for e in env],
                        "b64": base64.b64encode(enc.read_bytes()).decode()}
            report.append({"phrase": i, "text": texts[i], "from": round(a0, 2), "to": round(b0, 2), "dur": voice[i]["dur"],
                           "cut_confidence": conf[n_ - 1] if n_ else None})

    (out / "voice.json").write_text(json.dumps(voice, separators=(",", ":")), encoding="utf-8")
    (out / "cuts.json").write_text(json.dumps({"recording": str(a.recording), "cuts": [round(c, 2) for c in cuts], "confidence": conf,
                                               "syllables_text": sum(counts), "syllable_peaks": P, "phrases": report},
                                              ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Запись: {dur:.1f} c, речь {start:.2f}–{end:.2f} c" + (f", слоговых пиков {P} при {sum(counts)} слогах в тексте" if P else ""))
    if P and not .75 < P / sum(counts) < 1.25:
        print("ВНИМАНИЕ: число слогов в записи сильно отличается от текста. Возможно, прочитан другой текст.")
    for r in report:
        flag = "" if r["cut_confidence"] in (None, "high", "manual") else f"  <- разрез перед фразой: {r['cut_confidence']}"
        print(f"  {r['phrase']:02d}  {r['from']:6.2f}–{r['to']:6.2f}  {r['dur']:.2f} c  {r['text'][:48]}{flag}")
    print(f"Готово: {out / 'voice.json'}. Послушать фразы: {out / 'phrases'}. Дальше: python3 scripts/build.py {project}")


if __name__ == "__main__":
    main()
