import os
import re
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
# KONFIGURASI UTAMA (720x1280 @ 30fps - Hook Berlapis, Lukis Dunia Prosedural)
# ==============================================================================
WIDTH = 720
HEIGHT = 1280
FPS = 30
MIN_DURATION_SEC = 64.0
WIB = timezone(timedelta(hours=7))

FB_PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
FB_ACCESS_TOKEN = os.environ.get("FB_ACCESS_TOKEN", "").strip()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

HISTORY_FILE = "riwayat_nasihat.json"
STATUS_FILE = "status_nasihat.json"
RVC_MODEL_PATH = "suaraku.pth"

def log(msg):
    print(msg, flush=True)

def build_url(*parts):
    return "/".join(p.strip("/") for p in parts)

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
    ditemukan = []
    kata_terlarang = (
        "tts", "audio", "image", "vision", "embedding", "aqa",
        "imagen", "veo", "gemma", "robotics", "computer-use", "1.0", "1.5"
    )
    for api_ver in ("v1beta", "v1"):
        try:
            url = build_url("https://generativelanguage.googleapis.com", api_ver, f"models?key={GEMINI_API_KEY}")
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

def call_gemini(prompt, temperature=0.9):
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
        url = build_url("https://generativelanguage.googleapis.com", api_ver, "models", f"{model}:generateContent?key={GEMINI_API_KEY}")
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
# 2. SUTRADARA AI: HOOK BERLAPIS + ROTASI 8 DUNIA VISUAL UNIK
# ==============================================================================
def riset_ide_dan_storyboard(tema, history):
    riwayat_judul = history.get("used_titles", [])[-45:]
    riwayat_latar = history.get("recent_worlds", [])[-3:]

    deskripsi_pilar = {
        "ekonomi": "tekanan ekonomi keluarga, dompet menipis di akhir bulan, cicilan, usaha/warung yang sepi, dan perjuangan mencari nafkah",
        "rumah_tangga": "masalah rumah tangga, salah paham suami-istri, lelah mengurus rumah & anak, menahan ego, dan menjaga keutuhan keluarga",
        "beban_hidup": "beban hidup berat, kelelahan batin, rasa tertinggal saat melihat pencapaian orang lain, overthinking tengah malam, dan kekuatan untuk pulih"
    }[tema]

    prompt = f"""Kamu adalah Sutradara Animasi Refleksi Kehidupan & Spesialis Retensi Penonton (Hook Berlapis) Indonesia.
Buatkan 1 konsep video Reels vertikal berdurasi 68 - 80 detik (total 125 - 145 kata) bertema: {deskripsi_pilar}.
DILARANG mengulang judul yang mirip dengan: {json.dumps(riwayat_judul, ensure_ascii=False)}.
HINDARI memakai latar pembuka yang sama dengan video sebelumnya: {json.dumps(riwayat_latar, ensure_ascii=False)}.

ATURAN WAJIB HOOK BERLAPIS (3 LAPISAN RETENSI AGAR PENONTON TIDAK SWIPE):
1. SCENE 1 (HOOK LAPIS 1 - DETIK 0-6 | TAMPARAN REALITA):
   Kalimat pertama WAJIB langsung menampar emosi yang sering dipendam penonton (misal: "Pernah enggak sih kamu pura-pura kuat..." atau "Yang paling nyakitin itu bukan..."). Gunakan badge "STOP SEBENTAR" atau "JUJUR AJA" dan kamera "closeup_wajah".
2. SCENE 2 - 3 (PENDALAMAN EMOSI):
   Gambarkan situasi nyata sehari-hari. Latar WAJIB berbeda dari Scene 1.
3. SCENE 4 (HOOK LAPIS 2 / RE-HOOK - DETIK 22-30 | PEMBALIK SUDUT PANDANG):
   Kalimat pemutus pola yang menyentak kesadaran (misal: "Tapi anehnya, kita sering lupa satu hal ini..." atau "Padahal kalau terus kamu pendam sendirian..."). Gunakan badge "TAPI SADAR GAK?" dan ubah latar serta simbol.
4. SCENE 5 - 6 (KONTRAS DULU vs SEKARANG):
   Perbandingan beban batin vs cara pandang baru yang lebih lapang.
5. SCENE 7 (HOOK LAPIS 3 - DETIK 48-55 | PENAHAN KLIMAKS):
   Kalimat pengunci menjelang akhir agar penonton bertahan sampai titik lega (misal: "Coba dengerin ini baik-baik sebelum kamu tidur malam ini..."). Gunakan badge "DENGERIN INI".
6. SCENE 8 - 10 (RESOLUSI HANGAT & HARAPAN):
   Penutup yang menenangkan jiwa dan penuh harapan (akhiri dengan latar "fajar_terbuka").

ATURAN VARIASI VISUAL (ANTI-MONOTON):
- DILARANG memakai "latar" yang sama pada 2 scene berturutan!
- Rancang tepat 10 sampai 11 SCENE dengan tanda baca koma (,) dan elipsis (...) untuk mengatur jeda napas emosi.

Balas HANYA JSON valid (tanpa ```json) dengan struktur persis ini:
{{
  "judul": "Judul puitis 3-5 kata",
  "suara": "id-ID-ArdiNeural",
  "caption_fb": "Caption Facebook Reels 2 baris yang hangat + 4 hashtag relevan",
  "scenes": [
    {{
      "hook_layer": "hook_1 | story | hook_2 | hook_3 | closing",
      "badge": "Label singkat 1-2 kata di atas teks",
      "akting": "bisik_lelah | tertahan_haru | renung_dalam | hangat_menguatkan | penuh_harap",
      "narasi": "1 kalimat tutur percakapan 11-14 kata dengan koma (,) dan elipsis (...) untuk napas emosi.",
      "highlight_words": ["1 atau 2 kata kunci penting dari narasi di atas"],
      "latar": "pilih salah satu: halte_hujan | warung_sepi | kamar_tengah_malam | meja_makan | teras_malam | perjalanan_pulang | depan_cermin | fajar_terbuka",
      "kamera": "pilih salah satu: wide_shot | medium_shot | closeup_wajah | over_shoulder | pan_geser | zoom_out_lega",
      "pose": "pilih salah satu: menunduk_lelah | pijat_kening | tatap_jauh | peluk_lutut | pasangan_renggang | pasangan_menoleh | pasangan_mendekat | tarik_napas_lega | angkat_wajah_tenang",
      "simbol": "pilih salah satu: benang_beban | struk_melayang | hati_retak | pikiran_kusut | perisai_cahaya | hati_pulih | cahaya_hangat | none",
      "gender": "pria atau wanita"
    }}
  ]
}}"""

    raw = call_gemini(prompt, temperature=0.92)
    raw = raw.replace("```json", "").replace("```", "").strip()
    s_idx, e_idx = raw.find("{"), raw.rfind("}")
    if s_idx != -1 and e_idx != -1:
        raw = raw[s_idx:e_idx + 1]
    data = json.loads(raw)
    data["tema"] = tema

    semua_latar = [
        "halte_hujan", "warung_sepi", "kamar_tengah_malam", "meja_makan",
        "teras_malam", "perjalanan_pulang", "depan_cermin", "fajar_terbuka"
    ]
    # Pastikan tidak ada 2 scene berturutan dengan latar yang sama
    for i in range(1, len(data["scenes"])):
        if data["scenes"][i].get("latar") == data["scenes"][i - 1].get("latar"):
            kandidat = [l for l in semua_latar if l != data["scenes"][i - 1].get("latar")]
            data["scenes"][i]["latar"] = kandidat[i % len(kandidat)]

    while len(data["scenes"]) < 9:
        data["scenes"].append({
            "hook_layer": "closing",
            "badge": "HARAPAN",
            "akting": "penuh_harap",
            "narasi": "Tarik napas pelan malam ini... esok pagi akan selalu ada jalan keluar buat kamu.",
            "highlight_words": ["jalan keluar"],
            "latar": "fajar_terbuka",
            "kamera": "zoom_out_lega",
            "pose": "angkat_wajah_tenang",
            "simbol": "cahaya_hangat",
            "gender": data["scenes"][-1].get("gender", "pria")
        })

    log(f"[Sutradara AI] Storyboard siap: '{data['judul']}' ({len(data['scenes'])} scene prosedural)")
    return data

# ==============================================================================
# 3. STUDIO VOKAL MIKRO-FRASA PENUH EMOSI + DUKUNGAN RVC (suaraku.pth)
# ==============================================================================
def pecah_mikro_frasa(kalimat, akting):
    """Memecah 1 kalimat menjadi mikro-frasa agar tempo & nada naik-turun alami."""
    potongan = [p.strip() for p in re.split(r'(?<=[,…—])\s*|\.\.\.\s*', kalimat) if p.strip()]
    if not potongan:
        return [(kalimat, "-8%", "-2Hz", 0.0)]

    hasil = []
    for i, frasa in enumerate(potongan):
        if akting in ("bisik_lelah", "tertahan_haru"):
            rate = "-10%" if i == 0 else "-17%"
            pitch = "-3Hz" if i == 0 else "-5Hz"
            jeda_mikro = 0.0 if i == 0 else 0.34
        elif akting == "renung_dalam":
            rate = "-7%" if i == 0 else "-13%"
            pitch = "-1Hz" if i == 0 else "-4Hz"
            jeda_mikro = 0.0 if i == 0 else 0.28
        else:
            rate = "-5%" if i == 0 else "-8%"
            pitch = "0Hz" if i == 0 else "+2Hz"
            jeda_mikro = 0.0 if i == 0 else 0.22
        hasil.append((frasa, rate, pitch, jeda_mikro))
    return hasil

def konversi_ke_suaraku_rvc(in_mp3, out_mp3):
    """Jika model RVC suaraku.pth tersedia di repo, ubah warna suara ke suaramu."""
    if not os.path.exists(RVC_MODEL_PATH):
        return False
    try:
        log(f"[RVC Voice Clone] Mengubah karakter vokal ke {RVC_MODEL_PATH}...")
        from rvc_python.infer import RVCInference
        rvc = RVCInference(device="cpu")
        rvc.load_model(RVC_MODEL_PATH)
        rvc.set_params(f0method="rmvpe", f0up_key=0, index_rate=0.75, protect=0.33)
        rvc.infer_file(in_mp3, out_mp3)
        if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 1000:
            log("[RVC Voice Clone] Berhasil mengkloning warna suaramu!")
            return True
    except Exception as e:
        log(f"[RVC Voice Clone] Lewati RVC ({e}), gunakan vokal mikro-frasa.")
    return False

async def rekam_studio_vokal(storyboard, out_mp3="voice.mp3"):
    # Gunakan suara pria (ArdiNeural) sebagai basis utama agar selaras dengan karaktermu
    suara_utama = "id-ID-ArdiNeural"
    suara_cadangan = "id-ID-GadisNeural"

    jeda_akhir_scene = {
        "bisik_lelah": 0.72,
        "tertahan_haru": 0.68,
        "renung_dalam": 0.58,
        "hangat_menguatkan": 0.52,
        "penuh_harap": 0.75
    }

    concat_list = []
    scene_timings = []
    current_time = 0.0
    sub_counter = 0

    scenes = storyboard["scenes"]
    idx = 0
    while idx < len(scenes):
        if current_time >= 76.0 and idx >= 8:
            break

        sc = scenes[idx]
        akting = sc.get("akting", "renung_dalam")
        teks = sc["narasi"].strip()
        mikro_list = pecah_mikro_frasa(teks, akting)

        scene_start = current_time
        for m_idx, (frasa, rate, pitch, jeda_mikro) in enumerate(mikro_list):
            if jeda_mikro > 0:
                jm_wav = f"_jm_{sub_counter}.wav"
                subprocess.run([
                    "ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                    "-t", str(jeda_mikro), jm_wav
                ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
                concat_list.append(jm_wav)
                current_time += jeda_mikro

            seg_mp3 = f"_seg_{sub_counter}.mp3"
            seg_wav = f"_seg_{sub_counter}.wav"
            sub_counter += 1

            sukses = False
            for attempt in range(1, 5):
                voice_use = suara_utama if attempt <= 2 else suara_cadangan
                try:
                    comm = edge_tts.Communicate(
                        text=frasa,
                        voice=voice_use,
                        rate=rate,
                        pitch=pitch
                    )
                    with open(seg_mp3, "wb") as f:
                        async for chunk in comm.stream():
                            if chunk["type"] == "audio":
                                f.write(chunk["data"])
                    if os.path.exists(seg_mp3) and os.path.getsize(seg_mp3) > 600:
                        sukses = True
                        break
                except Exception as e:
                    log(f"[Studio Vokal] Retry mikro-frasa {sub_counter} percobaan {attempt}: {e}")
                    await asyncio.sleep(1.5 * attempt)

            if not sukses:
                raise RuntimeError(f"Gagal merekam mikro-frasa ke-{sub_counter}")

            subprocess.run([
                "ffmpeg", "-y", "-i", seg_mp3, "-ar", "44100", "-ac", "2", seg_wav
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

            seg_dur = float(subprocess.check_output([
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", seg_wav
            ]).decode().strip())

            concat_list.append(seg_wav)
            current_time += seg_dur

        speak_end = current_time
        jeda_dur = jeda_akhir_scene.get(akting, 0.58)
        jeda_wav = f"_jeda_{idx}.wav"
        subprocess.run([
            "ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
            "-t", str(jeda_dur), jeda_wav
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        concat_list.append(jeda_wav)
        current_time += jeda_dur

        scene_timings.append({
            "index": idx,
            "start": scene_start,
            "end": current_time,
            "speak_end": speak_end,
            "hook_layer": sc.get("hook_layer", "story"),
            "badge": sc.get("badge", "RENUNGKAN").upper(),
            "narasi": teks,
            "highlights": [h.lower() for h in sc.get("highlight_words", [])],
            "latar": sc.get("latar", "halte_hujan"),
            "kamera": sc.get("kamera", "wide_shot"),
            "pose": sc.get("pose", "menunduk_lelah"),
            "simbol": sc.get("simbol", "none"),
            "gender": sc.get("gender", "pria"),
            "akting": akting
        })

        idx += 1
        if idx == len(scenes) and current_time < MIN_DURATION_SEC and len(scenes) < 15:
            scenes.append({
                "hook_layer": "closing",
                "badge": "INGAT YA",
                "akting": "penuh_harap",
                "narasi": "Kamu enggak pernah benar-benar sendirian... pelan-pelan semua badai ini pasti lewat.",
                "highlight_words": ["pasti lewat"],
                "latar": "fajar_terbuka",
                "kamera": "zoom_out_lega",
                "pose": "angkat_wajah_tenang",
                "simbol": "cahaya_hangat",
                "gender": sc.get("gender", "pria")
            })

    with open("_concat.txt", "w", encoding="utf-8") as cf:
        for fn in concat_list:
            cf.write(f"file '{os.path.abspath(fn)}'\n")

    vocal_master_filter = (
        "highpass=f=85,"
        "equalizer=f=195:width_type=o:width=1.4:g=4.2,"
        "equalizer=f=4800:width_type=o:width=1.2:g=-4.5,"
        "equalizer=f=7600:width_type=o:width=1.5:g=-3.0,"
        "acompressor=threshold=-18dB:ratio=2.4:attack=15:release=180,"
        "aecho=0.85:0.88:28:0.14"
    )

    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "_concat.txt",
        "-af", vocal_master_filter,
        "-c:a", "libmp3lame", "-b:a", "192k", "_guide_voice.mp3"
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    if not konversi_ke_suaraku_rvc("_guide_voice.mp3", out_mp3):
        os.replace("_guide_voice.mp3", out_mp3)

    log(f"[Studio Vokal Emosional] Selesai! Total durasi {current_time:.1f} detik ({len(scene_timings)} scenes).")
    return current_time, scene_timings

# ==============================================================================
# 4. MUSIK STUDIO: 3 LAPIS INSTRUMEN KONTINU PENUH DARI AWAL SAMPAI AKHIR
# ==============================================================================
def buat_musik_piano_dan_string(durasi, out_wav="bgm.wav"):
    d = durasi + 1.5
    # Lapis 1: Warm Sustained String Pad (tidak pernah mati antar ketukan)
    pad = (
        "0.14*sin(2*PI*t*(if(lt(mod(t,16),4),220.00,if(lt(mod(t,16),8),174.61,if(lt(mod(t,16),12),261.63,196.00))))) + "
        "0.11*sin(2*PI*t*(if(lt(mod(t,16),4),261.63,if(lt(mod(t,16),8),220.00,if(lt(mod(t,16),12),329.63,246.94))))) + "
        "0.09*sin(2*PI*t*(if(lt(mod(t,16),4),329.63,if(lt(mod(t,16),8),261.63,if(lt(mod(t,16),12),392.00,293.66)))))"
    )
    # Lapis 2: Arpeggio Piano tiap 1 detik
    arp = (
        "0.18*sin(2*PI*t*(if(lt(mod(t,4),1),440.00,if(lt(mod(t,4),2),523.25,if(lt(mod(t,4),3),659.25,523.25)))))*"
        "exp(-1.35*mod(t,1))"
    )
    # Lapis 3: Sub-Bass Hangat
    bass = (
        "0.16*sin(2*PI*t*(if(lt(mod(t,16),4),110.00,if(lt(mod(t,16),8),87.31,if(lt(mod(t,16),12),130.81,98.00)))))"
    )
    expr = f"({pad}) + ({arp}) + ({bass})"
    cmd = [
        "ffmpeg", "-y", "-f", "lavfi",
        "-i", f"aevalsrc='{expr}':s=44100:d={d}",
        "-af", f"lowpass=f=880,aecho=0.82:0.88:85:0.42,afade=t=in:st=0:d=1.8,afade=t=out:st={max(0.5, d-2.5)}:d=2.5,volume=0.58",
        out_wav
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    log("[Musik Studio] Aransemen 3-lapis kontinu (Pad + Piano Arpeggio + Sub-Bass) selesai.")

# ==============================================================================
# 5. MESIN LUKIS PROSEDURAL: 8 DUNIA VISUAL BERBEDA TOTAL + KARAKTER EKSPRESIF
# ==============================================================================
def build_multiscene_html(storyboard, durasi, scene_timings):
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
const SCENES = {scenes_json};

const canvas = document.getElementById('stage');
const ctx = canvas.getContext('2d');

const rainDrops = Array.from({{length: 110}}, (_, i) => ({{
  x: (i * 83) % W,
  y: (i * 157) % H,
  len: 16 + (i % 4) * 7,
  spd: 460 + (i % 5) * 95
}}));

const bokehLights = Array.from({{length: 26}}, (_, i) => ({{
  x: (i * 137) % W,
  y: 440 + ((i * 89) % 460),
  r: 14 + (i % 5) * 9,
  hue: i % 2 === 0 ? '255, 195, 110' : '255, 110, 95',
  spd: 28 + (i % 4) * 14
}}));

const dustMotes = Array.from({{length: 45}}, (_, i) => ({{
  x: (i * 131) % W,
  y: (i * 197) % H,
  r: 1.5 + (i % 3) * 1.3,
  phase: i * 0.7
}}));

function lerp(a, b, t) {{ return a + (b - a) * Math.max(0, Math.min(1, t)); }}
function easeInOut(t) {{ t = Math.max(0, Math.min(1, t)); return t < 0.5 ? 2*t*t : -1+(4-2*t)*t; }}

// --- LUKIS SIMBOL EMOSI ---
function drawSymbolicEffect(ctx, simbol, cx, cy, t, localP) {{
  if (!simbol || simbol === 'none') return;
  ctx.save();

  if (simbol === 'benang_beban') {{
    const alpha = lerp(0.58, 0.14, localP);
    ctx.strokeStyle = `rgba(145, 185, 240, ${{alpha}})`;
    ctx.lineWidth = 2.4;
    for (let i = -2; i <= 2; i++) {{
      if (i === 0) continue;
      const side = i < 0 ? -1 : 1;
      const startX = cx + side * 62;
      const startY = cy + 25 + Math.abs(i) * 18;
      const endX = side < 0 ? 35 : W - 35;
      const endY = startY - 40 + Math.sin(t * 3 + i) * 15;
      ctx.beginPath();
      ctx.moveTo(startX, startY);
      ctx.quadraticCurveTo((startX + endX)/2, startY + Math.cos(t * 2.5 + i) * 26, endX, endY);
      ctx.stroke();
    }}
  }} else if (simbol === 'struk_melayang') {{
    const items = [
      {{ dx: -155, dy: -95, rot: -0.18 }},
      {{ dx: 150, dy: -70, rot: 0.22 }},
      {{ dx: -130, dy: 20, rot: -0.10 }}
    ];
    items.forEach((it, idx) => {{
      const floatY = Math.sin(t * 2.2 + idx) * 10;
      ctx.save();
      ctx.translate(cx + it.dx, cy + it.dy + floatY);
      ctx.rotate(it.rot + Math.sin(t + idx) * 0.05);
      ctx.fillStyle = 'rgba(238, 232, 220, 0.78)';
      ctx.fillRect(-24, -30, 48, 60);
      ctx.strokeStyle = 'rgba(110, 100, 90, 0.65)';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(-14, -14); ctx.lineTo(14, -14);
      ctx.moveTo(-14, -2); ctx.lineTo(10, -2);
      ctx.moveTo(-14, 10); ctx.lineTo(14, 10);
      ctx.stroke();
      ctx.restore();
    }});
  }} else if (simbol === 'hati_retak' || simbol === 'hati_pulih') {{
    const hy = cy - 165 + Math.sin(t * 2.5) * 6;
    const isHealed = (simbol === 'hati_pulih');
    ctx.save();
    ctx.translate(cx, hy);
    const s = 1.05 + Math.sin(t * 4) * 0.04;
    ctx.scale(s, s);
    ctx.fillStyle = isHealed ? 'rgba(255, 200, 115, 0.88)' : 'rgba(230, 105, 115, 0.82)';
    ctx.beginPath();
    ctx.moveTo(0, 14);
    ctx.bezierCurveTo(-24, -6, -24, -24, 0, -10);
    ctx.bezierCurveTo(24, -24, 24, -6, 0, 14);
    ctx.fill();
    if (!isHealed) {{
      ctx.strokeStyle = '#12151e';
      ctx.lineWidth = 2.6;
      ctx.beginPath();
      ctx.moveTo(0, -10); ctx.lineTo(-4, -1); ctx.lineTo(4, 5); ctx.lineTo(-1, 13);
      ctx.stroke();
    }}
    ctx.restore();
  }} else if (simbol === 'pikiran_kusut') {{
    const alpha = lerp(0.68, 0.20, localP);
    ctx.strokeStyle = `rgba(195, 210, 235, ${{alpha}})`;
    ctx.lineWidth = 2.2;
    ctx.beginPath();
    for (let a = 0; a < Math.PI * 6; a += 0.25) {{
      const rad = 18 + Math.sin(a * 2.3 + t * 2) * 14;
      const px = cx + Math.cos(a) * rad * 1.4;
      const py = cy - 155 + Math.sin(a) * rad * 0.7;
      if (a === 0) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    }}
    ctx.stroke();
  }} else if (simbol === 'perisai_cahaya' || simbol === 'cahaya_hangat') {{
    const rad = lerp(135, 185, easeInOut(localP)) + Math.sin(t * 2) * 6;
    const aura = ctx.createRadialGradient(cx, cy + 20, 30, cx, cy + 20, rad);
    aura.addColorStop(0, 'rgba(255, 212, 135, 0.32)');
    aura.addColorStop(0.75, 'rgba(255, 195, 110, 0.14)');
    aura.addColorStop(1, 'rgba(255, 195, 110, 0)');
    ctx.fillStyle = aura;
    ctx.beginPath();
    ctx.arc(cx, cy + 20, rad, 0, Math.PI * 2);
    ctx.fill();
  }}
  ctx.restore();
}}

// --- LUKIS KARAKTER EKSPRESIF (SAMPING, BELAKANG / OVER-SHOULDER, & PASANGAN) ---
function drawExpressiveHuman(ctx, cfg) {{
  const {{
    x, y, scale = 1, facing = 1, backView = false,
    t = 0, localProgress = 0,
    pose = 'menunduk_lelah',
    gender = 'pria',
    shirtColor = '#3a4d66',
    rimLight = 'rgba(255, 205, 135, 0.42)'
  }} = cfg;

  const isFemale = (gender === 'wanita');
  const breath = Math.sin(t * 2.1);
  const blinkCycle = (t + (facing > 0 ? 0 : 1.7)) % 4.1;
  const isBlinking = (blinkCycle > 3.85 && blinkCycle < 4.02);
  const relief = easeInOut(localProgress);

  let headAngle = 0.20, shoulderY = 10, browTilt = -0.22, mouthCurve = -2;
  if (pose === 'menunduk_lelah' || pose === 'pijat_kening' || pose === 'peluk_lutut') {{
    headAngle = lerp(0.32, 0.14, relief);
    shoulderY = lerp(14, 6, relief);
    browTilt = lerp(-0.30, -0.14, relief);
    mouthCurve = lerp(-4, -1, relief);
  }} else if (pose === 'tatap_jauh' || pose === 'pasangan_renggang') {{
    headAngle = lerp(0.10, -0.02, relief);
    shoulderY = lerp(7, 2, relief);
    browTilt = lerp(-0.16, 0.02, relief);
    mouthCurve = lerp(-2, 2, relief);
  }} else {{
    headAngle = lerp(0.06, -0.07, relief);
    shoulderY = lerp(4, -3, relief);
    browTilt = lerp(-0.08, 0.09, relief);
    mouthCurve = lerp(0, 6, relief);
  }}

  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale * facing, scale);

  // Bayangan pijak
  ctx.fillStyle = 'rgba(0,0,0,0.38)';
  ctx.beginPath();
  ctx.ellipse(0, 175, 92, 22, 0, 0, Math.PI * 2);
  ctx.fill();

  ctx.save();
  ctx.translate(0, breath * 4);

  // Badan
  ctx.fillStyle = shirtColor;
  ctx.beginPath();
  ctx.moveTo(-66, 170);
  ctx.quadraticCurveTo(-74, 40 + shoulderY * 0.5, -44, 10 + shoulderY);
  ctx.quadraticCurveTo(0, -4 + shoulderY, 44, 10 + shoulderY);
  ctx.quadraticCurveTo(74, 40 + shoulderY * 0.5, 66, 170);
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
  ctx.translate(backView ? 0 : 5, -28 + shoulderY);
  ctx.rotate((backView ? headAngle * 0.35 : headAngle) + breath * 0.02);

  if (backView) {{
    // Tampak belakang (over-the-shoulder menatap cakrawala / cermin)
    ctx.fillStyle = '#181a22';
    ctx.beginPath();
    ctx.ellipse(0, -28, isFemale ? 44 : 38, isFemale ? 54 : 44, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = rimLight;
    ctx.lineWidth = 3;
    ctx.stroke();
  }} else {{
    if (isFemale) {{
      ctx.fillStyle = '#181a22';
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

    // Alis, mata, mulut ekspresif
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

    ctx.strokeStyle = '#99554a';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(11, -5);
    ctx.quadraticCurveTo(19, -5 + mouthCurve, 26, -6);
    ctx.stroke();
  }}
  ctx.restore();

  // Tangan & gesture dinamis
  if (!backView) {{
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
    }} else if (pose === 'tatap_jauh' || pose === 'peluk_lutut') {{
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
  }}

  ctx.restore();
  ctx.restore();
}}

// --- 8 ARSITEKTUR LATAR BERBEDA TOTAL (ZERO-TEMPLATE) ---
function drawWorldArchitecture(ctx, latar, t, localP) {{
  if (latar === 'halte_hujan') {{
    // Langit malam hujan + lampu jalan kuning + atap halte + genangan aspal
    const bg = ctx.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, '#09111e'); bg.addColorStop(0.65, '#16253b'); bg.addColorStop(1, '#080c14');
    ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);

    // Tiang lampu jalan & sorot cahaya kerucut
    ctx.fillStyle = '#1d2636'; ctx.fillRect(545, 320, 14, 620);
    const cone = ctx.createRadialGradient(535, 340, 10, 500, 620, 360);
    cone.addColorStop(0, 'rgba(255, 210, 120, 0.55)');
    cone.addColorStop(1, 'rgba(255, 210, 120, 0)');
    ctx.fillStyle = cone; ctx.fillRect(0, 280, W, 720);

    // Atap halte
    ctx.fillStyle = '#1b2230';
    ctx.beginPath(); ctx.moveTo(40, 410); ctx.lineTo(480, 385); ctx.lineTo(480, 405); ctx.lineTo(40, 430); ctx.fill();
    ctx.fillRect(85, 420, 12, 520);

    // Aspal basah & pantulan cahaya
    ctx.fillStyle = '#0c121c'; ctx.fillRect(0, 910, W, 370);
    ctx.fillStyle = 'rgba(255, 200, 110, 0.16)';
    ctx.beginPath(); ctx.ellipse(490, 960, 130, 18, 0, 0, Math.PI * 2); ctx.fill();

    // Hujan deras
    ctx.strokeStyle = 'rgba(180, 215, 255, 0.34)'; ctx.lineWidth = 1.7;
    rainDrops.forEach(r => {{
      const ry = (r.y + t * r.spd) % H;
      const rx = (r.x + t * 35) % W;
      ctx.beginPath(); ctx.moveTo(rx, ry); ctx.lineTo(rx - 5, ry + r.len); ctx.stroke();
    }});

  }} else if (latar === 'warung_sepi') {{
    // Dinding warung/toko redup, rak barang di belakang, lampu gantung, meja kasir
    const bg = ctx.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, '#141118'); bg.addColorStop(0.6, '#231d29'); bg.addColorStop(1, '#0f0c12');
    ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);

    // Rak dagangan di dinding belakang
    ctx.fillStyle = '#1a1520'; ctx.fillRect(60, 380, 600, 440);
    for (let row = 0; row < 3; row++) {{
      const ry = 460 + row * 115;
      ctx.fillStyle = '#33293d'; ctx.fillRect(70, ry, 580, 10);
      for (let b = 0; b < 8; b++) {{
        ctx.fillStyle = b % 2 === 0 ? '#3f4e66' : '#5e4652';
        ctx.fillRect(95 + b * 68, ry - 44, 42, 44);
      }}
    }}
    // Lampu gantung redup
    ctx.strokeStyle = '#3a3542'; ctx.lineWidth = 3;
    ctx.beginPath(); ctx.moveTo(360, 260); ctx.lineTo(360, 355); ctx.stroke();
    const bulb = ctx.createRadialGradient(360, 370, 5, 360, 480, 340);
    bulb.addColorStop(0, 'rgba(255, 215, 145, 0.42)'); bulb.addColorStop(1, 'rgba(255, 215, 145, 0)');
    ctx.fillStyle = bulb; ctx.fillRect(0, 260, W, 650);

  }} else if (latar === 'kamar_tengah_malam') {{
    // Kamar gelap, jam dinding 01:45, celah cahaya pintu biru, ranjang
    ctx.fillStyle = '#070a12'; ctx.fillRect(0, 0, W, H);

    // Celah pintu cahaya biru redup di sisi kanan
    const doorGlow = ctx.createLinearGradient(540, 340, 320, 780);
    doorGlow.addColorStop(0, 'rgba(110, 165, 245, 0.26)'); doorGlow.addColorStop(1, 'rgba(110, 165, 245, 0)');
    ctx.fillStyle = doorGlow; ctx.fillRect(220, 340, 440, 600);
    ctx.fillStyle = 'rgba(155, 200, 255, 0.35)'; ctx.fillRect(610, 340, 16, 560);

    // Jam dinding tengah malam
    ctx.strokeStyle = 'rgba(180, 200, 230, 0.35)'; ctx.lineWidth = 4;
    ctx.beginPath(); ctx.arc(175, 430, 44, 0, Math.PI * 2); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(175, 430); ctx.lineTo(175, 402); ctx.moveTo(175, 430); ctx.lineTo(198, 438); ctx.stroke();

    // Ranjang & bantal
    ctx.fillStyle = '#131b2b'; ctx.beginPath(); ctx.roundRect(40, 820, 640, 280, 26); ctx.fill();
    ctx.fillStyle = '#1e2a40'; ctx.beginPath(); ctx.roundRect(70, 795, 170, 50, 18); ctx.fill();

  }} else if (latar === 'meja_makan') {{
    // Ruang makan rumah tangga, lampu gantung hangat, piring & teko di meja
    const bg = ctx.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, '#1c1518'); bg.addColorStop(0.6, '#2e2226'); bg.addColorStop(1, '#140f12');
    ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);

    const lamp = ctx.createRadialGradient(360, 410, 15, 360, 560, 380);
    lamp.addColorStop(0, 'rgba(255, 195, 125, 0.45)'); lamp.addColorStop(1, 'rgba(255, 195, 125, 0)');
    ctx.fillStyle = lamp; ctx.fillRect(0, 300, W, 700);

    // Kap lampu gantung
    ctx.fillStyle = '#3d2c2e';
    ctx.beginPath(); ctx.moveTo(310, 390); ctx.lineTo(410, 390); ctx.lineTo(380, 355); ctx.lineTo(340, 355); ctx.fill();

  }} else if (latar === 'teras_malam') {{
    // Langit malam berbintang + siluet atap rumah + pagar teras
    const bg = ctx.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, '#0b1021'); bg.addColorStop(0.6, '#1a2440'); bg.addColorStop(1, '#0d111c');
    ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);

    // Bulan sabit & bintang
    ctx.fillStyle = 'rgba(255, 242, 200, 0.85)';
    ctx.beginPath(); ctx.arc(530, 410, 26, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#11182e';
    ctx.beginPath(); ctx.arc(540, 404, 22, 0, Math.PI * 2); ctx.fill();

    // Pagar teras
    ctx.fillStyle = '#151b29'; ctx.fillRect(0, 770, W, 16);
    for (let px = 40; px < W; px += 55) ctx.fillRect(px, 770, 10, 180);

  }} else if (latar === 'perjalanan_pulang') {{
    // Bokeh lampu kota bergerak malam hari (suasana pulang kerja / di jalan)
    ctx.fillStyle = '#0b0d14'; ctx.fillRect(0, 0, W, H);
    bokehLights.forEach(b => {{
      const bx = (b.x - t * b.spd + W * 4) % W;
      ctx.fillStyle = `rgba(${{b.hue}}, 0.24)`;
      ctx.beginPath(); ctx.arc(bx, b.y, b.r, 0, Math.PI * 2); ctx.fill();
    }});
    ctx.fillStyle = '#121622'; ctx.fillRect(0, 880, W, 400);

  }} else if (latar === 'depan_cermin') {{
    // Dinding kamar mandi & cermin besar di tengah (monolog dengan diri sendiri)
    ctx.fillStyle = '#121822'; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = '#1c2636'; ctx.fillRect(140, 360, 440, 470);
    ctx.strokeStyle = '#3b4c66'; ctx.lineWidth = 10; ctx.strokeRect(140, 360, 440, 470);
    // Kilau kaca cermin
    ctx.strokeStyle = 'rgba(255,255,255,0.12)'; ctx.lineWidth = 18;
    ctx.beginPath(); ctx.moveTo(210, 410); ctx.lineTo(310, 780); ctx.stroke();
    // Wastafel
    ctx.fillStyle = '#253042'; ctx.fillRect(80, 860, 560, 45);

  }} else {{
    // fajar_terbuka: Langit luas gradasi ungu-oranye-emas, matahari terbit, burung jauh
    const bg = ctx.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, '#2a213d');
    bg.addColorStop(0.45, '#6b4252');
    bg.addColorStop(0.76, '#bd7455');
    bg.addColorStop(1, '#1c151e');
    ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);

    const sunY = lerp(690, 540, localP);
    const sunGlow = ctx.createRadialGradient(360, sunY, 15, 360, sunY, 340);
    sunGlow.addColorStop(0, 'rgba(255, 228, 155, 0.90)');
    sunGlow.addColorStop(0.4, 'rgba(255, 185, 110, 0.35)');
    sunGlow.addColorStop(1, 'rgba(255, 185, 110, 0)');
    ctx.fillStyle = sunGlow; ctx.fillRect(0, 250, W, 750);

    // Siluet bukit / cakrawala terbuka
    ctx.fillStyle = '#1b141f';
    ctx.beginPath();
    ctx.moveTo(0, 840);
    ctx.quadraticCurveTo(220, 770, 460, 825);
    ctx.quadraticCurveTo(600, 855, W, 800);
    ctx.lineTo(W, H); ctx.lineTo(0, H); ctx.fill();

    // Partikel cahaya emas naik
    dustMotes.forEach(m => {{
      const mx = (m.x + Math.sin(t + m.phase) * 28 + W) % W;
      const my = 380 + ((m.y - t * 22 + 520) % 520);
      ctx.fillStyle = 'rgba(255, 235, 175, 0.55)';
      ctx.beginPath(); ctx.arc(mx, my, m.r, 0, Math.PI * 2); ctx.fill();
    }});
  }}
}}

function drawSingleScene(ctx, scene, t) {{
  const dur = Math.max(0.1, scene.end - scene.start);
  const localP = Math.max(0, Math.min(1, (t - scene.start) / dur));

  ctx.save();
  let camScale = 1.0, camX = 0, camY = 0;
  if (scene.kamera === 'wide_shot') {{
    camScale = lerp(1.0, 1.07, localP);
  }} else if (scene.kamera === 'closeup_wajah') {{
    camScale = lerp(1.24, 1.32, localP);
    camY = -75;
  }} else if (scene.kamera === 'over_shoulder') {{
    camScale = lerp(1.12, 1.18, localP);
  }} else if (scene.kamera === 'pan_geser') {{
    camScale = 1.09;
    camX = lerp(-32, 32, localP);
  }} else if (scene.kamera === 'medium_shot') {{
    camScale = lerp(1.08, 1.15, localP);
  }} else {{
    camScale = lerp(1.14, 1.0, localP);
  }}

  ctx.translate(W / 2 + camX, H / 2 + camY);
  ctx.scale(camScale, camScale);
  ctx.translate(-W / 2, -H / 2);

  drawWorldArchitecture(ctx, scene.latar, t, localP);

  const isCouple = scene.pose.startsWith('pasangan');
  const isBackView = (scene.kamera === 'over_shoulder' || scene.latar === 'depan_cermin' || scene.latar === 'fajar_terbuka');
  drawSymbolicEffect(ctx, scene.simbol, 360, 675, t, localP);

  if (isCouple) {{
    const gap = scene.pose === 'pasangan_mendekat' ? lerp(28, 4, localP) : (scene.pose === 'pasangan_menoleh' ? 24 : 46);
    drawExpressiveHuman(ctx, {{
      x: 265 - gap, y: 710, scale: 1.24, facing: 1, backView: false,
      t, localProgress: localP, pose: scene.pose, gender: 'pria',
      shirtColor: '#374c66'
    }});
    drawExpressiveHuman(ctx, {{
      x: 455 + gap, y: 716, scale: 1.18, facing: -1, backView: false,
      t, localProgress: localP, pose: scene.pose, gender: 'wanita',
      shirtColor: '#7d4959'
    }});
  }} else {{
    // Variasikan posisi kiri / tengah / kanan berdasarkan index scene agar dinamis
    const posX = (scene.index % 3 === 1) ? 290 : ((scene.index % 3 === 2) ? 410 : 350);
    const facingDir = (scene.index % 3 === 2) ? -1 : 1;

    drawExpressiveHuman(ctx, {{
      x: posX, y: 710, scale: 1.38, facing: facingDir, backView: isBackView,
      t, localProgress: localP, pose: scene.pose, gender: scene.gender,
      shirtColor: scene.latar === 'fajar_terbuka' ? '#4c6578' : '#324459'
    }});
  }}

  // Properti meja depan khusus latar warung_sepi & meja_makan
  if (scene.latar === 'warung_sepi' || scene.latar === 'meja_makan') {{
    ctx.fillStyle = '#261b17'; ctx.fillRect(40, 855, 640, 28);
    ctx.fillStyle = '#17100d'; ctx.fillRect(75, 883, 570, 210);
    if (scene.latar === 'warung_sepi') {{
      ctx.fillStyle = '#e8e0d5'; ctx.fillRect(410, 843, 85, 12);
    }} else {{
      ctx.fillStyle = '#d98a5b'; ctx.beginPath(); ctx.roundRect(495, 814, 38, 41, 7); ctx.fill();
    }}
  }}

  ctx.restore();
}}

// --- TIPOGRAFI HOOK BERLAPIS DI BAGIAN ATAS LAYAR ---
function drawTopStoryTypography(ctx, scene, t) {{
  const topGrad = ctx.createLinearGradient(0, 0, 0, 395);
  topGrad.addColorStop(0, 'rgba(6, 9, 14, 0.96)');
  topGrad.addColorStop(0.68, 'rgba(6, 9, 14, 0.82)');
  topGrad.addColorStop(1, 'rgba(6, 9, 14, 0)');
  ctx.fillStyle = topGrad;
  ctx.fillRect(0, 0, W, 395);

  const isHook = (scene.hook_layer && scene.hook_layer.startsWith('hook'));
  const badgeText = scene.badge || 'RENUNGKAN';
  ctx.font = 'bold 18px sans-serif';
  const bw = ctx.measureText(badgeText).width + 34;
  const bx = (W - bw) / 2;
  const by = 86;

  ctx.fillStyle = isHook ? 'rgba(255, 107, 107, 0.24)' : 'rgba(255, 209, 102, 0.16)';
  ctx.strokeStyle = isHook ? 'rgba(255, 120, 120, 0.85)' : 'rgba(255, 209, 102, 0.65)';
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  ctx.roundRect(bx, by, bw, 32, 16);
  ctx.fill();
  ctx.stroke();

  ctx.fillStyle = isHook ? '#FF9F9F' : '#FFD166';
  ctx.textAlign = 'center';
  ctx.fillText(badgeText, W / 2, by + 22);

  const speakDur = Math.max(0.5, scene.speak_end - scene.start);
  const revealRatio = Math.min(1.0, (t - scene.start + 0.35) / speakDur);
  const allWords = scene.narasi.split(' ');
  const visibleCount = Math.max(1, Math.ceil(allWords.length * revealRatio));
  const shownWords = allWords.slice(0, visibleCount);

  ctx.font = 'bold 38px sans-serif';
  const maxLineW = W - 100;
  const lines = [];
  let curLine = [];
  let curW = 0;
  const spaceW = ctx.measureText(' ').width;

  for (const w of shownWords) {{
    const ww = ctx.measureText(w).width;
    if (curLine.length > 0 && curW + spaceW + ww > maxLineW) {{
      lines.push(curLine);
      curLine = [w];
      curW = ww;
    }} else {{
      curLine.push(w);
      curW += (curLine.length > 1 ? spaceW : 0) + ww;
    }}
  }}
  if (curLine.length > 0) lines.push(curLine);

  const highlights = scene.highlights || [];
  let startY = 172;
  lines.forEach((lineWords) => {{
    const totalLineW = lineWords.reduce((acc, w, i) => acc + ctx.measureText(w).width + (i > 0 ? spaceW : 0), 0);
    let drawX = (W - totalLineW) / 2;
    ctx.textAlign = 'left';

    lineWords.forEach((w) => {{
      const cleanW = w.toLowerCase().replace(/[.,!?…]/g, '');
      const isHighlight = highlights.some(h => h && (cleanW.includes(h) || h.includes(cleanW)) && cleanW.length > 2);

      ctx.fillStyle = 'rgba(0,0,0,0.85)';
      ctx.fillText(w, drawX + 2, startY + 2);

      ctx.fillStyle = isHighlight ? '#FFD166' : '#F8FAFC';
      ctx.fillText(w, drawX, startY);

      drawX += ctx.measureText(w).width + spaceW;
    }});
    startY += 50;
  }});
}}

window.renderFrame = function(t) {{
  let activeIdx = SCENES.findIndex(s => t >= s.start && t <= s.end);
  if (activeIdx === -1) activeIdx = SCENES.length - 1;
  const activeScene = SCENES[activeIdx];

  drawSingleScene(ctx, activeScene, t);

  const timeInScene = t - activeScene.start;
  if (activeIdx > 0 && timeInScene < 0.45) {{
    const alphaPrev = 1.0 - (timeInScene / 0.45);
    ctx.save();
    ctx.globalAlpha = alphaPrev;
    drawSingleScene(ctx, SCENES[activeIdx - 1], t);
    ctx.restore();
  }}

  const vig = ctx.createRadialGradient(W/2, H/2, 260, W/2, H/2, 760);
  vig.addColorStop(0, 'rgba(0,0,0,0)');
  vig.addColorStop(1, 'rgba(5,7,12,0.55)');
  ctx.fillStyle = vig;
  ctx.fillRect(0, 0, W, H);

  drawTopStoryTypography(ctx, activeScene, t);

  const count = SCENES.length;
  const gapB = 5;
  const barW = Math.min(40, Math.floor((W - 160 - (count - 1) * gapB) / count));
  const totalW = count * barW + (count - 1) * gapB;
  const startBX = (W - totalW) / 2;
  SCENES.forEach((_, i) => {{
    ctx.fillStyle = i <= activeIdx ? 'rgba(255, 209, 102, 0.85)' : 'rgba(255, 255, 255, 0.18)';
    ctx.beginPath();
    ctx.roundRect(startBX + i * (barW + gapB), 56, barW, 4, 2);
    ctx.fill();
  }});
}};

window.renderFrame(0);
</script>
</body>
</html>"""

    with open("scene_dinamis.html", "w", encoding="utf-8") as f:
        f.write(html)
    log(f"[Studio Visual] Mesin Lukis Prosedural ({len(scene_timings)} scene) selesai dirakit.")

# ==============================================================================
# 6. RENDERER KILAT + SOFT-DUCKING AUDIO MIXER (MUSIK TERDENGAR JELAS FULL)
# ==============================================================================
async def render_video_kilat(storyboard, durasi, scene_timings, out_mp4="output_reels.mp4"):
    build_multiscene_html(storyboard, durasi, scene_timings)
    total_frames = int(math.ceil(durasi * FPS))
    html_path = "file://" + os.path.abspath("scene_dinamis.html")

    # Musik tetap hangat di 30-35% saat narator bicara, lalu naik ke 65% saat jeda
    audio_mix = (
        "[1:a]volume=1.22,asplit=2[voice][sc];"
        "[2:a][sc]sidechaincompress=threshold=0.05:ratio=2.4:attack=160:release=700[bgm_ducked];"
        "[voice][bgm_ducked]amix=inputs=2:duration=first:normalize=0[aout]"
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
# 7. UPLOAD OTOMATIS KE FACEBOOK REELS
# ==============================================================================
def upload_facebook_reels(video_path, caption):
    if not FB_PAGE_ID or not FB_ACCESS_TOKEN:
        log("[Admin FB] FB_PAGE_ID atau FB_ACCESS_TOKEN kosong.")
        return "SIMULATED_VIDEO_ID"

    dur_vid = float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", video_path
    ]).decode().strip())

    file_size = os.path.getsize(video_path)
    with open(video_path, "rb") as vf:
        video_bytes = vf.read()

    log(f"[Admin FB] Mengunggah ke Facebook Reels ({dur_vid:.1f} dtk, {file_size // 1024} KB)...")
    fb_host = "https:" + chr(47) + chr(47) + "graph.facebook.com"
    init_url = build_url(fb_host, "v21.0", FB_PAGE_ID, "video_reels")

    try:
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
    except urllib.error.HTTPError as e:
        err_detail = e.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"Facebook API HTTP {e.code}: {err_detail}")

# ==============================================================================
# EKSEKUSI UTAMA
# ==============================================================================
async def main():
    now_wib = datetime.now(WIB)
    slot_id, tema, label_jam = cek_jadwal_wib(now_wib)
    force_run = os.environ.get("FORCE_RUN", "false").lower() == "true"

    history = load_json(HISTORY_FILE, {"posted_slots": [], "used_titles": [], "recent_worlds": [], "logs": []})
    history.setdefault("recent_worlds", [])

    if slot_id in history["posted_slots"] and not force_run:
        log(f"[Info] Slot {slot_id} ({label_jam}) sudah tayang hari ini. Melewati.")
        return

    log(f"=== SHIFT PRODUKSI LANTAI 4: {slot_id} | Target: {label_jam} | Tema: {tema.upper()} ===")

    storyboard = riset_ide_dan_storyboard(tema, history)
    durasi, scene_timings = await rekam_studio_vokal(storyboard, "voice.mp3")
    buat_musik_piano_dan_string(durasi, "bgm.wav")
    await render_video_kilat(storyboard, durasi, scene_timings, "output_reels.mp4")

    caption = f"{storyboard['judul']}\n\n{storyboard['caption_fb']}"
    video_id = upload_facebook_reels("output_reels.mp4", caption)

    if slot_id not in history["posted_slots"]:
        history["posted_slots"].append(slot_id)
    history["used_titles"].append(storyboard["judul"])
    if scene_timings:
        history["recent_worlds"].append(scene_timings[0]["latar"])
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
    history["recent_worlds"] = history["recent_worlds"][-15:]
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
