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
import urllib.parse
import urllib.error
from datetime import datetime, timezone, timedelta
from playwright.async_api import async_playwright

# ==============================================================================
# KONFIGURASI UTAMA (720x1280 logis -> 1080x1920 @ 30fps Output - 88 Detik)
# ==============================================================================
WIDTH = 720                 # koordinat logis storyboard AI
HEIGHT = 1280
OUTPUT_SCALE = 1.5          # hasil akhir 1080x1920
OUT_W = int(WIDTH * OUTPUT_SCALE)
OUT_H = int(HEIGHT * OUTPUT_SCALE)
FPS = 30
TARGET_DURATION = 88.0      # jarak aman 2 detik dari batas 90s Reels
WIB = timezone(timedelta(hours=7))

FB_PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
FB_ACCESS_TOKEN = os.environ.get("FB_ACCESS_TOKEN", "").strip()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
DRY_RUN = os.environ.get("DRY_RUN", "false").lower() == "true"

HISTORY_FILE = "riwayat_nasihat.json"
STATUS_FILE = "status_nasihat.json"
LEARNING_FILE = "belajar_nasihat.json"
LOCAL_MUSIC_DIR = "musik"

RESERVED_WORLD_NAMES = (
    "ctx", "W", "H", "t", "p", "DURATION", "ACCENT",
    "clamp01", "clamp", "lerp", "easeInOut", "rangeP", "sceneAlpha",
    "drawStickFigure", "drawPopBubble", "drawEscalatingTag",
    "drawRain", "drawStars", "drawSoftGlow", "drawFloatingHearts",
    "drawMoon", "drawCloud", "drawGroundFloor",
    "drawSkyGradient", "drawLightBeam", "drawFloatingDust", "drawClockCard",
)


def log(msg):
    print(msg, flush=True)


def build_url(*parts):
    return "/".join(p.strip("/") for p in parts)


# ==============================================================================
# 1. MANAJEMEN JADWAL PRIME TIME WIB & ANTI-DUPLIKAT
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

    if 5 <= jam < 10:
        return f"{tgl}_shift1_0700", "pagi_aktivitas", "07:00 WIB"
    elif 10 <= jam < 16:
        return f"{tgl}_shift2_1200", "siang_istirahat", "12:00 WIB"
    else:
        return f"{tgl}_shift3_1800", "sore_pulang", "18:00 WIB"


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


def call_gemini(prompt, temperature=0.92):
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
            with urllib.request.urlopen(req, timeout=120) as resp:
                res = json.loads(resp.read().decode("utf-8"))
                log(f"[Gemini Brain] Menggunakan model: {api_ver}/{model}")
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
# 1B. SISTEM SELF-LEARNING & EVALUASI HARIAN (BELAJAR_NASIHAT.JSON)
# ==============================================================================
def muat_memori_belajar():
    return load_json(LEARNING_FILE, {
        "level_studio": 1,
        "total_video_dievaluasi": 0,
        "best_practices": [
            "Gunakan kontras atmosfer yang jelas antara adegan konflik (dingin/gelap) dan titik balik (hangat/terang).",
            "Pastikan gerakan karakter selalu menggunakan lerp dan easeInOut agar halus dan ekspresif.",
            "Jangan menaruh elemen penting di bawah y=950 agar aman dari UI Facebook Reels."
        ],
        "avoid_mistakes": [
            "Jangan menggunakan teks penjelasan panjang di layar selama p < 0.86.",
            "Jangan membuat transisi adegan patah tanpa fade alpha."
        ],
        "winning_themes": [],
        "last_eval_date": ""
    })


def catat_kesalahan_belajar(memori, pesan_error):
    ringkas = re.sub(r"\s+", " ", str(pesan_error)).strip()[:140]
    if ringkas and ringkas not in memori["avoid_mistakes"]:
        memori["avoid_mistakes"].append(f"Hindari error JS/render ini: {ringkas}")
        memori["avoid_mistakes"] = memori["avoid_mistakes"][-15:]
        save_json(LEARNING_FILE, memori)


def evaluasi_dan_belajar(memori, now_wib):
    hari_ini = now_wib.strftime("%Y-%m-%d")
    if memori.get("last_eval_date") == hari_ini:
        return memori

    metrik_teks = []
    if FB_PAGE_ID and FB_ACCESS_TOKEN:
        try:
            fb_host = "https://graph.facebook.com"
            url = build_url(fb_host, "v25.0", FB_PAGE_ID, "video_reels")
            params = urllib.parse.urlencode({
                "fields": "id,description,comments.summary(true),likes.summary(true)",
                "limit": "8",
                "access_token": FB_ACCESS_TOKEN
            })
            req = urllib.request.Request(f"{url}?{params}")
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                for item in data.get("data", []):
                    desc = (item.get("description") or "").replace("\n", " ")[:120]
                    likes = (item.get("likes") or {}).get("summary", {}).get("total_count", 0)
                    comments = (item.get("comments") or {}).get("summary", {}).get("total_count", 0)
                    metrik_teks.append(f"- Video: '{desc}' | Likes: {likes} | Komentar: {comments}")
        except Exception as e:
            log(f"[Self-Learning] Evaluasi Graph API v25.0 dilewati: {e}")

    if metrik_teks:
        prompt_eval = f"""Kamu adalah Creative Director Studio Film Pendek Bisu.
Evaluasi performa video terbaru kita di Facebook Reels:
{chr(10).join(metrik_teks)}

Memori pelajaran saat ini:
- Best practices: {json.dumps(memori.get("best_practices", [])[-8:], ensure_ascii=False)}
- Avoid mistakes: {json.dumps(memori.get("avoid_mistakes", [])[-8:], ensure_ascii=False)}

Tugas: Simpulkan **1 pelajaran baru yang praktis** untuk meningkatkan emosi cerita, kelancaran animasi 8-10 adegan, dan daya tarik penonton di video berikutnya.
Balas HANYA JSON valid:
{{
  "new_best_practice": "1 kalimat pelajaran baru",
  "winning_theme_note": "catatan singkat tema/metafora yang paling menyentuh"
}}"""
        try:
            raw = call_gemini(prompt_eval, temperature=0.5)
            raw = raw.replace("```json", "").replace("```", "").strip()
            s_idx, e_idx = raw.find("{"), raw.rfind("}")
            if s_idx != -1 and e_idx != -1:
                raw = raw[s_idx:e_idx + 1]
            hasil = json.loads(raw)
            bp = (hasil.get("new_best_practice") or "").strip()
            wt = (hasil.get("winning_theme_note") or "").strip()
            if bp and bp not in memori["best_practices"]:
                memori["best_practices"].append(bp)
                memori["best_practices"] = memori["best_practices"][-20:]
            if wt:
                memori["winning_themes"].append(f"[{hari_ini}] {wt}")
                memori["winning_themes"] = memori["winning_themes"][-20:]
            memori["total_video_dievaluasi"] = int(memori.get("total_video_dievaluasi", 0)) + len(metrik_teks)
            memori["level_studio"] = 1 + (memori["total_video_dievaluasi"] // 10)
            log(f"[Self-Learning] Level Studio naik ke Lv.{memori['level_studio']} | Pelajaran baru: {bp}")
        except Exception as e:
            log(f"[Self-Learning] Gagal merangkum pelajaran: {e}")

    memori["last_eval_date"] = hari_ini
    save_json(LEARNING_FILE, memori)
    return memori


# ==============================================================================
# 2. SELF-RISET FILM PENDEK BISU 88 DETIK (NON-TEMPLATE, 8-10 ADEGAN)
# ==============================================================================
def riset_dan_rancang_dunia(slot_tema, history, memori_belajar):
    riwayat_judul = history.get("used_titles", [])[-60:]
    riwayat_topik = history.get("recent_topics", [])[-30:]
    riwayat_metafora = history.get("recent_metaphors", [])[-25:]
    metafora_dilarang_baru = riwayat_metafora[-5:]

    konteks_waktu = {
        "pagi_aktivitas": "audiens Indonesia di pagi hari sebelum beraktivitas",
        "siang_istirahat": "audiens Indonesia di jam istirahat siang",
        "sore_pulang": "audiens Indonesia sepulang kerja/aktivitas sore"
    }[slot_tema]

    reserved_list_str = ", ".join(RESERVED_WORLD_NAMES)

    prompt = f"""Kamu adalah Sutradara Film Pendek Bisu (Silent Animation) & Senior Creative Coder HTML5 Canvas 2D (Level Studio: Lv.{memori_belajar.get('level_studio', 1)}).

PELAJARAN & PENGALAMAN STUDIO (WAJIB DITERAPKAN):
- Best practices terbukti: {json.dumps(memori_belajar.get("best_practices", [])[-8:], ensure_ascii=False)}
- Kesalahan yang wajib dihindari: {json.dumps(memori_belajar.get("avoid_mistakes", [])[-6:], ensure_ascii=False)}

MISI UTAMA:
Buatkan 1 **Film Pendek Storytelling Tanpa Narasi** berdurasi **88 detik** untuk Reels/Shorts vertikal (`W=720`, `H=1280` koordinat logis; renderer mengekspor 1080x1920).

ATURAN EMAS (WAJIB DIPATUHI):
1. **HOOK 3 DETIK PERTAMA & TANPA NARASI PANJANG:**
  - Isi `"hook_awal"` dengan frasa super singkat **3–5 kata** yang langsung menghentikan scroll (misal: `"Jam 02:14. Belum selesai."`, `"Sendiri lagi malam ini."`). Sistem akan menampilkannya lembut di detik `0–3.8`, lalu menghilang otomatis.
  - Mulai **Adegan 1 langsung di tengah emosi/konflik** (jangan layar kosong!).
  - Setelah detik `4` sampai `75` (`p = 0.05 - 0.86`), **TIDAK ADA teks narasi di layar atas**. Cerita **HARUS** dipahami 100% dari aksi, ekspresi, gestur, perpindahan tempat, dan interaksi karakter (*pure show, don't tell*).
2. **BANYAK ADEGAN KARAKTER (8 sampai 10 ADEGAN BERURUTAN):**
  - Rancang 1 alur cerita utuh yang berkembang di **8–10 adegan berbeda** di dalam `world_js`:
    - Adegan 1–2: Pembukaan situasi & rutinitas awal karakter.
    - Adegan 3–5: Konflik, rintangan, kegagalan, atau pengorbanan yang dilakukan karakter dalam diam.
    - Adegan 6–7: Titik terendah / salah paham / momen hampir menyerah.
    - Adegan 8–9: Titik balik nyata (aksi kecil yang mengubah segalanya / bantuan / keberhasilan pelan).
    - Adegan 10 (`p = 0.86 - 1.00`): Adegan akhir tenang & hangat — baru di sini sistem akan menampilkan `pesan_akhir`.
  - Gunakan `sceneAlpha(p, start, end, 0.025)` di setiap adegan agar transisi *fade* masuk/keluar halus dan tidak patah.
3. **SAFE ZONE & VISUAL KAYA (NON-TEMPLATE):**
  - Area aksi karakter: `x = 110..610`, `y = 400..900`. Jangan taruh elemen penting di bawah `y = 950`.
  - **Gaya Visual Khas (Lo-Fi Flat 2D Atmosferik):** Setiap adegan wajib punya latar langit gradien (`drawSkyGradient`), sorot cahaya lembut (`drawLightBeam` / `drawSoftGlow`), debu/bokeh melayang (`drawFloatingDust`), dan transisi warna konsisten: **biru malam/abu dingin saat konflik -> emas/krem hangat saat titik balik & fajar**.
  - Karakter wajib bergerak natural dengan breathing, berjalan (`facing`: `1` kanan / `-1` kiri), duduk, menunduk, bangkit, dan berinteraksi. Jaga proporsi, kostum, warna, dan posisi karakter tetap konsisten di semua adegan.
4. **RISET BARU (ZERO TEMPLATE & ROTASI METAFORA):**
  - Target: {konteks_waktu}.
  - Rancang cerita fiktif yang realistis dan dekat dengan kehidupan sehari-hari.
  - **JANGAN** terpaku pada metafora bunga/tunas/pertumbuhan tanaman jika baru saja dipakai ({json.dumps(metafora_dilarang_baru, ensure_ascii=False)}). Gunakan objek sehari-hari lain yang segar (misalnya lampu meja, secangkir teh, payung, jam dinding, rak buku, tangga, sepatu kerja, kunci rumah, layangan, perahu kertas).
  - **DILARANG** mengulang:
    - Judul: {json.dumps(riwayat_judul, ensure_ascii=False)}
    - Topik: {json.dumps(riwayat_topik, ensure_ascii=False)}
    - Metafora: {json.dumps(riwayat_metafora, ensure_ascii=False)}

HELPER SIAP PAKAI DI DALAM `world_js`:
- Variabel: `ctx, W, H, t, p, DURATION, ACCENT`
- Matematika & Transisi: `clamp01(v), clamp(v, lo, hi), lerp(a, b, k), easeInOut(k), rangeP(p, start, end), sceneAlpha(p, start, end, fade)`
- Lingkungan:
  - `drawMoon(ctx, x, y, radius, alpha)`
  - `drawCloud(ctx, x, y, scale, alpha, color)`
  - `drawStars(ctx, t, count, alpha)`
  - `drawSoftGlow(ctx, x, y, radius, rgbaColor)`
  - `drawGroundFloor(ctx, floorY, topColor, bottomColor, glowX, glowColor)`
  - `drawSkyGradient(ctx, topColor, midColor, bottomColor)`
  - `drawLightBeam(ctx, x, y, width, height, angle, rgbaColor)`
  - `drawFloatingDust(ctx, t, count, color, alpha)`
  - `drawClockCard(ctx, x, y, timeStr, subText, alpha)` (kartu jam/status kaca tipis bergaya UI modern — maks 1-2 kata di `subText`)
  - `drawRain(ctx, t, intensity, color)`
  - `drawFloatingHearts(ctx, x, y, t, alpha)`
- Karakter & UI (auto-clamp safe zone!):
  - `drawStickFigure(ctx, x, y, scale, pose, color, t, label, facing)` -> pose: `'stand' | 'walk' | 'sit' | 'hold' | 'tired' | 'wave' | 'reach'`, `facing`: `1` (kanan) atau `-1` (kiri)
  - `drawPopBubble(ctx, x, y, text, align, showP)` (maks 2 kata saja!)
  - `drawEscalatingTag(ctx, x, y, text, bgColor, textColor, showP)`

TUGAS:
Tulis **140 sampai 220 baris JavaScript Canvas 2D murni** untuk `world_js` yang memuat 8–10 adegan karakter berurutan dengan transisi `sceneAlpha` halus.
DILARANG:
- menulis tag HTML, markdown, atau deklarasi `function`.
- mendeklarasikan ulang (`const`/`let`/`var`) nama parameter atau helper yang sudah ada: `{reserved_list_str}`.

Balas HANYA JSON valid (tanpa ```json):
{{
  "judul": "Judul film pendek 3-5 kata",
  "hook_awal": "3-5 kata hook pembuka yang menghentikan scroll",
  "topik_riset": "1 kalimat ringkasan alur cerita yang diriset",
  "metafora_utama": "nama singkat konsep cerita (2-4 kata)",
  "durasi": 88,
  "accent_color": "#F4C95D",
  "pesan_akhir": "1 kalimat motivasi penutup yang dalam (maksimal 10 kata).",
  "pesan_highlights": ["1-2 kata kunci"],
  "cta_bawah": "Kirim ke yang lagi berjuang.",
  "caption_fb": "Caption singkat 1 baris tajam + 4 hashtag relevan",
  "world_js": "kode JS Canvas 2D 8-10 adegan berurutan di sini"
}}"""

    raw = call_gemini(prompt, temperature=0.92)
    raw = raw.replace("```json", "").replace("```", "").strip()
    s_idx, e_idx = raw.find("{"), raw.rfind("}")
    if s_idx != -1 and e_idx != -1:
        raw = raw[s_idx:e_idx + 1]
    data = json.loads(raw)

    data.setdefault("hook_awal", "")
    data.setdefault("topik_riset", data.get("judul", ""))
    data.setdefault("metafora_utama", "film_bisu")
    data.setdefault("accent_color", "#F4C95D")
    data.setdefault("pesan_akhir", "Terus melangkah, pelan juga tetap sampai.")
    data.setdefault("pesan_highlights", [])
    data.setdefault("cta_bawah", "")
    data.setdefault("world_js", "")

    world_js_check = data.get("world_js", "")
    if not isinstance(world_js_check, str) or len(world_js_check.strip()) < 300:
        raise RuntimeError("Storyboard AI ditolak: kode world_js kosong atau terlalu pendek.")
    if re.search(r"<\s*(script|html|body|canvas)\b", world_js_check, re.IGNORECASE):
        raise RuntimeError("Storyboard AI ditolak: world_js mengandung tag HTML.")

    durasi = TARGET_DURATION
    data["durasi"] = durasi

    log(f"[Self-Riset AI] Film Bisu '{data['judul']}' | Konsep: {data['metafora_utama']} | {durasi:.0f} dtk")
    return data, durasi


# ==============================================================================
# 3. MUSIK STUDIO: PRIORITAS FOLDER LOKAL musik/ -> ARCHIVE.ORG CC0 -> SYNTH
# ==============================================================================
def pilih_musik_lokal():
    if not os.path.isdir(LOCAL_MUSIC_DIR):
        return None
    kandidat = [
        os.path.join(LOCAL_MUSIC_DIR, f)
        for f in os.listdir(LOCAL_MUSIC_DIR)
        if f.lower().endswith((".mp3", ".wav", ".m4a", ".ogg"))
    ]
    if not kandidat:
        return None
    pilihan = random.choice(kandidat)
    log(f"[Musik Lokal] Menggunakan trek pilihan dari folder '{LOCAL_MUSIC_DIR}/': {os.path.basename(pilihan)}")
    return pilihan


def cari_dan_unduh_musik_cc0(out_mp3="_raw_bgm.mp3"):
    query_list = [
        'collection:opensource_audio AND (piano OR ambient) AND (sad OR calm OR emotional OR peaceful) AND format:VBR MP3',
        'collection:opensource_audio AND "solo piano" AND format:VBR MP3',
        'mediatype:audio AND licenseurl:*publicdomain* AND piano AND format:VBR MP3',
    ]
    random.shuffle(query_list)

    for q in query_list:
        try:
            q_enc = urllib.parse.quote(q)
            search_url = (
                f"https://archive.org/advancedsearch.php?q={q_enc}"
                "&fl[]=identifier&fl[]=title&rows=20&page=1&output=json"
            )
            req = urllib.request.Request(search_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            docs = data.get("response", {}).get("docs", [])
            random.shuffle(docs)

            for doc in docs[:8]:
                ident = doc.get("identifier")
                if not ident:
                    continue
                meta_url = f"https://archive.org/metadata/{ident}"
                req_m = urllib.request.Request(meta_url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req_m, timeout=20) as rm:
                    meta = json.loads(rm.read().decode("utf-8"))

                license_url = str(meta.get("metadata", {}).get("licenseurl", "")).lower()
                if not any(tag in license_url for tag in (
                    "creativecommons.org/publicdomain/zero",
                    "creativecommons.org/publicdomain/mark",
                    "publicdomain"
                )):
                    continue

                files = meta.get("files", [])
                mp3s = [
                    f for f in files
                    if f.get("name", "").lower().endswith(".mp3")
                    and 350_000 < int(f.get("size", 0) or 0) < 12_000_000
                ]
                if not mp3s:
                    continue

                chosen = random.choice(mp3s)
                fname = urllib.parse.quote(chosen["name"])
                dl_url = f"https://archive.org/download/{ident}/{fname}"
                log(f"[Musik CC0] Mengunduh: {doc.get('title', ident)} ({chosen['name']})")

                req_dl = urllib.request.Request(dl_url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req_dl, timeout=40) as rdl, open(out_mp3, "wb") as f_out:
                    f_out.write(rdl.read())

                if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 200_000:
                    log(f"[Musik CC0] Berhasil unduh ({os.path.getsize(out_mp3) // 1024} KB).")
                    return True
        except Exception as e:
            log(f"[Musik CC0] Percobaan gagal: {e}")

    return False


def buat_musik_ambient(durasi, out_wav="bgm.wav"):
    sumber_audio = pilih_musik_lokal()
    if not sumber_audio:
        raw_mp3 = "_raw_bgm.mp3"
        if cari_dan_unduh_musik_cc0(raw_mp3):
            sumber_audio = raw_mp3

    if sumber_audio:
        try:
            cmd = [
                "ffmpeg", "-y",
                "-stream_loop", "-1",
                "-i", sumber_audio,
                "-t", str(durasi + 0.5),
                "-af", (
                    f"loudnorm=I=-18:TP=-2.0:LRA=11,"
                    f"afade=t=in:st=0:d=2.2,"
                    f"afade=t=out:st={max(0.5, durasi - 3.5)}:d=3.5"
                ),
                "-ar", "44100", "-ac", "2",
                out_wav
            ]
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            log("[Musik Studio] Trek audio siap dipakai!")
            return
        except Exception as e:
            log(f"[Musik Studio] Gagal proses audio ({e}), pakai fallback synthesizer.")

    log("[Musik Studio] Menggunakan musik piano sintetis orisinal sebagai fallback.")
    d = durasi + 1.0
    f1 = "if(lt(mod(t,16),4),220,if(lt(mod(t,16),8),174.61,if(lt(mod(t,16),12),261.63,196)))"
    f2 = "if(lt(mod(t,16),4),261.63,if(lt(mod(t,16),8),220,if(lt(mod(t,16),12),329.63,246.94)))"
    c1 = f"0.22*(sin(2*PI*t*({f1}))+0.4*sin(4*PI*t*({f1}))+0.15*sin(6*PI*t*({f1})))*exp(-0.85*mod(t,4))"
    c2 = f"0.18*(sin(2*PI*t*({f2}))+0.35*sin(4*PI*t*({f2})))*exp(-0.85*mod(t,4))"
    expr = f"{c1} + {c2}"
    cmd = [
        "ffmpeg", "-y", "-f", "lavfi",
        "-i", f"aevalsrc='{expr}':s=44100:d={d}",
        "-af", f"lowpass=f=1800,aecho=0.8:0.85:70:0.35,afade=t=in:st=0:d=2.2,afade=t=out:st={max(0.5, d-3.5)}:d=3.5,volume=0.72",
        out_wav
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)


# ==============================================================================
# 4. MESIN LUKIS HTML5: SILENT VISUAL FILM (1080x1920 CRISP OUTPUT)
# ==============================================================================
def sanitize_world_js(code):
    if not isinstance(code, str):
        return ""
    cleaned = re.sub(r"```(?:javascript|js)?|```", "", code).strip()
    # Ubah re-deklarasi tunggal parameter/helper menjadi variabel lokal aman (__local_<nama>)
    # agar tidak memicu SyntaxError dan tidak menimpa parameter frame (p, t, ctx, dll.)
    pattern = r"\b(const|let|var)\s+(" + "|".join(RESERVED_WORLD_NAMES) + r")\s*="
    cleaned = re.sub(pattern, r"\1 __local_\2 =", cleaned)
    return cleaned


def build_html(storyboard, durasi):
    accent_json = json.dumps(storyboard.get("accent_color", "#F4C95D"), ensure_ascii=False)
    cta_json = json.dumps(storyboard.get("cta_bawah", ""), ensure_ascii=False)
    pesan_json = json.dumps(storyboard.get("pesan_akhir", ""), ensure_ascii=False)
    pesan_hi_json = json.dumps([h.lower() for h in storyboard.get("pesan_highlights", [])], ensure_ascii=False)
    hook_json = json.dumps(storyboard.get("hook_awal", ""), ensure_ascii=False)

    world_js_raw = sanitize_world_js(storyboard.get("world_js", ""))
    world_js_json = json.dumps(world_js_raw, ensure_ascii=False)

    html = f"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<style>
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{ width: {OUT_W}px; height: {OUT_H}px; overflow: hidden; background: #080d16; }}
canvas {{ display: block; width: {OUT_W}px; height: {OUT_H}px; }}
</style>
</head>
<body>
<canvas id="stage" width="{OUT_W}" height="{OUT_H}"></canvas>
<script>
const W = {WIDTH}, H = {HEIGHT};
const DURATION = {durasi:.3f};
const ACCENT = {accent_json};
const CTA_BAWAH = {cta_json};
const PESAN_AKHIR = {pesan_json};
const PESAN_HIGHLIGHTS = {pesan_hi_json};
const HOOK_AWAL = {hook_json};
const WORLD_JS_CODE = {world_js_json};
const OUTPUT_SCALE = {OUTPUT_SCALE};

const canvas = document.getElementById('stage');
const ctx = canvas.getContext('2d', {{ alpha: false }});
ctx.setTransform(OUTPUT_SCALE, 0, 0, OUTPUT_SCALE, 0, 0);
ctx.imageSmoothingEnabled = true;
ctx.imageSmoothingQuality = 'high';

window.__lastWorldErr = null;
window.addEventListener('error', (ev) => {{
  window.__lastWorldErr = String(ev && ev.message ? ev.message : ev);
}});
window.addEventListener('unhandledrejection', (ev) => {{
  window.__lastWorldErr = String(ev && ev.reason ? ev.reason : ev);
}});

function clamp01(v) {{ return Math.max(0, Math.min(1, v)); }}
function clamp(v, lo, hi) {{ return Math.max(lo, Math.min(hi, v)); }}
function lerp(a, b, k) {{ return a + (b - a) * clamp01(k); }}
function easeInOut(k) {{
  k = clamp01(k);
  return k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
}}
function rangeP(p, start, end) {{
  if (end <= start) return 0;
  return clamp01((p - start) / (end - start));
}}
function sceneAlpha(p, start, end, fade = 0.025) {{
  if (p < start || p > end) return 0;
  const f = Math.max(0, Math.min(fade, (end - start) / 2));
  const fin = f > 0 ? clamp01((p - start) / f) : 1;
  const fout = f > 0 ? clamp01((end - p) / f) : 1;
  return easeInOut(Math.min(fin, fout));
}}

function drawSoftGlow(ctx, x, y, radius, rgbaColor) {{
  const r = Math.max(12, radius);
  const g = ctx.createRadialGradient(x, y, 4, x, y, r);
  g.addColorStop(0, rgbaColor || 'rgba(244, 201, 93, 0.35)');
  g.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = g;
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.fill();
}}

function drawSkyGradient(ctx, topColor = '#0f172a', midColor = '#1e293b', bottomColor = '#334155') {{
  const g = ctx.createLinearGradient(0, 0, 0, H);
  g.addColorStop(0, topColor);
  g.addColorStop(0.58, midColor);
  g.addColorStop(1, bottomColor);
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);
}}

function drawLightBeam(ctx, x, y, width = 180, height = 520, angle = 0.25, rgbaColor = 'rgba(255, 224, 150, 0.14)') {{
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(angle);
  const g = ctx.createLinearGradient(0, 0, 0, height);
  g.addColorStop(0, rgbaColor);
  g.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = g;
  ctx.beginPath();
  ctx.moveTo(-width * 0.28, 0);
  ctx.lineTo(width * 0.28, 0);
  ctx.lineTo(width * 0.65, height);
  ctx.lineTo(-width * 0.65, height);
  ctx.closePath();
  ctx.fill();
  ctx.restore();
}}

function drawFloatingDust(ctx, t, count = 26, color = 'rgba(255, 240, 200, 0.45)', alpha = 1.0) {{
  if (alpha <= 0.01) return;
  ctx.save();
  for (let i = 0; i < count; i++) {{
    const baseX = (i * 97 + 41) % W;
    const baseY = (i * 151 + 83) % (H - 220);
    const dx = Math.sin(t * 0.35 + i * 1.7) * 18;
    const dy = -((t * (8 + (i % 5) * 3) + i * 29) % 180);
    const pulse = 0.35 + 0.65 * (0.5 + 0.5 * Math.sin(t * 1.1 + i * 2.3));
    const r = (i % 4 === 0) ? 2.6 : 1.4;
    ctx.globalAlpha = alpha * pulse * 0.55;
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.arc(baseX + dx, ((baseY + dy) + H) % (H - 180), r, 0, Math.PI * 2);
    ctx.fill();
  }}
  ctx.restore();
}}

function drawClockCard(ctx, x, y, timeStr = '02:14', subText = '', alpha = 1.0) {{
  if (alpha <= 0.01) return;
  const cw = subText ? 156 : 118;
  const ch = subText ? 66 : 48;
  const sx = clamp(x, cw / 2 + 24, W - cw / 2 - 24);
  const sy = clamp(y, 120, 910);
  ctx.save();
  ctx.globalAlpha *= clamp01(alpha);
  ctx.translate(sx, sy);
  ctx.fillStyle = 'rgba(15, 23, 42, 0.48)';
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.24)';
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.roundRect(-cw / 2, -ch / 2, cw, ch, 14);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = '#F8FAFC';
  ctx.font = '700 22px sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(String(timeStr).slice(0, 8), 0, subText ? -9 : 1);
  if (subText) {{
    ctx.fillStyle = ACCENT;
    ctx.font = '600 13px sans-serif';
    ctx.fillText(String(subText).slice(0, 16), 0, 16);
  }}
  ctx.restore();
}}

function drawFilmGrain(ctx, t, alpha = 0.045) {{
  ctx.save();
  ctx.globalAlpha = alpha;
  const step = 3;
  const seed = Math.floor(t * 12);
  ctx.fillStyle = '#FFF7E8';
  for (let i = 0; i < 120; i++) {{
    const gx = (Math.sin((i + seed) * 12.9898) * 43758.5453) % 1;
    const gy = (Math.sin((i + seed) * 78.233) * 19341.123) % 1;
    const px = Math.abs(gx) * W;
    const py = Math.abs(gy) * H;
    ctx.fillRect(px, py, step, step);
  }}
  ctx.restore();
}}

function drawOpeningHook(ctx, p) {{
  if (!HOOK_AWAL || p > 0.055) return;
  const fin = rangeP(p, 0.0, 0.008);
  const fout = 1.0 - rangeP(p, 0.038, 0.055);
  const a = easeInOut(Math.min(fin, fout));
  if (a <= 0.01) return;
  const yShift = (1 - easeInOut(fin)) * 14;
  ctx.save();
  ctx.globalAlpha = a;
  ctx.font = '700 34px sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  const maxW = W - 120;
  const words = String(HOOK_AWAL).split(' ');
  const lines = [];
  let cur = '';
  for (const w of words) {{
    const test = cur ? `${{cur}} ${{w}}` : w;
    if (cur && ctx.measureText(test).width > maxW) {{
      lines.push(cur); cur = w;
    }} else {{
      cur = test;
    }}
  }}
  if (cur) lines.push(cur);
  let y0 = 185 + yShift;
  lines.forEach(line => {{
    ctx.fillStyle = 'rgba(0,0,0,0.62)';
    ctx.fillText(line, W / 2 + 2, y0 + 2);
    ctx.fillStyle = '#F8FAFC';
    ctx.fillText(line, W / 2, y0);
    y0 += 42;
  }});
  ctx.restore();
}}

function drawMoon(ctx, x, y, radius = 48, alpha = 0.92) {{
  if (alpha <= 0.01) return;
  ctx.save();
  ctx.globalAlpha *= alpha;
  drawSoftGlow(ctx, x, y, radius * 3.2, 'rgba(255, 240, 200, 0.25)');
  ctx.fillStyle = '#FFF7DF';
  ctx.beginPath();
  ctx.arc(x, y, radius, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}}

function drawCloud(ctx, x, y, scale = 1, alpha = 0.35, color = '#94A3B8') {{
  if (alpha <= 0.01) return;
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale, scale);
  ctx.globalAlpha *= alpha;
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.arc(0, 0, 32, 0, Math.PI * 2);
  ctx.arc(34, -8, 40, 0, Math.PI * 2);
  ctx.arc(74, 0, 30, 0, Math.PI * 2);
  ctx.arc(-32, 6, 24, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}}

function drawGroundFloor(ctx, floorY = 910, topColor = '#162235', bottomColor = '#090e17', glowX = 360, glowColor = 'rgba(244, 201, 93, 0.16)') {{
  const g = ctx.createLinearGradient(0, floorY, 0, H);
  g.addColorStop(0, topColor);
  g.addColorStop(1, bottomColor);
  ctx.fillStyle = g;
  ctx.fillRect(0, floorY, W, H - floorY);
  ctx.strokeStyle = 'rgba(255,255,255,0.16)';
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(0, floorY);
  ctx.lineTo(W, floorY);
  ctx.stroke();
  drawSoftGlow(ctx, glowX, floorY + 25, 220, glowColor);
}}

function drawStars(ctx, t, count = 42, alpha = 1.0) {{
  if (alpha <= 0.01) return;
  ctx.save();
  for (let i = 0; i < count; i++) {{
    const sx = ((i * 173) % (W - 40)) + 20;
    const sy = ((i * 97) % 520) + 25;
    const a = alpha * (0.20 + 0.54 * (0.5 + 0.5 * Math.sin(t * 1.15 + i * 1.7)));
    const r = (i % 3 === 0) ? 2.2 : 1.3;
    ctx.fillStyle = `rgba(255, 248, 225, ${{a}})`;
    ctx.beginPath();
    ctx.arc(sx, sy, r, 0, Math.PI * 2);
    ctx.fill();
  }}
  ctx.restore();
}}

function drawRain(ctx, t, intensity = 0.5, color = 'rgba(185, 215, 245, 0.38)') {{
  const k = clamp01(intensity);
  if (k <= 0.02) return;
  const count = Math.floor(k * 95);
  const spd = 340 + k * 280;
  ctx.save();
  ctx.globalAlpha *= (0.35 + k * 0.65);
  ctx.strokeStyle = color;
  ctx.lineWidth = 1.4 + k * 0.6;
  ctx.lineCap = 'round';
  for (let i = 0; i < count; i++) {{
    const rx = ((i * 89 + t * 55) % (W + 140)) - 70;
    const ry = ((i * 127 + t * spd) % (H + 140)) - 70;
    ctx.beginPath();
    ctx.moveTo(rx, ry);
    ctx.lineTo(rx - (8 + k * 6), ry + (22 + k * 16));
    ctx.stroke();
  }}
  ctx.restore();
}}

function drawEscalatingTag(ctx, x, y, text, bgColor = 'rgba(200, 62, 62, 0.92)', textColor = '#FFFFFF', showP = 1.0) {{
  const s = clamp01(showP);
  if (!text || s <= 0.01) return;
  ctx.save();
  ctx.font = 'bold 16px sans-serif';
  let displayText = String(text);
  while (displayText.length > 2 && ctx.measureText(displayText).width > 240) {{
    displayText = displayText.slice(0, -2) + '…';
  }}
  const tw = ctx.measureText(displayText).width;
  const pw = tw + 22, ph = 30;
  const safeX = clamp(x, pw / 2 + 28, W - pw / 2 - 28);
  const safeY = clamp(y, 180, 930);
  const scale = s < 0.7 ? lerp(0.6, 1.06, s / 0.7) : lerp(1.06, 1.0, (s - 0.7) / 0.3);

  ctx.translate(safeX, safeY);
  ctx.scale(scale, scale);
  ctx.globalAlpha *= s;
  ctx.fillStyle = bgColor;
  ctx.strokeStyle = 'rgba(255,255,255,0.32)';
  ctx.lineWidth = 1.4;
  ctx.beginPath();
  ctx.roundRect(-pw / 2, -ph / 2, pw, ph, 8);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = textColor;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(displayText, 0, 1);
  ctx.restore();
}}

function drawPopBubble(ctx, x, y, text, align = 'center', showP = 1.0) {{
  const s = clamp01(showP);
  if (!text || s <= 0.01) return;
  ctx.save();
  ctx.font = '600 18px sans-serif';
  let displayText = String(text);
  const maxTextW = 300;
  while (displayText.length > 2 && ctx.measureText(displayText).width > maxTextW) {{
    displayText = displayText.slice(0, -2) + '…';
  }}
  const tw = ctx.measureText(displayText).width;
  const pw = Math.min(340, tw + 30), ph = 44;
  let boxLeft = x - pw / 2;
  if (align === 'left') boxLeft = x - 18;
  if (align === 'right') boxLeft = x - pw + 18;
  boxLeft = clamp(boxLeft, 24, W - pw - 24);
  const safeCenterX = boxLeft + pw / 2;
  const safeY = clamp(y, 190, 920);
  const by = safeY - ph - 10;
  const scale = s < 0.65 ? lerp(0.55, 1.05, s / 0.65) : lerp(1.05, 1.0, (s - 0.65) / 0.35);

  ctx.translate(safeCenterX, safeY);
  ctx.scale(scale, scale);
  ctx.globalAlpha *= s;
  ctx.fillStyle = 'rgba(252, 250, 245, 0.96)';
  ctx.strokeStyle = 'rgba(28, 34, 44, 0.25)';
  ctx.lineWidth = 1.8;
  ctx.beginPath();
  ctx.roundRect(-pw / 2, by - safeY, pw, ph, 14);
  ctx.fill();
  ctx.stroke();

  const tailOffset = clamp(x - safeCenterX, -pw / 2 + 24, pw / 2 - 24);
  ctx.fillStyle = 'rgba(252, 250, 245, 0.96)';
  ctx.beginPath();
  ctx.moveTo(tailOffset - 8, by - safeY + ph);
  ctx.lineTo(tailOffset + 8, by - safeY + ph);
  ctx.lineTo(tailOffset, by - safeY + ph + 10);
  ctx.closePath();
  ctx.fill();

  ctx.fillStyle = '#1a202c';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(displayText, 0, by - safeY + ph / 2 + 1);
  ctx.restore();
}}

function drawFloatingHearts(ctx, x, y, t, alpha = 1.0) {{
  if (alpha <= 0.01) return;
  ctx.save();
  for (let i = 0; i < 6; i++) {{
    const cycle = ((t * 0.45 + i * 0.17) % 1.0);
    const hx = x + Math.sin(t * 2.0 + i * 1.9) * (26 + i * 7);
    const hy = y - cycle * 110;
    const ha = alpha * (1 - cycle);
    const s = 0.55 + (i % 3) * 0.2;
    ctx.save();
    ctx.translate(hx, hy);
    ctx.scale(s, s);
    ctx.globalAlpha *= ha;
    ctx.fillStyle = '#ff758f';
    ctx.beginPath();
    ctx.moveTo(0, 8);
    ctx.bezierCurveTo(-14, -4, -14, -16, 0, -6);
    ctx.bezierCurveTo(14, -16, 14, -4, 0, 8);
    ctx.fill();
    ctx.restore();
  }}
  ctx.restore();
}}

function drawStickFigure(ctx, x, y, scale = 1, pose = 'stand', color = '#F1F5F9', t = 0, label = '', facing = 1) {{
  const s = clamp(scale || 1, 0.45, 1.8);
  const safeX = clamp(x, 110, 610);
  const safeY = clamp(y, 400, 900);
  const dir = facing < 0 ? -1 : 1;

  const isWalk = pose === 'walk';
  const isSit = pose === 'sit';
  const isTired = pose === 'tired';
  const isHold = pose === 'hold';
  const isWave = pose === 'wave';
  const isReach = pose === 'reach';

  const skin = '#D99A72', hair = '#29232A', ink = '#202A38';
  const breath = Math.sin(t * 2.1) * 1.8;
  const sway = Math.sin(t * 1.25) * 1.6;
  const walkPhase = t * 5.2;
  const step = isWalk ? Math.sin(walkPhase) : 0;
  const stepLiftL = isWalk ? Math.max(0, Math.sin(walkPhase)) * 11 : 0;
  const stepLiftR = isWalk ? Math.max(0, -Math.sin(walkPhase)) * 11 : 0;
  const walkBob = isWalk ? Math.abs(Math.cos(walkPhase)) * -4.5 : 0;

  const sitDrop = isSit ? 28 : 0;
  const hx = (isSit ? 4 : 0) + (isWalk ? 0 : sway * 0.35);
  const hy = (isTired ? -143 : -151) + sitDrop + breath * 0.45 + walkBob;
  const headTilt = isTired ? 0.14 : isWalk ? step * 0.04 : isReach ? -0.07 : sway * 0.025;
  const hip = -58 + sitDrop + breath * 0.25 + walkBob * 0.5;
  const shoulder = -119 + sitDrop + breath * 0.4 + walkBob;

  // Kedipan mata alami setiap ~3.6 detik
  const isBlink = (t % 3.6) > 3.45;

  ctx.save();
  ctx.translate(safeX, safeY);
  ctx.scale(s * dir, s);

  // Bayangan tanah
  ctx.fillStyle = 'rgba(0,0,0,0.22)';
  ctx.beginPath();
  ctx.ellipse(0, 3, isSit ? 33 : 31, 7, 0, 0, Math.PI * 2);
  ctx.fill();

  // Kaki & lutut
  ctx.strokeStyle = ink;
  ctx.lineWidth = 13;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  ctx.beginPath();
  if (isWalk) {{
    ctx.moveTo(-5, hip);
    ctx.lineTo(-10 - step * 16, -28 - stepLiftL * 0.55);
    ctx.lineTo(-14 - step * 23, -5 - stepLiftL);
    ctx.moveTo(5, hip);
    ctx.lineTo(10 + step * 16, -28 - stepLiftR * 0.55);
    ctx.lineTo(14 + step * 23, -5 - stepLiftR);
  }} else if (isSit) {{
    ctx.moveTo(-6, hip); ctx.lineTo(18, hip + 6); ctx.lineTo(20, -5);
    ctx.moveTo(6, hip); ctx.lineTo(28, hip + 10); ctx.lineTo(30, -5);
  }} else {{
    ctx.moveTo(-6, hip); ctx.lineTo(-12 + sway * 0.25, -28); ctx.lineTo(-14, -5);
    ctx.moveTo(6, hip); ctx.lineTo(12 + sway * 0.25, -28); ctx.lineTo(14, -5);
  }}
  ctx.stroke();

  // Sepatu
  ctx.fillStyle = '#171E29';
  ctx.beginPath();
  if (isWalk) {{
    ctx.ellipse(-14 - step * 23, -4 - stepLiftL, 14, 6, step * 0.08, 0, Math.PI * 2);
    ctx.ellipse(14 + step * 23, -4 - stepLiftR, 14, 6, -step * 0.08, 0, Math.PI * 2);
  }} else if (isSit) {{
    ctx.ellipse(22, -4, 15, 6, 0.04, 0, Math.PI * 2);
    ctx.ellipse(32, -4, 15, 6, 0.08, 0, Math.PI * 2);
  }} else {{
    ctx.ellipse(-18, -4, 15, 6, -0.08, 0, Math.PI * 2);
    ctx.ellipse(17, -4, 15, 6, 0.08, 0, Math.PI * 2);
  }}
  ctx.fill();

  // Badan / jaket
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.moveTo(-20 + sway * 0.2, shoulder);
  ctx.quadraticCurveTo(-29, -91 + sitDrop + walkBob, -22, hip);
  ctx.quadraticCurveTo(0, hip + 7, 22, hip);
  ctx.quadraticCurveTo(29, -91 + sitDrop + walkBob, 20 + sway * 0.2, shoulder);
  ctx.quadraticCurveTo(0, -130 + sitDrop + breath * 0.4 + walkBob, -20 + sway * 0.2, shoulder);
  ctx.closePath();
  ctx.fill();

  ctx.strokeStyle = 'rgba(255,255,255,0.25)';
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(0, -126 + sitDrop + walkBob);
  ctx.lineTo(0, hip - 3);
  ctx.stroke();
  ctx.fillStyle = 'rgba(255,255,255,0.18)';
  ctx.fillRect(-17, -103 + sitDrop + walkBob, 9, 3);
  ctx.fillRect(8, -103 + sitDrop + walkBob, 9, 3);

  // Lengan (dipisah tegas: walk vs stand vs pose khusus)
  ctx.strokeStyle = color;
  ctx.lineWidth = 12;
  ctx.beginPath();
  if (isWave) {{
    ctx.moveTo(-17, shoulder + 3);
    ctx.quadraticCurveTo(-34, -104 + sitDrop, -29 + Math.sin(t * 6.5) * 6, -137 + sitDrop + breath * 0.5);
    ctx.moveTo(17, shoulder + 3);
    ctx.lineTo(28 + sway * 0.4, -91 + sitDrop + breath * 0.5);
  }} else if (isReach) {{
    ctx.moveTo(17, shoulder + 3);
    ctx.quadraticCurveTo(42, -125 + sitDrop + breath * 0.5, 48, -145 + sitDrop + breath * 0.6);
    ctx.moveTo(-17, shoulder + 3);
    ctx.lineTo(-30, -88 + sitDrop + breath * 0.4);
  }} else if (isHold) {{
    const holdBob = breath * 0.7;
    ctx.moveTo(17, shoulder + 3);
    ctx.quadraticCurveTo(39, -105 + sitDrop + holdBob, 23, -91 + sitDrop + holdBob);
    ctx.moveTo(-17, shoulder + 3);
    ctx.quadraticCurveTo(-35, -105 + sitDrop + holdBob, -20, -91 + sitDrop + holdBob);
  }} else if (isTired) {{
    ctx.moveTo(-17, shoulder + 4);
    ctx.lineTo(-27, -81 + sitDrop + breath * 0.6);
    ctx.moveTo(17, shoulder + 4);
    ctx.lineTo(29, -80 + sitDrop + breath * 0.6);
  }} else if (isSit) {{
    ctx.moveTo(-17, shoulder + 3);
    ctx.lineTo(-10, -84 + sitDrop + breath * 0.5);
    ctx.moveTo(17, shoulder + 3);
    ctx.lineTo(31, -83 + sitDrop + breath * 0.5);
  }} else if (isWalk) {{
    ctx.moveTo(-17, shoulder + 3);
    ctx.lineTo(-21 + step * 19, -87 + sitDrop + walkBob);
    ctx.moveTo(17, shoulder + 3);
    ctx.lineTo(21 - step * 19, -87 + sitDrop + walkBob);
  }} else {{
    // stand: tenang, hanya mengikuti napas & sway halus
    ctx.moveTo(-17, shoulder + 3);
    ctx.lineTo(-23 + sway * 0.45, -88 + sitDrop + breath * 0.55);
    ctx.moveTo(17, shoulder + 3);
    ctx.lineTo(23 + sway * 0.45, -88 + sitDrop + breath * 0.55);
  }}
  ctx.stroke();

  // Leher & kepala (rotasi halus + kedipan)
  ctx.fillStyle = skin;
  ctx.fillRect(hx - 6, hy + 19, 12, 15);
  ctx.save();
  ctx.translate(hx, hy);
  ctx.rotate(headTilt);
  ctx.beginPath();
  ctx.ellipse(0, 0, 22, 26, 0, 0, Math.PI * 2);
  ctx.fill();

  ctx.fillStyle = hair;
  ctx.beginPath();
  ctx.moveTo(-22, -2);
  ctx.quadraticCurveTo(-23, -31, 2, -28);
  ctx.quadraticCurveTo(24, -27, 22, -3);
  ctx.quadraticCurveTo(8, -13, -2, -10);
  ctx.quadraticCurveTo(-12, -7, -22, -2);
  ctx.fill();

  const eyeShift = isSit ? 4 : 0;
  ctx.fillStyle = '#2B2424';
  if (isBlink) {{
    ctx.fillRect(eyeShift - 9.5, 0.5, 5, 1.6);
    ctx.fillRect(eyeShift + 4.5, 0.5, 5, 1.6);
  }} else {{
    ctx.beginPath();
    ctx.ellipse(eyeShift - 7, 1, 2.1, isTired ? 1.1 : 2.6, 0, 0, Math.PI * 2);
    ctx.ellipse(eyeShift + 7, 1, 2.1, isTired ? 1.1 : 2.6, 0, 0, Math.PI * 2);
    ctx.fill();
  }}

  ctx.strokeStyle = '#8D5148';
  ctx.lineWidth = 1.7;
  ctx.beginPath();
  if (isTired) {{
    ctx.moveTo(eyeShift - 4, 13);
    ctx.quadraticCurveTo(eyeShift, 10, eyeShift + 4, 13);
  }} else {{
    ctx.moveTo(eyeShift - 4, 12);
    ctx.quadraticCurveTo(eyeShift, 16, eyeShift + 4, 12);
  }}
  ctx.stroke();
  ctx.restore();

  ctx.restore();

  if (label) {{
    ctx.save();
    ctx.font = '600 13px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillStyle = 'rgba(255,255,255,0.94)';
    ctx.shadowColor = 'rgba(0,0,0,0.7)';
    ctx.shadowBlur = 7;
    const labelY = clamp(safeY + (hy - 39) * s, 160, 935);
    ctx.fillText(String(label).slice(0, 14), safeX + hx * s * dir, labelY);
    ctx.restore();
  }}
}}

// Kompilasi aman fungsi dunia multi-adegan buatan Gemini (STRICT: error akan menolak video)
let worldFn = null;
try {{
  worldFn = new Function(
    'ctx', 'W', 'H', 't', 'p', 'DURATION', 'ACCENT',
    'clamp01', 'clamp', 'lerp', 'easeInOut', 'rangeP', 'sceneAlpha',
    'drawStickFigure', 'drawPopBubble', 'drawEscalatingTag',
    'drawRain', 'drawStars', 'drawSoftGlow', 'drawFloatingHearts',
    'drawMoon', 'drawCloud', 'drawGroundFloor',
    'drawSkyGradient', 'drawLightBeam', 'drawFloatingDust', 'drawClockCard',
    WORLD_JS_CODE
  );
}} catch (e) {{
  worldFn = null;
  window.__lastWorldErr = String(e);
}}

function drawTopCaptions(ctx, p) {{
  if (p < 0.86) return;

  const endP = rangeP(p, 0.86, 0.91);
  const fadeOut = 1.0 - rangeP(p, 0.985, 1.0);
  const alpha = endP * fadeOut;

  ctx.save();
  ctx.globalAlpha = alpha * 0.65;
  ctx.fillStyle = '#05080f';
  ctx.fillRect(0, 0, W, H);
  ctx.restore();

  if (PESAN_AKHIR) {{
    ctx.save();
    ctx.globalAlpha = alpha;
    const yShift = (1 - easeInOut(endP)) * 18;
    ctx.font = 'bold 42px sans-serif';
    const maxLineW = W - 120;
    const spaceW = ctx.measureText(' ').width;
    const words = PESAN_AKHIR.split(' ');
    const lines = [];
    let curLine = [], curW = 0;

    for (const w of words) {{
      const ww = ctx.measureText(w).width;
      if (curLine.length > 0 && curW + spaceW + ww > maxLineW) {{
        lines.push(curLine); curLine = [w]; curW = ww;
      }} else {{
        curLine.push(w); curW += (curLine.length > 1 ? spaceW : 0) + ww;
      }}
    }}
    if (curLine.length > 0) lines.push(curLine);

    let startY = H / 2 - ((lines.length - 1) * 28) + yShift;
    lines.forEach(lineWords => {{
      const totalW = lineWords.reduce((acc, w, i) => acc + ctx.measureText(w).width + (i > 0 ? spaceW : 0), 0);
      let dx = (W - totalW) / 2;
      ctx.textAlign = 'left';
      lineWords.forEach(w => {{
        const cleanW = w.toLowerCase().replace(/[^a-z0-9]/gi, '');
        const isHi = PESAN_HIGHLIGHTS.some(h => h && cleanW === h.toLowerCase().replace(/[^a-z0-9]/gi, ''));
        ctx.fillStyle = 'rgba(0,0,0,0.85)';
        ctx.fillText(w, dx + 2, startY + 2);
        ctx.fillStyle = isHi ? ACCENT : '#F8FAFC';
        ctx.fillText(w, dx, startY);
        dx += ctx.measureText(w).width + spaceW;
      }});
      startY += 56;
    }});
    ctx.restore();
  }}

  if (CTA_BAWAH && p > 0.90) {{
    const ctaAlpha = rangeP(p, 0.90, 0.94) * fadeOut;
    ctx.save();
    ctx.globalAlpha = ctaAlpha;
    ctx.font = '600 24px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillStyle = ACCENT;
    ctx.fillText(CTA_BAWAH, W / 2, Math.min(H - 340, 940));
    ctx.restore();
  }}
}}

window.renderFrame = function(t) {{
  const p = clamp01(t / DURATION);
  ctx.setTransform(OUTPUT_SCALE, 0, 0, OUTPUT_SCALE, 0, 0);
  ctx.imageSmoothingEnabled = true;
  ctx.imageSmoothingQuality = 'high';
  ctx.clearRect(0, 0, W, H);

  // Kamera aman: zoom minimal 1.025 & offset selalu diklem di dalam margin zoom
  const cameraBeat = 0.5 + 0.5 * Math.sin(t * 0.22);
  const cameraZoom = 1.025 + cameraBeat * 0.025;
  const maxOffsetX = (cameraZoom - 1) * (W / 2) - 1;
  const maxOffsetY = (cameraZoom - 1) * (H / 2) - 1;
  const cameraX = clamp(Math.sin(t * 0.17) * 5.5, -maxOffsetX, maxOffsetX);
  const cameraY = clamp(Math.cos(t * 0.13) * 3.5, -maxOffsetY, maxOffsetY);

  ctx.save();
  ctx.translate(W / 2 + cameraX, H / 2 + cameraY);
  ctx.scale(cameraZoom, cameraZoom);
  ctx.translate(-W / 2, -H / 2);

  if (worldFn) {{
    ctx.save();
    try {{
      worldFn(
        ctx, W, H, t, p, DURATION, ACCENT,
        clamp01, clamp, lerp, easeInOut, rangeP, sceneAlpha,
        drawStickFigure, drawPopBubble, drawEscalatingTag,
        drawRain, drawStars, drawSoftGlow, drawFloatingHearts,
        drawMoon, drawCloud, drawGroundFloor,
        drawSkyGradient, drawLightBeam, drawFloatingDust, drawClockCard
      );
    }} catch (e) {{
      window.__lastWorldErr = String(e && e.stack ? e.stack : e);
    }}
    ctx.restore();
  }}
  ctx.restore();

  // Gradasi hangat halus menuju klimaks & penutup (malam dingin -> fajar hangat)
  const warmMix = rangeP(p, 0.62, 0.92);
  if (warmMix > 0.01) {{
    ctx.save();
    ctx.globalAlpha = warmMix * 0.11;
    ctx.fillStyle = '#F59E0B';
    ctx.fillRect(0, 0, W, H);
    ctx.restore();
  }}

  drawFilmGrain(ctx, t, 0.045);

  const vig = ctx.createRadialGradient(W / 2, H / 2, 270, W / 2, H / 2, 780);
  vig.addColorStop(0, 'rgba(0,0,0,0)');
  vig.addColorStop(1, 'rgba(4,7,12,0.40)');
  ctx.fillStyle = vig;
  ctx.fillRect(0, 0, W, H);

  drawOpeningHook(ctx, p);
  drawTopCaptions(ctx, p);

  ctx.fillStyle = 'rgba(255,255,255,0.14)';
  ctx.fillRect(48, 50, W - 96, 3);
  ctx.fillStyle = ACCENT;
  ctx.fillRect(48, 50, (W - 96) * p, 3);
}};

window.renderFrame(0);
</script>
</body>
</html>"""

    with open("scene_dinamis.html", "w", encoding="utf-8") as f:
        f.write(html)
    log(f"[Studio Visual] Silent Visual Film 88s ({OUT_W}x{OUT_H}) HTML selesai dirakit.")


# ==============================================================================
# 5. RENDERER PLAYWRIGHT -> FFMPEG (1080x1920 @ 30fps, STRICT ERROR CHECK)
# ==============================================================================
async def render_video(storyboard, durasi, memori_belajar, out_mp4="output_reels.mp4"):
    build_html(storyboard, durasi)
    total_frames = int(math.ceil(durasi * FPS))
    html_path = "file://" + os.path.abspath("scene_dinamis.html")

    # Pre-flight probe sebelum membuka FFmpeg agar error di tengah adegan langsung terdeteksi
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        try:
            page = await browser.new_page(viewport={"width": OUT_W, "height": OUT_H})
            await page.goto(html_path, wait_until="load")

            probe_err = await page.evaluate("""() => {
                if (window.__lastWorldErr) return window.__lastWorldErr;
                const samples = 20;
                for (let i = 0; i <= samples; i++) {
                    const tTest = (i / samples) * DURATION;
                    window.renderFrame(tTest);
                    if (window.__lastWorldErr) {
                        return `t=${tTest.toFixed(2)}s: ${window.__lastWorldErr}`;
                    }
                }
                return null;
            }""")
            if probe_err:
                log(f"[Strict Mode] Menolak video pada pre-flight probe: {probe_err}")
                catat_kesalahan_belajar(memori_belajar, probe_err)
                raise RuntimeError(f"Render ditolak karena error JS pada world_js: {probe_err}")

            ffmpeg_cmd = [
                "ffmpeg", "-y",
                "-f", "image2pipe", "-vcodec", "png",
                "-framerate", str(FPS), "-i", "-",
                "-i", "bgm.wav",
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "libx264", "-preset", os.environ.get("RENDER_PRESET", "medium"),
                "-crf", os.environ.get("RENDER_CRF", "18"),
                "-profile:v", "high", "-level:v", "4.1",
                "-pix_fmt", "yuv420p", "-r", str(FPS),
                "-c:a", "aac", "-b:a", "192k",
                "-af", "aresample=async=1:first_pts=0",
                "-movflags", "+faststart", "-shortest", out_mp4
            ]
            ffmpeg_log = open("ffmpeg_render.log", "w", encoding="utf-8")
            proc = subprocess.Popen(
                ffmpeg_cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=ffmpeg_log
            )

            t_start = time.time()
            world_err = None
            try:
                for frame_idx in range(total_frames):
                    t = frame_idx / float(FPS)
                    res = await page.evaluate(f"""() => {{
                        window.renderFrame({t:.4f});
                        return {{
                            dataUrl: document.getElementById('stage').toDataURL('image/png'),
                            err: window.__lastWorldErr
                        }};
                    }}""")
                    if res.get("err"):
                        world_err = f"frame {frame_idx} (t={t:.2f}s): {res['err']}"
                        break
                    proc.stdin.write(base64.b64decode(res["dataUrl"].split(",", 1)[1]))

                    if (frame_idx + 1) % 300 == 0 or frame_idx + 1 == total_frames:
                        log(f"[Render Studio] Progres: {frame_idx + 1}/{total_frames} frame ({time.time() - t_start:.1f} dtk)")
            finally:
                if proc.stdin:
                    proc.stdin.close()
                proc.wait()
                ffmpeg_log.close()

            if world_err:
                if os.path.exists(out_mp4):
                    try:
                        os.remove(out_mp4)
                    except OSError:
                        pass
                log(f"[Strict Mode] Menolak video karena error visual JS: {world_err}")
                catat_kesalahan_belajar(memori_belajar, world_err)
                raise RuntimeError(f"Render ditolak karena error JS pada world_js: {world_err}")

            if proc.returncode != 0:
                if os.path.exists(out_mp4):
                    try:
                        os.remove(out_mp4)
                    except OSError:
                        pass
                err_tail = ""
                try:
                    with open("ffmpeg_render.log", "r", encoding="utf-8") as lf:
                        err_tail = "\n".join(lf.read().splitlines()[-20:])
                except Exception:
                    pass
                raise RuntimeError(f"FFmpeg gagal dengan kode {proc.returncode}\n{err_tail}")

            log(f"[Render Studio] Selesai! ({durasi:.1f} dtk @ {OUT_W}x{OUT_H}) dalam {time.time() - t_start:.1f} detik.")
        finally:
            await browser.close()


# ==============================================================================
# 6. UPLOAD OTOMATIS KE FACEBOOK REELS (GRAPH API v25.0)
# ==============================================================================
def upload_facebook_reels(video_path, caption):
    if DRY_RUN:
        log("[DRY_RUN] Mode uji aktif — video selesai dirender dan TIDAK diunggah ke Facebook.")
        return None

    if not FB_PAGE_ID or not FB_ACCESS_TOKEN:
        log("[Admin FB] FB_PAGE_ID atau FB_ACCESS_TOKEN kosong. Slot TIDAK dicatat sebagai sudah tayang.")
        return None

    file_size = os.path.getsize(video_path)
    with open(video_path, "rb") as vf:
        video_bytes = vf.read()

    log(f"[Admin FB] Mengunggah ke Facebook Reels API v25.0 ({file_size // 1024} KB)...")
    fb_host = "https://graph.facebook.com"
    init_url = build_url(fb_host, "v25.0", FB_PAGE_ID, "video_reels")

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
            log(f"[Admin FB] Sukses tayang! Video ID: {video_id} | Response: {res3}")
            return video_id
    except urllib.error.HTTPError as e:
        err_detail = e.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"Facebook API v25.0 HTTP {e.code}: {err_detail}")


# ==============================================================================
# EKSEKUSI UTAMA
# ==============================================================================
async def main():
    now_wib = datetime.now(WIB)
    slot_id, slot_tema, label_jam = cek_jadwal_wib(now_wib)
    force_run = os.environ.get("FORCE_RUN", "false").lower() == "true"

    history = load_json(HISTORY_FILE, {
        "posted_slots": [],
        "used_titles": [],
        "recent_topics": [],
        "recent_metaphors": [],
        "logs": []
    })
    history.setdefault("recent_topics", [])
    history.setdefault("recent_metaphors", [])

    memori_belajar = muat_memori_belajar()
    memori_belajar = evaluasi_dan_belajar(memori_belajar, now_wib)

    if slot_id in history["posted_slots"] and not force_run and not DRY_RUN:
        log(f"[Info] Slot {slot_id} ({label_jam}) sudah tayang hari ini. Melewati.")
        return

    log(f"=== SHIFT LANTAI 4 (Lv.{memori_belajar.get('level_studio', 1)}): {slot_id} | Target: {label_jam} | Auto-Post: {not DRY_RUN} ===")

    storyboard, durasi = riset_dan_rancang_dunia(slot_tema, history, memori_belajar)
    buat_musik_ambient(durasi, "bgm.wav")
    await render_video(storyboard, durasi, memori_belajar, "output_reels.mp4")

    caption = f"{storyboard['judul']}\n\n{storyboard['caption_fb']}"
    video_id = upload_facebook_reels("output_reels.mp4", caption)

    if video_id:
        if slot_id not in history["posted_slots"]:
            history["posted_slots"].append(slot_id)
        history["used_titles"].append(storyboard["judul"])
        history["recent_topics"].append(storyboard.get("topik_riset", storyboard["judul"]))
        history["recent_metaphors"].append(storyboard.get("metafora_utama", ""))
        history["logs"].append({
            "waktu_wib": now_wib.strftime("%Y-%m-%d %H:%M:%S WIB"),
            "slot": slot_id,
            "judul": storyboard["judul"],
            "topik_riset": storyboard.get("topik_riset", ""),
            "metafora_utama": storyboard.get("metafora_utama", ""),
            "pesan_akhir": storyboard.get("pesan_akhir", ""),
            "durasi_detik": round(durasi, 1),
            "video_id": video_id
        })

        history["posted_slots"] = history["posted_slots"][-90:]
        history["used_titles"] = history["used_titles"][-150:]
        history["recent_topics"] = history["recent_topics"][-50:]
        history["recent_metaphors"] = history["recent_metaphors"][-50:]
        history["logs"] = history["logs"][-100:]
        save_json(HISTORY_FILE, history)

    save_json(STATUS_FILE, {
        "last_run_wib": now_wib.strftime("%Y-%m-%d %H:%M:%S WIB"),
        "last_slot": slot_id,
        "last_title": storyboard["judul"],
        "level_studio": memori_belajar.get("level_studio", 1),
        "topik_riset": storyboard.get("topik_riset", ""),
        "metafora_utama": storyboard.get("metafora_utama", ""),
        "pesan_akhir": storyboard.get("pesan_akhir", ""),
        "durasi_detik": round(durasi, 1),
        "status": "SUCCESS_PUBLISHED" if video_id else "RENDERED_NOT_PUBLISHED"
    })


if __name__ == "__main__":
    asyncio.run(main())
