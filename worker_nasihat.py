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

# Mode baru: "story_chibi" (VO + subtitle pop-up + chibi 2.5D) atau "bisu" (silent film asli)
MODE_ANIMASI = os.environ.get("MODE_ANIMASI", "story_chibi").strip().lower()
TTS_VOICE = os.environ.get("TTS_VOICE", "id-ID-ArdiNeural").strip()

HISTORY_FILE = "riwayat_nasihat.json"
STATUS_FILE = "status_nasihat.json"
LEARNING_FILE = "belajar_nasihat.json"
LOCAL_MUSIC_DIR = "musik"

RESERVED_WORLD_NAMES = (
    "ctx", "W", "H", "t", "p", "DURATION", "ACCENT",
    "clamp01", "clamp", "lerp", "easeInOut", "rangeP", "sceneAlpha",
    "drawStickFigure", "drawChibiFigure", "drawPerspectiveGround",
    "drawPopBubble", "drawEscalatingTag", "drawRoundedCard",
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
            "Buka adegan pertama dengan hook konflik atau aksi unik dalam 0-5 detik.",
            "Hadirkan dua karakter kontras: pejuang yang konsisten vs teman skeptis yang mudah menyerah.",
            "Jangan taruh elemen penting atau subtitle di bawah y=860 (area UI Reels)."
        ],
        "avoid_mistakes": [
            "Jangan membuat satu shot statis lebih dari 4 detik tanpa gerak kamera atau ekspresi.",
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
        prompt_eval = f"""Kamu adalah Creative Director Studio Animasi Cerita Motivasi.
Evaluasi performa video terbaru kita di Facebook Reels:
{chr(10).join(metrik_teks)}

Memori pelajaran saat ini:
- Best practices: {json.dumps(memori.get("best_practices", [])[-8:], ensure_ascii=False)}
- Avoid mistakes: {json.dumps(memori.get("avoid_mistakes", [])[-8:], ensure_ascii=False)}

Tugas: Simpulkan 1 pelajaran baru yang praktis untuk meningkatkan daya tahan tonton (retention), emosi cerita, dan daya tarik penonton.
Balas HANYA JSON valid:
{{
  "new_best_practice": "1 kalimat pelajaran baru",
  "winning_theme_note": "catatan singkat tema/konflik yang paling menyentuh"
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
# 2. SELF-RISET CERITA MOTIVASI 7 BABAK (GAYA CHIBI 2.5D + VO + SUBTITLE POP-UP)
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

    if MODE_ANIMASI == "story_chibi":
        instruksi_gaya = """
GAYA VISUAL & CERITA: **ANIMASI CERITA MOTIVASI CHIBI 2.5D (ala FB Reels Viral Indonesia)**
1. **FORMULA 7 BABAK (CURIOSITY LOOP):**
   - Babak 1 (p=0.00-0.08): Hook aksi/kebiasaan kecil yang terlihat aneh atau diremehkan.
   - Babak 2 (p=0.08-0.22): Usaha awal yang terasa lambat dan melelahkan.
   - Babak 3 (p=0.22-0.36): Tokoh pembanding skeptis tertawa/nyinyir (pakai `expr: 'laugh'`).
   - Babak 4 (p=0.36-0.52): Krisis/ujian nyata datang; tokoh skeptis panik (`expr: 'shock'`, `sweat: true`).
   - Babak 5 (p=0.52-0.68): Titik balik & pembuktian hasil dari konsistensi tokoh utama (`drawRoundedCard`).
   - Babak 6 (p=0.68-0.82): Insight/prinsip motivasi singkat yang mudah diingat (1 fakta/metafora kuat).
   - Babak 7 (p=0.82-1.00): Callback hangat atau twist lucu ringan yang bikin penonton senyum & mau komentar.
2. **KARAKTER UTAMA & VISUAL:**
   - Wajib gunakan `drawChibiFigure(...)` (kepala besar, badan kapsul, outline gelap tebal, ekspresi `happy`/`laugh`/`worried`/`shock`/`wink`) dan `drawPerspectiveGround(...)` untuk kedalaman 2.5D.
   - Boleh padukan dengan `drawSkyGradient`, `drawCloud`, `drawMoon`, `drawStars`, `drawRoundedCard`, `drawLightBeam`, `drawFloatingDust`.
3. **NASKAH VOICE-OVER & SUBTITLE POP-UP:**
   - Tulis `naskah_vo` (~150-185 kata, bahasa Indonesia lisan, hangat, akrab, mudah diucapkan TTS dalam ~65-82 detik).
   - Jangan menaruh paragraf panjang di layar — sistem otomatis memecah `naskah_vo` menjadi subtitle pop-up 2-4 kata di zona aman FB Reels!
"""
    else:
        instruksi_gaya = """
GAYA VISUAL & CERITA: **SILENT VISUAL FILM (TANPA NARASI)**
- Setelah detik 4 sampai 75 (p=0.05-0.86), tidak ada teks narasi di layar atas.
- Gunakan `drawStickFigure(...)` atau `drawChibiFigure(...)` dalam 8-10 adegan berurutan dengan transisi `sceneAlpha`.
- Isi `naskah_vo` dengan string kosong `""`.
"""

    prompt = f"""Kamu adalah Sutradara Animasi Motivasi & Senior Creative Coder HTML5 Canvas 2D (Level Studio: Lv.{memori_belajar.get('level_studio', 1)}).

PELAJARAN STUDIO (WAJIB DITERAPKAN):
- Best practices: {json.dumps(memori_belajar.get("best_practices", [])[-8:], ensure_ascii=False)}
- Hindari: {json.dumps(memori_belajar.get("avoid_mistakes", [])[-6:], ensure_ascii=False)}

{instruksi_gaya}

TARGET AUDIENS: {konteks_waktu} (W=720, H=1280 koordinat logis; diekspor 1080x1920).
SAFE ZONE: Karakter utama di x=120..600, y=420..820. Jangan taruh elemen penting di bawah y=930.

ROTASI METAFORA & ANTI-DUPLIKAT:
- Pilih cerita motivasi kehidupan nyata yang segar dan menyentuh (karier, kebiasaan kecil, menabung, belajar, disiplin, hubungan keluarga, usaha sampingan).
- Hindari metafora yang baru dipakai: {json.dumps(metafora_dilarang_baru, ensure_ascii=False)}
- DILARANG mengulang Judul: {json.dumps(riwayat_judul, ensure_ascii=False)}
- DILARANG mengulang Topik: {json.dumps(riwayat_topik, ensure_ascii=False)}

HELPER SIAP PAKAI DI DALAM `world_js`:
- Variabel: `ctx, W, H, t, p, DURATION, ACCENT`
- Matematika: `clamp01(v), clamp(v, lo, hi), lerp(a, b, k), easeInOut(k), rangeP(p, start, end), sceneAlpha(p, start, end, fade)`
- Latar 2.5D: `drawSkyGradient(ctx, top, mid, bot)`, `drawPerspectiveGround(ctx, horizonY, groundColor, lineColor)`, `drawMoon(ctx, x, y, r, a)`, `drawCloud(ctx, x, y, scale, a, color)`, `drawStars(ctx, t, count, a)`, `drawSoftGlow(ctx, x, y, r, rgba)`, `drawLightBeam(ctx, x, y, w, h, angle, rgba)`, `drawFloatingDust(ctx, t, count, color, a)`, `drawRain(ctx, t, intensity, color)`, `drawFloatingHearts(ctx, x, y, t, a)`
- Karakter & UI:
  - `drawChibiFigure(ctx, x, y, scale, shirtColor, expr, opts, t)` -> `expr`: `'happy' | 'laugh' | 'worried' | 'shock' | 'wink'`, `opts`: `{{ glasses: false, sweat: false, bob: 0, label: '', facing: 1 }}`
  - `drawStickFigure(ctx, x, y, scale, pose, color, t, label, facing)`
  - `drawRoundedCard(ctx, x, y, w, h, title, subtitle, bgColor, textColor, alpha)`
  - `drawClockCard(ctx, x, y, timeStr, subText, alpha)`
  - `drawPopBubble(ctx, x, y, text, align, showP)` (maks 2-3 kata)
  - `drawEscalatingTag(ctx, x, y, text, bgColor, textColor, showP)`

TUGAS:
Tulis **120 sampai 220 baris JavaScript Canvas 2D murni** untuk `world_js` dengan perpindahan adegan halus memakai `sceneAlpha(p, start, end, 0.025)`.
DILARANG: menulis tag HTML, markdown, deklarasi `function`, atau mendeklarasikan ulang: `{reserved_list_str}`.

Balas HANYA JSON valid (tanpa ```json):
{{
  "judul": "Judul Reels 4-7 kata yang memancing rasa penasaran",
  "hook_awal": "3-5 kata hook pembuka",
  "naskah_vo": "Teks narasi bahasa Indonesia utuh 150-185 kata (atau kosong jika mode bisu)",
  "topik_riset": "1 kalimat ringkasan alur cerita",
  "metafora_utama": "nama singkat konsep cerita (2-4 kata)",
  "badge_atas": "MOTIVASI CERITA",
  "durasi": 88,
  "accent_color": "#F4C95D",
  "pesan_akhir": "1 kalimat punchline motivasi hangat (maks 10 kata).",
  "pesan_highlights": ["1-2 kata kunci"],
  "cta_bawah": "Tag teman yang butuh dengar ini!",
  "caption_fb": "Caption singkat 1-2 baris memancing komentar + 4 hashtag relevan",
  "world_js": "kode JS Canvas 2D di sini"
}}"""

    raw = call_gemini(prompt, temperature=0.92)
    raw = raw.replace("```json", "").replace("```", "").strip()
    s_idx, e_idx = raw.find("{"), raw.rfind("}")
    if s_idx != -1 and e_idx != -1:
        raw = raw[s_idx:e_idx + 1]
    data = json.loads(raw)

    data.setdefault("hook_awal", "")
    data.setdefault("naskah_vo", "")
    data.setdefault("badge_atas", "MOTIVASI CERITA")
    data.setdefault("topik_riset", data.get("judul", ""))
    data.setdefault("metafora_utama", "cerita_motivasi")
    data.setdefault("accent_color", "#F4C95D")
    data.setdefault("pesan_akhir", "Pelan tapi konsisten selalu mengalahkan cepat tapi berhenti.")
    data.setdefault("pesan_highlights", [])
    data.setdefault("cta_bawah", "")
    data.setdefault("world_js", "")

    world_js_check = data.get("world_js", "")
    if not isinstance(world_js_check, str) or len(world_js_check.strip()) < 300:
        raise RuntimeError("Storyboard AI ditolak: kode world_js kosong atau terlalu pendek.")
    if re.search(r"<\s*(script|html|body|canvas)\b", world_js_check, re.IGNORECASE):
        raise RuntimeError("Storyboard AI ditolak: world_js mengandung tag HTML.")

    data["durasi"] = TARGET_DURATION
    log(f"[Self-Riset AI] ({MODE_ANIMASI}) '{data['judul']}' | Konsep: {data['metafora_utama']}")
    return data, TARGET_DURATION


# ==============================================================================
# 3. VOICE-OVER INDONESIA (EDGE-TTS) + SUBTITLE CHUNKS + AUTO-DUCKING MUSIK
# ==============================================================================
def pecah_subtitle_pop(teks, total_durasi):
    """Pecah naskah VO menjadi potongan 2-4 kata dengan estimasi waktu merata."""
    if not teks or not teks.strip():
        return []
    kata = re.sub(r"\s+", " ", teks.strip()).split(" ")
    chunks = []
    i = 0
    while i < len(kata):
        ambil = 3 if (len(kata) - i) >= 4 else len(kata) - i
        chunks.append(" ".join(kata[i:i + ambil]))
        i += ambil

    total_bobot = sum(max(1, len(c)) for c in chunks)
    hasil = []
    t_cur = 0.25
    usable = max(5.0, total_durasi - 1.2)
    for c in chunks:
        dur_c = usable * (max(1, len(c)) / total_bobot)
        hasil.append({"start": round(t_cur, 2), "end": round(t_cur + dur_c, 2), "text": c})
        t_cur += dur_c
    return hasil


def ukur_durasi_audio(path):
    try:
        out = subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", path
        ], stderr=subprocess.DEVNULL).decode("utf-8").strip()
        return float(out)
    except Exception:
        return 0.0


async def buat_voice_over(teks, out_mp3="vo.mp3"):
    if MODE_ANIMASI != "story_chibi" or not teks or not teks.strip():
        return None, 0.0
    try:
        import edge_tts
        comm = edge_tts.Communicate(teks.strip(), TTS_VOICE, rate="+6%")
        await comm.save(out_mp3)
        dur = ukur_durasi_audio(out_mp3)
        if dur > 1.0:
            log(f"[Voice-Over] edge-tts ({TTS_VOICE}) selesai: {dur:.1f} detik")
            return out_mp3, dur
    except Exception as e:
        log(f"[Voice-Over] edge-tts tidak tersedia/gagal ({e}). Melanjutkan dengan musik latar saja.")
    return None, 0.0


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
    log(f"[Musik Lokal] Menggunakan trek: {os.path.basename(pilihan)}")
    return pilihan


def cari_dan_unduh_musik_cc0(out_mp3="_raw_bgm.mp3"):
    query_list = [
        'collection:opensource_audio AND (piano OR ambient) AND (calm OR emotional OR peaceful) AND format:VBR MP3',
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
                log(f"[Musik CC0] Mengunduh: {doc.get('title', ident)}")

                req_dl = urllib.request.Request(dl_url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req_dl, timeout=40) as rdl, open(out_mp3, "wb") as f_out:
                    f_out.write(rdl.read())

                if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 200_000:
                    return True
        except Exception as e:
            log(f"[Musik CC0] Percobaan gagal: {e}")

    return False


def buat_audio_akhir(durasi, vo_path=None, out_wav="audio_mix.wav"):
    raw_bgm = "bgm_base.wav"
    sumber_audio = pilih_musik_lokal()
    if not sumber_audio:
        raw_mp3 = "_raw_bgm.mp3"
        if cari_dan_unduh_musik_cc0(raw_mp3):
            sumber_audio = raw_mp3

    if sumber_audio:
        try:
            cmd = [
                "ffmpeg", "-y", "-stream_loop", "-1", "-i", sumber_audio,
                "-t", str(durasi + 0.5),
                "-af", (
                    f"loudnorm=I=-18:TP=-2.0:LRA=11,"
                    f"afade=t=in:st=0:d=1.8,"
                    f"afade=t=out:st={max(0.5, durasi - 3.0)}:d=3.0"
                ),
                "-ar", "44100", "-ac", "2", raw_bgm
            ]
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        except Exception:
            sumber_audio = None

    if not sumber_audio:
        log("[Musik Studio] Menggunakan piano sintetis orisinal sebagai fallback.")
        d = durasi + 1.0
        f1 = "if(lt(mod(t,16),4),220,if(lt(mod(t,16),8),174.61,if(lt(mod(t,16),12),261.63,196)))"
        f2 = "if(lt(mod(t,16),4),261.63,if(lt(mod(t,16),8),220,if(lt(mod(t,16),12),329.63,246.94)))"
        expr = (
            f"0.22*(sin(2*PI*t*({f1}))+0.4*sin(4*PI*t*({f1})))*exp(-0.85*mod(t,4)) + "
            f"0.18*(sin(2*PI*t*({f2}))+0.35*sin(4*PI*t*({f2})))*exp(-0.85*mod(t,4))"
        )
        cmd = [
            "ffmpeg", "-y", "-f", "lavfi",
            "-i", f"aevalsrc='{expr}':s=44100:d={d}",
            "-af", f"lowpass=f=1800,aecho=0.8:0.85:70:0.35,afade=t=in:st=0:d=1.8,afade=t=out:st={max(0.5, d-3.0)}:d=3.0,volume=0.72",
            raw_bgm
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    # Jika ada VO, lakukan auto-ducking musik saat narator berbicara
    if vo_path and os.path.exists(vo_path):
        cmd_mix = [
            "ffmpeg", "-y",
            "-i", raw_bgm,
            "-i", vo_path,
            "-filter_complex",
            "[0:a]volume=0.45[bg];[1:a]aresample=44100,pan=stereo|c0=c0|c1=c0,volume=1.15[vo];"
            "[bg][vo]sidechaincompress=threshold=0.04:ratio=6:attack=80:release=350[bgd];"
            "[bgd][vo]amix=inputs=2:duration=first:dropout_transition=2,alimiter=limit=0.95[out]",
            "-map", "[out]", "-t", str(durasi),
            "-ar", "44100", "-ac", "2", out_wav
        ]
        subprocess.run(cmd_mix, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        log("[Audio Mix] VO + musik latar (auto-ducking) selesai digabung.")
    else:
        os.replace(raw_bgm, out_wav)


# ==============================================================================
# 4. MESIN LUKIS HTML5: CHIBI 2.5D + SUBTITLE POP-UP + SAFE ZONE REELS
# ==============================================================================
def sanitize_world_js(code):
    if not isinstance(code, str):
        return ""
    cleaned = re.sub(r"```(?:javascript|js)?|```", "", code).strip()
    pattern = r"\b(const|let|var)\s+(" + "|".join(RESERVED_WORLD_NAMES) + r")\s*="
    cleaned = re.sub(pattern, r"\1 __local_\2 =", cleaned)
    return cleaned


def build_html(storyboard, durasi, subtitles):
    accent_json = json.dumps(storyboard.get("accent_color", "#F4C95D"), ensure_ascii=False)
    cta_json = json.dumps(storyboard.get("cta_bawah", ""), ensure_ascii=False)
    pesan_json = json.dumps(storyboard.get("pesan_akhir", ""), ensure_ascii=False)
    pesan_hi_json = json.dumps([h.lower() for h in storyboard.get("pesan_highlights", [])], ensure_ascii=False)
    hook_json = json.dumps(storyboard.get("hook_awal", ""), ensure_ascii=False)
    badge_json = json.dumps(storyboard.get("badge_atas", "MOTIVASI CERITA"), ensure_ascii=False)
    subs_json = json.dumps(subtitles or [], ensure_ascii=False)
    world_js_json = json.dumps(sanitize_world_js(storyboard.get("world_js", "")), ensure_ascii=False)

    # FIX: Perbaikan CSS reset dari '- {' menjadi '* {'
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
const BADGE_ATAS = {badge_json};
const SUBTITLES = {subs_json};
const MODE_ANIMASI = {json.dumps(MODE_ANIMASI)};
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

function drawPerspectiveGround(ctx, horizonY = 560, groundColor = '#E8DFC8', lineColor = '#C7BBA0') {{
  ctx.fillStyle = groundColor;
  ctx.fillRect(0, horizonY, W, H - horizonY);
  ctx.strokeStyle = '#181822';
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.moveTo(0, horizonY);
  ctx.lineTo(W, horizonY);
  ctx.stroke();

  ctx.strokeStyle = lineColor;
  ctx.lineWidth = 2;
  for (let x = -280; x <= W + 280; x += 120) {{
    ctx.beginPath();
    ctx.moveTo(W / 2 + (x - W / 2) * 0.25, horizonY);
    ctx.lineTo(x, H);
    ctx.stroke();
  }}
  [58, 128, 220, 340, 490].forEach(dy => {{
    ctx.beginPath();
    ctx.moveTo(0, horizonY + dy);
    ctx.lineTo(W, horizonY + dy);
    ctx.stroke();
  }});
}}

function drawRoundedCard(ctx, x, y, w, h, title, subtitle = '', bgColor = '#FFF9E6', textColor = '#181822', alpha = 1.0) {{
  if (alpha <= 0.01) return;
  ctx.save();
  ctx.globalAlpha *= clamp01(alpha);
  ctx.fillStyle = bgColor;
  ctx.strokeStyle = '#181822';
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, 20);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = textColor;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = 'bold 26px sans-serif';
  ctx.fillText(String(title || ''), x + w / 2, subtitle ? y + h * 0.38 : y + h / 2);
  if (subtitle) {{
    ctx.font = '600 18px sans-serif';
    ctx.fillStyle = '#334155';
    ctx.fillText(String(subtitle), x + w / 2, y + h * 0.70);
  }}
  ctx.restore();
}}

// Karakter Chibi/Kapsul 2D ekspresif bergaya FB Reels Edukasi Cerita Indonesia
function drawChibiFigure(ctx, x, y, scale = 1, shirtColor = '#42A5F5', expr = 'happy', opts = {{}}, t = 0) {{
  const s = clamp(scale || 1, 0.5, 1.8);
  const safeX = clamp(x, 110, 610);
  const safeY = clamp(y, 400, 900);
  const dir = (opts && opts.facing < 0) ? -1 : 1;
  const bob = (opts && typeof opts.bob === 'number') ? opts.bob : Math.sin(t * 5.0) * 4;
  const blink = (t % 3.4) > 3.26;
  const ink = '#181822';

  ctx.save();
  ctx.translate(safeX, safeY + bob);
  ctx.scale(s * dir, s);

  // Soft shadow
  ctx.fillStyle = 'rgba(18, 22, 32, 0.25)';
  ctx.beginPath();
  ctx.ellipse(0, 76, 54, 14, 0, 0, Math.PI * 2);
  ctx.fill();

  // Legs & shoes
  ctx.strokeStyle = ink;
  ctx.lineWidth = 12;
  ctx.lineCap = 'round';
  ctx.beginPath();
  ctx.moveTo(-18, 34); ctx.lineTo(-20, 72);
  ctx.moveTo(18, 34);  ctx.lineTo(20, 72);
  ctx.stroke();
  ctx.fillStyle = '#3B2B23';
  ctx.beginPath();
  ctx.ellipse(-22, 74, 16, 9, 0, 0, Math.PI * 2);
  ctx.ellipse(22, 74, 16, 9, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.lineWidth = 3;
  ctx.stroke();

  // Capsule torso
  ctx.fillStyle = shirtColor;
  ctx.strokeStyle = ink;
  ctx.lineWidth = 5;
  ctx.beginPath();
  ctx.roundRect(-42, -16, 84, 62, 32);
  ctx.fill();
  ctx.stroke();

  // Arms
  ctx.lineWidth = 10;
  ctx.beginPath();
  ctx.moveTo(-40, 2); ctx.lineTo(-64, expr === 'shock' ? -24 : 26);
  ctx.moveTo(40, 2);  ctx.lineTo(64, expr === 'shock' || expr === 'laugh' ? -22 : 26);
  ctx.stroke();

  // Big Chibi Head
  ctx.fillStyle = '#FFE0C4';
  ctx.strokeStyle = ink;
  ctx.lineWidth = 5;
  ctx.beginPath();
  ctx.arc(0, -64, 54, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  // Hair cap
  ctx.fillStyle = (opts && opts.hairColor) || '#242430';
  ctx.beginPath();
  ctx.arc(0, -64, 54, Math.PI * 1.04, Math.PI * 1.96);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // Blush
  ctx.fillStyle = 'rgba(255, 138, 138, 0.55)';
  ctx.beginPath();
  ctx.ellipse(-30, -50, 10, 7, 0, 0, Math.PI * 2);
  ctx.ellipse(30, -50, 10, 7, 0, 0, Math.PI * 2);
  ctx.fill();

  // Eyes / Glasses
  if (opts && opts.glasses) {{
    ctx.fillStyle = '#1B1E28';
    ctx.beginPath();
    ctx.roundRect(-34, -76, 28, 22, 6);
    ctx.roundRect(6, -76, 28, 22, 6);
    ctx.fill();
    ctx.lineWidth = 4;
    ctx.beginPath(); ctx.moveTo(-6, -65); ctx.lineTo(6, -65); ctx.stroke();
  }} else if (blink) {{
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(-26, -64); ctx.lineTo(-10, -64);
    ctx.moveTo(10, -64);  ctx.lineTo(26, -64);
    ctx.stroke();
  }} else if (expr === 'wink') {{
    ctx.fillStyle = ink;
    ctx.beginPath(); ctx.arc(-18, -64, 7, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#FFF';
    ctx.beginPath(); ctx.arc(-20, -67, 2.5, 0, Math.PI * 2); ctx.fill();
    ctx.lineWidth = 4;
    ctx.beginPath(); ctx.moveTo(10, -64); ctx.lineTo(26, -68); ctx.stroke();
  }} else if (expr === 'shock') {{
    ctx.fillStyle = '#FFF';
    ctx.lineWidth = 3;
    ctx.beginPath(); ctx.arc(-18, -64, 11, 0, Math.PI * 2); ctx.arc(18, -64, 11, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.fillStyle = ink;
    ctx.beginPath(); ctx.arc(-18, -64, 4, 0, Math.PI * 2); ctx.arc(18, -64, 4, 0, Math.PI * 2); ctx.fill();
  }} else {{
    ctx.fillStyle = ink;
    ctx.beginPath(); ctx.arc(-18, -64, 7.5, 0, Math.PI * 2); ctx.arc(18, -64, 7.5, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#FFF';
    ctx.beginPath(); ctx.arc(-20, -67, 2.5, 0, Math.PI * 2); ctx.arc(16, -67, 2.5, 0, Math.PI * 2); ctx.fill();
  }}

  // Mouth
  ctx.strokeStyle = ink;
  ctx.lineWidth = 4;
  ctx.beginPath();
  if (expr === 'laugh') {{
    ctx.fillStyle = '#D9464A';
    ctx.arc(0, -44, 15, 0, Math.PI);
    ctx.closePath(); ctx.fill(); ctx.stroke();
  }} else if (expr === 'shock') {{
    ctx.fillStyle = '#B8323B';
    ctx.ellipse(0, -40, 12, 14, 0, 0, Math.PI * 2);
    ctx.fill(); ctx.stroke();
  }} else if (expr === 'worried') {{
    ctx.arc(0, -34, 12, Math.PI * 1.15, Math.PI * 1.85);
    ctx.stroke();
  }} else {{
    ctx.arc(0, -46, 13, Math.PI * 0.12, Math.PI * 0.88);
    ctx.stroke();
  }}

  // Sweat drop
  if (opts && opts.sweat) {{
    ctx.fillStyle = '#6ED2FF';
    ctx.strokeStyle = ink;
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.ellipse(48, -86, 8, 13, 0, 0, Math.PI * 2);
    ctx.fill(); ctx.stroke();
  }}

  ctx.restore();

  if (opts && opts.label) {{
    ctx.save();
    ctx.font = 'bold 16px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillStyle = '#FFFFFF';
    ctx.strokeStyle = '#181822';
    ctx.lineWidth = 4;
    ctx.strokeText(String(opts.label), safeX, safeY - 130 * s);
    ctx.fillText(String(opts.label), safeX, safeY - 130 * s);
    ctx.restore();
  }}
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
    ctx.globalAlpha = alpha * pulse * 0.55;
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.arc(baseX + dx, ((baseY + dy) + H) % (H - 180), (i % 4 === 0) ? 2.6 : 1.4, 0, Math.PI * 2);
    ctx.fill();
  }}
  ctx.restore();
}}

function drawClockCard(ctx, x, y, timeStr = '02:14', subText = '', alpha = 1.0) {{
  if (alpha <= 0.01) return;
  const cw = subText ? 156 : 118, ch = subText ? 66 : 48;
  ctx.save();
  ctx.globalAlpha *= clamp01(alpha);
  ctx.translate(clamp(x, cw / 2 + 24, W - cw / 2 - 24), clamp(y, 120, 910));
  ctx.fillStyle = 'rgba(15, 23, 42, 0.56)';
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.24)';
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.roundRect(-cw / 2, -ch / 2, cw, ch, 14);
  ctx.fill(); ctx.stroke();
  ctx.fillStyle = '#F8FAFC';
  ctx.font = '700 22px sans-serif';
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillText(String(timeStr).slice(0, 8), 0, subText ? -9 : 1);
  if (subText) {{
    ctx.fillStyle = ACCENT; ctx.font = '600 13px sans-serif';
    ctx.fillText(String(subText).slice(0, 16), 0, 16);
  }}
  ctx.restore();
}}

function drawMoon(ctx, x, y, radius = 48, alpha = 0.92) {{
  if (alpha <= 0.01) return;
  ctx.save(); ctx.globalAlpha *= alpha;
  drawSoftGlow(ctx, x, y, radius * 3.2, 'rgba(255, 240, 200, 0.25)');
  ctx.fillStyle = '#FFF7DF';
  ctx.beginPath(); ctx.arc(x, y, radius, 0, Math.PI * 2); ctx.fill();
  ctx.restore();
}}

function drawCloud(ctx, x, y, scale = 1, alpha = 0.75, color = '#FFFFFF') {{
  if (alpha <= 0.01) return;
  ctx.save(); ctx.translate(x, y); ctx.scale(scale, scale); ctx.globalAlpha *= alpha;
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
  g.addColorStop(0, topColor); g.addColorStop(1, bottomColor);
  ctx.fillStyle = g; ctx.fillRect(0, floorY, W, H - floorY);
  drawSoftGlow(ctx, glowX, floorY + 25, 220, glowColor);
}}

function drawStars(ctx, t, count = 42, alpha = 1.0) {{
  if (alpha <= 0.01) return;
  ctx.save();
  for (let i = 0; i < count; i++) {{
    const sx = ((i * 173) % (W - 40)) + 20;
    const sy = ((i * 97) % 520) + 25;
    const a = alpha * (0.20 + 0.54 * (0.5 + 0.5 * Math.sin(t * 1.15 + i * 1.7)));
    ctx.fillStyle = `rgba(255, 248, 225, ${{a}})`;
    ctx.beginPath(); ctx.arc(sx, sy, (i % 3 === 0) ? 2.2 : 1.3, 0, Math.PI * 2); ctx.fill();
  }}
  ctx.restore();
}}

function drawRain(ctx, t, intensity = 0.5, color = 'rgba(185, 215, 245, 0.38)') {{
  const k = clamp01(intensity);
  if (k <= 0.02) return;
  const count = Math.floor(k * 95), spd = 340 + k * 280;
  ctx.save(); ctx.strokeStyle = color; ctx.lineWidth = 1.5; ctx.lineCap = 'round';
  for (let i = 0; i < count; i++) {{
    const rx = ((i * 89 + t * 55) % (W + 140)) - 70;
    const ry = ((i * 127 + t * spd) % (H + 140)) - 70;
    ctx.beginPath(); ctx.moveTo(rx, ry); ctx.lineTo(rx - 12, ry + 30); ctx.stroke();
  }}
  ctx.restore();
}}

function drawEscalatingTag(ctx, x, y, text, bgColor = 'rgba(200, 62, 62, 0.92)', textColor = '#FFFFFF', showP = 1.0) {{
  const s = clamp01(showP);
  if (!text || s <= 0.01) return;
  ctx.save();
  ctx.font = 'bold 18px sans-serif';
  const tw = ctx.measureText(String(text)).width;
  const pw = tw + 26, ph = 34;
  ctx.translate(clamp(x, pw / 2 + 28, W - pw / 2 - 28), clamp(y, 180, 920));
  ctx.globalAlpha *= s;
  ctx.fillStyle = bgColor;
  ctx.beginPath(); ctx.roundRect(-pw / 2, -ph / 2, pw, ph, 10); ctx.fill();
  ctx.fillStyle = textColor; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillText(String(text), 0, 1);
  ctx.restore();
}}

function drawPopBubble(ctx, x, y, text, align = 'center', showP = 1.0) {{
  const s = clamp01(showP);
  if (!text || s <= 0.01) return;
  ctx.save();
  ctx.font = 'bold 20px sans-serif';
  const tw = ctx.measureText(String(text)).width;
  const pw = Math.min(340, tw + 30), ph = 44;
  const sx = clamp(x, pw / 2 + 24, W - pw / 2 - 24);
  const sy = clamp(y, 200, 880);
  ctx.translate(sx, sy); ctx.globalAlpha *= s;
  ctx.fillStyle = 'rgba(255,255,255,0.96)'; ctx.strokeStyle = '#181822'; ctx.lineWidth = 3;
  ctx.beginPath(); ctx.roundRect(-pw / 2, -ph, pw, ph, 14); ctx.fill(); ctx.stroke();
  ctx.fillStyle = '#181822'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillText(String(text), 0, -ph / 2 + 1);
  ctx.restore();
}}

function drawFloatingHearts(ctx, x, y, t, alpha = 1.0) {{
  if (alpha <= 0.01) return;
  ctx.save();
  for (let i = 0; i < 6; i++) {{
    const cycle = ((t * 0.45 + i * 0.17) % 1.0);
    ctx.save();
    ctx.translate(x + Math.sin(t * 2.0 + i * 1.9) * 32, y - cycle * 110);
    ctx.scale(0.65, 0.65); ctx.globalAlpha *= alpha * (1 - cycle);
    ctx.fillStyle = '#ff758f';
    ctx.beginPath();
    ctx.moveTo(0, 8); ctx.bezierCurveTo(-14, -4, -14, -16, 0, -6);
    ctx.bezierCurveTo(14, -16, 14, -4, 0, 8); ctx.fill();
    ctx.restore();
  }}
  ctx.restore();
}}

function drawStickFigure(ctx, x, y, scale = 1, pose = 'stand', color = '#F1F5F9', t = 0, label = '', facing = 1) {{
  // Fallback kompatibel stick-figure untuk mode bisu
  drawChibiFigure(ctx, x, y, scale, color, pose === 'tired' ? 'worried' : 'happy', {{ label, facing }}, t);
}}

// Kompilasi aman kode world_js buatan Gemini
let worldFn = null;
try {{
  worldFn = new Function(
    'ctx', 'W', 'H', 't', 'p', 'DURATION', 'ACCENT',
    'clamp01', 'clamp', 'lerp', 'easeInOut', 'rangeP', 'sceneAlpha',
    'drawStickFigure', 'drawChibiFigure', 'drawPerspectiveGround',
    'drawPopBubble', 'drawEscalatingTag', 'drawRoundedCard',
    'drawRain', 'drawStars', 'drawSoftGlow', 'drawFloatingHearts',
    'drawMoon', 'drawCloud', 'drawGroundFloor',
    'drawSkyGradient', 'drawLightBeam', 'drawFloatingDust', 'drawClockCard',
    WORLD_JS_CODE
  );
}} catch (e) {{
  worldFn = null;
  window.__lastWorldErr = String(e);
}}

// Subtitle pop-up 2-4 kata ala FB Reels (di atas area aman 35% bawah -> y=795)
function drawPopSubtitles(ctx, t) {{
  if (!SUBTITLES || SUBTITLES.length === 0) return;
  const active = SUBTITLES.find(s => t >= s.start && t < s.end);
  if (!active) return;
  const local = t - active.start;
  const pop = local < 0.12 ? lerp(0.92, 1.0, local / 0.12) : 1.0;

  ctx.save();
  ctx.translate(W / 2, 795);
  ctx.scale(pop, pop);
  ctx.font = '900 42px sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.lineJoin = 'round';
  ctx.strokeStyle = '#14141D';
  ctx.lineWidth = 11;
  ctx.strokeText(active.text, 0, 0);
  ctx.fillStyle = '#FFFFFF';
  ctx.fillText(active.text, 0, 0);
  ctx.restore();
}}

function drawTopBadge(ctx) {{
  if (!BADGE_ATAS) return;
  ctx.save();
  ctx.font = 'bold 20px sans-serif';
  const tw = ctx.measureText(BADGE_ATAS).width;
  ctx.fillStyle = 'rgba(20, 20, 30, 0.92)';
  ctx.beginPath();
  ctx.roundRect(36, 178, tw + 36, 42, 21);
  ctx.fill();
  ctx.fillStyle = '#FFE05A';
  ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
  ctx.fillText(BADGE_ATAS, 54, 199);
  ctx.restore();
}}

function drawTopCaptions(ctx, p) {{
  if (p < 0.88) return;
  const endP = rangeP(p, 0.88, 0.92);
  const fadeOut = 1.0 - rangeP(p, 0.985, 1.0);
  const alpha = endP * fadeOut;

  ctx.save();
  ctx.globalAlpha = alpha * 0.62;
  ctx.fillStyle = '#05080f';
  ctx.fillRect(0, 0, W, H);
  ctx.restore();

  if (PESAN_AKHIR) {{
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.font = 'bold 42px sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    const words = PESAN_AKHIR.split(' ');
    const lines = []; let cur = '';
    for (const w of words) {{
      const test = cur ? cur + ' ' + w : w;
      if (cur && ctx.measureText(test).width > W - 120) {{ lines.push(cur); cur = w; }}
      else cur = test;
    }}
    if (cur) lines.push(cur);
    let y0 = H / 2 - (lines.length - 1) * 28;
    lines.forEach(line => {{
      ctx.strokeStyle = '#000'; ctx.lineWidth = 8;
      ctx.strokeText(line, W / 2, y0);
      ctx.fillStyle = '#F8FAFC';
      ctx.fillText(line, W / 2, y0);
      y0 += 56;
    }});
    ctx.restore();
  }}

  if (CTA_BAWAH && p > 0.91) {{
    ctx.save();
    ctx.globalAlpha = rangeP(p, 0.91, 0.94) * fadeOut;
    ctx.font = 'bold 26px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillStyle = ACCENT;
    ctx.fillText(CTA_BAWAH, W / 2, 910);
    ctx.restore();
  }}
}}

window.renderFrame = function(t) {{
  const p = clamp01(t / DURATION);
  ctx.setTransform(OUTPUT_SCALE, 0, 0, OUTPUT_SCALE, 0, 0);
  ctx.imageSmoothingEnabled = true;
  ctx.imageSmoothingQuality = 'high';
  ctx.clearRect(0, 0, W, H);

  // Subtle breathing camera zoom (anti-statis)
  const cameraZoom = 1.02 + (0.5 + 0.5 * Math.sin(t * 0.25)) * 0.025;
  ctx.save();
  ctx.translate(W / 2 + Math.sin(t * 0.19) * 5, H / 2 + Math.cos(t * 0.14) * 3);
  ctx.scale(cameraZoom, cameraZoom);
  ctx.translate(-W / 2, -H / 2);

  if (worldFn) {{
    try {{
      worldFn(
        ctx, W, H, t, p, DURATION, ACCENT,
        clamp01, clamp, lerp, easeInOut, rangeP, sceneAlpha,
        drawStickFigure, drawChibiFigure, drawPerspectiveGround,
        drawPopBubble, drawEscalatingTag, drawRoundedCard,
        drawRain, drawStars, drawSoftGlow, drawFloatingHearts,
        drawMoon, drawCloud, drawGroundFloor,
        drawSkyGradient, drawLightBeam, drawFloatingDust, drawClockCard
      );
    }} catch (e) {{
      window.__lastWorldErr = String(e && e.stack ? e.stack : e);
    }}
  }}
  ctx.restore();

  drawTopBadge(ctx);
  if (MODE_ANIMASI === 'story_chibi') {{
    drawPopSubtitles(ctx, t);
  }}
  drawTopCaptions(ctx, p);

  // Progress bar di bagian bawah
  ctx.fillStyle = 'rgba(20,20,30,0.65)';
  ctx.fillRect(42, H - 54, W - 84, 8);
  ctx.fillStyle = ACCENT;
  ctx.fillRect(42, H - 54, (W - 84) * p, 8);
}};

window.renderFrame(0);
</script>
</body>
</html>"""

    with open("scene_dinamis.html", "w", encoding="utf-8") as f:
        f.write(html)
    log(f"[Studio Visual] HTML ({OUT_W}x{OUT_H}, mode={MODE_ANIMASI}) siap dirender.")


# ==============================================================================
# 5. RENDERER PLAYWRIGHT -> FFMPEG (1080x1920 @ 30fps, STRICT ERROR CHECK)
# ==============================================================================
async def render_video(storyboard, durasi, subtitles, audio_wav, memori_belajar, out_mp4="output_reels.mp4"):
    build_html(storyboard, durasi, subtitles)
    total_frames = int(math.ceil(durasi * FPS))
    html_path = "file://" + os.path.abspath("scene_dinamis.html")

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
                catat_kesalahan_belajar(memori_belajar, probe_err)
                raise RuntimeError(f"Render ditolak pada pre-flight probe: {probe_err}")

            ffmpeg_cmd = [
                "ffmpeg", "-y",
                "-f", "image2pipe", "-vcodec", "png",
                "-framerate", str(FPS), "-i", "-",
                "-i", audio_wav,
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "libx264", "-preset", os.environ.get("RENDER_PRESET", "medium"),
                "-crf", os.environ.get("RENDER_CRF", "18"),
                "-profile:v", "high", "-level:v", "4.1",
                "-pix_fmt", "yuv420p", "-r", str(FPS),
                "-c:a", "aac", "-b:a", "192k",
                "-af", "aresample=async=1:first_pts=0",
                "-movflags", "+faststart", "-shortest", out_mp4
            ]
            with open("ffmpeg_render.log", "w", encoding="utf-8") as ffmpeg_log:
                proc = subprocess.Popen(
                    ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=ffmpeg_log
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

            if world_err:
                if os.path.exists(out_mp4):
                    os.remove(out_mp4)
                catat_kesalahan_belajar(memori_belajar, world_err)
                raise RuntimeError(f"Render ditolak karena error JS: {world_err}")

            if proc.returncode != 0:
                if os.path.exists(out_mp4):
                    os.remove(out_mp4)
                raise RuntimeError(f"FFmpeg gagal dengan kode {proc.returncode}")

            log(f"[Render Studio] Selesai! {out_mp4} ({durasi:.1f} dtk @ {OUT_W}x{OUT_H})")
        finally:
            await browser.close()


# ==============================================================================
# 6. UPLOAD OTOMATIS KE FACEBOOK REELS (GRAPH API v25.0)
# ==============================================================================
def upload_facebook_reels(video_path, caption):
    if DRY_RUN:
        log("[DRY_RUN] Mode uji aktif — video TIDAK diunggah ke Facebook.")
        return None
    if not FB_PAGE_ID or not FB_ACCESS_TOKEN:
        log("[Admin FB] FB_PAGE_ID atau FB_ACCESS_TOKEN kosong.")
        return None

    file_size = os.path.getsize(video_path)
    with open(video_path, "rb") as vf:
        video_bytes = vf.read()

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
        "posted_slots": [], "used_titles": [], "recent_topics": [], "recent_metaphors": [], "logs": []
    })
    memori_belajar = evaluasi_dan_belajar(muat_memori_belajar(), now_wib)

    if slot_id in history["posted_slots"] and not force_run and not DRY_RUN:
        log(f"[Info] Slot {slot_id} ({label_jam}) sudah tayang hari ini. Melewati.")
        return

    log(f"=== STUDIO CERITA MOTIVASI (Lv.{memori_belajar.get('level_studio', 1)} | mode={MODE_ANIMASI}): {slot_id} ===")

    storyboard, durasi = riset_dan_rancang_dunia(slot_tema, history, memori_belajar)
    vo_path, vo_dur = await buat_voice_over(storyboard.get("naskah_vo", ""), "vo.mp3")
    if vo_dur > 5.0:
        durasi = min(TARGET_DURATION, vo_dur + 1.2)
    subtitles = pecah_subtitle_pop(storyboard.get("naskah_vo", ""), durasi) if MODE_ANIMASI == "story_chibi" else []

    buat_audio_akhir(durasi, vo_path=vo_path, out_wav="audio_mix.wav")
    await render_video(storyboard, durasi, subtitles, "audio_mix.wav", memori_belajar, "output_reels.mp4")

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
            "mode": MODE_ANIMASI,
            "judul": storyboard["judul"],
            "durasi_detik": round(durasi, 1),
            "video_id": video_id
        })
        save_json(HISTORY_FILE, history)

    save_json(STATUS_FILE, {
        "last_run_wib": now_wib.strftime("%Y-%m-%d %H:%M:%S WIB"),
        "last_slot": slot_id,
        "last_title": storyboard["judul"],
        "mode": MODE_ANIMASI,
        "durasi_detik": round(durasi, 1),
        "status": "SUCCESS_PUBLISHED" if video_id else "RENDERED_NOT_PUBLISHED"
    })


if __name__ == "__main__":
    asyncio.run(main())
