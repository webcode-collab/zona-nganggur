import os
import re
import ast
import sys
import json
import time
import base64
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
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash-lite",
    "gemini-2.5-pro"
]

ART_STYLES_2D = [
    "Atmospheric Lo-Fi Anime 2D background art, Makoto Shinkai inspired lighting, painterly clouds, rich depth, clean composition",
    "Modern Editorial 2D Vector & Grain Illustration, warm cinematic color palette, subtle paper texture, architectural framing",
    "Moody Graphic Novel 2D ink and cel-shaded watercolor background, dramatic rim lighting, expressive brushstrokes, deep shadows",
    "Stylized 2D Flat Scenic Concept Art, Studio Ghibli inspired environmental storytelling, soft volumetric light rays, crisp foreground"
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
    return 40.0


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


def generate_bg_image_2d(prompt_text, out_path):
    """Menghasilkan ilustrasi latar 2D 9:16 tanpa karakter manusia via Gemini/Imagen API."""
    if not GEMINI_API_KEY:
        return False

    full_prompt = (
        f"{prompt_text}. Strictly 2D flat/illustrated art style, NO 3D render, "
        f"NO people, NO humans, NO characters, NO text, NO watermarks, "
        f"clean lower-third ground/floor space for a 2D foreground character to walk on, vertical 9:16 composition."
    )

    # Jalur 1: Imagen 3.0 Predict Endpoint
    imagen_url = f"https://generativelanguage.googleapis.com/v1beta/models/imagen-3.0-generate-002:predict?key={GEMINI_API_KEY}"
    try:
        res = requests.post(
            imagen_url,
            json={
                "instances": [{"prompt": full_prompt}],
                "parameters": {"sampleCount": 1, "aspectRatio": "9:16"}
            },
            timeout=60
        )
        if res.ok:
            preds = res.json().get("predictions", [])
            if preds and preds[0].get("bytesBase64Encoded"):
                img_bytes = base64.b64decode(preds[0]["bytesBase64Encoded"])
                with open(out_path, "wb") as f:
                    f.write(img_bytes)
                return True
    except Exception:
        pass

    # Jalur 2: Gemini Native Image Generation Fallback
    for img_model in ["gemini-2.5-flash-image", "gemini-2.0-flash-exp-image-generation"]:
        gen_url = f"https://generativelanguage.googleapis.com/v1beta/models/{img_model}:generateContent?key={GEMINI_API_KEY}"
        try:
            res = requests.post(
                gen_url,
                json={
                    "contents": [{"parts": [{"text": full_prompt}]}],
                    "generationConfig": {"responseModalities": ["IMAGE"]}
                },
                timeout=60
            )
            if res.ok:
                parts = res.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
                for p in parts:
                    inline = p.get("inlineData") or p.get("inline_data")
                    if inline and inline.get("data"):
                        img_bytes = base64.b64decode(inline["data"])
                        with open(out_path, "wb") as f:
                            f.write(img_bytes)
                        return True
        except Exception:
            pass

    return False


def perintahkan_raka_buat_konsep(riwayat_topik, state):
    update_crew(state, "raka", "Working", "Meriset analogi 2D Hybrid & gaya seni episode...")

    jumlah_segmen = 8
    chosen_art_style = random.choice(ART_STYLES_2D)
    seed_acak = f"FB Session {waktu_wib().strftime('%Y-%m-%d %H:%M:%S')} | Seed #{random.randint(10000, 99999)}"

    prompt = f"""
You are RAKA, the creative director for the Facebook Reels page "{CHANNEL_NAME}".
Create a motivational, deeply relatable US English visual metaphor about PROBLEM SOLVING & OVERCOMING OBSTACLES using a **HYBRID 2D ANIMATION** format:
- Layer 1 (AI 2D Background): Rich, atmospheric 2D scenic environment WITHOUT any people/characters (`bg_prompt`).
- Layer 2 (Animated 2D Character): A expressive 2D human character animated in front of the background performing clear physical actions.

Selected 2D Art Direction for this episode: "{chosen_art_style}"
Randomizer seed: {seed_acak}
STRICT RULE: NEVER repeat or closely resemble ANY of these past topics:
{json.dumps(list(riwayat_topik)[-40:])}

Requirements:
- Format: Facebook Reels (9:16 vertical, ~38 seconds total, {jumlah_segmen} scenes).
- Exact number of segments: {jumlah_segmen}
- Each segment "text" MUST be 11 to 14 words in natural, compelling US English voiceover narration (~4.5 to 5 seconds spoken).
- Choose `character_action` ONLY from: ["walk_heavy", "push_obstacle", "step_back_think", "climb_up", "leap_gap", "stride_confident", "stand_horizon"].
- Choose `weather_fx` ONLY from: ["dust_motes", "light_rain", "fireflies", "wind_streaks", "none"].

Return ONLY a valid JSON object with these keys:
{{
  "topic": "Fresh problem-solving metaphor title",
  "art_style": {json.dumps(chosen_art_style)},
  "visual_theme": "Atmosphere & color palette matching the 2D art style",
  "accent_hex": "#38BDF8",
  "fb_caption": "2 punchy paragraphs in US English for Facebook Reels with a question CTA + 6 hashtags including #MotionPulse #ProblemSolving",
  "segments": [
    {{
      "text": "11-14 words spoken voiceover narration...",
      "headline": "3-6 word bold kinetic subtitle",
      "tag": "2-WORD STAGE",
      "character_action": "push_obstacle",
      "weather_fx": "dust_motes",
      "bg_prompt": "Detailed 25-word 2D scenic background description matching the art style, showing the symbolic environment/obstacle on a clear ground path, NO humans or people"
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
            tambah_log(state, f"Raka mengulang penyusunan analogi ({coba}/3): {e}")
            time.sleep(3)

    if not data_naskah or not data_naskah.get("segments"):
        raise RuntimeError("Raka gagal membuat konsep analogi baru dari Gemini.")

    page_link = f"https://www.facebook.com/{FB_PAGE_ID}" if FB_PAGE_ID else "https://www.facebook.com/"
    state["watchlist"] = [{
        "title": data_naskah["topic"],
        "url": page_link,
        "engagement_score": random.randint(180000, 720000),
        "dub_type": f"Hybrid 2D • {len(data_naskah['segments'])} Scenes"
    }]

    os.makedirs(STORYBOARD_DIR, exist_ok=True)
    safe_stem = re.sub(r"[^a-zA-Z0-9_-]", "_", data_naskah["topic"][:35]).strip("_") or "motionpulse_reel"
    simpan_json(os.path.join(STORYBOARD_DIR, f"{safe_stem}_fb.json"), data_naskah)

    update_crew(state, "raka", "Standby", f"Konsep Hybrid 2D '{data_naskah['topic'][:22]}...' siap!")
    tambah_log(state, f"Raka menyerahkan konsep Hybrid 2D '{data_naskah['topic']}' ({len(data_naskah['segments'])} scene) ke Tari.")
    return data_naskah


async def _buat_audio_dan_timeline(segments, audio_path, bg_dir, art_style):
    full_text = " ".join([s["text"] for s in segments])
    voice = random.choice(["en-US-AndrewMultilingualNeural", "en-US-ChristopherNeural"])
    communicate = edge_tts.Communicate(full_text, voice=voice, rate="-4%", pitch="-2Hz")
    await communicate.save(audio_path)

    total_dur = get_audio_duration_sec(audio_path)
    total_chars = max(1, sum(len(s["text"]) for s in segments))
    os.makedirs(bg_dir, exist_ok=True)

    timeline = []
    cursor = 0.0
    bg_generated_count = 0

    for idx, s in enumerate(segments):
        dur = (len(s["text"]) / total_chars) * total_dur
        bg_file = os.path.abspath(os.path.join(bg_dir, f"bg_scene_{idx}.png"))
        bg_prompt = f"{art_style}. {s.get('bg_prompt', 'Atmospheric symbolic landscape with clear path')}"

        ok_img = await asyncio.to_thread(generate_bg_image_2d, bg_prompt, bg_file)
        bg_uri = ""
        if ok_img and os.path.exists(bg_file):
            bg_generated_count += 1
            with open(bg_file, "rb") as imgf:
                b64 = base64.b64encode(imgf.read()).decode("ascii")
                bg_uri = f"data:image/png;base64,{b64}"

        timeline.append({
            "index": idx,
            "start": round(cursor, 3),
            "end": round(cursor + dur, 3),
            "headline": s.get("headline", ""),
            "tag": s.get("tag", "STAGE"),
            "character_action": s.get("character_action", "stride_confident"),
            "weather_fx": s.get("weather_fx", "dust_motes"),
            "bg_uri": bg_uri
        })
        cursor += dur

    return total_dur, timeline, bg_generated_count


def perintahkan_tari_render_reel(data_naskah, state):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(GENERATED_JOBS_DIR, exist_ok=True)

    width, height, fps = 1080, 1920, 24
    ts = waktu_wib().strftime("%Y%m%d_%H%M%S")
    temp_audio = os.path.abspath(f"temp_fb_audio_{ts}.mp3")
    temp_timeline = os.path.abspath(f"temp_fb_timeline_{ts}.json")
    temp_bg_dir = os.path.abspath(f"temp_fb_bgs_{ts}")
    tari_script_path = os.path.abspath(os.path.join(GENERATED_JOBS_DIR, f"tari_fb_job_{ts}.py"))
    out_mp4 = os.path.abspath(os.path.join(OUTPUT_DIR, f"motion_pulse_reel_{ts}.mp4"))
    ffmpeg_bin = get_ffmpeg_exe()

    update_crew(state, "tari", "Working", "Membuat vocal AI & melukis 8 latar 2D sinematik...")
    art_style = data_naskah.get("art_style", ART_STYLES_2D[0])
    total_dur, timeline, bg_ok_count = asyncio.run(
        _buat_audio_dan_timeline(data_naskah["segments"], temp_audio, temp_bg_dir, art_style)
    )
    simpan_json(temp_timeline, timeline)
    tambah_log(state, f"Tari melukis {bg_ok_count}/{len(timeline)} latar ilustrasi 2D AI untuk layer background.")

    timeline_preview = [
        {k: v for k, v in item.items() if k != "bg_uri"}
        for item in timeline[:3]
    ]

    catatan_error = ""
    sukses = False

    for percobaan in range(1, 4):
        update_crew(state, "tari", "Working", f"Tari merakit animasi karakter 2D Hybrid ({percobaan}/3)...")

        bagian_fix = ""
        if catatan_error:
            bagian_fix = f"""
YOUR PREVIOUS SCRIPT FAILED WITH THIS ERROR:
{catatan_error}
Fix the bug completely and keep the script compact (~360-440 lines total)!
"""

        perintah_ke_tari = f"""
You are TARI, an autonomous 2D motion-graphics director for "{CHANNEL_NAME}" Facebook Reels.
Write a COMPLETE, COMPACT (~360 to 440 lines total, NEVER exceeding 500 lines), standalone Python 3 script that renders a **HYBRID 2D ANIMATED REEL** (9:16 vertical, {len(timeline)} scenes).

HARDCODE THESE EXACT CONSTANTS IN PYTHON:
- TIMELINE_PATH = {json.dumps(temp_timeline)}
- AUDIO_PATH = {json.dumps(temp_audio)}
- OUTPUT_MP4 = {json.dumps(out_mp4)}
- FFMPEG_BIN = {json.dumps(ffmpeg_bin)}
- WIDTH = {width}
- HEIGHT = {height}
- FPS = {fps}
- TOTAL_DUR = {total_dur:.3f}
- ACCENT_HEX = {json.dumps(data_naskah.get("accent_hex", "#38BDF8"))}

EPISODE BRIEF:
- Topic: {json.dumps(data_naskah.get("topic", ""))}
- Art Style: {json.dumps(art_style)}
- Segments metadata preview (full list including base64 `bg_uri` images is inside `TIMELINE_PATH` — load `TIMELINE_PATH` at runtime and pass `json.dumps(timeline)` into the HTML!):
{json.dumps(timeline_preview, indent=2)}
{bagian_fix}

HYBRID 2D VISUAL ARCHITECTURE (CRITICAL — NO 3D, NO STICKMEN):
1. **Layer 1 — AI 2D Background Image + 2.5D Parallax Camera**:
   - Each segment in `TIMELINE_PATH` has `bg_uri` (a `data:image/png;base64,...` 2D illustration). Preload all `Image()` objects in JS before rendering frames!
   - If `seg.bg_uri` is empty for any segment, draw a rich multi-layered 2D procedural painterly sky, distant mountains/city silhouette, and textured ground path as fallback.
   - Apply smooth Ken Burns slow zoom (1.03x to 1.13x) and subtle horizontal parallax pan (`ctx.drawImage`) plus a subtle dark vignette gradient at top & bottom so text and character pop cleanly.
2. **Layer 2 — Expressive Full-Bodied 2D Character Rig (Animated in Foreground)**:
   - Draw a stylized, expressive 2D human character (NOT a stickman!) standing/moving along the ground plane (`y ~ 1380px`):
     * Detailed 2D head with expressive eyes that blink periodically, dynamic eyebrows, hair strands that sway smoothly with movement/wind, casual t-shirt (kaos oblong) with shading/rim-light matching `ACCENT_HEX`, articulated torso lean, upper/lower arms with hands, upper/lower legs with shoes, and soft contact shadow on the ground.
   - Animate distinct, smooth, lifelike poses based on `seg.character_action`:
     * `"walk_heavy"`: hunched shoulders, slow heavy footsteps, head tilted down.
     * `"push_obstacle"`: leaning forward at 35 degrees, hands braced against a translucent glowing 2D energy/glass barrier with ripple rings.
     * `"step_back_think"`: stepping backward, hand raised to chin, upward lightbulb/clarity aura pulsing.
     * `"climb_up"`: ascending stepped 2D stone/light platforms upward across the frame.
     * `"leap_gap"`: dynamic squash-and-stretch jump arc across a glowing chasm with trailing motion lines.
     * `"stride_confident"`: upright chest, brisk rhythmic walk cycle, warm rim light glowing brighter.
     * `"stand_horizon"`: standing tall facing forward/horizon, hair & shirt gently fluttering in the breeze, radiant sunrise/clarity halo.
3. **Layer 3 — Atmospheric Weather & Kinetic Typography**:
   - Render `seg.weather_fx` (`dust_motes`, `light_rain`, `fireflies`, `wind_streaks`) across the scene.
   - Top segmented progress bar, uppercase `seg.tag` pill, bold kinetic `seg.headline` in the upper-middle safe zone (`top: 270px` with dark translucent backdrop blur/shadow for high readability), and subtle `@MotionPulse` watermark at `bottom: 130px`.
4. **FAST JPEG PIPE TO FFMPEG**:
   - Launch Chromium via `playwright.async_api.async_playwright` with `args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]` and `viewport={{"width": WIDTH, "height": HEIGHT}}, device_scale_factor=1`.
   - Pipe JPEG screenshots (`quality=88, animations="disabled"`) directly to FFmpeg:
     `[FFMPEG_BIN, "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(FPS), "-i", "-", "-i", AUDIO_PATH, "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.016:d={{TOTAL_DUR+1:.2f}}", "-filter_complex", "[2:a]lowpass=f=320,volume=0.30[amb];[1:a][amb]amix=inputs=2:duration=first[aout]", "-map", "0:v", "-map", "[aout]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-crf", "22", "-c:a", "aac", "-b:a", "160k", "-shortest", OUTPUT_MP4]`
5. **ZERO SYNTAX ERROR RULES**:
   - NEVER embed the timeline JSON manually in Python; always read `TIMELINE_PATH` at runtime.
   - NEVER use Python f-strings (`f'''...'''` or `f\"\"\"...\"\"\"`) for HTML/CSS/JS; use plain `'''...'''` + `.replace(...)`.
   - Ensure every triple-quoted string `'''` is closed and output ONLY raw executable Python code (no markdown fences).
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
            catatan_error = f"SyntaxError at line {syn_err.lineno}: {syn_err.msg}. Keep the script modular (~360-430 lines) and close all triple quotes!"
            tambah_log(state, f"Percobaan Tari {percobaan}/3 gagal sintaks ({syn_err.msg}), menulis ulang...")
            continue

        tambah_log(state, f"Tari menulis kode Hybrid 2D '{os.path.basename(tari_script_path)}' ({len(kode_tari.splitlines())} baris) & merender...")
        update_crew(state, "tari", "Working", f"Merender {len(timeline)} scene Hybrid 2D...")

        hasil = subprocess.run(
            [sys.executable, tari_script_path],
            capture_output=True,
            text=True,
            timeout=600
        )

        if hasil.returncode == 0 and os.path.exists(out_mp4) and os.path.getsize(out_mp4) > 35000:
            sukses = True
            tambah_log(state, f"BERHASIL! Tari merender Reel Hybrid 2D {total_dur:.1f}s ({len(timeline)} scene, {bg_ok_count} ilustrasi AI).")
            break
        else:
            catatan_error = (hasil.stderr or hasil.stdout or "Unknown execution error")[-1500:]
            tambah_log(state, f"Percobaan Tari {percobaan}/3 menemui error, memperbaiki kode...")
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
    if os.path.exists(temp_bg_dir):
        shutil.rmtree(temp_bg_dir, ignore_errors=True)

    if not sukses:
        raise RuntimeError(f"Tari gagal menyelesaikan render setelah 3 percobaan. Error: {catatan_error[:300]}")

    update_crew(state, "tari", "Standby", "Video Reel Hybrid 2D siap upload!")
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
        "raka": {"name": "Raka", "role": f"{CHANNEL_NAME} Analogy Lead", "division": "Riset Problem Solving & Gaya Seni 2D", "status": "Standby", "bubble": "Siap meriset analogi Hybrid 2D"},
        "tari": {"name": "Tari", "role": "Autonomous Hybrid 2D & Voice Coder", "division": "Ilustrasi Latar AI + Rigging Karakter 2D", "status": "Standby", "bubble": "Menunggu konsep dari Raka"},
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
    tambah_log(state, f"Bos Jem memerintahkan Raka & Tari memproduksi Facebook Reel Hybrid 2D #{reel_ke}/{TARGET_REELS_HARIAN} untuk {CHANNEL_NAME}...")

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
            f"• Gaya Seni 2D: {data_naskah.get('art_style', '-')[:65]}...\n"
            f"• Jumlah Adegan: {len(data_naskah['segments'])} scene Hybrid 2D + Vocal AI\n"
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
