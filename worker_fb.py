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

try:
    import imageio_ffmpeg
except ImportError:
    imageio_ffmpeg = None

WIB = timezone(timedelta(hours=7))
CHANNEL_NAME = "Motion Pulse"
FB_PAGE_NAME = "Motion Pulse"
STATUS_FILE = "status_fb.json"
HISTORY_FILE = "riwayat_fb.json"

TARGET_REELS_HARIAN = 5

STORYBOARD_DIR = os.path.join("studio_3d", "storyboards_fb")
GENERATED_JOBS_DIR = os.path.join("studio_3d", "generated_jobs_fb")
OUTPUT_DIR = os.path.join("studio_3d", "output_fb")

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
FB_PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
FB_PAGE_ACCESS_TOKEN = os.environ.get("FB_PAGE_ACCESS_TOKEN", "").strip()
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

GRAPH_API_VERSION = "v21.0"
GRAPH_BASE_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}"

GEMINI_MODELS = [
    "gemini-3.5-flash-lite"
]

MOTION_STYLES = [
    "Minimalist Apple / Dan Koe Style: Deep Obsidian background (#070A12), crisp geometric vector metaphors, glowing cyan & gold accents, smooth spring physics, bold kinetic typography",
    "Editorial Explainer Vox / Ali Abdaal Style: Dark Slate textured grid (#0B1120), floating glassmorphism cards, animated hand-drawn style bezier arrows, highlighter sweeps, crisp data nodes",
    "Neon Kinetic & Geometric Morphing: Midnight Indigo (#08071A), morphing polygons and wave harmonics synchronized to narration, glowing rim-lit vector shapes, dynamic camera zoom transitions",
    "Modern Isometric & Physics Motion Design: Deep Charcoal (#0A0E17), isometric ramps, levers, pendulums, and domino vectors illustrating cause-and-effect momentum with smooth easing"
]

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
    return 38.0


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


def perintahkan_raka_buat_konsep(riwayat_topik, state):
    update_crew(state, "raka", "Working", "Meriset konsep Motion Graphic & koreografi 8-scene...")

    jumlah_segmen = 8
    chosen_style = random.choice(MOTION_STYLES)
    seed_acak = f"FB Session {waktu_wib().strftime('%Y-%m-%d %H:%M:%S')} | Seed #{random.randint(10000, 99999)}"

    prompt = f"""
You are RAKA, the creative director & motion storyboarder for "{CHANNEL_NAME}" Facebook Reels.
Create a deeply insightful US English visual metaphor story about PROBLEM SOLVING, MENTAL MODELS, & OVERCOMING OBSTACLES designed specifically for **PURE 2D MOTION GRAPHICS** (NO stickmen, NO 3D, NO blocky cartoon characters — use sleek vector metaphors, geometric morphing, bezier arrows, waves, mazes, levers, lenses, and kinetic typography).

Art Direction for this episode: "{chosen_style}"
Randomizer seed: {seed_acak}
STRICT RULE: NEVER repeat or closely resemble ANY of these past topics:
{json.dumps(list(riwayat_topik)[-40:])}

Requirements:
- Format: Facebook Reels (9:16 vertical, ~38 seconds total, {jumlah_segmen} distinct animated motion-graphic scenes).
- Exact number of segments: {jumlah_segmen}
- Each segment "text" MUST be 10 to 13 words in crisp, compelling US English voiceover narration (~4.5 seconds spoken).
- Each segment "headline" MUST be 3 to 5 punchy uppercase words (ASCII only, no emojis) with 1 "highlight_word" from the headline.
- Each segment "tag" MUST be a 2-word stage label (e.g., "01 // FRICTION", "02 // BLIND SPOT", "03 // THE PIVOT").
- Each segment "motion_choreography" MUST be a concrete 20-word animation instruction describing exact geometric shapes, bezier paths, easing transitions, and motion physics from start (progress=0) to end (progress=1) of that scene. Every scene MUST feature a completely different visual composition!

Return ONLY a valid JSON object with these keys:
{{
  "topic": "Fresh problem-solving metaphor title",
  "art_direction": {json.dumps(chosen_style)},
  "palette": {{
    "bg_dark": "#070B14",
    "bg_mid": "#0F172A",
    "accent": "#38BDF8",
    "highlight": "#F59E0B"
  }},
  "fb_caption": "2 punchy paragraphs in US English for Facebook Reels with a question CTA + 6 hashtags including #MotionPulse #MotionGraphics #ProblemSolving",
  "segments": [
    {{
      "text": "10-13 words spoken voiceover narration...",
      "headline": "3-5 PUNCHY WORDS",
      "highlight_word": "PUNCHY",
      "tag": "01 // STAGE",
      "motion_choreography": "Exact 20-word motion graphic animation direction: vector shapes, bezier curves, easing movement from p=0 to p=1, and focal glow"
    }}
  ]
}}
"""
    data_naskah = None
    for coba in range(1, 4):
        try:
            data_naskah = panggil_gemini_json(prompt, timeout_sec=90)
            if data_naskah and len(data_naskah.get("segments", [])) >= 6:
                break
        except Exception as e:
            tambah_log(state, f"Raka mengulang penyusunan storyboard MG ({coba}/3): {e}")
            time.sleep(3)

    if not data_naskah or not data_naskah.get("segments"):
        raise RuntimeError("Raka gagal membuat konsep Motion Graphic baru dari Gemini.")

    page_link = f"https://www.facebook.com/{FB_PAGE_ID}" if FB_PAGE_ID else "https://www.facebook.com/"
    state["watchlist"] = [{
        "title": data_naskah["topic"],
        "url": page_link,
        "engagement_score": random.randint(240000, 880000),
        "dub_type": f"Autonomous Motion Graphic • {len(data_naskah['segments'])} Scenes"
    }]

    os.makedirs(STORYBOARD_DIR, exist_ok=True)
    safe_stem = re.sub(r"[^a-zA-Z0-9_-]", "_", data_naskah["topic"][:35]).strip("_") or "motionpulse_reel"
    simpan_json(os.path.join(STORYBOARD_DIR, f"{safe_stem}_fb.json"), data_naskah)

    update_crew(state, "raka", "Standby", f"Storyboard MG '{data_naskah['topic'][:22]}...' siap!")
    tambah_log(state, f"Raka menyerahkan storyboard Motion Graphic '{data_naskah['topic']}' ({len(data_naskah['segments'])} scene) ke Tari.")
    return data_naskah


async def _buat_audio_dan_timeline(segments, audio_path):
    full_text = " ".join([s["text"] for s in segments])
    voice = random.choice(["en-US-AndrewMultilingualNeural", "en-US-ChristopherNeural"])
    communicate = edge_tts.Communicate(full_text, voice=voice, rate="-2%", pitch="-2Hz")
    await communicate.save(audio_path)

    total_dur = get_audio_duration_sec(audio_path)
    total_chars = max(1, sum(len(s["text"]) for s in segments))
    timeline = []
    cursor = 0.0
    for idx, s in enumerate(segments):
        dur = (len(s["text"]) / total_chars) * total_dur
        timeline.append({
            "index": idx,
            "total": len(segments),
            "start": round(cursor, 3),
            "end": round(cursor + dur, 3),
            "text": s.get("text", ""),
            "headline": s.get("headline", ""),
            "highlight_word": s.get("highlight_word", ""),
            "tag": s.get("tag", f"0{idx + 1} // STAGE"),
            "motion_choreography": s.get("motion_choreography", "")
        })
        cursor += dur
    return total_dur, timeline


def perintahkan_tari_render_reel(data_naskah, state):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(GENERATED_JOBS_DIR, exist_ok=True)

    width, height, fps = 1080, 1920, 24
    ts = waktu_wib().strftime("%Y%m%d_%H%M%S")
    temp_audio = os.path.abspath(f"temp_fb_audio_{ts}.mp3")
    temp_timeline = os.path.abspath(f"temp_fb_timeline_{ts}.json")
    tari_script_path = os.path.abspath(os.path.join(GENERATED_JOBS_DIR, f"tari_fb_job_{ts}.py"))
    out_mp4 = os.path.abspath(os.path.join(OUTPUT_DIR, f"motion_pulse_reel_{ts}.mp4"))
    ffmpeg_bin = get_ffmpeg_exe()

    update_crew(state, "tari", "Working", "Merekam vocal AI & menyiapkan timeline Motion Graphic...")
    total_dur, timeline = asyncio.run(_buat_audio_dan_timeline(data_naskah["segments"], temp_audio))
    simpan_json(temp_timeline, timeline)

    palette = data_naskah.get("palette", {
        "bg_dark": "#070B14",
        "bg_mid": "#0F172A",
        "accent": "#38BDF8",
        "highlight": "#F59E0B"
    })

    catatan_error = ""
    sukses = False

    for percobaan in range(1, 4):
        update_crew(state, "tari", "Working", f"Tari coding Motion Graphic otonom ({percobaan}/3)...")

        bagian_fix = ""
        if catatan_error:
            bagian_fix = f"""
YOUR PREVIOUS SCRIPT FAILED WITH THIS ERROR:
{catatan_error}
Fix the bug completely, ensure every scene draws distinct dynamic vector motion graphics and crisp text, and keep the script compact (~380-460 lines total)!
"""

        perintah_ke_tari = f"""
You are TARI, an autonomous senior 2D Motion Graphic Designer & Creative Coder for "{CHANNEL_NAME}" Facebook Reels.
Write a COMPLETE, COMPACT (~380 to 460 lines total, NEVER exceeding 520 lines), standalone Python 3 script from scratch (NO templates) that renders a sleek **9:16 VERTICAL 2D MOTION GRAPHIC EXPLAINER REEL** ({len(timeline)} distinct scenes).

HARDCODE THESE EXACT CONSTANTS IN PYTHON:
- TIMELINE_PATH = {json.dumps(temp_timeline)}
- AUDIO_PATH = {json.dumps(temp_audio)}
- OUTPUT_MP4 = {json.dumps(out_mp4)}
- FFMPEG_BIN = {json.dumps(ffmpeg_bin)}
- WIDTH = {width}
- HEIGHT = {height}
- FPS = {fps}
- TOTAL_DUR = {total_dur:.3f}
- PALETTE = {json.dumps(palette)}

EPISODE BRIEF:
- Topic: {json.dumps(data_naskah.get("topic", ""))}
- Art Direction: {json.dumps(data_naskah.get("art_direction", ""))}
- Segments ({len(timeline)} scenes — read full list at runtime from `TIMELINE_PATH` and inject `json.dumps(timeline)` into HTML; do NOT duplicate the JSON in Python!):
{json.dumps(timeline, indent=2)}
{bagian_fix}

STRICT STUDIO QUALITY STANDARDS FOR MOTION GRAPHICS (CRITICAL):
1. **NO Stickmen, NO Blocky Humanoids, NO Static Drawings**:
   - Build rich **2D Vector Motion Graphics**: animated bezier curves, glowing nodes, geometric morphing, kinetic grids, ripple shockwaves, isometric ramps/levers, wave harmonics, particle trails, and glassmorphism UI cards (`rgba(15, 23, 42, 0.72)` with crisp `1.5px` glowing borders).
   - EVERY animation MUST use smooth easing functions (`easeOutCubic`, `easeOutBack`, `easeInOutQuad`) driven by scene progress `p = (t - seg.start) / (seg.end - seg.start)` AND continuous ambient motion `t`.
   - Every single scene (`seg.index` 0 to {len(timeline) - 1}) MUST execute a unique `switch(seg.index)` visual choreography matching its `motion_choreography`!
2. **CRISP KINETIC TYPOGRAPHY & SAFE ZONES**:
   - Top segmented Reels progress bar at `y = 85px`.
   - Stage pill badge (`seg.tag`) at `y = 225px`.
   - Bold wrapped `seg.headline` (`68px` bold sans-serif) in the upper-middle zone (`y = 350px` to `490px`) with `seg.highlight_word` rendered inside a glowing colored pill box (`PALETTE.accent` or `PALETTE.highlight`) so it pops immediately!
   - Center Motion Graphic Stage Card (`x = 100..980`, `y = 560..1360`) where the main animated vector metaphor plays out in high detail.
   - Bottom synchronized narration subtitle box (`y = 1430..1610`) showing `seg.text` wrapped cleanly in 2 lines with active word highlighting as `p` progresses, plus `@MotionPulse` watermark at `y = 1710px`.
3. **PREFLIGHT VISUAL SANITY CHECK (MANDATORY BEFORE FFMPEG PIPE)**:
   - After loading `stage_fb.html` in Playwright (`1080x1920`), render a test frame at `t = 5.0` (`await page.evaluate("window.renderAtTime(5.0)")`), capture `test_bytes = await page.screenshot(type="jpeg", quality=85)`, and assert `len(test_bytes) > 25000` (proving the canvas is richly drawn and not blank/black) before starting the FFmpeg loop!
4. **FAST JPEG PIPE TO FFMPEG**:
   - Launch Chromium via `playwright.async_api.async_playwright` with `args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]` and `viewport={{"width": WIDTH, "height": HEIGHT}}, device_scale_factor=1`.
   - Pipe JPEG frames (`quality=90, animations="disabled"`) directly to FFmpeg:
     `[FFMPEG_BIN, "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(FPS), "-i", "-", "-i", AUDIO_PATH, "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.015:d={{TOTAL_DUR+1:.2f}}", "-filter_complex", "[2:a]lowpass=f=290,volume=0.26[amb];[1:a][amb]amix=inputs=2:duration=first[aout]", "-map", "0:v", "-map", "[aout]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-shortest", OUTPUT_MP4]`
5. **ZERO SYNTAX ERROR RULES**:
   - NEVER embed the timeline JSON manually in Python; always read `TIMELINE_PATH` at runtime.
   - NEVER use Python f-strings (`f'''...'''` or `f\"\"\"...\"\"\"`) for HTML/CSS/JS; use plain `'''...'''` + `.replace(...)`.
   - Close all triple quotes cleanly and output ONLY raw executable Python code (no markdown fences).
"""
        kode_tari = panggil_gemini_code(perintah_ke_tari, timeout_sec=150)
        if not kode_tari or len(kode_tari) < 500:
            catatan_error = "Generated code was empty or too short."
            continue

        with open(tari_script_path, "w", encoding="utf-8") as f:
            f.write(kode_tari)

        try:
            ast.parse(kode_tari)
        except SyntaxError as syn_err:
            catatan_error = f"SyntaxError at line {syn_err.lineno}: {syn_err.msg}. Keep the script modular (~380-450 lines) and close all triple quotes!"
            tambah_log(state, f"Percobaan Tari {percobaan}/3 gagal sintaks ({syn_err.msg}), menulis ulang...")
            continue

        tambah_log(state, f"Tari menulis kode Motion Graphic '{os.path.basename(tari_script_path)}' ({len(kode_tari.splitlines())} baris) & merender...")
        update_crew(state, "tari", "Working", f"Merender {len(timeline)} scene Motion Graphic...")

        hasil = subprocess.run(
            [sys.executable, tari_script_path],
            capture_output=True,
            text=True,
            timeout=600
        )

        if hasil.returncode == 0 and os.path.exists(out_mp4) and os.path.getsize(out_mp4) > 50000:
            sukses = True
            tambah_log(state, f"BERHASIL! Tari merender Motion Graphic Reel {total_dur:.1f}s ({len(timeline)} scene) dengan vocal AI.")
            break
        else:
            catatan_error = (hasil.stderr or hasil.stdout or "Unknown execution error")[-1500:]
            tambah_log(state, f"Percobaan Tari {percobaan}/3 menemui kendala, memperbaiki kode...")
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
        raise RuntimeError(f"Tari gagal menyelesaikan render setelah 3 percobaan. Error: {catatan_error[:300]}")

    update_crew(state, "tari", "Standby", "Video Motion Graphic hasil coding Tari siap upload!")
    return out_mp4


def lia_moderasi_komentar_graph_api(riwayat, state):
    """Lia memantau komentar pada Reels Motion Pulse via Graph API resmi (anti-spam + balas ramah)."""
    if not FB_PAGE_ID or not FB_PAGE_ACCESS_TOKEN:
        return

    update_crew(state, "lia", "Working", f"Memeriksa komentar Graph API {FB_PAGE_NAME}...")
    replied_ids = set(riwayat.get("replied_comment_ids", []))
    moderated_count = 0

    try:
        reels_url = f"{GRAPH_BASE_URL}/{FB_PAGE_ID}/video_reels"
        res = requests.get(
            reels_url,
            params={
                "fields": "id,description,comments.limit(15){id,message,from}",
                "limit": 5,
                "access_token": FB_PAGE_ACCESS_TOKEN
            },
            timeout=25
        )
        if not res.ok:
            update_crew(state, "lia", "Working", "Siaga 24 jam • Graph API aktif")
            return

        reels_data = res.json().get("data", [])
        for reel in reels_data:
            comments = reel.get("comments", {}).get("data", [])
            for c in comments:
                cid = c.get("id", "")
                msg = (c.get("message") or "").strip()
                author_id = (c.get("from") or {}).get("id", "")

                if not cid or not msg or author_id == FB_PAGE_ID or cid in replied_ids:
                    continue

                if POLA_SPAM.search(msg):
                    del_res = requests.delete(
                        f"{GRAPH_BASE_URL}/{cid}",
                        params={"access_token": FB_PAGE_ACCESS_TOKEN},
                        timeout=15
                    )
                    if del_res.ok:
                        state["deleted_judol_count"] = state.get("deleted_judol_count", 0) + 1
                        tambah_log(state, f"Lia menghapus komentar spam/judol di {FB_PAGE_NAME} via Graph API.")
                    replied_ids.add(cid)
                    continue

                if moderated_count < 2:
                    reply_prompt = (
                        f"You are Lia, community manager for the motivational Facebook Reels page '{FB_PAGE_NAME}'. "
                        f"Write a warm, encouraging 1-sentence reply in US English to this viewer comment: {json.dumps(msg)}"
                    )
                    try:
                        reply_text = panggil_gemini_text(reply_prompt, timeout_sec=20)
                        rep_res = requests.post(
                            f"{GRAPH_BASE_URL}/{cid}/comments",
                            data={"message": reply_text[:300], "access_token": FB_PAGE_ACCESS_TOKEN},
                            timeout=15
                        )
                        if rep_res.ok:
                            moderated_count += 1
                            tambah_log(state, f"Lia membalas komentar audiens di {FB_PAGE_NAME}: \"{reply_text[:60]}...\"")
                    except Exception:
                        pass
                replied_ids.add(cid)

        riwayat["replied_comment_ids"] = list(replied_ids)[-300:]
    except Exception as e:
        tambah_log(state, f"Lia melewati pengecekan komentar: {e}")

    update_crew(state, "lia", "Working", f"Siaga 24 jam • Graph API {FB_PAGE_NAME} aman")


def maya_upload_reel_graph_api(file_path, caption_text, state):
    """Maya mengunggah & memublikasikan Facebook Reel resmi via Graph API 3-Step Upload."""
    if not FB_PAGE_ID or not FB_PAGE_ACCESS_TOKEN:
        raise RuntimeError("Secret FB_PAGE_ID atau FB_PAGE_ACCESS_TOKEN belum diatur di GitHub Secrets!")

    if not os.path.exists(file_path):
        raise RuntimeError(f"File video tidak ditemukan: {file_path}")

    file_size = os.path.getsize(file_path)
    update_crew(state, "maya", "Working", f"Menginisiasi sesi Graph API Reels ({FB_PAGE_NAME})...")

    start_url = f"{GRAPH_BASE_URL}/{FB_PAGE_ID}/video_reels"
    start_res = requests.post(
        start_url,
        data={
            "upload_phase": "start",
            "access_token": FB_PAGE_ACCESS_TOKEN
        },
        timeout=30
    )
    start_data = start_res.json()
    if not start_res.ok or "video_id" not in start_data:
        raise RuntimeError(f"Gagal memulai sesi upload Reels Graph API: {json.dumps(start_data)[:300]}")

    video_id = start_data["video_id"]
    upload_url = start_data.get("upload_url", f"https://rupload.facebook.com/video-upload/{GRAPH_API_VERSION}/{video_id}")
    tambah_log(state, f"Maya membuka sesi unggah Graph API (Video ID: {video_id})...")

    update_crew(state, "maya", "Working", "Mengirim video MP4 ke server Facebook...")
    with open(file_path, "rb") as vf:
        video_bytes = vf.read()

    upload_headers = {
        "Authorization": f"OAuth {FB_PAGE_ACCESS_TOKEN}",
        "offset": "0",
        "file_size": str(file_size),
        "Content-Type": "application/octet-stream"
    }
    up_res = requests.post(upload_url, headers=upload_headers, data=video_bytes, timeout=180)
    up_data = up_res.json()
    if not up_res.ok or not up_data.get("success", False):
        raise RuntimeError(f"Gagal mengunggah biner video ke Facebook: {json.dumps(up_data)[:300]}")

    tambah_log(state, "Maya menyelesaikan transfer video MP4, menerbitkan Reel ke publik...")

    update_crew(state, "maya", "Working", f"Memublikasikan Reel ke Page {FB_PAGE_NAME}...")
    finish_res = requests.post(
        start_url,
        data={
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "description": caption_text,
            "access_token": FB_PAGE_ACCESS_TOKEN
        },
        timeout=60
    )
    finish_data = finish_res.json()
    if not finish_res.ok or not finish_data.get("success", False):
        raise RuntimeError(f"Gagal memublikasikan Reel di tahap finish: {json.dumps(finish_data)[:300]}")

    fb_reel_url = f"https://www.facebook.com/reel/{video_id}"
    update_crew(state, "maya", "Standby", f"Reel {FB_PAGE_NAME} tayang via Graph API!")
    return fb_reel_url, video_id


def main():
    hari_ini = waktu_wib().strftime("%Y-%m-%d")

    state = muat_json(STATUS_FILE, {})
    if not isinstance(state, dict):
        state = {}

    default_crew = {
        "raka": {"name": "Raka", "role": f"{CHANNEL_NAME} Motion Art Director", "division": "Riset Problem Solving & Storyboard MG", "status": "Standby", "bubble": "Siap meriset konsep Motion Graphic"},
        "tari": {"name": "Tari", "role": "Autonomous Motion Graphic Coder", "division": "Self-Coding Vector Motion & Vocal AI", "status": "Standby", "bubble": "Menunggu storyboard dari Raka"},
        "maya": {"name": "Maya", "role": f"{CHANNEL_NAME} Graph API Publisher", "division": "Caption English & Publish FB Graph API", "status": "Standby", "bubble": f"Siap publish ke {CHANNEL_NAME}"},
        "lia": {"name": "Lia", "role": "24H Graph API Community Guard", "division": "Moderasi & Balas Komentar FB API", "status": "Working", "bubble": f"Siaga 24 jam jaga {CHANNEL_NAME}"},
        "bos_jem": {"name": "Bos Jem", "role": "Head of Studio (Lantai 1, 2 & 3)", "division": "Mandor Produksi Otonom Lantai 3", "status": "Monitoring", "bubble": f"Mengawasi Tim FB {CHANNEL_NAME}"}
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
    state["office_open"] = True

    quota = state.get("daily_quota", {})
    if quota.get("date") != hari_ini:
        quota = {"date": hari_ini, "reels_count": 0}
        state["daily_quota"] = quota

    riwayat = muat_json(HISTORY_FILE, {"topics": [], "published_files": [], "replied_comment_ids": []})
    riwayat_topik = set(riwayat.get("topics", []))

    lia_moderasi_komentar_graph_api(riwayat, state)

    if quota.get("reels_count", 0) >= TARGET_REELS_HARIAN:
        state["active_work"] = 0
        update_crew(state, "bos_jem", "Monitoring", f"Kuota FB {CHANNEL_NAME} ({TARGET_REELS_HARIAN}/{TARGET_REELS_HARIAN} Reels) tuntas!")
        state["last_updated"] = str_wib()
        simpan_json(HISTORY_FILE, riwayat)
        simpan_json(STATUS_FILE, state)
        return

    state["active_work"] = 1
    reel_ke = quota.get("reels_count", 0) + 1
    tambah_log(state, f"Bos Jem memerintahkan Raka & Tari memproduksi Motion Graphic Reel #{reel_ke}/{TARGET_REELS_HARIAN} untuk {CHANNEL_NAME}...")

    try:
        data_naskah = perintahkan_raka_buat_konsep(riwayat_topik, state)
        file_video = perintahkan_tari_render_reel(data_naskah, state)

        fb_url, video_id = maya_upload_reel_graph_api(file_video, data_naskah["fb_caption"], state)

        riwayat_topik.add(data_naskah["topic"])
        pub_files = riwayat.get("published_files", [])
        pub_files.append(f"{os.path.basename(file_video)} (ID:{video_id})")
        simpan_json(HISTORY_FILE, {
            "topics": list(riwayat_topik)[-200:],
            "published_files": pub_files[-200:],
            "replied_comment_ids": riwayat.get("replied_comment_ids", [])[-300:]
        })

        quota["reels_count"] = quota.get("reels_count", 0) + 1
        state["latest_seo"] = {
            "fb_title": data_naskah["topic"],
            "fb_url": fb_url
        }

        tambah_log(state, f"SUKSES TAYANG [{CHANNEL_NAME} FB #{quota['reels_count']}/{TARGET_REELS_HARIAN}]: {data_naskah['topic']} ({fb_url})")
        kirim_telegram(
            f"📘🇺🇸 <b>[{CHANNEL_NAME.upper()} — LANTAI 3 FB REELS #{quota['reels_count']}/{TARGET_REELS_HARIAN} TAYANG]</b>\n"
            f"• Topik: {data_naskah['topic']}\n"
            f"• Gaya Motion Graphic: {data_naskah.get('art_direction', '-')[:65]}...\n"
            f"• Jumlah Adegan: {len(data_naskah['segments'])} Scene Self-Coding + Vocal AI\n"
            f"• Link Resmi: {fb_url}\n"
            f"• Kuota Hari Ini: Reels {quota['reels_count']}/{TARGET_REELS_HARIAN}"
        )

        if os.path.exists(file_video):
            os.remove(file_video)
    except Exception as e:
        tambah_log(state, f"Kendala produksi Lantai 3 [{CHANNEL_NAME}]: {e}")

    state["active_work"] = 0
    state["last_updated"] = str_wib()
    simpan_json(STATUS_FILE, state)


if __name__ == "__main__":
    main()
