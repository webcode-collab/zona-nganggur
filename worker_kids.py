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

GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash-lite",
    "gemini-2.5-pro"
]

MADE_FOR_KIDS = False

TARGET_SHORTS_HARIAN = 2
TARGET_LONG_HARIAN = 1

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
    creds = Credentials.from_authorized_user_info(info)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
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


def perintahkan_nana_buat_konsep(mode_shorts, riwayat_topik, state):
    label_mode = "Shorts 90s (9:16)" if mode_shorts else "YouTube Long 3.5m (16:9)"
    update_crew(state, "nana", "Working", f"Mencari topik segar & naskah 5s-cut ({label_mode})...")

    jumlah_segmen = 18 if mode_shorts else 36
    seed_acak = f"Session {waktu_wib().strftime('%Y-%m-%d %H:%M:%S')} | Seed #{random.randint(10000, 99999)}"

    prompt = f"""
You are the creative director for the American psychology, human behavior & self-mastery YouTube channel "{CHANNEL_NAME}".
Invent a COMPLETELY FRESH, deeply intriguing topic and write a fast-paced voiceover script where the visual scene changes EVERY ~5 SECONDS!

Randomizer seed (use this to explore a brand-new angle): {seed_acak}
STRICT RULE: NEVER repeat or closely resemble ANY of these past topics:
{json.dumps(list(riwayat_topik)[-40:])}

Explore diverse angles across episodes (cognitive biases, social psychology, neuroscience of focus, stoic discipline, hidden habits, emotional resilience, paradoxes of modern life, memory, solitude, decision-making).

Requirements:
- Format: {"YouTube Shorts (90 seconds, 18 scenes)" if mode_shorts else "YouTube Long-Form (3 minutes, 36 scenes)"}
- Exact number of segments: {jumlah_segmen}
- Each segment "text" MUST be 11 to 14 words in natural, compelling US English (~4.5 to 5 seconds when spoken).
- Each segment MUST specify a distinct, vivid 2D animated visual concept in "scene_direction" so the animation changes dramatically every 5 seconds!

Return ONLY a valid JSON object with these keys:
{{
  "topic": "Fresh specific topic title",
  "visual_theme": "Unique color palette & atmospheric art direction for this episode (e.g. 'Deep Cosmic Indigo with Neon Cyan & Gold Geometry' or 'Noir Rainy City with Warm Amber Streetlights')",
  "youtube_title": "High-CTR US English title (max 80 chars, add #Shorts ONLY if Shorts)",
  "youtube_description": "2 engaging paragraphs in US English for {CHANNEL_NAME} + relevant hashtags",
  "tags": ["yakbayak", "psychology", "selfimprovement", "mindset", "humanbehavior"],
  "segments": [
    {{
      "text": "11-14 words spoken narration...",
      "headline": "3-6 word bold kinetic caption",
      "tag": "2-WORD BADGE",
      "scene_direction": "Concise 15-word visual direction: background, animated human silhouette/object metaphor, and camera motion"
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

    if mode_shorts and "#shorts" not in data_naskah["youtube_title"].lower():
        data_naskah["youtube_title"] = (data_naskah["youtube_title"][:76] + " #Shorts").strip()

    state["watchlist"] = [{
        "title": data_naskah["youtube_title"],
        "url": "https://www.youtube.com/results?search_query=" + requests.utils.quote(f"{CHANNEL_NAME} {data_naskah['topic']}"),
        "engagement_score": random.randint(150000, 650000),
        "dub_type": f"Bimo Autonomous Code • {len(data_naskah['segments'])} Scenes"
    }]

    os.makedirs(STORYBOARD_DIR, exist_ok=True)
    safe_stem = re.sub(r"[^a-zA-Z0-9_-]", "_", data_naskah["topic"][:35]).strip("_") or "yakbayak_ep"
    simpan_json(os.path.join(STORYBOARD_DIR, f"{safe_stem}_{'shorts' if mode_shorts else 'long'}.json"), data_naskah)

    update_crew(state, "nana", "Standby", f"Konsep '{data_naskah['topic'][:28]}...' siap!")
    tambah_log(state, f"Nana menyerahkan konsep baru '{data_naskah['youtube_title']}' ({len(data_naskah['segments'])} adegan) ke Bimo.")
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

    update_crew(state, "bimo", "Working", "Membuat narasi suara & timeline 5 detik/scene...")
    total_dur, timeline = asyncio.run(_buat_audio_dan_timeline(data_naskah["segments"], temp_audio))
    simpan_json(temp_timeline, timeline)

    catatan_error = ""
    sukses = False

    for percobaan in range(1, 4):
        update_crew(state, "bimo", "Working", f"Bimo menulis seluruh kode animasi dari nol ({percobaan}/3)...")

        bagian_fix = ""
        if catatan_error:
            bagian_fix = f"""
YOUR PREVIOUS SCRIPT FAILED WITH THIS ERROR:
{catatan_error}
Fix the bug completely and keep the script compact (~350-450 lines total)!
"""

        perintah_ke_bimo = f"""
You are BIMO, an autonomous creative coder and 2D motion-graphics director for "{CHANNEL_NAME}".
Write a COMPLETE, COMPACT (~350 to 450 lines total, NEVER exceeding 520 lines), standalone Python 3 script that renders a rich 2D animated video where the scene changes EVERY ~5 SECONDS ({len(timeline)} scenes).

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
- Visual Theme: {json.dumps(data_naskah.get("visual_theme", "Cinematic Midnight & Gold Editorial Motion Graphics"))}
- Segments ({len(timeline)} scenes, read full list at runtime from `TIMELINE_PATH`—do NOT duplicate the JSON inside your Python code!):
{json.dumps(timeline[:5], indent=2)}
... (remaining {max(0, len(timeline) - 5)} segments are inside `TIMELINE_PATH`—load `TIMELINE_PATH` in Python and inject `json.dumps(timeline)` into the HTML!)
{bagian_fix}

FAST RENDERING & VISUAL ARCHITECTURE (CRITICAL FOR SPEED < 90 SECONDS):
1. Load `TIMELINE_PATH` at runtime, generate `stage.html` with HTML5 Canvas 2D + CSS, launch Chromium via `playwright.async_api.async_playwright` with `args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]` and `viewport={{"width": WIDTH, "height": HEIGHT}}, device_scale_factor=1`.
2. FAST JPEG PIPE TO FFMPEG (NEVER use PNG screenshots because PNG is 8x slower!):
  - Start FFmpeg with:
     `[FFMPEG_BIN, "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(FPS), "-i", "-", "-i", AUDIO_PATH, "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.02:d={{TOTAL_DUR+1:.2f}}", "-filter_complex", "[2:a]lowpass=f=360,volume=0.35[amb];[1:a][amb]amix=inputs=2:duration=first[aout]", "-map", "0:v", "-map", "[aout]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-crf", "22", "-c:a", "aac", "-b:a", "160k", "-shortest", OUTPUT_MP4]`
- In the frame loop (`for i in range(int(TOTAL_DUR * FPS)):`), call `await page.evaluate(f"window.renderAtTime({{i / FPS:.4f}})")` and capture `await page.screenshot(type="jpeg", quality=88, animations="disabled")` directly into `proc.stdin.write(...)`.
3. RICH VISUALS CHANGING EVERY ~5 SECONDS:
- Every `seg.index` must switch visual composition across 10+ distinct procedural Canvas 2D scenes (cosmic horizon & thinker silhouette, rain-streaked city window, glowing neural web, rotating clockwork gears, ascending light staircase, ocean wave reflections, protective orbit shield, hourglass particles, compass & light rays, expanding focus rings), plus twinkling stars, bokeh dust, per-scene camera zoom/pan, and crisp cut flash transitions.
  - Top segmented story progress bar (1 bar per segment), "{CHANNEL_NAME}" pill badge, uppercase `seg.tag`, and word-by-word kinetic `seg.headline` in the safe zone (`{"bottom: 290px" if mode_shorts else "bottom: 110px"}`).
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
            catatan_error = f"SyntaxError at line {syn_err.lineno}: {syn_err.msg}. Keep the script modular (~350-430 lines) and close all triple quotes!"
            tambah_log(state, f"Percobaan Bimo {percobaan}/3 gagal validasi sintaks ({syn_err.msg}), meminta Bimo menulis ulang...")
            continue

        tambah_log(state, f"Bimo menulis kodingan sendiri '{os.path.basename(bimo_script_path)}' ({len(kode_bimo.splitlines())} baris) & mulai merender...")
        update_crew(state, "bimo", "Working", f"Bimo mengeksekusi kodingannya ({len(timeline)} adegan)...")

        hasil = subprocess.run(
            [sys.executable, bimo_script_path],
            capture_output=True,
            text=True,
            timeout=900
        )

        if hasil.returncode == 0 and os.path.exists(out_mp4) and os.path.getsize(out_mp4) > 35000:
            sukses = True
            tambah_log(state, f"BERHASIL! Bimo selesai merender video {total_dur:.1f}s ({len(timeline)} adegan berganti tiap ~5 detik) dari kodenya sendiri.")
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

    update_crew(state, "bimo", "Standby", "Video hasil coding Bimo siap upload!")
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


def moderasi_dan_balas_komentar(youtube, state):
    update_crew(state, "indah", "Working", f"Memindai komentar {CHANNEL_NAME} & menyapu spam...")
    try:
        ch_res = youtube.channels().list(part="id", mine=True).execute()
        items = ch_res.get("items", [])
        if not items:
            return
        channel_id = items[0]["id"]

        threads_res = youtube.commentThreads().list(
            part="snippet,replies",
            allThreadsRelatedToChannelId=channel_id,
            maxResults=25,
            order="time"
        ).execute()

        spam_terhapus = 0
        komentar_dibalas = 0

        for item in threads_res.get("items", []):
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

            if not sudah_dibalas and komentar_dibalas < 5:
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
                    time.sleep(random.uniform(2.0, 5.0))
                except Exception as e:
                    print(f"[Gagal balas komen] {e}")

        state["deleted_judol_count"] = state.get("deleted_judol_count", 0) + spam_terhapus
        if spam_terhapus > 0 or komentar_dibalas > 0:
            tambah_log(state, f"Indah ({CHANNEL_NAME}): Menghapus {spam_terhapus} spam & membalas {komentar_dibalas} komentar.")
            update_crew(state, "indah", "Working", f"Sapu {spam_terhapus} spam • Balas {komentar_dibalas} komen")
        else:
            update_crew(state, "indah", "Working", f"Siaga 24 jam • Komentar {CHANNEL_NAME} bersih")
    except Exception as e:
        print(f"[Moderasi Lt.2 Error] {e}")


def main():
    hari_ini = waktu_wib().strftime("%Y-%m-%d")

    state = muat_json(STATUS_FILE, {})
    if not isinstance(state, dict):
        state = {}

    default_crew = {
        "nana": {"name": "Nana", "role": f"{CHANNEL_NAME} Creative Lead", "division": "Riset Topik Unik & Konsep 5s-Cut", "status": "Standby", "bubble": "Siap meriset ide segar"},
        "bimo": {"name": "Bimo", "role": "Autonomous Creative Coder", "division": "Menulis Kodingan Animasi & Render", "status": "Standby", "bubble": "Menunggu perintah untuk mulai coding"},
        "dina": {"name": "Dina", "role": f"{CHANNEL_NAME} Publisher", "division": "SEO Bahasa Inggris & Publikasi", "status": "Standby", "bubble": f"Siap upload ke {CHANNEL_NAME}"},
        "indah": {"name": "Indah", "role": "23H Community & Anti-Spam", "division": "Hapus Spam & Balas Komen Inggris", "status": "Working", "bubble": f"Siaga 24 jam jaga {CHANNEL_NAME}"},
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

    riwayat = muat_json(HISTORY_FILE, {"uploaded_ids": [], "topics": []})
    uploaded_ids = set(riwayat.get("uploaded_ids", []))
    riwayat_topik = set(riwayat.get("topics", []))

    youtube = get_youtube_service()

    moderasi_dan_balas_komentar(youtube, state)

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
        data_naskah = perintahkan_nana_buat_konsep(is_shorts, riwayat_topik, state)
        file_video = perintahkan_bimo_kerjakan_semua(data_naskah, is_shorts, state)

        vid_id, yt_url = dina_upload_youtube_us(youtube, file_video, data_naskah, state)
        uploaded_ids.add(vid_id)
        riwayat_topik.add(data_naskah["topic"])
        simpan_json(HISTORY_FILE, {
            "uploaded_ids": list(uploaded_ids)[-300:],
            "topics": list(riwayat_topik)[-200:]
        })

        if is_shorts:
            quota["shorts_count"] = quota.get("shorts_count", 0) + 1
        else:
            quota["long_count"] = quota.get("long_count", 0) + 1

        tambah_log(state, f"SUKSES TAYANG [{CHANNEL_NAME}]: {data_naskah['youtube_title']} ({yt_url})")
        kirim_telegram(
            f"🤖🇺🇸 <b>[{CHANNEL_NAME.upper()} — KARYA CODING BIMO TAYANG]</b>\n"
            f"• Format: {label_mode}\n"
            f"• Judul: {data_naskah['youtube_title']}\n"
            f"• Tema Visual: {data_naskah.get('visual_theme', '-')}\n"
            f"• Ritme: {len(data_naskah['segments'])} adegan (~5 detik/scene)\n"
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
