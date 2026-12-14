import os
import json
import time
import math
import base64
import asyncio
import subprocess
import urllib.request
import urllib.error
from datetime import datetime, timezone, timedelta
import edge_tts
from playwright.async_api import async_playwright

# ==============================================================================
# KONFIGURASI UTAMA (720x1280 @ 30fps - Durasi > 65 Detik, Multi-Scene Dinamis)
# ==============================================================================
WIDTH = 720
HEIGHT = 1280
FPS = 30
MIN_DURATION_SEC = 65.0
WIB = timezone(timedelta(hours=7))

FB_PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
FB_ACCESS_TOKEN = os.environ.get("FB_ACCESS_TOKEN", "").strip()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

HISTORY_FILE = "riwayat_nasihat.json"
STATUS_FILE = "status_nasihat.json"

def log(msg):
    print(msg, flush=True)

# ==============================================================================
# 1. MANAJEMEN JADWAL WIB & ANTI-DUPLIKAT
# ==============================================================================
def load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def cek_jadwal_wib(now_wib):
    jam = now_wib.hour
    tgl = now_wib.strftime("%Y-%m-%d")

    if 10 <= jam < 16:
        return f"{tgl}_shift1_1200", "ekonomi", "12:00 WIB"
    elif 16 <= jam < 20:
        return f"{tgl}_shift2_1830", "rumah_tangga", "18:30 WIB"
    else:
        return f"{tgl}_shift3_2130", "beban_hidup", "21:30 WIB"

def deteksi_model_terupdate():
    """Mendeteksi model teks Gemini terbaru (seri 3.x & 2.5) dari API key."""
    ditemukan = []
    kata_terlarang = (
        "tts", "audio", "image", "vision", "embedding", "aqa",
        "imagen", "veo", "gemma", "robotics", "computer-use", "1.0", "1.5"
    )
    for api_ver in ("v1beta", "v1"):
        try:
            url = f"https://generativelanguage.googleapis.com/{api_ver}/models?key={GEMINI_API_KEY}"
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                for m in data.get("models", []):
                    methods = m.get("supportedGenerationMethods", [])
                    name = m.get("name", "").replace("models/", "")
                    lower_name = name.lower()
                    if (
                        "generateContent" in methods
                        and "gemini" in lower_name
                        and not any(bad in lower_name for bad in kata_terlarang)
                    ):
                        item = (api_ver, name)
                        if item not in ditemukan:
                            ditemukan.append(item)
        except Exception:
            pass

    def skor_versi(item):
        ver, nama = item
        skor = 0
        if "gemini-3" in nama:
            skor += 100
        elif "gemini-2.5" in nama:
            skor += 80
        elif "gemini-2.0" in nama:
            skor += 50
        if "flash" in nama and "lite" not in nama:
            skor += 15
        elif "pro" in nama:
            skor += 12
        if ver == "v1beta":
            skor += 2
        return -skor

    ditemukan.sort(key=skor_versi)
    if ditemukan:
        log(f"[AI Discovery] Model terupdate aktif: {[f'{v}/{m}' for v, m in ditemukan[:6]]}")
    return ditemukan

def call_gemini(prompt, temperature=0.85):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY belum diset di GitHub Secrets!")

    daftar_kandidat = [
        ("v1beta", "gemini-3-flash-preview"),
        ("v1beta", "gemini-2.5-flash"),
        ("v1", "gemini-2.5-flash"),
        ("v1beta", "gemini-2.5-pro"),
        ("v1beta", "gemini-2.5-flash-lite"),
        ("v1beta", "gemini-2.0-flash"),
    ]

    last_err = None
    sudah_discovery = False
    idx = 0

    while idx < len(daftar_kandidat):
        api_ver, model = daftar_kandidat[idx]
        idx += 1
        url = f"https://generativelanguage.googleapis.com/{api_ver}/models/{model}:generateContent?key={GEMINI_API_KEY}"
        payload = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": temperature}
        }).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})

        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                res = json.loads(resp.read().decode("utf-8"))
                log(f"[Gemini Brain] Menggunakan model terupdate: {api_ver}/{model}")
                return res["candidates"][0]["content"]["parts"][0]["text"].strip()
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code} ({api_ver}/{model})"
            if e.code in (429, 503):
                time.sleep(2)
        except Exception as e:
            last_err = str(e)

        if idx == len(daftar_kandidat) and not sudah_discovery:
            sudah_discovery = True
            for item in deteksi_model_terupdate():
                if item not in daftar_kandidat:
                    daftar_kandidat.append(item)

    raise RuntimeError(f"Semua model Gemini gagal dipanggil. Error terakhir: {last_err}")

# ==============================================================================
# 2. KARYAWAN AI #1: SUTRADARA FILM PENDEK (10-14 SCENE DINAMIS, DURASI > 1 MENIT)
# ==============================================================================
def riset_ide_dan_storyboard(tema, history):
    riwayat_judul = history.get("used_titles", [])[-45:]
    deskripsi_pilar = {
        "ekonomi": "tekanan ekonomi keluarga, dompet menipis di akhir bulan, cicilan, usaha sepi, dan perjuangan ikhtiar menjemput rezeki",
        "rumah_tangga": "masalah rumah tangga, salah paham suami-istri, lelah mengurus rumah & anak, menahan ego, dan menjaga keutuhan keluarga",
        "beban_hidup": "beban hidup berat, kelelahan batin, rasa tertinggal dari orang lain, overthinking tengah malam, dan kekuatan untuk pulih"
    }[tema]

    prompt = f"""Kamu adalah Sutradara Film Pendek & Penulis Monolog Emosional Indonesia.
Buatkan 1 konsep video Reels vertikal berdurasi WAJIB LEBIH DARI 1 MENIT (target 70 - 85 detik, total 145 - 175 kata) bertema: {deskripsi_pilar}.
DILARANG mengulang judul yang mirip dengan: {json.dumps(riwayat_judul, ensure_ascii=False)}.

ATURAN PENTING CERITA & VISUAL:
1. Pecah cerita menjadi 10 sampai 13 SCENE VISUAL BERBEDA yang mengalir seperti film pendek sesuai perkembangan cerita (bukan hanya 4 scene, dan jangan mengulang latar/sudut kamera yang sama berturut-turut!).
2. Tulis kalimat narasi yang sangat menyentuh, membumi, seperti curhat hangat dari hati ke hati. Gunakan tanda baca koma (,) untuk jeda napas pendek dan elipsis (...) untuk jeda haru.
3. Setiap scene memiliki arahan akting suara dan komposisi visual masing-masing.

Balas HANYA JSON valid (tanpa ```json) dengan struktur:
{{
  "judul": "Judul puitis 4-6 kata",
  "suara": "pilih salah satu: id-ID-GadisNeural atau id-ID-ArdiNeural",
  "caption_fb": "Caption Facebook Reels 2 baris yang hangat + 4 hashtag relevan",
  "scenes": [
    {{
      "akting": "pilih salah satu: bisik_lelah | tertahan_haru | renung_dalam | hangat_menguatkan | penuh_harap",
      "narasi": "1 kalimat monolog 12-17 kata yang mengalir alami.",
      "latar": "pilih salah satu sesuai alur cerita: hujan_jendela | meja_tagihan | kamar_tengah_malam | ruang_tamu_redup | teras_malam | dapur_sepi | balkon_subuh | fajar_hangat",
      "kamera": "pilih salah satu: wide_zoom_in | medium_shot | closeup_wajah | closeup_detail | pan_kanan | zoom_out_lega",
      "pose": "pilih salah satu: menunduk_lelah | pijat_kening | tatap_jendela | peluk_lutut | pasangan_renggang | pasangan_menoleh | pasangan_mendekat | tarik_napas_lega | angkat_wajah_tenang",
      "gender": "pria atau wanita"
    }}
  ]
}}"""

    raw = call_gemini(prompt, temperature=0.9)
    raw = raw.replace("```json", "").replace("```", "").strip()
    s_idx, e_idx = raw.find("{"), raw.rfind("}")
    if s_idx != -1 and e_idx != -1:
        raw = raw[s_idx:e_idx + 1]
    data = json.loads(raw)
    data["tema"] = tema

    # Pastikan jumlah scene minimal 10 agar alur film pendek kaya dan berdurasi > 1 menit
    while len(data["scenes"]) < 10:
        data["scenes"].append({
            "akting": "penuh_harap",
            "narasi": "Tarik napas pelan malam ini... esok pagi akan selalu membawa kekuatan baru untukmu melangkah.",
            "latar": "fajar_hangat",
            "kamera": "zoom_out_lega",
            "pose": "angkat_wajah_tenang",
            "gender": data["scenes"][-1].get("gender", "wanita")
        })

    log(f"[Sutradara AI] Storyboard siap: '{data['judul']}' ({len(data['scenes'])} scene dinamis)")
    return data

# ==============================================================================
# 3. KARYAWAN AI #2: STUDIO VOKAL AKTING + MASTERING AUDIO (ANTI-ROBOT)
# ==============================================================================
async def rekam_studio_vokal(storyboard, out_mp3="voice.mp3"):
    suara_utama = storyboard.get("suara", "id-ID-GadisNeural")
    if suara_utama not in ("id-ID-GadisNeural", "id-ID-ArdiNeural"):
        suara_utama = "id-ID-GadisNeural"
    suara_cadangan = "id-ID-ArdiNeural" if suara_utama == "id-ID-GadisNeural" else "id-ID-GadisNeural"

    # Parameter akting vokal per emosi agar terdengar manusiawi dan penuh perasaan
    akting_cfg = {
        "bisik_lelah":       {"rate": "-15%", "pitch": "-4Hz", "jeda": 0.75},
        "tertahan_haru":     {"rate": "-13%", "pitch": "-3Hz", "jeda": 0.70},
        "renung_dalam":      {"rate": "-10%", "pitch": "-2Hz", "jeda": 0.60},
        "hangat_menguatkan": {"rate": "-7%",  "pitch": "-1Hz", "jeda": 0.55},
        "penuh_harap":       {"rate": "-5%",  "pitch": "+1Hz", "jeda": 0.80}
    }

    concat_list = []
    subtitles = []
    scene_timings = []
    current_time = 0.0

    scenes = storyboard["scenes"]
    idx = 0
    while idx < len(scenes):
        sc = scenes[idx]
        akting = sc.get("akting", "renung_dalam")
        cfg = akting_cfg.get(akting, akting_cfg["renung_dalam"])
        teks = sc["narasi"].strip()

        seg_mp3 = f"_seg_{idx}.mp3"
        seg_wav = f"_seg_{idx}.wav"
        jeda_wav = f"_jeda_{idx}.wav"

        sukses = False
        words = []
        for attempt in range(1, 5):
            voice_use = suara_utama if attempt <= 2 else suara_cadangan
            try:
                words = []
                comm = edge_tts.Communicate(
                    text=teks,
                    voice=voice_use,
                    rate=cfg["rate"],
                    pitch=cfg["pitch"]
                )
                with open(seg_mp3, "wb") as f:
                    async for chunk in comm.stream():
                        if chunk["type"] == "audio":
                            f.write(chunk["data"])
                        elif chunk["type"] == "WordBoundary":
                            st = chunk["offset"] / 10_000_000.0
                            dur = chunk["duration"] / 10_000_000.0
                            words.append({"text": chunk["text"], "start": st, "end": st + dur})
                if os.path.exists(seg_mp3) and os.path.getsize(seg_mp3) > 800:
                    sukses = True
                    break
            except Exception as e:
                log(f"[Studio Vokal] Retry segmen {idx+1} percobaan {attempt}: {e}")
                await asyncio.sleep(1.5 * attempt)

        if not sukses:
            raise RuntimeError(f"Gagal merekam segmen vokal ke-{idx+1}")

        # Konversi ke WAV 44.1kHz stereo
        subprocess.run([
            "ffmpeg", "-y", "-i", seg_mp3, "-ar", "44100", "-ac", "2", seg_wav
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        seg_dur = float(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", seg_wav
        ]).decode().strip())

        jeda_dur = cfg["jeda"]
        subprocess.run([
            "ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
            "-t", str(jeda_dur), jeda_wav
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        concat_list.append(seg_wav)
        concat_list.append(jeda_wav)

        scene_start = current_time
        scene_end = current_time + seg_dur + jeda_dur
        scene_timings.append({
            "index": idx,
            "start": scene_start,
            "end": scene_end,
            "latar": sc.get("latar", "hujan_jendela"),
            "kamera": sc.get("kamera", "wide_zoom_in"),
            "pose": sc.get("pose", "menunduk_lelah"),
            "gender": sc.get("gender", "wanita"),
            "akting": akting
        })

        # Sinkronisasi subtitle
        if words:
            buf, st_w = [], current_time + words[0]["start"]
            for w in words:
                buf.append(w["text"])
                if len(buf) >= 4 or w["text"].endswith((".", ",", "?", "!")):
                    subtitles.append({
                        "start": st_w,
                        "end": current_time + w["end"] + 0.18,
                        "text": " ".join(buf)
                    })
                    buf, st_w = [], current_time + w["end"]
            if buf:
                subtitles.append({"start": st_w, "end": current_time + seg_dur, "text": " ".join(buf)})
        else:
            kata = teks.split()
            grup = [" ".join(kata[j:j+4]) for j in range(0, len(kata), 4)]
            d_sub = seg_dur / max(1, len(grup))
            for k, g in enumerate(grup):
                subtitles.append({
                    "start": current_time + k * d_sub,
                    "end": current_time + (k + 1) * d_sub,
                    "text": g
                })

        current_time = scene_end
        idx += 1

        # Penjaga durasi wajib > 1 menit (minimal 65 detik): tambahkan scene renungan jika masih kurang
        if idx == len(scenes) and current_time < MIN_DURATION_SEC and len(scenes) < 16:
            scenes.append({
                "akting": "penuh_harap",
                "narasi": "Ingatlah, kamu tidak pernah benar-benar sendirian... pelan-pelan semua badai ini pasti akan berlalu.",
                "latar": "fajar_hangat",
                "kamera": "zoom_out_lega",
                "pose": "angkat_wajah_tenang",
                "gender": sc.get("gender", "wanita")
            })

    # Gabungkan semua segmen & lakukan Vocal Mastering (Warm EQ + De-esser + Intimate Room Reverb)
    with open("_concat.txt", "w", encoding="utf-8") as cf:
        for fn in concat_list:
            cf.write(f"file '{os.path.abspath(fn)}'\n")

    vocal_master_filter = (
        "highpass=f=85,"
        "equalizer=f=220:width_type=o:width=1.4:g=3.5,"    # Kehangatan suara dada
        "equalizer=f=4800:width_type=o:width=1.2:g=-3.8,"   # Pangkas desis tajam khas TTS robot
        "equalizer=f=7500:width_type=o:width=1.5:g=-2.5,"   # Lembutkan frekuensi tinggi
        "acompressor=threshold=-18dB:ratio=2.5:attack=15:release=180,"
        "aecho=0.85:0.88:28:0.14"                           # Intimate room reverb halus
    )

    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "_concat.txt",
        "-af", vocal_master_filter,
        "-c:a", "libmp3lame", "-b:a", "192k", out_mp3
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    log(f"[Studio Vokal Mastering] Selesai! Total durasi {current_time:.1f} detik ({len(scene_timings)} scenes).")
    return current_time, subtitles, scene_timings

def buat_musik_piano_dan_string(durasi, out_wav="bgm.wav"):
    """
    Mensintesis instrumen akor piano melankolis + ambient string pad (Am - F - C - G)
    dengan reverb hangat untuk mengiringi monolog > 1 menit.
    """
    d = durasi + 1.5
    expr = (
        "0.20*sin(2*PI*t*(if(lt(mod(t,16),4),220.00,if(lt(mod(t,16),8),174.61,if(lt(mod(t,16),12),261.63,196.00)))))*"
        "exp(-0.95*mod(t,4)) + "
        "0.13*sin(2*PI*t*(if(lt(mod(t,16),4),261.63,if(lt(mod(t,16),8),220.00,if(lt(mod(t,16),12),329.63,246.94)))))*"
        "exp(-0.80*mod(t,4)) + "
        "0.09*sin(2*PI*t*(if(lt(mod(t,16),4),329.63,if(lt(mod(t,16),8),261.63,if(lt(mod(t,16),12),392.00,293.66)))))*"
        "exp(-0.65*mod(t,4)) + "
        "0.06*sin(2*PI*t*110.00)"
    )
    cmd = [
        "ffmpeg", "-y", "-f", "lavfi",
        "-i", f"aevalsrc='{expr}':s=44100:d={d}",
        "-af", f"lowpass=f=640,aecho=0.8:0.88:75:0.38,afade=t=in:st=0:d=2.2,afade=t=out:st={max(0.5, d-2.5)}:d=2.5,volume=0.34",
        out_wav
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    log("[Musik Studio] Aransemen piano & ambient string selesai diracik.")

# ==============================================================================
# 4. STUDIO VISUAL MULTI-SCENE DINAMIS (8 LATAR RUANGAN + 6 KAMERA + 9 POSE)
# ==============================================================================
def build_multiscene_html(storyboard, durasi, subtitles, scene_timings):
    subs_json = json.dumps(subtitles, ensure_ascii=False)
    scenes_json = json.dumps(scene_timings, ensure_ascii=False)
    judul_json = json.dumps(storyboard["judul"], ensure_ascii=False)

    html = f"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ width: {WIDTH}px; height: {HEIGHT}px; overflow: hidden; background: #080b10; }}
  canvas {{ display: block; width: {WIDTH}px; height: {HEIGHT}px; }}
</style>
</head>
<body>
<canvas id="stage" width="{WIDTH}" height="{HEIGHT}"></canvas>
<script>
const W = {WIDTH}, H = {HEIGHT};
const DURATION = {durasi:.3f};
const JUDUL = {judul_json};
const SUBS = {subs_json};
const SCENES = {scenes_json};

const canvas = document.getElementById('stage');
const ctx = canvas.getContext('2d');

const rainDrops = Array.from({{length: 95}}, (_, i) => ({{
  x: (i * 83) % W,
  y: (i * 157) % H,
  len: 14 + (i % 4) * 6,
  spd: 420 + (i % 5) * 90
}}));

const dustMotes = Array.from({{length: 40}}, (_, i) => ({{
  x: (i * 131) % W,
  y: (i * 197) % H,
  r: 1.5 + (i % 3) * 1.2,
  phase: i * 0.7
}}));

function lerp(a, b, t) {{ return a + (b - a) * Math.max(0, Math.min(1, t)); }}
function easeInOut(t) {{ t = Math.max(0, Math.min(1, t)); return t < 0.5 ? 2*t*t : -1+(4-2*t)*t; }}

function drawExpressiveHuman(ctx, cfg) {{
  const {{
    x, y, scale = 1, facing = 1,
    t = 0, localProgress = 0,
    pose = 'menunduk_lelah',
    gender = 'wanita',
    shirtColor = '#3a4d66',
    rimLight = 'rgba(255, 200, 130, 0.35)'
  }} = cfg;

  const isFemale = (gender === 'wanita');
  const breath = Math.sin(t * 2.1);
  const blinkCycle = (t + (facing > 0 ? 0 : 1.7)) % 4.1;
  const isBlinking = (blinkCycle > 3.85 && blinkCycle < 4.02);
  const relief = easeInOut(localProgress);

  let headAngle = 0.22, shoulderY = 10, browTilt = -0.22, mouthCurve = -2;
  if (pose === 'menunduk_lelah' || pose === 'pijat_kening' || pose === 'peluk_lutut') {{
    headAngle = lerp(0.34, 0.16, relief);
    shoulderY = lerp(15, 7, relief);
    browTilt = lerp(-0.30, -0.15, relief);
    mouthCurve = lerp(-4, -1, relief);
  }} else if (pose === 'tatap_jendela' || pose === 'pasangan_renggang') {{
    headAngle = lerp(0.12, -0.02, relief);
    shoulderY = lerp(8, 2, relief);
    browTilt = lerp(-0.18, 0.02, relief);
    mouthCurve = lerp(-2, 2, relief);
  }} else {{
    headAngle = lerp(0.08, -0.07, relief);
    shoulderY = lerp(5, -3, relief);
    browTilt = lerp(-0.08, 0.09, relief);
    mouthCurve = lerp(0, 6, relief);
  }}

  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale * facing, scale);

  // Bayangan lembut
  ctx.fillStyle = 'rgba(0,0,0,0.36)';
  ctx.beginPath();
  ctx.ellipse(0, 175, 92, 22, 0, 0, Math.PI * 2);
  ctx.fill();

  // Torso
  ctx.save();
  ctx.translate(0, breath * 4);
  ctx.fillStyle = shirtColor;
  ctx.beginPath();
  ctx.moveTo(-64, 170);
  ctx.quadraticCurveTo(-72, 40 + shoulderY * 0.5, -42, 10 + shoulderY);
  ctx.quadraticCurveTo(0, -4 + shoulderY, 42, 10 + shoulderY);
  ctx.quadraticCurveTo(72, 40 + shoulderY * 0.5, 64, 170);
  ctx.closePath();
  ctx.fill();

  ctx.strokeStyle = rimLight;
  ctx.lineWidth = 4;
  ctx.stroke();

  // Leher
  ctx.fillStyle = '#cf9674';
  ctx.beginPath();
  ctx.roundRect(-13, -18 + shoulderY, 26, 34, 10);
  ctx.fill();

  // Kepala
  ctx.save();
  ctx.translate(5, -28 + shoulderY);
  ctx.rotate(headAngle + breath * 0.02);

  ctx.fillStyle = '#181a22';
  if (isFemale) {{
    ctx.beginPath();
    ctx.ellipse(-10, -12, 48, 62, -0.08, 0, Math.PI * 2);
    ctx.fill();
  }}

  ctx.fillStyle = '#eab694';
  ctx.beginPath();
  ctx.ellipse(2, -28, 35, 41, 0, 0, Math.PI * 2);
  ctx.fill();

  const wind = Math.sin(t * 1.6) * 3.5;
  ctx.fillStyle = '#181a22';
  ctx.beginPath();
  ctx.moveTo(-34, -26);
  ctx.quadraticCurveTo(-36, -74, 8, -72);
  ctx.quadraticCurveTo(42, -68, 38, -32 + wind * 0.4);
  ctx.quadraticCurveTo(22, -48, 5, -42 + wind);
  ctx.quadraticCurveTo(-14, -46, -26, -18);
  ctx.closePath();
  ctx.fill();

  // Alis
  ctx.save();
  ctx.translate(18, -36);
  ctx.rotate(browTilt);
  ctx.strokeStyle = '#181a22';
  ctx.lineWidth = 3.6;
  ctx.lineCap = 'round';
  ctx.beginPath();
  ctx.moveTo(-9, 0); ctx.lineTo(9, 0);
  ctx.stroke();
  ctx.restore();

  // Mata
  ctx.strokeStyle = '#1f1c24';
  ctx.lineWidth = 3.4;
  ctx.lineCap = 'round';
  ctx.beginPath();
  if (isBlinking || pose === 'menunduk_lelah' || pose === 'pijat_kening') {{
    ctx.moveTo(9, -24); ctx.quadraticCurveTo(18, -19, 27, -24);
  }} else {{
    ctx.moveTo(9, -24); ctx.quadraticCurveTo(18, -29, 27, -24);
  }}
  ctx.stroke();

  // Mulut
  ctx.strokeStyle = '#99554a';
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(11, -5);
  ctx.quadraticCurveTo(19, -5 + mouthCurve, 26, -6);
  ctx.stroke();

  ctx.restore(); // Kepala

  // Lengan & Tangan
  ctx.strokeStyle = shirtColor;
  ctx.lineWidth = 25;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';

  if (pose === 'pijat_kening') {{
    const hx = lerp(30, 36, relief);
    const hy = lerp(-44, -20, relief);
    ctx.beginPath();
    ctx.moveTo(22, 26 + shoulderY);
    ctx.quadraticCurveTo(60, 75, 48, 128);
    ctx.lineTo(hx, hy);
    ctx.stroke();
    ctx.fillStyle = '#eab694';
    ctx.beginPath();
    ctx.arc(hx, hy, 12, 0, Math.PI * 2);
    ctx.fill();
  }} else if (pose === 'tatap_jendela' || pose === 'peluk_lutut') {{
    ctx.beginPath();
    ctx.moveTo(14, 28 + shoulderY);
    ctx.quadraticCurveTo(50, 72, 32, 102);
    ctx.stroke();
    ctx.fillStyle = '#eab694';
    ctx.beginPath();
    ctx.arc(32, 102, 11, 0, Math.PI * 2);
    ctx.fill();
  }} else {{
    const reach = lerp(16, 44, relief);
    ctx.beginPath();
    ctx.moveTo(18, 28 + shoulderY);
    ctx.quadraticCurveTo(42, 82, reach, 132);
    ctx.stroke();
    ctx.fillStyle = '#eab694';
    ctx.beginPath();
    ctx.arc(reach, 132, 11, 0, Math.PI * 2);
    ctx.fill();
  }}

  ctx.restore(); // Torso
  ctx.restore();
}}

function drawSingleScene(ctx, scene, t) {{
  const dur = Math.max(0.1, scene.end - scene.start);
  const localP = Math.max(0, Math.min(1, (t - scene.start) / dur));

  ctx.save();
  let camScale = 1.0, camX = 0, camY = 0;
  if (scene.kamera === 'wide_zoom_in') {{
    camScale = lerp(1.0, 1.09, localP);
  }} else if (scene.kamera === 'closeup_wajah') {{
    camScale = lerp(1.22, 1.30, localP);
    camY = -55;
  }} else if (scene.kamera === 'closeup_detail') {{
    camScale = lerp(1.28, 1.36, localP);
    camX = -35; camY = 35;
  }} else if (scene.kamera === 'pan_kanan') {{
    camScale = 1.08;
    camX = lerp(-28, 28, localP);
  }} else if (scene.kamera === 'medium_shot') {{
    camScale = lerp(1.10, 1.15, localP);
  }} else {{
    camScale = lerp(1.14, 1.0, localP);
  }}

  ctx.translate(W / 2 + camX, H / 2 + camY);
  ctx.scale(camScale, camScale);
  ctx.translate(-W / 2, -H / 2);

  const isWarm = (scene.latar === 'fajar_hangat' || scene.latar === 'balkon_subuh');
  const bg = ctx.createLinearGradient(0, 0, 0, H);
  if (isWarm) {{
    bg.addColorStop(0, '#2c223b');
    bg.addColorStop(0.48, '#5e3c4a');
    bg.addColorStop(0.78, '#915c4e');
    bg.addColorStop(1, '#1a141c');
  }} else if (scene.latar === 'kamar_tengah_malam') {{
    bg.addColorStop(0, '#070a12');
    bg.addColorStop(0.6, '#101726');
    bg.addColorStop(1, '#06080d');
  }} else if (scene.latar === 'ruang_tamu_redup' || scene.latar === 'teras_malam') {{
    bg.addColorStop(0, '#181421');
    bg.addColorStop(0.6, '#282036');
    bg.addColorStop(1, '#110e17');
  }} else {{
    bg.addColorStop(0, '#0c131f');
    bg.addColorStop(0.6, '#172438');
    bg.addColorStop(1, '#0a0e17');
  }}
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);

  // Cahaya ambient
  const glow = ctx.createRadialGradient(W * 0.5, H * 0.42, 20, W * 0.5, H * 0.42, 470);
  glow.addColorStop(0, isWarm ? 'rgba(255, 198, 118, 0.52)' : 'rgba(255, 185, 110, 0.22)');
  glow.addColorStop(1, 'rgba(255, 185, 110, 0)');
  ctx.fillStyle = glow;
  ctx.fillRect(0, 0, W, H);

  // Jendela
  ctx.fillStyle = isWarm ? '#3d293a' : '#080d14';
  ctx.fillRect(85, 155, 550, 410);
  ctx.strokeStyle = isWarm ? '#523a49' : '#263042';
  ctx.lineWidth = 12;
  ctx.strokeRect(85, 155, 550, 410);
  ctx.beginPath();
  ctx.moveTo(360, 155); ctx.lineTo(360, 565);
  ctx.moveTo(85, 360); ctx.lineTo(635, 360);
  ctx.stroke();

  // Jam dinding jika latar kamar tengah malam
  if (scene.latar === 'kamar_tengah_malam') {{
    ctx.strokeStyle = 'rgba(200, 215, 240, 0.35)';
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.arc(165, 110, 32, 0, Math.PI * 2);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(165, 110); ctx.lineTo(175, 92);
    ctx.moveTo(165, 110); ctx.lineTo(165, 134);
    ctx.stroke();
  }}

  // Matahari / Bulan
  ctx.fillStyle = isWarm ? 'rgba(255, 222, 145, 0.92)' : 'rgba(240, 245, 255, 0.72)';
  ctx.beginPath();
  ctx.arc(515, isWarm ? 325 - localP * 48 : 235, isWarm ? 44 : 23, 0, Math.PI * 2);
  ctx.fill();

  // Partikel hujan / debu cahaya
  ctx.save();
  ctx.beginPath();
  ctx.rect(90, 160, 540, 400);
  ctx.clip();
  if (!isWarm) {{
    ctx.strokeStyle = 'rgba(175, 215, 255, 0.28)';
    ctx.lineWidth = 1.6;
    rainDrops.forEach(r => {{
      const ry = 160 + ((r.y + t * r.spd) % 400);
      const rx = 90 + ((r.x + t * 25) % 540);
      ctx.beginPath();
      ctx.moveTo(rx, ry);
      ctx.lineTo(rx - 4, ry + r.len);
      ctx.stroke();
    }});
  }} else {{
    dustMotes.forEach(m => {{
      const mx = 90 + ((m.x + Math.sin(t + m.phase) * 25 + 540) % 540);
      const my = 160 + ((m.y - t * 18 + 400) % 400);
      ctx.fillStyle = 'rgba(255, 232, 170, 0.48)';
      ctx.beginPath();
      ctx.arc(mx, my, m.r, 0, Math.PI * 2);
      ctx.fill();
    }});
  }}
  ctx.restore();

  // Karakter & Properti sesuai latar
  const isCouple = scene.pose.startsWith('pasangan');
  if (isCouple) {{
    ctx.fillStyle = '#251e30';
    ctx.beginPath();
    ctx.roundRect(70, 585, 580, 175, 30);
    ctx.fill();

    const gap = scene.pose === 'pasangan_mendekat' ? lerp(24, 4, localP) : (scene.pose === 'pasangan_menoleh' ? 22 : 42);
    drawExpressiveHuman(ctx, {{
      x: 270 - gap, y: 545, scale: 1.24, facing: 1,
      t, localProgress: localP, pose: scene.pose, gender: 'pria',
      shirtColor: '#374c66'
    }});
    drawExpressiveHuman(ctx, {{
      x: 450 + gap, y: 552, scale: 1.18, facing: -1,
      t, localProgress: localP, pose: scene.pose, gender: 'wanita',
      shirtColor: '#7d4959'
    }});
  }} else {{
    drawExpressiveHuman(ctx, {{
      x: 345, y: 545, scale: 1.38, facing: 1,
      t, localProgress: localP, pose: scene.pose, gender: scene.gender,
      shirtColor: isWarm ? '#4b6375' : '#33455c'
    }});

    if (scene.latar === 'meja_tagihan' || scene.latar === 'dapur_sepi' || isWarm) {{
      ctx.fillStyle = '#261b17';
      ctx.fillRect(50, 685, 620, 28);
      ctx.fillStyle = '#18110e';
      ctx.fillRect(80, 713, 560, 190);

      if (scene.latar === 'meja_tagihan') {{
        // Kertas tagihan & buku catatan
        ctx.fillStyle = '#e8e0d5';
        ctx.save();
        ctx.translate(435, 678);
        ctx.rotate(-0.06);
        ctx.fillRect(-45, -7, 90, 12);
        ctx.restore();
      }}

      // Cangkir hangat + uap
      ctx.fillStyle = '#e08b5c';
      ctx.beginPath();
      ctx.roundRect(515, 644, 38, 41, 7);
      ctx.fill();

      ctx.strokeStyle = 'rgba(255, 240, 220, 0.36)';
      ctx.lineWidth = 2.6;
      for (let s = 0; s < 2; s++) {{
        ctx.beginPath();
        const sx = 528 + s * 12;
        for (let dy = 0; dy < 40; dy += 4) {{
          const wave = Math.sin(t * 3.2 + dy * 0.18 + s) * 4.5;
          if (dy === 0) ctx.moveTo(sx + wave, 638 - dy);
          else ctx.lineTo(sx + wave, 638 - dy);
        }}
        ctx.stroke();
      }}
    }}
  }}

  ctx.restore();
}}

window.renderFrame = function(t) {{
  let activeIdx = SCENES.findIndex(s => t >= s.start && t <= s.end);
  if (activeIdx === -1) activeIdx = SCENES.length - 1;
  const activeScene = SCENES[activeIdx];

  drawSingleScene(ctx, activeScene, t);

  const timeInScene = t - activeScene.start;
  if (activeIdx > 0 && timeInScene < 0.45) {{
    ctx.save();
    ctx.globalAlpha = 1.0 - (timeInScene / 0.45);
    drawSingleScene(ctx, SCENES[activeIdx - 1], t);
    ctx.restore();
  }}

  // Vignette
  const vig = ctx.createRadialGradient(W/2, H/2, 260, W/2, H/2, 760);
  vig.addColorStop(0, 'rgba(0,0,0,0)');
  vig.addColorStop(1, 'rgba(5,7,12,0.58)');
  ctx.fillStyle = vig;
  ctx.fillRect(0, 0, W, H);

  // Gradasi bawah untuk subtitle
  const botGrad = ctx.createLinearGradient(0, 760, 0, H);
  botGrad.addColorStop(0, 'rgba(8, 11, 16, 0)');
  botGrad.addColorStop(0.32, 'rgba(8, 11, 16, 0.87)');
  botGrad.addColorStop(1, 'rgba(8, 11, 16, 0.98)');
  ctx.fillStyle = botGrad;
  ctx.fillRect(0, 760, W, H - 760);

  // Judul & Indikator Babak Dinamis
  ctx.fillStyle = 'rgba(255, 215, 160, 0.85)';
  ctx.font = '600 22px sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText(JUDUL.toUpperCase(), W / 2, 108);

  const count = SCENES.length;
  const gapB = 6;
  const barW = Math.min(42, Math.floor((W - 180 - (count - 1) * gapB) / count));
  const totalW = count * barW + (count - 1) * gapB;
  const startBX = (W - totalW) / 2;
  SCENES.forEach((_, i) => {{
    ctx.fillStyle = i <= activeIdx ? 'rgba(255, 215, 160, 0.88)' : 'rgba(255, 255, 255, 0.2)';
    ctx.beginPath();
    ctx.roundRect(startBX + i * (barW + gapB), 76, barW, 4, 2);
    ctx.fill();
  }});

  // Subtitle aktif
  const activeSub = SUBS.find(s => t >= s.start && t <= s.end) || SUBS[SUBS.length - 1];
  if (activeSub) {{
    ctx.font = 'bold 42px sans-serif';
    ctx.textAlign = 'center';
    const words = activeSub.text.split(' ');
    const lines = [];
    let line = '';
    for (const w of words) {{
      const test = line ? line + ' ' + w : w;
      if (ctx.measureText(test).width > W - 110) {{
        lines.push(line);
        line = w;
      }} else {{
        line = test;
      }}
    }}
    if (line) lines.push(line);

    const startY = 935 - (lines.length - 1) * 28;
    lines.forEach((ln, idx) => {{
      const ly = startY + idx * 56;
      ctx.fillStyle = 'rgba(0,0,0,0.88)';
      ctx.fillText(ln, W / 2 + 3, ly + 3);
      ctx.fillStyle = '#ffffff';
      ctx.fillText(ln, W / 2, ly);
    }});
  }}
}};

window.renderFrame(0);
</script>
</body>
</html>"""

    with open("scene_dinamis.html", "w", encoding="utf-8") as f:
        f.write(html)
    log(f"[Studio Visual] HTML5 Canvas ({len(scene_timings)} scene) selesai dirakit.")

# ==============================================================================
# 5. RENDERER KILAT + SIDECHAIN DUCKING AUDIO MIXER
# ==============================================================================
async def render_video_kilat(storyboard, durasi, subtitles, scene_timings, out_mp4="output_reels.mp4"):
    build_multiscene_html(storyboard, durasi, subtitles, scene_timings)
    total_frames = int(math.ceil(durasi * FPS))
    html_path = "file://" + os.path.abspath("scene_dinamis.html")

    # Sidechaincompress membuat musik piano otomatis mengecil lembut saat narator berbicara
    audio_mix = (
        "[1:a]volume=1.22,asplit=2[voice][sc];"
        "[2:a][sc]sidechaincompress=threshold=0.03:ratio=4:attack=120:release=650[bgm_ducked];"
        "[voice][bgm_ducked]amix=inputs=2:duration=first[aout]"
    )

    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "image2pipe", "-vcodec", "mjpeg",
        "-r", str(FPS), "-i", "-",
        "-i", "voice.mp3", "-i", "bgm.wav",
        "-filter_complex", audio_mix,
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-shortest", out_mp4
    ]
    proc = subprocess.Popen(
        ffmpeg_cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

    t_start = time.time()
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        await page.goto(html_path, wait_until="load")

        for frame_idx in range(total_frames):
            t = frame_idx / float(FPS)
            data_url = await page.evaluate(f"""() => {{
                window.renderFrame({t:.4f});
                return document.getElementById('stage').toDataURL('image/jpeg', 0.93);
            }}""")
            proc.stdin.write(base64.b64decode(data_url.split(",", 1)[1]))

            if (frame_idx + 1) % 450 == 0 or frame_idx + 1 == total_frames:
                log(f"[Render Studio] Progres: {frame_idx + 1}/{total_frames} frame ({time.time() - t_start:.1f} dtk)")

        await browser.close()

    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg gagal dengan kode {proc.returncode}")
    log(f"[Render Studio] Video selesai ({durasi:.1f} dtk) dalam {time.time() - t_start:.1f} detik!")

# ==============================================================================
# 6. UPLOAD OTOMATIS KE FACEBOOK REELS
# ==============================================================================
def upload_facebook_reels(video_path, caption):
    if not FB_PAGE_ID or not FB_ACCESS_TOKEN:
        log("[Admin FB] FB_PAGE_ID atau FB_ACCESS_TOKEN kosong.")
        return "SIMULATED_VIDEO_ID"

    # Cek durasi video aktual
    dur_vid = float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", video_path
    ]).decode().strip())

    file_size = os.path.getsize(video_path)
    with open(video_path, "rb") as vf:
        video_bytes = vf.read()

    # Facebook Reels maksimal 90 detik; jika > 90 detik otomatis unggah sebagai Video Halaman
    if dur_vid <= 89.5:
        log(f"[Admin FB] Mengunggah sebagai Facebook Reels ({dur_vid:.1f} dtk)...")
        init_url = "https://graph.facebook.com/v21.0/" + FB_PAGE_ID + "/video_reels"
        req1 = urllib.request.Request(
            init_url,
            data=json.dumps({"upload_phase": "start", "access_token": FB_ACCESS_TOKEN}).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req1, timeout=30) as r1:
            res1 = json.loads(r1.read().decode("utf-8"))
            video_id = res1["video_id"]
            upload_url = res1["upload_url"]

        req2 = urllib.request.Request(upload_url, data=video_bytes, headers={
            "Authorization": f"OAuth {FB_ACCESS_TOKEN}",
            "offset": "0",
            "file_size": str(file_size),
            "Content-Type": "application/octet-stream"
        })
        with urllib.request.urlopen(req2, timeout=120) as r2:
            _ = r2.read()

        req3 = urllib.request.Request(
            init_url,
            data=json.dumps({
                "upload_phase": "finish",
                "video_id": video_id,
                "video_state": "PUBLISHED",
                "description": caption,
                "access_token": FB_ACCESS_TOKEN
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req3, timeout=30) as r3:
            res3 = json.loads(r3.read().decode("utf-8"))
            log(f"[Admin FB] Sukses tayang di Facebook Reels! Video ID: {video_id} | Response: {res3}")
            return video_id
    else:
        log(f"[Admin FB] Durasi {dur_vid:.1f} dtk (>90 dtk), mengunggah sebagai Facebook Video...")
        boundary = "----BoundaryKaryawanAI778899"
        fields = {
            "access_token": FB_ACCESS_TOKEN,
            "description": caption,
            "title": caption.splitlines()[0][:100]
        }
        body = bytearray()
        for k, v in fields.items():
            body.extend(f"--{boundary}\r\n".encode("utf-8"))
            body.extend(f'Content-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode("utf-8"))

        body.extend(f"--{boundary}\r\n".encode("utf-8"))
        body.extend(b'Content-Disposition: form-data; name="source"; filename="output_reels.mp4"\r\n')
        body.extend(b"Content-Type: video/mp4\r\n\r\n")
        body.extend(video_bytes)
        body.extend(f"\r\n--{boundary}--\r\n".encode("utf-8"))

        vid_url = "https://graph-video.facebook.com/v21.0/" + FB_PAGE_ID + "/videos"
        req = urllib.request.Request(
            vid_url,
            data=bytes(body),
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}
        )
        with urllib.request.urlopen(req, timeout=180) as resp:
            res = json.loads(resp.read().decode("utf-8"))
            video_id = res.get("id", "UNKNOWN")
            log(f"[Admin FB] Sukses tayang di Facebook Video! Video ID: {video_id}")
            return video_id
# ==============================================================================
# EKSEKUSI UTAMA
# ==============================================================================
async def main():
    now_wib = datetime.now(WIB)
    slot_id, tema, label_jam = cek_jadwal_wib(now_wib)
    force_run = os.environ.get("FORCE_RUN", "false").lower() == "true"

    history = load_json(HISTORY_FILE, {"posted_slots": [], "used_titles": [], "logs": []})

    if slot_id in history["posted_slots"] and not force_run:
        log(f"[Info] Slot {slot_id} ({label_jam}) sudah tayang hari ini. Melewati.")
        return

    log(f"=== SHIFT PRODUKSI LANTAI 4: {slot_id} | Target: {label_jam} | Tema: {tema.upper()} ===")

    storyboard = riset_ide_dan_storyboard(tema, history)
    durasi, subtitles, scene_timings = await rekam_studio_vokal(storyboard, "voice.mp3")
    buat_musik_piano_dan_string(durasi, "bgm.wav")
    await render_video_kilat(storyboard, durasi, subtitles, scene_timings, "output_reels.mp4")

    caption = f"{storyboard['judul']}\n\n{storyboard['caption_fb']}"
    video_id = upload_facebook_reels("output_reels.mp4", caption)

    if slot_id not in history["posted_slots"]:
        history["posted_slots"].append(slot_id)
    history["used_titles"].append(storyboard["judul"])
    history["logs"].append({
        "waktu_wib": now_wib.strftime("%Y-%m-%d %H:%M:%S WIB"),
        "slot": slot_id,
        "tema": tema,
        "judul": storyboard["judul"],
        "durasi_detik": round(durasi, 1),
        "jumlah_scene": len(scene_timings),
        "video_id": video_id
    })
    history["posted_slots"] = history["posted_slots"][-90:]
    history["used_titles"] = history["used_titles"][-150:]
    history["logs"] = history["logs"][-100:]
    save_json(HISTORY_FILE, history)

    save_json(STATUS_FILE, {
        "last_run_wib": now_wib.strftime("%Y-%m-%d %H:%M:%S WIB"),
        "last_slot": slot_id,
        "last_title": storyboard["judul"],
        "durasi_detik": round(durasi, 1),
        "jumlah_scene": len(scene_timings),
        "status": "SUCCESS"
    })

if __name__ == "__main__":
    asyncio.run(main())
