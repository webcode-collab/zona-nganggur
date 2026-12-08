import os
import re
import ast
import sys
import json
import time
import random
import shutil
import asyncio
import subprocess
from datetime import datetime, timezone, timedelta
import requests
import edge_tts
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google.auth.exceptions import RefreshError
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

try:
    import imageio_ffmpeg
except ImportError:
    imageio_ffmpeg = None

WIB = timezone(timedelta(hours=7))
CHANNEL_NAME = "Yak Bayak"
STATUS_FILE = "status_kids.json"
QUEUE_FILE = "antrean_kids.json"
HISTORY_FILE = "riwayat_kids.json"

STORYBOARD_DIR = os.path.join("studio_3d", "storyboards")
GENERATED_JOBS_DIR = os.path.join("studio_3d", "generated_jobs")
OUTPUT_DIR = os.path.join("studio_3d", "output")

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
YOUTUBE_TOKEN_KIDS_JSON = os.environ.get("YOUTUBE_TOKEN_KIDS_JSON", "").strip()
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

YOUTUBE_SCOPES = ["https://www.googleapis.com/auth/youtube"]

GEMINI_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash-lite"
]

MADE_FOR_KIDS = False

TARGET_SHORTS_HARIAN = 2
TARGET_LONG_HARIAN = 1
MAX_BALAS_KOMENTAR_PER_RUN = 20

VISUAL_STYLE_SPECS = {
    "Minimalist": "Off-white/cream paper (#F8F6F0) background, ultra-clean thin #111111 vector strokes, subtle monochrome pendulums/orbits, and warm amber/yellow (#FACC15) accent highlights on key moments.",
    "Kinetic Typography": "High-contrast dark (#0B0F19) and electric yellow (#FACC15) editorial canvas where giant bold stacked typography animates with bouncy scale/slide physics alongside scrolling bottom ticker bands.",
    "Swiss / Editorial": "International Typographic Style poster layout on #F4F4F2 with crisp black & crimson (#E11D48) structural grid lines, top index header 'FIG. 0X | YAK BAYAK', and asymmetrical modernist geometry.",
    "Infographic / Dataviz": "Dark slate (#0F172A) analytical dashboard with glowing cyan (#38BDF8) & emerald (#22C55E) animated line curves, bar gauges, radar rings, percentage counters, and dashed measurement axes.",
    "Flat Design": "Clean vibrant vector illustration without outlines, using a cohesive coral, sky-blue, mint, and navy palette with smooth multi-layer parallax geometric landscapes and crisp vector icons.",
    "Corporate": "Modern executive presentation deck (#FFFFFF + #1E3A8A + #2563EB) featuring clean rounded KPI cards, rising growth arrows, structured milestone badges, and polished business motion graphics.",
    "2D Character": "Expressive 2D vector character animation with bold #111111 outlines, animated head tilt, blinking eyes, gesturing arms, and dynamic floating thought/metaphor icons around the character.",
    "Typography Kinetic Collage": "Dynamic mixed-media collage where tilted colored paper/sticker blocks (#FDE047, #FB7185, #38BDF8, #111111) slap onto the canvas around central vector symbols with bold cut-out words.",
    "UI/UX": "Sleek modern mobile/web app interface mockup with top status bar, animated toggles, progress sliders, floating notification toast cards, and smooth cursor click ripples.",
    "Memphis / Geometric": "Bold 80s/90s Memphis design with floating squiggles, zig-zags, polka dots, striped circles, and primary color geometric triangles/blocks (#FF3B30, #FFCC00, #007AFF, #111111)."
}

POLA_SPAM = re.compile(
    r"(slot|gacor|maxwin|zeus|scatter|togel|judi|depo|withdraw|situs\s*resmi|link\s*bio|crypto\s*signals|whatsapp\s*me|telegram\s*me|free\s*money|sugar\s*daddy)",
    re.IGNORECASE
)


def waktu_wib():
    return datetime.now(WIB)


def str_wib():
    return waktu_wib().strftime("%Y-%m-%d %H:%M:%S WIB")


def jam_wib_str():
    return waktu_wib().strftime("%H:%M:%S WIB")


def kirim_telegram(pesan):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": pesan, "parse_mode": "HTML"}, timeout=15)
    except Exception as e:
        print(f"[Telegram Error] {e}")


def muat_json(path, default_val):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default_val


def simpan_json(path, data):
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def tambah_log(state, pesan):
    entri = f"[{jam_wib_str()}] {pesan}"
    print(entri)
    logs = state.get("logs", [])
    logs.insert(0, entri)
    state["logs"] = logs[:35]


def update_crew(state, member_id, status, bubble):
    if "crew" not in state:
        state["crew"] = {}
    if member_id in state["crew"]:
        state["crew"][member_id]["status"] = status
        state["crew"][member_id]["bubble"] = bubble


def get_ffmpeg_exe():
    found = shutil.which("ffmpeg")
    if found:
        return found
    if imageio_ffmpeg is not None:
        return imageio_ffmpeg.get_ffmpeg_exe()
    return "ffmpeg"


def get_audio_duration_sec(filepath):
    ffprobe_bin = shutil.which("ffprobe")
    if ffprobe_bin:
        try:
            out = subprocess.check_output([
                ffprobe_bin, "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", filepath
            ], text=True, timeout=30).strip()
            val = float(out)
            if val > 1.0:
                return val
        except Exception:
            pass
    return 90.0


def get_youtube_service():
    if not YOUTUBE_TOKEN_KIDS_JSON:
        raise RuntimeError("Secret YOUTUBE_TOKEN_KIDS_JSON belum diatur di GitHub Secrets!")
    info = json.loads(YOUTUBE_TOKEN_KIDS_JSON)
    creds = Credentials.from_authorized_user_info(info, scopes=YOUTUBE_SCOPES)
    if creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
        except RefreshError as e:
            raise RuntimeError(
                "Refresh token YOUTUBE_TOKEN_KIDS_JSON kedaluwarsa atau dicabut. "
                "Buat ulang token dengan scope https://www.googleapis.com/auth/youtube lalu perbarui GitHub Secret."
            ) from e
    return build("youtube", "v3", credentials=creds)


def _request_gemini(payload, timeout_sec=120):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY belum diatur!")
    last_err = ""
    for model_name in GEMINI_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={GEMINI_API_KEY}"
        try:
            res = requests.post(url, json=payload, timeout=timeout_sec)
            if res.ok:
                data = res.json()
                return data["candidates"][0]["content"]["parts"][0]["text"].strip()
            last_err = f"[{model_name}] HTTP {res.status_code}: {res.text[:220]}"
        except Exception as e:
            last_err = f"[{model_name}] {e}"
    raise RuntimeError(last_err)


def panggil_gemini_json(prompt_teks, timeout_sec=90):
    payload = {
        "contents": [{"parts": [{"text": prompt_teks}]}],
        "generationConfig": {
            "temperature": 0.95,
            "responseMimeType": "application/json",
            "maxOutputTokens": 16384
        }
    }
    raw = _request_gemini(payload, timeout_sec=timeout_sec)
    raw = re.sub(r"^```json|```$", "", raw, flags=re.MULTILINE).strip()
    return json.loads(raw)


def panggil_gemini_code(prompt_teks, timeout_sec=150):
    payload = {
        "contents": [{"parts": [{"text": prompt_teks}]}],
        "generationConfig": {
            "temperature": 0.65,
            "maxOutputTokens": 32768
        }
    }
    raw = _request_gemini(payload, timeout_sec=timeout_sec)
    raw = re.sub(r"^```python|^```py|^```|```$", "", raw, flags=re.MULTILINE).strip()
    return raw


def panggil_gemini_text(prompt_teks, timeout_sec=30):
    payload = {
        "contents": [{"parts": [{"text": prompt_teks}]}],
        "generationConfig": {"temperature": 0.7}
    }
    return _request_gemini(payload, timeout_sec=timeout_sec)


def pilih_gaya_episode_berikutnya(riwayat_gaya):
    semua_gaya = list(VISUAL_STYLE_SPECS.keys())
    gaya_terakhir = set(riwayat_gaya[-6:]) if riwayat_gaya else set()
    kandidat = [g for g in semua_gaya if g not in gaya_terakhir]
    if not kandidat:
        kandidat = [g for g in semua_gaya if not riwayat_gaya or g != riwayat_gaya[-1]]
    return random.choice(kandidat)


def perintahkan_nana_buat_konsep(mode_shorts, riwayat_topik, riwayat_gaya, state):
    gaya_terpilih = pilih_gaya_episode_berikutnya(riwayat_gaya)
    deskripsi_gaya = VISUAL_STYLE_SPECS[gaya_terpilih]

    label_mode = "Shorts 90s (9:16)" if mode_shorts else "YouTube Long 3.5m (16:9)"
    update_crew(state, "nana", "Working", f"Meriset konsep [{gaya_terpilih}] ({label_mode})...")

    jumlah_segmen = 18 if mode_shorts else 36
    seed_acak = f"Session {waktu_wib().strftime('%Y-%m-%d %H:%M:%S')} | Seed #{random.randint(10000, 99999)}"

    prompt = f"""
You are the creative director for the American psychology, human behavior & self-mastery YouTube channel "{CHANNEL_NAME}".
Invent a COMPLETELY FRESH, deeply intriguing topic and write a fast-paced voiceover script where the scene changes EVERY ~5 SECONDS, using ONE UNIFIED VISUAL STYLE across the entire video!

ASSIGNED EPISODE VISUAL STYLE: "{gaya_terpilih}"
Style Art Direction: {deskripsi_gaya}

Randomizer seed (use this to explore a brand-new angle): {seed_acak}
STRICT RULE: NEVER repeat or closely resemble ANY of these past topics:
{json.dumps(list(riwayat_topik)[-40:])}

Explore diverse angles across episodes (cognitive biases, social psychology, neuroscience of focus, stoic discipline, hidden habits, emotional resilience, paradoxes of modern life, memory, solitude, decision-making).

Requirements:
- Format: {"YouTube Shorts (90 seconds, 18 scenes)" if mode_shorts else "YouTube Long-Form (3 minutes, 36 scenes)"}
- Exact number of segments: {jumlah_segmen}
- Each segment "text" MUST be 11 to 14 words in natural, compelling US English (~4.5 to 5 seconds when spoken).
- Every segment's "scene_direction" MUST design a unique visual metaphor/composition specifically tailored to the "{gaya_terpilih}" style so the whole episode feels like a cohesive studio production!

Return ONLY a valid JSON object with these keys:
{{
  "topic": "Fresh specific topic title",
  "episode_style": "{gaya_terpilih}",
  "visual_theme": "{gaya_terpilih} — {deskripsi_gaya}",
  "youtube_title": "High-CTR US English title (max 80 chars, add #Shorts ONLY if Shorts)",
  "youtube_description": "2 engaging paragraphs in US English for {CHANNEL_NAME} + relevant hashtags",
  "tags": ["yakbayak", "psychology", "selfimprovement", "mindset", "humanbehavior"],
  "segments": [
    {{
      "text": "11-14 words spoken narration...",
      "headline": "3-6 word bold kinetic caption",
      "tag": "2-WORD BADGE",
      "scene_direction": "Concise 15-word visual composition tailored to {gaya_terpilih} style"
    }}
  ]
}}
"""
    data_naskah = None
    for coba in range(1, 4):
        try:
            data_naskah = panggil_gemini_json(prompt, timeout_sec=90)
            if data_naskah and len(data_naskah.get("segments", [])) >= 12:
                break
        except Exception as e:
            tambah_log(state, f"Nana mengulang penyusunan konsep ({coba}/3): {e}")
            time.sleep(3)

    if not data_naskah or not data_naskah.get("segments"):
        raise RuntimeError("Nana gagal membuat konsep baru dari Gemini.")

    data_naskah["episode_style"] = gaya_terpilih
    data_naskah["visual_theme"] = f"{gaya_terpilih} — {deskripsi_gaya}"

    if mode_shorts and "#shorts" not in data_naskah["youtube_title"].lower():
        data_naskah["youtube_title"] = (data_naskah["youtube_title"][:76] + " #Shorts").strip()

    state["watchlist"] = [{
        "title": data_naskah["youtube_title"],
        "url": "https://www.youtube.com/results?search_query=" + requests.utils.quote(f"{CHANNEL_NAME} {data_naskah['topic']}"),
        "engagement_score": random.randint(150000, 650000),
        "dub_type": f"Style: {gaya_terpilih} • {len(data_naskah['segments'])} Scenes"
    }]

    os.makedirs(STORYBOARD_DIR, exist_ok=True)
    safe_stem = re.sub(r"[^a-zA-Z0-9_-]", "_", data_naskah["topic"][:35]).strip("_") or "yakbayak_ep"
    simpan_json(os.path.join(STORYBOARD_DIR, f"{safe_stem}_{'shorts' if mode_shorts else 'long'}.json"), data_naskah)

    update_crew(state, "nana", "Standby", f"Konsep '{data_naskah['topic'][:24]}...' [{gaya_terpilih}] siap!")
    tambah_log(state, f"Nana menyerahkan konsep '{data_naskah['youtube_title']}' (Gaya: {gaya_terpilih}, {len(data_naskah['segments'])} adegan) ke Bimo.")
    return data_naskah


async def _buat_audio_dan_timeline(segments, audio_path):
    full_text = " ".join([s["text"] for s in segments])
    voice = random.choice(["en-US-AndrewMultilingualNeural", "en-US-BrianMultilingualNeural"])
    communicate = edge_tts.Communicate(full_text, voice=voice, rate="-5%", pitch="-2Hz")
    await communicate.save(audio_path)

    total_dur = get_audio_duration_sec(audio_path)
    total_chars = max(1, sum(len(s["text"]) for s in segments))
    timeline = []
    cursor = 0.0
    for idx, s in enumerate(segments):
        dur = (len(s["text"]) / total_chars) * total_dur
        timeline.append({
            "index": idx,
            "start": round(cursor, 3),
            "end": round(cursor + dur, 3),
            "headline": s.get("headline", ""),
            "tag": s.get("tag", "INSIGHT"),
            "scene_direction": s.get("scene_direction", "")
        })
        cursor += dur
    return total_dur, timeline


def perintahkan_bimo_kerjakan_semua(data_naskah, mode_shorts, state):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(GENERATED_JOBS_DIR, exist_ok=True)

    gaya_episode = data_naskah.get("episode_style", "Infographic / Dataviz")
    spesifikasi_gaya = VISUAL_STYLE_SPECS.get(gaya_episode, VISUAL_STYLE_SPECS["Infographic / Dataviz"])

    width = 1080 if mode_shorts else 1920
    height = 1920 if mode_shorts else 1080
    fps = 18 if mode_shorts else 15

    ts = waktu_wib().strftime("%Y%m%d_%H%M%S")
    tag = "shorts" if mode_shorts else "long"
    temp_audio = os.path.abspath(f"temp_audio_{tag}_{ts}.mp3")
    temp_timeline = os.path.abspath(f"temp_timeline_{tag}_{ts}.json")
    bimo_script_path = os.path.abspath(os.path.join(GENERATED_JOBS_DIR, f"bimo_job_{tag}_{ts}.py"))
    out_mp4 = os.path.abspath(os.path.join(OUTPUT_DIR, f"yak_bayak_{tag}_{ts}.mp4"))
    ffmpeg_bin = get_ffmpeg_exe()

    update_crew(state, "bimo", "Working", f"Membuat narasi & timeline [{gaya_episode}]...")
    total_dur, timeline = asyncio.run(_buat_audio_dan_timeline(data_naskah["segments"], temp_audio))
    simpan_json(temp_timeline, timeline)

    catatan_error = ""
    sukses = False

    for percobaan in range(1, 4):
        update_crew(state, "bimo", "Working", f"Bimo coding style '{gaya_episode}' ({percobaan}/3)...")

        bagian_fix = ""
        if catatan_error:
            bagian_fix = f"""
YOUR PREVIOUS SCRIPT FAILED WITH THIS ERROR:
{catatan_error}
Fix the bug completely and keep the script compact (~360-440 lines total)!
"""

        perintah_ke_bimo = f"""
You are BIMO, an autonomous creative coder and 2D motion-graphics director for "{CHANNEL_NAME}".
Write a COMPLETE, COMPACT (~360 to 440 lines total, NEVER exceeding 500 lines), standalone Python 3 script that renders a cohesive 2D animated video ({len(timeline)} scenes, cutting every ~5 seconds) strictly in ONE UNIFIED MOTION-GRAPHICS STYLE: "{gaya_episode}".

HARDCODE THESE EXACT CONSTANTS IN PYTHON:
- TIMELINE_PATH = {json.dumps(temp_timeline)}
- AUDIO_PATH = {json.dumps(temp_audio)}
- OUTPUT_MP4 = {json.dumps(out_mp4)}
- FFMPEG_BIN = {json.dumps(ffmpeg_bin)}
- WIDTH = {width}
- HEIGHT = {height}
- FPS = {fps}
- TOTAL_DUR = {total_dur:.3f}

EPISODE BRIEF:
- Topic: {json.dumps(data_naskah.get("topic", ""))}
- MANDATORY UNIFIED STYLE FOR ALL SCENES: "{gaya_episode}"
- Style Visual Blueprint: {json.dumps(spesifikasi_gaya)}
- Segments ({len(timeline)} scenes, read full list at runtime from `TIMELINE_PATH`—do NOT duplicate the JSON inside your Python code!):
{json.dumps(timeline[:4], indent=2)}
... (remaining {max(0, len(timeline) - 4)} segments are inside `TIMELINE_PATH`—load `TIMELINE_PATH` in Python and inject `json.dumps(timeline)` into the HTML!)
{bagian_fix}

VISUAL & FAST-RENDER ARCHITECTURE (CRITICAL FOR SPEED < 90 SECONDS):
1. Load `TIMELINE_PATH` at runtime, generate `stage.html` with HTML5 Canvas 2D + CSS, launch Chromium via `playwright.async_api.async_playwright` with `args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]` and `viewport={{"width": WIDTH, "height": HEIGHT}}, device_scale_factor=1`.
2. FAST JPEG PIPE TO FFMPEG (NEVER use PNG screenshots because PNG is 8x slower!):
   - Start FFmpeg with:
     `[FFMPEG_BIN, "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(FPS), "-i", "-", "-i", AUDIO_PATH, "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.02:d={{TOTAL_DUR+1:.2f}}", "-filter_complex", "[2:a]lowpass=f=360,volume=0.35[amb];[1:a][amb]amix=inputs=2:duration=first[aout]", "-map", "0:v", "-map", "[aout]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-crf", "22", "-c:a", "aac", "-b:a", "160k", "-shortest", OUTPUT_MP4]`
   - In the frame loop (`for i in range(int(TOTAL_DUR * FPS)):`), call `await page.evaluate(f"window.renderAtTime({{i / FPS:.4f}})")` and capture `await page.screenshot(type="jpeg", quality=88, animations="disabled")` directly into `proc.stdin.write(...)`.
3. UNIFIED "{gaya_episode}" ART DIRECTION ACROSS EVERY 5-SECOND SCENE:
   - Keep the exact color palette, typography, grid/UI framing, and visual grammar of "{gaya_episode}" consistent throughout the ENTIRE video from start to finish!
   - Vary the animated visual metaphor, charts/cards/figures, and camera motion on every `seg.index` (~5 seconds per cut) so each scene illustrates its specific `seg.scene_direction` while staying unmistakably "{gaya_episode}".
   - Top segmented story progress bar (1 bar per segment), subtle "{CHANNEL_NAME} • {gaya_episode.upper()}" badge, and high-contrast readable kinetic caption (`seg.headline`) inside the safe zone (`{"bottom: 290px" if mode_shorts else "bottom: 110px"}`).
4. ZERO SYNTAX ERROR RULES:
   - NEVER embed the timeline JSON manually in Python; always read `TIMELINE_PATH` at runtime.
   - NEVER use Python f-strings (`f'''...'''` or `f\"\"\"...\"\"\"`) for HTML/CSS/JS; use plain `'''...'''` + `.replace(...)`.
   - Ensure every triple-quoted string `'''` is closed and output ONLY raw executable Python code (no markdown fences).
"""
        kode_bimo = panggil_gemini_code(perintah_ke_bimo, timeout_sec=150)
        if not kode_bimo or len(kode_bimo) < 500:
            catatan_error = "Generated code was empty or too short."
            continue

        with open(bimo_script_path, "w", encoding="utf-8") as f:
            f.write(kode_bimo)

        try:
            ast.parse(kode_bimo)
        except SyntaxError as syn_err:
            catatan_error = f"SyntaxError at line {syn_err.lineno}: {syn_err.msg}. Keep the script modular (~360-440 lines) and close all triple quotes!"
            tambah_log(state, f"Percobaan Bimo {percobaan}/3 gagal validasi sintaks ({syn_err.msg}), meminta Bimo menulis ulang...")
            continue

        tambah_log(state, f"Bimo menulis kodingan '{os.path.basename(bimo_script_path)}' [Gaya: {gaya_episode}] ({len(kode_bimo.splitlines())} baris) & mulai merender...")
        update_crew(state, "bimo", "Working", f"Bimo merender gaya '{gaya_episode}' ({len(timeline)} adegan)...")

        hasil = subprocess.run(
            [sys.executable, bimo_script_path],
            capture_output=True,
            text=True,
            timeout=900
        )

        if hasil.returncode == 0 and os.path.exists(out_mp4) and os.path.getsize(out_mp4) > 35000:
            sukses = True
            tambah_log(state, f"BERHASIL! Bimo selesai merender video [{gaya_episode}] {total_dur:.1f}s ({len(timeline)} adegan).")
            break
        else:
            catatan_error = (hasil.stderr or hasil.stdout or "Unknown execution error")[-1500:]
            tambah_log(state, f"Percobaan Bimo {percobaan}/3 menemui error, memerintahkan Bimo memperbaiki kodenya...")
            if os.path.exists(out_mp4):
                try:
                    os.remove(out_mp4)
                except Exception:
                    pass

    for tmp in (temp_audio, temp_timeline):
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except Exception:
                pass

    if not sukses:
        raise RuntimeError(f"Bimo gagal menyelesaikan render setelah 3 kali perbaikan kode. Error terakhir: {catatan_error[:300]}")

    update_crew(state, "bimo", "Standby", f"Video [{gaya_episode}] siap upload!")
    return out_mp4


def dina_upload_youtube_us(youtube, file_path, data_naskah, state):
    update_crew(state, "dina", "Working", f"Mengunggah video ke {CHANNEL_NAME}...")
    body = {
        "snippet": {
            "title": data_naskah["youtube_title"][:95],
            "description": data_naskah["youtube_description"],
            "tags": data_naskah.get("tags", ["yakbayak", "psychology", "selfimprovement", "mindset"]),
            "categoryId": "27",
            "defaultLanguage": "en-US",
            "defaultAudioLanguage": "en-US"
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": MADE_FOR_KIDS
        }
    }
    media = MediaFileUpload(file_path, chunksize=1024 * 1024 * 8, resumable=True, mimetype="video/mp4")
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        _, response = req.next_chunk()

    vid_id = response["id"]
    yt_url = f"https://www.youtube.com/watch?v={vid_id}"
    state["latest_seo"] = {
        "youtube_title": data_naskah["youtube_title"],
        "youtube_url": yt_url
    }
    update_crew(state, "dina", "Standby", f"Publikasi {CHANNEL_NAME} sukses!")
    return vid_id, yt_url


def _ambil_thread_komentar(youtube, channel_id, uploaded_ids):
    threads_map = {}

    def _kumpulkan(kwargs):
        try:
            page_token = None
            halaman = 0
            while halaman < 3:
                params = dict(kwargs)
                if page_token:
                    params["pageToken"] = page_token
                res = youtube.commentThreads().list(**params).execute()
                for item in res.get("items", []):
                    tid = item.get("id")
                    if tid and tid not in threads_map:
                        threads_map[tid] = item
                page_token = res.get("nextPageToken")
                halaman += 1
                if not page_token:
                    break
        except Exception as e:
            print(f"[Scan Komentar] {e}")

    _kumpulkan({
        "part": "snippet,replies",
        "allThreadsRelatedToChannelId": channel_id,
        "maxResults": 50,
        "order": "time"
    })

    for vid_id in list(uploaded_ids)[-15:]:
        _kumpulkan({
            "part": "snippet,replies",
            "videoId": vid_id,
            "maxResults": 50,
            "order": "time"
        })

    return list(threads_map.values())


def moderasi_dan_balas_komentar(youtube, state, uploaded_ids=None):
    update_crew(state, "indah", "Working", f"Memantau komentar baru {CHANNEL_NAME} 24 jam...")
    try:
        ch_res = youtube.channels().list(part="id", mine=True).execute()
        items = ch_res.get("items", [])
        if not items:
            tambah_log(state, f"Indah ({CHANNEL_NAME}): Channel tidak ditemukan saat memindai komentar.")
            return
        channel_id = items[0]["id"]

        all_threads = _ambil_thread_komentar(youtube, channel_id, uploaded_ids or set())

        spam_terhapus = 0
        komentar_dibalas = 0
        gagal_balas = 0

        for item in all_threads:
            top = item["snippet"]["topLevelComment"]
            comment_id = top["id"]
            c_snip = top["snippet"]
            author_channel = c_snip.get("authorChannelId", {}).get("value", "")
            teks_asli = c_snip.get("textOriginal", "")

            if author_channel == channel_id:
                continue

            if POLA_SPAM.search(teks_asli):
                try:
                    youtube.comments().setModerationStatus(
                        id=comment_id,
                        moderationStatus="rejected"
                    ).execute()
                    spam_terhapus += 1
                    continue
                except Exception as e:
                    print(f"[Gagal hapus spam] {e}")

            sudah_dibalas = any(
                rep["snippet"].get("authorChannelId", {}).get("value", "") == channel_id
                for rep in item.get("replies", {}).get("comments", [])
            )

            if not sudah_dibalas and komentar_dibalas < MAX_BALAS_KOMENTAR_PER_RUN:
                prompt = (
                    f"You are the thoughtful community manager for the American psychology YouTube channel '{CHANNEL_NAME}'. "
                    "Reply to this viewer's comment in warm, natural US English (max 20 words, no hashtags, no links):\n"
                    f"Viewer comment: \"{teks_asli}\""
                )
                try:
                    balasan = panggil_gemini_text(prompt, timeout_sec=25)
                except Exception:
                    balasan = ""
                if not balasan:
                    balasan = "Thank you for sharing this perspective. Small moments of awareness change everything."
                try:
                    youtube.comments().insert(
                        part="snippet",
                        body={
                            "snippet": {
                                "parentId": comment_id,
                                "textOriginal": balasan[:220]
                            }
                        }
                    ).execute()
                    komentar_dibalas += 1
                    time.sleep(random.uniform(1.5, 3.5))
                except Exception as e:
                    gagal_balas += 1
                    print(f"[Gagal balas komen {comment_id}] {e}")

        state["deleted_judol_count"] = state.get("deleted_judol_count", 0) + spam_terhapus
        state["replied_comments_count"] = state.get("replied_comments_count", 0) + komentar_dibalas
        if spam_terhapus > 0 or komentar_dibalas > 0 or gagal_balas > 0:
            tambah_log(
                state,
                f"Indah ({CHANNEL_NAME}): Hapus {spam_terhapus} spam, balas {komentar_dibalas} komentar"
                + (f" (gagal: {gagal_balas})" if gagal_balas else "")
            )
            update_crew(state, "indah", "Working", f"Sapu {spam_terhapus} spam • Balas {komentar_dibalas} komen")
        else:
            update_crew(state, "indah", "Working", f"Siaga 24 jam • Semua komentar {CHANNEL_NAME} terpantau")
    except Exception as e:
        tambah_log(state, f"[Moderasi Lt.2 Error] {e}")


def main():
    hari_ini = waktu_wib().strftime("%Y-%m-%d")

    state = muat_json(STATUS_FILE, {})
    if not isinstance(state, dict):
        state = {}

    default_crew = {
        "nana": {"name": "Nana", "role": f"{CHANNEL_NAME} Creative Lead", "division": "Riset Topik Unik & Tema Gaya Visual", "status": "Standby", "bubble": "Siap meriset ide segar"},
        "bimo": {"name": "Bimo", "role": "Autonomous Creative Coder", "division": "Coding Gaya Animasi Episode & Render", "status": "Standby", "bubble": "Menunggu perintah untuk mulai coding"},
        "dina": {"name": "Dina", "role": f"{CHANNEL_NAME} Publisher", "division": "SEO Bahasa Inggris & Publikasi", "status": "Standby", "bubble": f"Siap upload ke {CHANNEL_NAME}"},
        "indah": {"name": "Indah", "role": "24H Community & Anti-Spam", "division": "Pantau Komentar 24 Jam, Hapus Spam & Balas Komen", "status": "Working", "bubble": f"Siaga 24 jam jaga {CHANNEL_NAME}"},
        "bos_jem": {"name": "Bos Jem", "role": "Head of Studio (Lantai 1 & 2)", "division": "Mandor Perintah Produksi Otonom", "status": "Monitoring", "bubble": f"Mengawasi Robot {CHANNEL_NAME}"}
    }
    if "crew" not in state or not isinstance(state["crew"], dict):
        state["crew"] = default_crew
    else:
        for k, v in default_crew.items():
            state["crew"].setdefault(k, v)
            state["crew"][k]["role"] = v["role"]
            state["crew"][k]["division"] = v["division"]

    state.setdefault("deleted_judol_count", 0)
    state.setdefault("replied_comments_count", 0)
    state.setdefault("watchlist", [])
    state.setdefault("latest_seo", {})
    state.setdefault("logs", [])
    state["channel_name"] = CHANNEL_NAME
    state["made_for_kids"] = MADE_FOR_KIDS
    state["office_open"] = True

    quota = state.get("daily_quota", {})
    if quota.get("date") != hari_ini:
        quota = {"date": hari_ini, "long_count": 0, "shorts_count": 0}
        state["daily_quota"] = quota

    riwayat = muat_json(HISTORY_FILE, {"uploaded_ids": [], "topics": [], "styles": []})
    uploaded_ids = set(riwayat.get("uploaded_ids", []))
    riwayat_topik = set(riwayat.get("topics", []))
    riwayat_gaya = list(riwayat.get("styles", []))

    youtube = get_youtube_service()

    # Indah selalu memantau komentar baru dan membalas yang belum dibalas terlebih dahulu
    moderasi_dan_balas_komentar(youtube, state, uploaded_ids=uploaded_ids)

    target_mode = None
    if quota.get("shorts_count", 0) < TARGET_SHORTS_HARIAN:
        target_mode = "shorts"
    elif quota.get("long_count", 0) < TARGET_LONG_HARIAN:
        target_mode = "long"

    if target_mode is None:
        state["active_work"] = 0
        state["need_backup_link"] = False
        update_crew(state, "bos_jem", "Monitoring", f"Kuota {CHANNEL_NAME} ({TARGET_LONG_HARIAN} Long + {TARGET_SHORTS_HARIAN} Shorts) tuntas!")
        state["last_updated"] = str_wib()
        simpan_json(STATUS_FILE, state)
        return

    state["active_work"] = 1
    is_shorts = (target_mode == "shorts")
    shorts_ke = quota.get("shorts_count", 0) + 1
    label_mode = f"Shorts #{shorts_ke}/{TARGET_SHORTS_HARIAN} 90s (9:16)" if is_shorts else "YouTube Long 3.5m (16:9)"
    tambah_log(state, f"Bos Jem memerintahkan Nana & Bimo memproduksi {label_mode} baru...")

    try:
        data_naskah = perintahkan_nana_buat_konsep(is_shorts, riwayat_topik, riwayat_gaya, state)
        gaya_dipakai = data_naskah.get("episode_style", "Infographic / Dataviz")
        file_video = perintahkan_bimo_kerjakan_semua(data_naskah, is_shorts, state)

        vid_id, yt_url = dina_upload_youtube_us(youtube, file_video, data_naskah, state)
        uploaded_ids.add(vid_id)
        riwayat_topik.add(data_naskah["topic"])
        riwayat_gaya.append(gaya_dipakai)
        simpan_json(HISTORY_FILE, {
            "uploaded_ids": list(uploaded_ids)[-300:],
            "topics": list(riwayat_topik)[-200:],
            "styles": riwayat_gaya[-50:]
        })

        # Setelah video baru terbit, Indah cek ulang komentar terbaru
        moderasi_dan_balas_komentar(youtube, state, uploaded_ids=uploaded_ids)

        if is_shorts:
            quota["shorts_count"] = quota.get("shorts_count", 0) + 1
        else:
            quota["long_count"] = quota.get("long_count", 0) + 1

        tambah_log(state, f"SUKSES TAYANG [{CHANNEL_NAME}]: {data_naskah['youtube_title']} | Gaya: {gaya_dipakai} ({yt_url})")
        kirim_telegram(
            f"🤖🇺🇸 <b>[{CHANNEL_NAME.upper()} — KARYA CODING BIMO TAYANG]</b>\n"
            f"• Format: {label_mode}\n"
            f"• Judul: {data_naskah['youtube_title']}\n"
            f"• Gaya Episode: <b>{gaya_dipakai}</b> ({len(data_naskah['segments'])} adegan ~5s/scene)\n"
            f"• Link: {yt_url}\n"
            f"• Kuota Hari Ini: Long {quota['long_count']}/{TARGET_LONG_HARIAN} • Shorts {quota['shorts_count']}/{TARGET_SHORTS_HARIAN}"
        )

        if os.path.exists(file_video):
            os.remove(file_video)
    except Exception as e:
        tambah_log(state, f"Kendala produksi Bimo [{CHANNEL_NAME}]: {e}")

    state["active_work"] = 0
    state["last_updated"] = str_wib()
    simpan_json(STATUS_FILE, state)


if __name__ == "__main__":
    main()
