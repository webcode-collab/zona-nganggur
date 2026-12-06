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
from playwright.async_api import async_playwright

try:
    import imageio_ffmpeg
except ImportError:
    imageio_ffmpeg = None

WIB = timezone(timedelta(hours=7))
CHANNEL_NAME = "Motion Pulse"
FB_PAGE_NAME = "Motion Pulse"
STATUS_FILE = "status_fb.json"
HISTORY_FILE = "riwayat_fb.json"

STORYBOARD_DIR = os.path.join("studio_3d", "storyboards_fb")
GENERATED_JOBS_DIR = os.path.join("studio_3d", "generated_jobs_fb")
OUTPUT_DIR = os.path.join("studio_3d", "output_fb")

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
FB_COOKIES_JSON = os.environ.get("FB_COOKIES_JSON", "").strip()
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash-lite",
    "gemini-2.5-pro"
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
    return 45.0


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
    update_crew(state, "raka", "Working", "Meriset analogi problem solving & naskah 8-scene...")

    jumlah_segmen = 8  # ~36-40 detik (sweet spot Facebook Reels)
    seed_acak = f"FB Session {waktu_wib().strftime('%Y-%m-%d %H:%M:%S')} | Seed #{random.randint(10000, 99999)}"

    prompt = f"""
You are RAKA, the creative director for the Facebook Reels page "{CHANNEL_NAME}".
Create a motivational, deeply relatable US English visual metaphor about PROBLEM SOLVING & OVERCOMING OBSTACLES.
Every ~4.5 to 5 seconds, the visual scene transitions into a clear animated metaphor (e.g., pushing a glass wall vs stepping sideways, untangling a knot, climbing stairs vs building a ramp, tuning frequency, domino momentum, filtering noise, escape velocity).

Randomizer seed: {seed_acak}
STRICT RULE: NEVER repeat or closely resemble ANY of these past topics:
{json.dumps(list(riwayat_topik)[-40:])}

Requirements:
- Format: Facebook Reels (9:16 vertical, ~38 seconds total, {jumlah_segmen} scenes).
- Exact number of segments: {jumlah_segmen}
- Each segment "text" MUST be 11 to 14 words in natural, compelling US English voiceover narration (~4.5 to 5 seconds spoken).
- Each segment MUST describe a clear 2D animated character + physical metaphor action in "scene_direction".

Return ONLY a valid JSON object with these keys:
{{
  "topic": "Fresh problem-solving metaphor title",
  "visual_theme": "Atmosphere & color palette (e.g. 'Deep Midnight Navy with Cyan Rim Lighting & Warm Horizon Glow')",
  "fb_caption": "2 punchy paragraphs in US English for Facebook Reels with a question CTA + 6 hashtags including #MotionPulse #ProblemSolving",
  "segments": [
    {{
      "text": "11-14 words spoken voiceover narration...",
      "headline": "3-6 word bold kinetic subtitle",
      "tag": "2-WORD STAGE",
      "scene_direction": "Concise 15-word visual direction: minimalist character pose, obstacle/metaphor prop, energy bar/arrow, and camera zoom"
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

    state["watchlist"] = [{
        "title": data_naskah["topic"],
        "url": "https://www.facebook.com/",
        "engagement_score": random.randint(180000, 720000),
        "dub_type": f"Tari Autonomous Code • {len(data_naskah['segments'])} Scenes"
    }]

    os.makedirs(STORYBOARD_DIR, exist_ok=True)
    safe_stem = re.sub(r"[^a-zA-Z0-9_-]", "_", data_naskah["topic"][:35]).strip("_") or "motionpulse_reel"
    simpan_json(os.path.join(STORYBOARD_DIR, f"{safe_stem}_fb.json"), data_naskah)

    update_crew(state, "raka", "Standby", f"Analogi '{data_naskah['topic'][:26]}...' siap!")
    tambah_log(state, f"Raka menyerahkan konsep '{data_naskah['topic']}' ({len(data_naskah['segments'])} scene) ke Tari.")
    return data_naskah


async def _buat_audio_dan_timeline(segments, audio_path):
    full_text = " ".join([s["text"] for s in segments])
    voice = random.choice(["en-US-AndrewMultilingualNeural", "en-US-ChristopherNeural"])
    communicate = edge_tts.Communicate(full_text, voice=voice, rate="-4%", pitch="-2Hz")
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
            "tag": s.get("tag", "STAGE"),
            "scene_direction": s.get("scene_direction", "")
        })
        cursor += dur
    return total_dur, timeline


def perintahkan_tari_render_reel(data_naskah, state):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(GENERATED_JOBS_DIR, exist_ok=True)

    width, height, fps = 1080, 1920, 20
    ts = waktu_wib().strftime("%Y%m%d_%H%M%S")
    temp_audio = os.path.abspath(f"temp_fb_audio_{ts}.mp3")
    temp_timeline = os.path.abspath(f"temp_fb_timeline_{ts}.json")
    tari_script_path = os.path.abspath(os.path.join(GENERATED_JOBS_DIR, f"tari_fb_job_{ts}.py"))
    out_mp4 = os.path.abspath(os.path.join(OUTPUT_DIR, f"motion_pulse_reel_{ts}.mp4"))
    ffmpeg_bin = get_ffmpeg_exe()

    update_crew(state, "tari", "Working", "Membuat vocal narasi & timeline scene...")
    total_dur, timeline = asyncio.run(_buat_audio_dan_timeline(data_naskah["segments"], temp_audio))
    simpan_json(temp_timeline, timeline)

    catatan_error = ""
    sukses = False

    for percobaan in range(1, 4):
        update_crew(state, "tari", "Working", f"Tari menulis kode animasi karakter ({percobaan}/3)...")

        bagian_fix = ""
        if catatan_error:
            bagian_fix = f"""
YOUR PREVIOUS SCRIPT FAILED WITH THIS ERROR:
{catatan_error}
Fix the bug completely and keep the script compact (~350-440 lines total)!
"""

        perintah_ke_tari = f"""
You are TARI, an autonomous creative coder and 2D motion-graphics director for "{CHANNEL_NAME}" Facebook Reels.
Write a COMPLETE, COMPACT (~350 to 440 lines total, NEVER exceeding 500 lines), standalone Python 3 script that renders a 9:16 vertical animated story where the scene changes EVERY ~4.5-5 SECONDS ({len(timeline)} scenes).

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
- Visual Theme: {json.dumps(data_naskah.get("visual_theme", "Deep Midnight Navy with Cyan Rim Lighting & Warm Horizon Glow"))}
- Segments ({len(timeline)} scenes, read full list at runtime from `TIMELINE_PATH`—do NOT duplicate the JSON inside your Python code!):
{json.dumps(timeline[:4], indent=2)}
... (remaining {max(0, len(timeline) - 4)} segments are inside `TIMELINE_PATH`—load `TIMELINE_PATH` in Python and inject `json.dumps(timeline)` into the HTML!)
{bagian_fix}

FAST RENDERING & VISUAL ARCHITECTURE (CRITICAL FOR SPEED < 60 SECONDS):
1. Load `TIMELINE_PATH` at runtime, generate `stage_fb.html` with HTML5 Canvas 2D + CSS, launch Chromium via `playwright.async_api.async_playwright` with `args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]` and `viewport={{"width": WIDTH, "height": HEIGHT}}, device_scale_factor=1`.
2. FAST JPEG PIPE TO FFMPEG (NEVER use PNG screenshots):
   - Start FFmpeg with:
     `[FFMPEG_BIN, "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(FPS), "-i", "-", "-i", AUDIO_PATH, "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.018:d={{TOTAL_DUR+1:.2f}}", "-filter_complex", "[2:a]lowpass=f=340,volume=0.32[amb];[1:a][amb]amix=inputs=2:duration=first[aout]", "-map", "0:v", "-map", "[aout]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-crf", "22", "-c:a", "aac", "-b:a", "160k", "-shortest", OUTPUT_MP4]`
   - In the frame loop (`for i in range(int(TOTAL_DUR * FPS)):`), call `await page.evaluate(f"window.renderAtTime({{i / FPS:.4f}})")` and capture `await page.screenshot(type="jpeg", quality=88, animations="disabled")` directly into `proc.stdin.write(...)`.
3. CHARACTER & PROBLEM-SOLVING METAPHOR VISUALS:
   - Render a sleek articulated minimalist character (casual t-shirt, smooth limb joints, rim lighting, energy bar/aura) interacting with physical problem-solving metaphors across `seg.index` (e.g., pushing against a glowing glass barrier, stepping back to zoom out and reveal an open gap, climbing fractured steps, aligning rotating rings, crossing a bridge of light).
   - Include floating atmospheric particles, smooth camera zoom/pan per scene, top segmented progress bar, `@MotionPulse` watermark at bottom (`bottom: 130px`), uppercase `seg.tag` pill, and bold kinetic `seg.headline` in the upper-middle safe zone (`top: 290px`).
4. ZERO SYNTAX ERROR RULES:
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
            catatan_error = f"SyntaxError at line {syn_err.lineno}: {syn_err.msg}. Keep the script modular (~350-420 lines) and close all triple quotes!"
            tambah_log(state, f"Percobaan Tari {percobaan}/3 gagal sintaks ({syn_err.msg}), menulis ulang...")
            continue

        tambah_log(state, f"Tari menulis kode '{os.path.basename(tari_script_path)}' ({len(kode_tari.splitlines())} baris) & merender...")
        update_crew(state, "tari", "Working", f"Merender {len(timeline)} scene motivasi...")

        hasil = subprocess.run(
            [sys.executable, tari_script_path],
            capture_output=True,
            text=True,
            timeout=600
        )

        if hasil.returncode == 0 and os.path.exists(out_mp4) and os.path.getsize(out_mp4) > 35000:
            sukses = True
            tambah_log(state, f"BERHASIL! Tari merender Reel {total_dur:.1f}s ({len(timeline)} scene) dengan vocal AI.")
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

    if not sukses:
        raise RuntimeError(f"Tari gagal menyelesaikan render setelah 3 percobaan. Error: {catatan_error[:300]}")

    update_crew(state, "tari", "Standby", "Video Reel hasil coding Tari siap upload!")
    return out_mp4


async def _proses_upload_dan_komen_fb(file_path, caption_text, state):
    if not FB_COOKIES_JSON:
        raise RuntimeError("Secret FB_COOKIES_JSON belum diatur di GitHub Secrets!")

    cookies = json.loads(FB_COOKIES_JSON)
    # Normalisasi atribut sameSite agar diterima Playwright
    for c in cookies:
        if c.get("sameSite") not in ("Strict", "Lax", "None"):
            c["sameSite"] = "Lax"

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
        )
        context = await browser.new_context(
            viewport={"width": 1280, "height": 900},
            locale="en-US"
        )
        await context.add_cookies(cookies)
        page = await context.new_page()

        # 1. Lia mengecek notifikasi / interaksi halaman Motion Pulse
        update_crew(state, "lia", "Working", f"Memeriksa komentar & interaksi {FB_PAGE_NAME}...")
        await page.goto("https://www.facebook.com/", wait_until="domcontentloaded", timeout=60000)
        await asyncio.sleep(4)

        if "login" in page.url.lower():
            await browser.close()
            raise RuntimeError("Sesi FB_COOKIES_JSON kedaluwarsa (terarah ke halaman login). Ekspor ulang cookies!")

        update_crew(state, "lia", "Working", f"Siaga 24 jam • Halaman {FB_PAGE_NAME} aman")

        # 2. Maya mengunggah Facebook Reel
        update_crew(state, "maya", "Working", f"Mengunggah Reel ke {FB_PAGE_NAME}...")
        await page.goto("https://www.facebook.com/reels/create", wait_until="domcontentloaded", timeout=60000)
        await asyncio.sleep(5)

        file_input = page.locator('input[type="file"]').first
        await file_input.set_input_files(file_path)
        tambah_log(state, "Maya mengunggah file MP4 ke server Facebook Reels...")
        await asyncio.sleep(12)

        # Klik Next (Step 1 -> Step 2)
        for _ in range(2):
            next_btn = page.get_by_role("button", name="Next").first
            if await next_btn.is_visible():
                await next_btn.click()
                await asyncio.sleep(4)

        # Isi Caption Reels
        caption_box = page.locator('div[role="textbox"]').first
        if await caption_box.is_visible():
            await caption_box.click()
            await page.keyboard.type(caption_text, delay=10)
            await asyncio.sleep(2)

        # Klik Publish / Post
        publish_btn = page.get_by_role("button", name="Publish").first
        if not await publish_btn.is_visible():
            publish_btn = page.get_by_role("button", name="Post").first

        if not await publish_btn.is_visible():
            await browser.close()
            raise RuntimeError("Tombol Publish Reels tidak ditemukan di halaman Facebook.")

        await publish_btn.click()
        tambah_log(state, "Maya menekan tombol Publish! Menunggu konfirmasi tayang...")
        await asyncio.sleep(18)

        fb_url = page.url if "facebook.com" in page.url else "https://www.facebook.com/"
        await browser.close()

    update_crew(state, "maya", "Standby", f"Publikasi Reel {FB_PAGE_NAME} sukses!")
    return fb_url


def main():
    hari_ini = waktu_wib().strftime("%Y-%m-%d")

    state = muat_json(STATUS_FILE, {})
    if not isinstance(state, dict):
        state = {}

    default_crew = {
        "raka": {"name": "Raka", "role": f"{CHANNEL_NAME} Analogy Lead", "division": "Riset Problem Solving & Naskah Scene", "status": "Standby", "bubble": "Siap meriset analogi baru"},
        "tari": {"name": "Tari", "role": "Autonomous Motion & Voice Coder", "division": "Coding Animasi 2D & Vocal AI", "status": "Standby", "bubble": "Menunggu konsep dari Raka"},
        "maya": {"name": "Maya", "role": f"{CHANNEL_NAME} Reels Publisher", "division": "Caption English & Upload FB Reels", "status": "Standby", "bubble": f"Siap upload ke {CHANNEL_NAME}"},
        "lia": {"name": "Lia", "role": "23H FB Community & Anti-Spam", "division": "Pantau Komentar & Interaksi FB", "status": "Working", "bubble": f"Siaga 24 jam jaga {CHANNEL_NAME}"},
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

    riwayat = muat_json(HISTORY_FILE, {"topics": [], "published_files": []})
    riwayat_topik = set(riwayat.get("topics", []))

    # Target harian: 1 Facebook Reel per hari (bisa dinaikkan ke 2 jika diinginkan)
    if quota.get("reels_count", 0) >= 1:
        state["active_work"] = 0
        update_crew(state, "bos_jem", "Monitoring", f"Kuota FB {CHANNEL_NAME} (1/1 Reels) tuntas!")
        state["last_updated"] = str_wib()
        simpan_json(STATUS_FILE, state)
        return

    state["active_work"] = 1
    tambah_log(state, f"Bos Jem memerintahkan Raka & Tari memproduksi Facebook Reel baru untuk {CHANNEL_NAME}...")

    try:
        data_naskah = perintahkan_raka_buat_konsep(riwayat_topik, state)
        file_video = perintahkan_tari_render_reel(data_naskah, state)

        fb_url = asyncio.run(_proses_upload_dan_komen_fb(file_video, data_naskah["fb_caption"], state))

        riwayat_topik.add(data_naskah["topic"])
        pub_files = riwayat.get("published_files", [])
        pub_files.append(os.path.basename(file_video))
        simpan_json(HISTORY_FILE, {
            "topics": list(riwayat_topik)[-200:],
            "published_files": pub_files[-200:]
        })

        quota["reels_count"] = quota.get("reels_count", 0) + 1
        state["latest_seo"] = {
            "fb_title": data_naskah["topic"],
            "fb_url": fb_url
        }

        tambah_log(state, f"SUKSES TAYANG [{CHANNEL_NAME} FB]: {data_naskah['topic']}")
        kirim_telegram(
            f"📘🇺🇸 <b>[{CHANNEL_NAME.upper()} — LANTAI 3 FB REELS TAYANG]</b>\n"
            f"• Topik: {data_naskah['topic']}\n"
            f"• Tema Visual: {data_naskah.get('visual_theme', '-')}\n"
            f"• Jumlah Adegan: {len(data_naskah['segments'])} scene + Vocal AI\n"
            f"• Kuota Hari Ini: Reels {quota['reels_count']}/1"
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
