import os
import re
import json
import time
import math
import base64
import random
import asyncio
import subprocess
import urllib.request
import urllib.error
from datetime import datetime, timezone, timedelta
import edge_tts
from playwright.async_api import async_playwright

# ==============================================================================
# KONFIGURASI UTAMA (720x1280 @ 30fps - Pemeran Utama Tetap, Objek Koding AI)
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
# 0. KOLEKSI GAYA PAKAIAN HARIAN (PEMERAN UTAMA TETAP, PAKAIAN BERBEDA TIAP VIDEO)
# ==============================================================================
DAFTAR_GAYA_PAKAIAN = [
    {
        "id": "kaos_pendek_kasual",
        "jenis": "kaos_pendek",
        "label": "Kaos Pendek Kasual",
        "pria": {"baju": "#2d6a8a", "celana": "#2b303a", "sepatu": "#1f2329", "aksesori": "jam"},
        "wanita": {"baju": "#b56576", "celana": "#353945", "sepatu": "#2c2226", "aksesori": "tas_selempang"}
    },
    {
        "id": "kemeja_panjang_rapi",
        "jenis": "kemeja_panjang",
        "label": "Kemeja Lengan Panjang",
        "pria": {"baju": "#d8dee9", "celana": "#2e3440", "sepatu": "#3b2a22", "aksesori": "dasi_kendor"},
        "wanita": {"baju": "#6d8a96", "celana": "#2e3440", "sepatu": "#3b2a22", "aksesori": "hijab_krem"}
    },
    {
        "id": "jaket_hoodie_malam",
        "jenis": "jaket_hoodie",
        "label": "Jaket Hoodie",
        "pria": {"baju": "#435058", "celana": "#1f242c", "sepatu": "#4a4e57", "aksesori": "tas_ransel"},
        "wanita": {"baju": "#7b5e7b", "celana": "#252932", "sepatu": "#3d3f47", "aksesori": "hijab_abu"}
    },
    {
        "id": "sweater_hangat",
        "jenis": "sweater",
        "label": "Sweater Rajut",
        "pria": {"baju": "#8d5b4c", "celana": "#2c313c", "sepatu": "#231e1c", "aksesori": "jam"},
        "wanita": {"baju": "#c9a66b", "celana": "#34302d", "sepatu": "#3a2e28", "aksesori": "syal"}
    },
    {
        "id": "kemeja_pendek_harian",
        "jenis": "kemeja_pendek",
        "label": "Kemeja Lengan Pendek",
        "pria": {"baju": "#4f775d", "celana": "#3a352f", "sepatu": "#2c2623", "aksesori": "none"},
        "wanita": {"baju": "#5a6b8c", "celana": "#2c303a", "sepatu": "#262830", "aksesori": "tas_selempang"}
    },
    {
        "id": "polo_kerah_santai",
        "jenis": "polo",
        "label": "Baju Polo Kerah",
        "pria": {"baju": "#a44a3f", "celana": "#2b2f38", "sepatu": "#d8d8d8", "aksesori": "jam"},
        "wanita": {"baju": "#4a8b7c", "celana": "#333842", "sepatu": "#e0ddd5", "aksesori": "none"}
    }
]

def pilih_pakaian_hari_ini(history):
    recent = history.get("recent_outfits", [])[-4:]
    kandidat = [g for g in DAFTAR_GAYA_PAKAIAN if g["id"] not in recent]
    if not kandidat:
        kandidat = DAFTAR_GAYA_PAKAIAN
    pilihan = random.choice(kandidat)
    log(f"[Wardrobe] Gaya pakaian video ini: {pilihan['label']} ({pilihan['id']})")
    return pilihan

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
# 2. SUTRADARA AI: HOOK BERLAPIS + KODING OBJEK & FIGURAN PROSEDURAL UNIK
# ==============================================================================
def riset_ide_dan_storyboard(tema, history):
    riwayat_judul = history.get("used_titles", [])[-45:]
    riwayat_latar = history.get("recent_worlds", [])[-3:]

    deskripsi_pilar = {
        "ekonomi": "tekanan ekonomi keluarga, dompet menipis di akhir bulan, cicilan, usaha/warung yang sepi, dan perjuangan mencari nafkah",
        "rumah_tangga": "masalah rumah tangga, salah paham suami-istri, lelah mengurus rumah & anak, menahan ego, dan menjaga keutuhan keluarga",
        "beban_hidup": "beban hidup berat, kelelahan batin, rasa tertinggal saat melihat pencapaian orang lain, overthinking tengah malam, dan kekuatan untuk pulih"
    }[tema]

    prompt = f"""Kamu adalah Sutradara Animasi Refleksi Kehidupan & Programmer Canvas 2D Indonesia.
Buatkan 1 konsep video Reels vertikal berdurasi 68 - 80 detik (total 125 - 145 kata) bertema: {deskripsi_pilar}.
DILARANG mengulang judul yang mirip dengan: {json.dumps(riwayat_judul, ensure_ascii=False)}.
HINDARI memakai latar pembuka yang sama dengan video sebelumnya: {json.dumps(riwayat_latar, ensure_ascii=False)}.

ATURAN WAJIB HOOK BERLAPIS:
1. SCENE 1 (HOOK LAPIS 1 - DETIK 0-6): Tamparan realita emosi. Badge "STOP SEBENTAR" atau "JUJUR AJA", kamera "closeup_wajah".
2. SCENE 2 - 3 (PENDALAMAN EMOSI): Situasi nyata sehari-hari.
3. SCENE 4 (HOOK LAPIS 2 / RE-HOOK - DETIK 22-30): Pembalik sudut pandang. Badge "TAPI SADAR GAK?".
4. SCENE 5 - 6 (KONTRAS DULU vs SEKARANG).
5. SCENE 7 (HOOK LAPIS 3 - DETIK 48-55): Pengunci klimaks. Badge "DENGERIN INI".
6. SCENE 8 - 10 (RESOLUSI HANGAT & HARAPAN): Akhiri dengan latar "fajar_terbuka".

ATURAN KHUSUS `objek_koding_js` (WAJIB KODING SENDIRI, BUKAN TEMPLATE):
- Pemeran utama sudah digambar otomatis oleh fungsi utama di tengah bawah (x sekitar 360, kaki di y=985).
- Untuk SETIAP scene, tulis kode JavaScript Canvas 2D murni (1 sampai 8 baris ringkas, menggunakan variabel `ctx`, `W`, `H`, `t`, `localP`) untuk menggambar objek pendukung/properti unik atau figuran siluet jauh yang relevan dengan narasi scene tersebut (misal: tumpukan nota di samping, kucing duduk di pojok, sepeda motor parkir, burung terbang, lampu gantung bergoyang, gerobak kopi, dll).
- DILARANG menulis tag HTML, markdown, atau deklarasi ulang fungsi. Tulis isi baris perintah `ctx...` saja.
- Pastikan koordinat tidak menutupi teks atas (y > 410) dan menyatu dengan suasana malam/hangat.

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
      "gender": "pria atau wanita",
      "keramaian": 0,
      "objek_koding_js": "ctx.fillStyle='#2b303a'; ctx.fillRect(540, 860, 70, 50);"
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
            "gender": data["scenes"][-1].get("gender", "pria"),
            "keramaian": 0,
            "objek_koding_js": ""
        })

    log(f"[Sutradara AI] Storyboard siap: '{data['judul']}' ({len(data['scenes'])} scene + objek koding AI)")
    return data

# ==============================================================================
# 3. STUDIO VOKAL MIKRO-FRASA PENUH EMOSI + DUKUNGAN RVC (suaraku.pth)
# ==============================================================================
def bersihkan_teks_tts(teks):
    """Membersihkan tanda baca berulang atau simbol aneh yang membuat edge-tts gagal bersuara."""
    t = re.sub(r'\.{2,}', ', ', teks)
    t = re.sub(r'[—–]+', ', ', t)
    t = re.sub(r'[^\w\s,\.\?\!\-\'"]', ' ', t)
    t = re.sub(r'\s+', ' ', t).strip(' ,.-')
    return t

def pecah_mikro_frasa(kalimat, akting):
    """Memecah 1 kalimat menjadi mikro-frasa valid yang pasti mengandung kata untuk dibaca TTS."""
    raw_potongan = re.split(r'(?<=[,…—])\s*|\.{2,}\s*', kalimat)
    potongan = []
    for p in raw_potongan:
        bersih = bersihkan_teks_tts(p)
        if re.search(r'[a-zA-Z0-9]', bersih):
            potongan.append(bersih)

    if not potongan:
        fallback = bersihkan_teks_tts(kalimat) or "Tarik napas pelan sejenak"
        return [(fallback, "-8%", "-2Hz", 0.0)]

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
            pitch = "+0Hz" if i == 0 else "+2Hz"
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
        rvc_wav = "_rvc_raw.wav"
        rvc = RVCInference(device="cpu")
        rvc.load_model(RVC_MODEL_PATH)
        rvc.set_params(f0method="rmvpe", f0up_key=0, index_rate=0.75, protect=0.33)
        rvc.infer_file(in_mp3, rvc_wav)
        if os.path.exists(rvc_wav) and os.path.getsize(rvc_wav) > 1000:
            subprocess.run([
                "ffmpeg", "-y", "-i", rvc_wav,
                "-af", "highpass=f=80,loudnorm=I=-16:TP=-1.5:LRA=11",
                "-c:a", "libmp3lame", "-b:a", "192k", out_mp3
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            log("[RVC Voice Clone] Berhasil mengkloning warna suaramu!")
            return True
    except Exception as e:
        log(f"[RVC Voice Clone] Lewati RVC ({e}), gunakan vokal mikro-frasa.")
    return False

async def rekam_studio_vokal(storyboard, out_mp3="voice.mp3"):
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

            await asyncio.sleep(0.35)
            sukses = False
            for attempt in range(1, 5):
                voice_use = suara_utama if attempt <= 2 else suara_cadangan
                rate_use = rate if attempt <= 2 else "-5%"
                pitch_use = pitch if attempt <= 2 else "+0Hz"
                try:
                    comm = edge_tts.Communicate(
                        text=frasa,
                        voice=voice_use,
                        rate=rate_use,
                        pitch=pitch_use
                    )
                    with open(seg_mp3, "wb") as f:
                        async for chunk in comm.stream():
                            if chunk["type"] == "audio":
                                f.write(chunk["data"])
                    if os.path.exists(seg_mp3) and os.path.getsize(seg_mp3) > 600:
                        sukses = True
                        break
                except Exception as e:
                    log(f"[Studio Vokal] Retry mikro-frasa {sub_counter} ('{frasa}') percobaan {attempt}: {e}")
                    await asyncio.sleep(1.5 * attempt)

            if not sukses:
                log(f"[Studio Vokal] Melewati mikro-frasa '{frasa}' dengan jeda hening 0.3 dtk.")
                subprocess.run([
                    "ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                    "-t", "0.3", seg_wav
                ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            else:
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
            "keramaian": int(sc.get("keramaian", 0) or 0),
            "objek_koding_js": str(sc.get("objek_koding_js", "") or ""),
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
                "gender": sc.get("gender", "pria"),
                "keramaian": 0,
                "objek_koding_js": ""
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
    pad = (
        "0.14*sin(2*PI*t*(if(lt(mod(t,16),4),220.00,if(lt(mod(t,16),8),174.61,if(lt(mod(t,16),12),261.63,196.00))))) + "
        "0.11*sin(2*PI*t*(if(lt(mod(t,16),4),261.63,if(lt(mod(t,16),8),220.00,if(lt(mod(t,16),12),329.63,246.94))))) + "
        "0.09*sin(2*PI*t*(if(lt(mod(t,16),4),329.63,if(lt(mod(t,16),8),261.63,if(lt(mod(t,16),12),392.00,293.66)))))"
    )
    arp = (
        "0.18*sin(2*PI*t*(if(lt(mod(t,4),1),440.00,if(lt(mod(t,4),2),523.25,if(lt(mod(t,4),3),659.25,523.25)))))*"
        "exp(-1.35*mod(t,1))"
    )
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
# 5. MESIN LUKIS PROSEDURAL: PEMERAN UTAMA TETAP + EKSEKUTOR OBJEK KODING AI
# ==============================================================================
def build_multiscene_html(storyboard, durasi, scene_timings, outfit_hari_ini):
    scenes_json = json.dumps(scene_timings, ensure_ascii=False)
    judul_json = json.dumps(storyboard["judul"], ensure_ascii=False)
    outfit_json = json.dumps(outfit_hari_ini, ensure_ascii=False)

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
const OUTFIT = {outfit_json};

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

const crowdPool = Array.from({{length: 10}}, (_, i) => ({{
  baseX: 60 + ((i * 145) % 680),
  dir: i % 2 === 0 ? 1 : -1,
  spd: 18 + (i % 4) * 12,
  scale: 0.42 + (i % 3) * 0.11,
  shirt: ['#394961', '#5a4450', '#41574c', '#6b5342', '#3a4254'][i % 5],
  pants: ['#1c212b', '#262328', '#1e2422'][i % 3],
  gender: i % 2 === 0 ? 'pria' : 'wanita',
  jenis: ['kaos_pendek', 'kemeja_panjang', 'jaket_hoodie', 'sweater'][i % 4],
  hasUmbrella: (i % 3 === 0)
}}));

function lerp(a, b, t) {{ return a + (b - a) * Math.max(0, Math.min(1, t)); }}
function easeInOut(t) {{ t = Math.max(0, Math.min(1, t)); return t < 0.5 ? 2*t*t : -1+(4-2*t)*t; }}

// Eksekutor aman untuk objek_koding_js yang ditulis Gemini per scene
const customRenderers = SCENES.map(sc => {{
  const code = (sc.objek_koding_js || '').trim();
  if (!code) return null;
  try {{
    return new Function('ctx', 'W', 'H', 't', 'localP', code);
  }} catch (e) {{
    return null;
  }}
}});

function drawCustomAIObjects(ctx, sceneIndex, t, localP) {{
  const fn = customRenderers[sceneIndex];
  if (!fn) return;
  ctx.save();
  try {{
    fn(ctx, W, H, t, localP);
  }} catch (e) {{
    // Jika ada error runtime dari kode prosedural AI, abaikan agar video tetap selesai
  }}
  ctx.restore();
}}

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
      const startY = cy - 45 + Math.abs(i) * 18;
      const endX = side < 0 ? 35 : W - 35;
      const endY = startY - 40 + Math.sin(t * 3 + i) * 15;
      ctx.beginPath();
      ctx.moveTo(startX, startY);
      ctx.quadraticCurveTo((startX + endX)/2, startY + Math.cos(t * 2.5 + i) * 26, endX, endY);
      ctx.stroke();
    }}
  }} else if (simbol === 'struk_melayang') {{
    const items = [
      {{ dx: -165, dy: -160, rot: -0.18 }},
      {{ dx: 160, dy: -135, rot: 0.22 }},
      {{ dx: -140, dy: -45, rot: -0.10 }}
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
    const hy = cy - 235 + Math.sin(t * 2.5) * 6;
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
      const py = cy - 235 + Math.sin(a) * rad * 0.7;
      if (a === 0) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    }}
    ctx.stroke();
  }} else if (simbol === 'perisai_cahaya' || simbol === 'cahaya_hangat') {{
    const rad = lerp(145, 210, easeInOut(localP)) + Math.sin(t * 2) * 6;
    const aura = ctx.createRadialGradient(cx, cy - 40, 30, cx, cy - 40, rad);
    aura.addColorStop(0, 'rgba(255, 212, 135, 0.30)');
    aura.addColorStop(0.75, 'rgba(255, 195, 110, 0.12)');
    aura.addColorStop(1, 'rgba(255, 195, 110, 0)');
    ctx.fillStyle = aura;
    ctx.beginPath();
    ctx.arc(cx, cy - 40, rad, 0, Math.PI * 2);
    ctx.fill();
  }}
  ctx.restore();
}}

// --- KARAKTER MANUSIA TUBUH LENGKAP (PEMERAN UTAMA KONSISTEN) ---
function drawFullBodyHuman(ctx, cfg) {{
  const {{
    x, y, scale = 1, facing = 1, backView = false,
    t = 0, localProgress = 0,
    pose = 'menunduk_lelah',
    gender = 'pria',
    jenisBaju = 'kaos_pendek',
    shirtColor = '#2d6a8a',
    pantsColor = '#2b303a',
    shoeColor = '#1f2329',
    aksesori = 'none',
    isWalking = false,
    hasUmbrella = false,
    alpha = 1.0,
    rimLight = 'rgba(255, 205, 135, 0.38)'
  }} = cfg;

  const isFemale = (gender === 'wanita');
  const isShortSleeve = (jenisBaju === 'kaos_pendek' || jenisBaju === 'kemeja_pendek' || jenisBaju === 'polo');
  const skinColor = '#eab694';
  const skinDark = '#cf9674';
  const breath = Math.sin(t * 2.1);
  const walkSwing = isWalking ? Math.sin(t * 5.2) : 0;
  const blinkCycle = (t + (facing > 0 ? 0 : 1.7)) % 4.1;
  const isBlinking = (blinkCycle > 3.85 && blinkCycle < 4.02);
  const relief = easeInOut(localProgress);

  let headAngle = 0.08, shoulderY = 0, browTilt = -0.15, mouthCurve = -1;
  if (pose === 'menunduk_lelah' || pose === 'pijat_kening' || pose === 'peluk_lutut') {{
    headAngle = lerp(0.26, 0.10, relief);
    shoulderY = lerp(8, 2, relief);
    browTilt = lerp(-0.28, -0.12, relief);
    mouthCurve = lerp(-4, -1, relief);
  }} else if (pose === 'tatap_jauh' || pose === 'pasangan_renggang') {{
    headAngle = lerp(0.08, -0.02, relief);
    shoulderY = lerp(4, 0, relief);
    browTilt = lerp(-0.14, 0.02, relief);
    mouthCurve = lerp(-2, 2, relief);
  }} else {{
    headAngle = lerp(0.04, -0.06, relief);
    shoulderY = lerp(2, -3, relief);
    browTilt = lerp(-0.06, 0.08, relief);
    mouthCurve = lerp(0, 6, relief);
  }}

  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.translate(x, y);
  ctx.scale(scale * facing, scale);

  ctx.fillStyle = 'rgba(0,0,0,0.40)';
  ctx.beginPath();
  ctx.ellipse(0, 4, 46, 11, 0, 0, Math.PI * 2);
  ctx.fill();

  const legLeftOffset = isWalking ? walkSwing * 18 : -11;
  const legRightOffset = isWalking ? -walkSwing * 18 : 13;

  ctx.strokeStyle = pantsColor;
  ctx.lineWidth = 22;
  ctx.lineCap = 'round';
  ctx.beginPath(); ctx.moveTo(-8, -125); ctx.lineTo(legLeftOffset, -14); ctx.stroke();
  ctx.fillStyle = shoeColor;
  ctx.beginPath(); ctx.ellipse(legLeftOffset + 7, -6, 18, 9, 0, 0, Math.PI * 2); ctx.fill();

  ctx.strokeStyle = pantsColor;
  ctx.lineWidth = 24;
  ctx.beginPath(); ctx.moveTo(8, -125); ctx.lineTo(legRightOffset, -14); ctx.stroke();
  ctx.fillStyle = shoeColor;
  ctx.beginPath(); ctx.ellipse(legRightOffset + 8, -6, 20, 9, 0, 0, Math.PI * 2); ctx.fill();

  ctx.fillStyle = '#1b1d24';
  ctx.beginPath(); ctx.roundRect(-29, -138, 58, 16, 6); ctx.fill();

  ctx.save();
  ctx.translate(0, -130 + breath * 2.5);

  if (aksesori === 'tas_ransel') {{
    ctx.fillStyle = '#252a33';
    ctx.beginPath(); ctx.roundRect(-48, -108 + shoulderY, 26, 78, 10); ctx.fill();
  }}

  ctx.strokeStyle = isShortSleeve ? skinDark : shirtColor;
  ctx.lineWidth = 17;
  ctx.lineCap = 'round';
  ctx.beginPath(); ctx.moveTo(-22, -98 + shoulderY); ctx.lineTo(-34 - walkSwing * 14, -22 + shoulderY); ctx.stroke();
  if (isShortSleeve) {{
    ctx.strokeStyle = shirtColor; ctx.lineWidth = 20;
    ctx.beginPath(); ctx.moveTo(-22, -98 + shoulderY); ctx.lineTo(-27 - walkSwing * 5, -62 + shoulderY); ctx.stroke();
  }}

  ctx.fillStyle = shirtColor;
  ctx.beginPath();
  ctx.moveTo(-32, 6);
  ctx.quadraticCurveTo(-38, -58 + shoulderY, -28, -108 + shoulderY);
  ctx.quadraticCurveTo(0, -120 + shoulderY, 28, -108 + shoulderY);
  ctx.quadraticCurveTo(38, -58 + shoulderY, 32, 6);
  ctx.closePath();
  ctx.fill();
  ctx.strokeStyle = rimLight; ctx.lineWidth = 2.5; ctx.stroke();

  if (jenisBaju === 'kemeja_panjang' || jenisBaju === 'kemeja_pendek') {{
    ctx.strokeStyle = 'rgba(0,0,0,0.22)'; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(4, -106 + shoulderY); ctx.lineTo(4, 2); ctx.stroke();
    ctx.fillStyle = 'rgba(255,255,255,0.65)';
    for (let k = -88; k <= -10; k += 22) {{
      ctx.beginPath(); ctx.arc(4, k + shoulderY, 2.3, 0, Math.PI * 2); ctx.fill();
    }}
    ctx.fillStyle = shirtColor;
    ctx.beginPath();
    ctx.moveTo(-14, -110 + shoulderY); ctx.lineTo(0, -96 + shoulderY); ctx.lineTo(14, -110 + shoulderY);
    ctx.closePath(); ctx.fill();
  }} else if (jenisBaju === 'jaket_hoodie') {{
    ctx.fillStyle = 'rgba(0,0,0,0.18)';
    ctx.beginPath(); ctx.roundRect(-20, -40, 40, 32, 8); ctx.fill();
    ctx.strokeStyle = '#e5e9f0'; ctx.lineWidth = 2.2;
    ctx.beginPath();
    ctx.moveTo(-6, -106 + shoulderY); ctx.lineTo(-8, -74 + shoulderY);
    ctx.moveTo(6, -106 + shoulderY); ctx.lineTo(8, -74 + shoulderY);
    ctx.stroke();
  }} else if (jenisBaju === 'polo') {{
    ctx.strokeStyle = 'rgba(0,0,0,0.28)'; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(4, -108 + shoulderY); ctx.lineTo(4, -80 + shoulderY); ctx.stroke();
  }} else if (jenisBaju === 'sweater') {{
    ctx.fillStyle = 'rgba(0,0,0,0.16)'; ctx.fillRect(-32, -8, 64, 14);
  }}

  if (aksesori === 'tas_selempang') {{
    ctx.strokeStyle = '#241b18'; ctx.lineWidth = 5;
    ctx.beginPath(); ctx.moveTo(-22, -108 + shoulderY); ctx.lineTo(28, -4); ctx.stroke();
  }} else if (aksesori === 'dasi_kendor') {{
    ctx.fillStyle = '#3d2228';
    ctx.beginPath();
    ctx.moveTo(2, -100 + shoulderY); ctx.lineTo(10, -44 + shoulderY);
    ctx.lineTo(4, -34 + shoulderY); ctx.lineTo(-3, -44 + shoulderY);
    ctx.closePath(); ctx.fill();
  }}

  ctx.fillStyle = skinDark;
  ctx.beginPath(); ctx.roundRect(-9, -128 + shoulderY, 18, 22, 7); ctx.fill();

  ctx.save();
  ctx.translate(backView ? 0 : 2, -142 + shoulderY);
  ctx.rotate((backView ? headAngle * 0.35 : headAngle) + breath * 0.015);

  if (backView) {{
    ctx.fillStyle = (aksesori === 'hijab_krem') ? '#d8c3a5' : (aksesori === 'hijab_abu' ? '#5c6370' : '#181a22');
    ctx.beginPath(); ctx.ellipse(0, -18, isFemale ? 30 : 26, isFemale ? 36 : 30, 0, 0, Math.PI * 2); ctx.fill();
  }} else {{
    if (isFemale && (aksesori === 'hijab_krem' || aksesori === 'hijab_abu')) {{
      ctx.fillStyle = aksesori === 'hijab_krem' ? '#d8c3a5' : '#5c6370';
      ctx.beginPath(); ctx.ellipse(-2, -14, 34, 40, -0.05, 0, Math.PI * 2); ctx.fill();
    }} else if (isFemale) {{
      ctx.fillStyle = '#181a22';
      ctx.beginPath(); ctx.ellipse(-8, -8, 32, 42, -0.08, 0, Math.PI * 2); ctx.fill();
    }}
    ctx.fillStyle = skinColor;
    ctx.beginPath(); ctx.ellipse(2, -18, 24, 29, 0, 0, Math.PI * 2); ctx.fill();

    if (!(aksesori === 'hijab_krem' || aksesori === 'hijab_abu')) {{
      const wind = Math.sin(t * 1.6) * 2.5;
      ctx.fillStyle = '#181a22';
      ctx.beginPath();
      ctx.moveTo(-24, -18);
      ctx.quadraticCurveTo(-25, -52, 6, -50);
      ctx.quadraticCurveTo(30, -47, 26, -22 + wind * 0.4);
      ctx.quadraticCurveTo(14, -34, 3, -28 + wind);
      ctx.quadraticCurveTo(-10, -32, -18, -12);
      ctx.closePath(); ctx.fill();
    }}

    ctx.save();
    ctx.translate(13, -24); ctx.rotate(browTilt);
    ctx.strokeStyle = '#181a22'; ctx.lineWidth = 2.8; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(-6, 0); ctx.lineTo(6, 0); ctx.stroke();
    ctx.restore();

    ctx.strokeStyle = '#1f1c24'; ctx.lineWidth = 2.6; ctx.lineCap = 'round';
    ctx.beginPath();
    if (isBlinking || pose === 'menunduk_lelah' || pose === 'pijat_kening') {{
      ctx.moveTo(7, -15); ctx.quadraticCurveTo(13, -11, 19, -15);
    }} else {{
      ctx.moveTo(7, -15); ctx.quadraticCurveTo(13, -19, 19, -15);
    }}
    ctx.stroke();

    ctx.strokeStyle = '#99554a'; ctx.lineWidth = 2.4;
    ctx.beginPath(); ctx.moveTo(8, -2); ctx.quadraticCurveTo(14, -2 + mouthCurve, 19, -3); ctx.stroke();
  }}
  ctx.restore();

  if (!backView) {{
    let handX = 16 + walkSwing * 14, handY = -20 + shoulderY;
    if (pose === 'pijat_kening') {{ handX = lerp(22, 26, relief); handY = lerp(-152, -138, relief); }}
    else if (pose === 'tatap_jauh' || pose === 'peluk_lutut') {{ handX = 24; handY = -44; }}
    else if (hasUmbrella) {{ handX = 26; handY = -92; }}

    ctx.strokeStyle = isShortSleeve ? skinColor : shirtColor;
    ctx.lineWidth = 17; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    ctx.beginPath(); ctx.moveTo(14, -96 + shoulderY); ctx.quadraticCurveTo(34, -56 + shoulderY, handX, handY); ctx.stroke();
    if (isShortSleeve) {{
      ctx.strokeStyle = shirtColor; ctx.lineWidth = 21;
      ctx.beginPath(); ctx.moveTo(14, -96 + shoulderY); ctx.lineTo(24, -64 + shoulderY); ctx.stroke();
    }}
    ctx.fillStyle = skinColor;
    ctx.beginPath(); ctx.arc(handX, handY, 8.5, 0, Math.PI * 2); ctx.fill();
    if (aksesori === 'jam') {{ ctx.fillStyle = '#d4af37'; ctx.fillRect(handX - 5, handY - 9, 10, 4); }}
    if (hasUmbrella) {{
      ctx.strokeStyle = '#d8dee9'; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(handX, handY); ctx.lineTo(handX + 2, handY - 125); ctx.stroke();
      ctx.fillStyle = '#2c3e50';
      ctx.beginPath(); ctx.arc(handX + 2, handY - 115, 62, Math.PI, 0, false); ctx.closePath(); ctx.fill();
    }}
  }}

  ctx.restore();
  ctx.restore();
}}

function drawBackgroundCrowd(ctx, latar, t, extraCount = 0) {{
  let jumlah = 0, groundY = 920;
  if (latar === 'halte_hujan') {{ jumlah = 4; groundY = 920; }}
  else if (latar === 'perjalanan_pulang') {{ jumlah = 6; groundY = 900; }}
  else if (latar === 'warung_sepi') {{ jumlah = 1; groundY = 920; }}
  else if (latar === 'fajar_terbuka') {{ jumlah = 2; groundY = 855; }}
  jumlah = Math.min(crowdPool.length, jumlah + extraCount);

  for (let i = 0; i < jumlah; i++) {{
    const p = crowdPool[i];
    const px = ((p.baseX + p.dir * t * p.spd) % (W + 160) + (W + 160)) % (W + 160) - 80;
    drawFullBodyHuman(ctx, {{
      x: px, y: groundY + (i % 2) * 14, scale: p.scale, facing: p.dir, backView: false,
      t: t + i * 0.6, localProgress: 0.5, pose: 'tatap_jauh', gender: p.gender,
      jenisBaju: p.jenis, shirtColor: p.shirt, pantsColor: p.pants, shoeColor: '#171a21',
      isWalking: true, hasUmbrella: (latar === 'halte_hujan' && p.hasUmbrella), alpha: 0.42
    }});
  }}
}}

function drawWorldArchitecture(ctx, latar, t, localP, extraCrowd = 0, sceneIndex = 0) {{
  if (latar === 'halte_hujan') {{
    const bg = ctx.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, '#09111e'); bg.addColorStop(0.65, '#16253b'); bg.addColorStop(1, '#080c14');
    ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = '#0e1726';
    [0, 120, 250, 390, 520, 620].forEach((gx, idx) => {{
      const gh = 220 + (idx % 3) * 80;
      ctx.fillRect(gx, 910 - gh, 105, gh);
    }});
    ctx.fillStyle = '#1d2636'; ctx.fillRect(585, 320, 14, 620);
    const cone = ctx.createRadialGradient(575, 340, 10, 520, 640, 370);
    cone.addColorStop(0, 'rgba(255, 210, 120, 0.55)'); cone.addColorStop(1, 'rgba(255, 210, 120, 0)');
    ctx.fillStyle = cone; ctx.fillRect(0, 280, W, 720);
    ctx.fillStyle = '#1b2230';
    ctx.beginPath(); ctx.moveTo(30, 415); ctx.lineTo(485, 390); ctx.lineTo(485, 410); ctx.lineTo(30, 435); ctx.fill();
    ctx.fillRect(75, 425, 12, 515); ctx.fillRect(420, 405, 10, 535);
    ctx.fillStyle = '#0c121c'; ctx.fillRect(0, 930, W, 350);
    drawBackgroundCrowd(ctx, latar, t, extraCrowd);
    drawCustomAIObjects(ctx, sceneIndex, t, localP);
    ctx.strokeStyle = 'rgba(180, 215, 255, 0.34)'; ctx.lineWidth = 1.7;
    rainDrops.forEach(r => {{
      const ry = (r.y + t * r.spd) % H;
      const rx = (r.x + t * 35) % W;
      ctx.beginPath(); ctx.moveTo(rx, ry); ctx.lineTo(rx - 5, ry + r.len); ctx.stroke();
    }});
  }} else if (latar === 'warung_sepi') {{
    const bg = ctx.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, '#141118'); bg.addColorStop(0.6, '#231d29'); bg.addColorStop(1, '#0f0c12');
    ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = '#110d14'; ctx.fillRect(0, 930, W, 350);
    drawBackgroundCrowd(ctx, latar, t, extraCrowd);
    drawCustomAIObjects(ctx, sceneIndex, t, localP);
  }} else if (latar === 'kamar_tengah_malam') {{
    ctx.fillStyle = '#070a12'; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = '#090c14'; ctx.fillRect(0, 935, W, 345);
    drawCustomAIObjects(ctx, sceneIndex, t, localP);
  }} else if (latar === 'meja_makan') {{
    const bg = ctx.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, '#1c1518'); bg.addColorStop(0.6, '#2e2226'); bg.addColorStop(1, '#140f12');
    ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = '#140f12'; ctx.fillRect(0, 935, W, 345);
    drawCustomAIObjects(ctx, sceneIndex, t, localP);
  }} else if (latar === 'teras_malam') {{
    const bg = ctx.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, '#0b1021'); bg.addColorStop(0.6, '#1a2440'); bg.addColorStop(1, '#0d111c');
    ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = 'rgba(255, 242, 200, 0.85)';
    ctx.beginPath(); ctx.arc(530, 410, 26, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#0d111c'; ctx.fillRect(0, 935, W, 345);
    drawCustomAIObjects(ctx, sceneIndex, t, localP);
  }} else if (latar === 'perjalanan_pulang') {{
    ctx.fillStyle = '#0b0d14'; ctx.fillRect(0, 0, W, H);
    bokehLights.forEach(b => {{
      const bx = (b.x - t * b.spd + W * 4) % W;
      ctx.fillStyle = `rgba(${{b.hue}}, 0.24)`;
      ctx.beginPath(); ctx.arc(bx, b.y, b.r, 0, Math.PI * 2); ctx.fill();
    }});
    ctx.fillStyle = '#161b26'; ctx.fillRect(0, 910, W, 370);
    drawBackgroundCrowd(ctx, latar, t, extraCrowd);
    drawCustomAIObjects(ctx, sceneIndex, t, localP);
  }} else if (latar === 'depan_cermin') {{
    ctx.fillStyle = '#121822'; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = '#1c2636'; ctx.fillRect(140, 360, 440, 470);
    ctx.strokeStyle = '#3b4c66'; ctx.lineWidth = 10; ctx.strokeRect(140, 360, 440, 470);
    ctx.fillStyle = '#0d1118'; ctx.fillRect(0, 935, W, 345);
    drawCustomAIObjects(ctx, sceneIndex, t, localP);
  }} else {{
    const bg = ctx.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, '#2a213d'); bg.addColorStop(0.45, '#6b4252');
    bg.addColorStop(0.76, '#bd7455'); bg.addColorStop(1, '#1c151e');
    ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);
    const sunY = lerp(690, 540, localP);
    const sunGlow = ctx.createRadialGradient(360, sunY, 15, 360, sunY, 340);
    sunGlow.addColorStop(0, 'rgba(255, 228, 155, 0.90)');
    sunGlow.addColorStop(1, 'rgba(255, 185, 110, 0)');
    ctx.fillStyle = sunGlow; ctx.fillRect(0, 250, W, 750);
    ctx.fillStyle = '#1b141f';
    ctx.beginPath(); ctx.moveTo(0, 855); ctx.quadraticCurveTo(220, 785, 460, 835);
    ctx.quadraticCurveTo(600, 865, W, 815); ctx.lineTo(W, H); ctx.lineTo(0, H); ctx.fill();
    drawBackgroundCrowd(ctx, latar, t, extraCrowd);
    drawCustomAIObjects(ctx, sceneIndex, t, localP);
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
  if (scene.kamera === 'wide_shot') camScale = lerp(1.0, 1.06, localP);
  else if (scene.kamera === 'closeup_wajah') {{ camScale = lerp(1.18, 1.24, localP); camY = 30; }}
  else if (scene.kamera === 'over_shoulder') camScale = lerp(1.10, 1.15, localP);
  else if (scene.kamera === 'pan_geser') {{ camScale = 1.07; camX = lerp(-28, 28, localP); }}
  else if (scene.kamera === 'medium_shot') camScale = lerp(1.06, 1.12, localP);
  else camScale = lerp(1.12, 1.0, localP);

  ctx.translate(W / 2 + camX, H / 2 + camY);
  ctx.scale(camScale, camScale);
  ctx.translate(-W / 2, -H / 2);

  drawWorldArchitecture(ctx, scene.latar, t, localP, scene.keramaian || 0, scene.index);

  const isCouple = scene.pose.startsWith('pasangan');
  const isBackView = (scene.kamera === 'over_shoulder' || scene.latar === 'depan_cermin' || scene.latar === 'fajar_terbuka');
  const groundY = 985;
  drawSymbolicEffect(ctx, scene.simbol, 360, groundY - 85, t, localP);

  const outfitPria = OUTFIT.pria;
  const outfitWanita = OUTFIT.wanita;

  if (isCouple) {{
    const gap = scene.pose === 'pasangan_mendekat' ? lerp(28, 4, localP) : (scene.pose === 'pasangan_menoleh' ? 24 : 46);
    drawFullBodyHuman(ctx, {{
      x: 270 - gap, y: groundY, scale: 1.38, facing: 1, backView: false,
      t, localProgress: localP, pose: scene.pose, gender: 'pria',
      jenisBaju: OUTFIT.jenis, shirtColor: outfitPria.baju,
      pantsColor: outfitPria.celana, shoeColor: outfitPria.sepatu, aksesori: outfitPria.aksesori
    }});
    drawFullBodyHuman(ctx, {{
      x: 450 + gap, y: groundY, scale: 1.32, facing: -1, backView: false,
      t, localProgress: localP, pose: scene.pose, gender: 'wanita',
      jenisBaju: OUTFIT.jenis, shirtColor: outfitWanita.baju,
      pantsColor: outfitWanita.celana, shoeColor: outfitWanita.sepatu, aksesori: outfitWanita.aksesori
    }});
  }} else {{
    const isFemale = (scene.gender === 'wanita');
    const chosen = isFemale ? outfitWanita : outfitPria;
    const posX = (scene.index % 3 === 1) ? 305 : ((scene.index % 3 === 2) ? 415 : 360);
    const facingDir = (scene.index % 3 === 2) ? -1 : 1;

    drawFullBodyHuman(ctx, {{
      x: posX, y: groundY, scale: 1.48, facing: facingDir, backView: isBackView,
      t, localProgress: localP, pose: scene.pose, gender: scene.gender,
      jenisBaju: OUTFIT.jenis, shirtColor: chosen.baju,
      pantsColor: chosen.celana, shoeColor: chosen.sepatu, aksesori: chosen.aksesori,
      isWalking: (scene.latar === 'perjalanan_pulang')
    }});
  }}

  ctx.restore();
}}

function drawTopStoryTypography(ctx, scene, t) {{
  const topGrad = ctx.createLinearGradient(0, 0, 0, 395);
  topGrad.addColorStop(0, 'rgba(6, 9, 14, 0.96)');
  topGrad.addColorStop(0.68, 'rgba(6, 9, 14, 0.82)');
  topGrad.addColorStop(1, 'rgba(6, 9, 14, 0)');
  ctx.fillStyle = topGrad; ctx.fillRect(0, 0, W, 395);

  const isHook = (scene.hook_layer && scene.hook_layer.startsWith('hook'));
  const badgeText = scene.badge || 'RENUNGKAN';
  ctx.font = 'bold 18px sans-serif';
  const bw = ctx.measureText(badgeText).width + 34;
  const bx = (W - bw) / 2, by = 86;

  ctx.fillStyle = isHook ? 'rgba(255, 107, 107, 0.24)' : 'rgba(255, 209, 102, 0.16)';
  ctx.strokeStyle = isHook ? 'rgba(255, 120, 120, 0.85)' : 'rgba(255, 209, 102, 0.65)';
  ctx.lineWidth = 1.6;
  ctx.beginPath(); ctx.roundRect(bx, by, bw, 32, 16); ctx.fill(); ctx.stroke();

  ctx.fillStyle = isHook ? '#FF9F9F' : '#FFD166';
  ctx.textAlign = 'center'; ctx.fillText(badgeText, W / 2, by + 22);

  const speakDur = Math.max(0.5, scene.speak_end - scene.start);
  const revealRatio = Math.min(1.0, (t - scene.start + 0.35) / speakDur);
  const allWords = scene.narasi.split(' ');
  const visibleCount = Math.max(1, Math.ceil(allWords.length * revealRatio));
  const shownWords = allWords.slice(0, visibleCount);

  ctx.font = 'bold 38px sans-serif';
  const maxLineW = W - 100, lines = [];
  let curLine = [], curW = 0;
  const spaceW = ctx.measureText(' ').width;

  for (const w of shownWords) {{
    const ww = ctx.measureText(w).width;
    if (curLine.length > 0 && curW + spaceW + ww > maxLineW) {{
      lines.push(curLine); curLine = [w]; curW = ww;
    }} else {{
      curLine.push(w); curW += (curLine.length > 1 ? spaceW : 0) + ww;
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
      ctx.fillStyle = 'rgba(0,0,0,0.85)'; ctx.fillText(w, drawX + 2, startY + 2);
      ctx.fillStyle = isHighlight ? '#FFD166' : '#F8FAFC'; ctx.fillText(w, drawX, startY);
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
    ctx.save();
    ctx.globalAlpha = 1.0 - (timeInScene / 0.45);
    drawSingleScene(ctx, SCENES[activeIdx - 1], t);
    ctx.restore();
  }}

  const vig = ctx.createRadialGradient(W/2, H/2, 260, W/2, H/2, 760);
  vig.addColorStop(0, 'rgba(0,0,0,0)'); vig.addColorStop(1, 'rgba(5,7,12,0.55)');
  ctx.fillStyle = vig; ctx.fillRect(0, 0, W, H);

  drawTopStoryTypography(ctx, activeScene, t);

  const count = SCENES.length, gapB = 5;
  const barW = Math.min(40, Math.floor((W - 160 - (count - 1) * gapB) / count));
  const totalW = count * barW + (count - 1) * gapB, startBX = (W - totalW) / 2;
  SCENES.forEach((_, i) => {{
    ctx.fillStyle = i <= activeIdx ? 'rgba(255, 209, 102, 0.85)' : 'rgba(255, 255, 255, 0.18)';
    ctx.beginPath(); ctx.roundRect(startBX + i * (barW + gapB), 56, barW, 4, 2); ctx.fill();
  }});
}};

window.renderFrame(0);
</script>
</body>
</html>"""

    with open("scene_dinamis.html", "w", encoding="utf-8") as f:
        f.write(html)
    log(f"[Studio Visual] Mesin Lukis Pemeran Utama Tetap + Eksekutor Objek Koding AI ({len(scene_timings)} scene) selesai dirakit.")

# ==============================================================================
# 6. RENDERER KILAT + SOFT-DUCKING AUDIO MIXER
# ==============================================================================
async def render_video_kilat(storyboard, durasi, scene_timings, outfit_hari_ini, out_mp4="output_reels.mp4"):
    build_multiscene_html(storyboard, durasi, scene_timings, outfit_hari_ini)
    total_frames = int(math.ceil(durasi * FPS))
    html_path = "file://" + os.path.abspath("scene_dinamis.html")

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

    history = load_json(HISTORY_FILE, {
        "posted_slots": [],
        "used_titles": [],
        "recent_worlds": [],
        "recent_outfits": [],
        "logs": []
    })
    history.setdefault("recent_worlds", [])
    history.setdefault("recent_outfits", [])

    if slot_id in history["posted_slots"] and not force_run:
        log(f"[Info] Slot {slot_id} ({label_jam}) sudah tayang hari ini. Melewati.")
        return

    log(f"=== SHIFT PRODUKSI LANTAI 4: {slot_id} | Target: {label_jam} | Tema: {tema.upper()} ===")

    outfit_hari_ini = pilih_pakaian_hari_ini(history)
    storyboard = riset_ide_dan_storyboard(tema, history)
    durasi, scene_timings = await rekam_studio_vokal(storyboard, "voice.mp3")
    buat_musik_piano_dan_string(durasi, "bgm.wav")
    await render_video_kilat(storyboard, durasi, scene_timings, outfit_hari_ini, "output_reels.mp4")

    caption = f"{storyboard['judul']}\n\n{storyboard['caption_fb']}"
    video_id = upload_facebook_reels("output_reels.mp4", caption)

    if slot_id not in history["posted_slots"]:
        history["posted_slots"].append(slot_id)
    history["used_titles"].append(storyboard["judul"])
    history["recent_outfits"].append(outfit_hari_ini["id"])
    if scene_timings:
        history["recent_worlds"].append(scene_timings[0]["latar"])
    history["logs"].append({
        "waktu_wib": now_wib.strftime("%Y-%m-%d %H:%M:%S WIB"),
        "slot": slot_id,
        "tema": tema,
        "judul": storyboard["judul"],
        "pakaian": outfit_hari_ini["label"],
        "durasi_detik": round(durasi, 1),
        "jumlah_scene": len(scene_timings),
        "video_id": video_id
    })
    history["posted_slots"] = history["posted_slots"][-90:]
    history["used_titles"] = history["used_titles"][-150:]
    history["recent_worlds"] = history["recent_worlds"][-15:]
    history["recent_outfits"] = history["recent_outfits"][-12:]
    history["logs"] = history["logs"][-100:]
    save_json(HISTORY_FILE, history)

    save_json(STATUS_FILE, {
        "last_run_wib": now_wib.strftime("%Y-%m-%d %H:%M:%S WIB"),
        "last_slot": slot_id,
        "last_title": storyboard["judul"],
        "pakaian": outfit_hari_ini["label"],
        "durasi_detik": round(durasi, 1),
        "jumlah_scene": len(scene_timings),
        "status": "SUCCESS"
    })

if __name__ == "__main__":
    asyncio.run(main())
