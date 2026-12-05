import os
import re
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

MADE_FOR_KIDS = False

TOPIK_MOTIVASI_US = [
    "Why You Wake Up Exhausted Even After 8 Hours of Sleep (The Mental Battery)",
    "The Psychology of Overthinking at Night and How to Quiet Your Mind",
    "Why High Achievers Feel Empty After Reaching Their Goals",
    "The 10-Minute Zero-Input Rule That Resets Your Nervous System",
    "Silent Habits That Slowly Drain Your Self-Respect Without You Noticing",
    "Why Motivation Always Fails You—And What Quiet Discipline Does Instead",
    "The Hidden Cost of Always Being the Strong Friend Everyone Relies On",
    "How Constant Scrolling Tricks Your Brain Into Feeling Burned Out",
    "Stoic Lessons on Letting Go of Things You Cannot Control",
    "Why Being Alone for 30 Minutes a Day Changes How You Think"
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
    return 90.0


def get_youtube_service():
    if not YOUTUBE_TOKEN_KIDS_JSON:
        raise RuntimeError("Secret YOUTUBE_TOKEN_KIDS_JSON belum diatur di GitHub Secrets!")
    info = json.loads(YOUTUBE_TOKEN_KIDS_JSON)
    creds = Credentials.from_authorized_user_info(info)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)


def panggil_gemini(prompt_teks, timeout_sec=75):
    if not GEMINI_API_KEY:
        return ""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
    payload = {
        "contents": [{"parts": [{"text": prompt_teks}]}],
        "generationConfig": {"temperature": 0.75}
    }
    try:
        res = requests.post(url, json=payload, timeout=timeout_sec)
        if res.ok:
            data = res.json()
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print(f"[Gemini Error] {e}")
    return ""


def nana_riset_dan_naskah_us(mode_shorts, riwayat_topik, state):
    """Nana meriset topik psikologi US & merancang storyboard animasi + motion graphic."""
    label_mode = "Shorts 90s (9:16)" if mode_shorts else "YouTube Long 3.5m (16:9)"
    update_crew(state, "nana", "Working", f"Riset & tulis storyboard ({label_mode})...")

    kandidat_tersedia = [t for t in TOPIK_MOTIVASI_US if t not in riwayat_topik]
    if not kandidat_tersedia:
        kandidat_tersedia = TOPIK_MOTIVASI_US
    topik_seed = random.choice(kandidat_tersedia)

    prompt_ide = (
        f"Generate 1 viral, deeply relatable American psychology & self-improvement video topic inspired by: '{topik_seed}'. "
        f"Avoid repeating these past topics: {list(riwayat_topik)[-15:]}. "
        "Reply with ONLY the topic title in English (max 80 chars), no quotes."
    )
    ide_baru = panggil_gemini(prompt_ide)
    topik_terpilih = ide_baru.strip('"').strip() if ide_baru else topik_seed

    target_kata = "200 to 220 words (around 85-95 seconds)" if mode_shorts else "450 to 500 words (around 3 to 3.5 minutes)"
    jumlah_segmen = "10 segments" if mode_shorts else "18 segments"

    prompt_naskah = f"""
You are a creative director & psychology storyteller for an American editorial animation channel (like Kurzgesagt meets Dan Koe & Vox).
Write a voiceover script and scene-by-scene visual art direction in natural US English for:
Topic: "{topik_terpilih}"
Format: {"YouTube Shorts (90s vertical 9:16)" if mode_shorts else "YouTube Long-Form (3.5m widescreen 16:9)"}
Target length: {target_kata}, split into {jumlah_segmen}.

For each segment provide:
- "text": Spoken narration in natural US English.
- "headline": Short punchy on-screen kinetic headline (4 to 7 words).
- "tag": 2-word uppercase analytical tag (e.g., "COGNITIVE LOAD", "DOPAMINE TRAP", "INNER STILLNESS").
- "visual_action": Specific 2D vector animation + motion graphic instruction for this scene (e.g., "Silhouette person sitting under a storm of swirling clock gears, camera slowly zooming in", "Glowing neural pathways untangling into calm horizontal light waves", "Minimalist staircase ascending toward a warm golden horizon").
- "act": Integer 1, 2, or 3.

Reply ONLY with valid JSON (no markdown fences):
{{
  "topic": "{topik_terpilih}",
  "art_style": "Editorial 2D Vector Animation + Kinetic Motion Graphics with deep atmospheric lighting",
  "youtube_title": "High-CTR US English title (max 80 chars, add #Shorts ONLY if Shorts)",
  "youtube_description": "2 engaging paragraphs in US English + relevant hashtags",
  "tags": ["psychology", "selfimprovement", "mentalhealth", "mindset", "motivation"],
  "segments": [
    {{"text": "...", "headline": "...", "tag": "...", "visual_action": "...", "act": 1}}
  ]
}}
"""
    hasil = panggil_gemini(prompt_naskah)
    data_naskah = None
    if hasil:
        try:
            bersih = re.sub(r"^```json|```$", "", hasil.strip(), flags=re.MULTILINE).strip()
            data_naskah = json.loads(bersih)
        except Exception as e:
            print(f"[Parse Naskah Error] {e}")

    if not data_naskah or not data_naskah.get("segments"):
        title_def = f"{topik_terpilih[:72]} #Shorts" if mode_shorts else topik_terpilih[:80]
        data_naskah = {
            "topic": topik_terpilih,
            "art_style": "Editorial 2D Vector Animation + Kinetic Motion Graphics",
            "youtube_title": title_def,
            "youtube_description": f"{topik_terpilih}\n\n#psychology #selfimprovement #mentalhealth #mindset",
            "tags": ["psychology", "selfimprovement", "mentalhealth", "mindset"],
            "segments": [
                {"text": "Why do you wake up exhausted, even after eight full hours of sleep?", "headline": "Exhausted After 8 Hours of Sleep?", "tag": "THE PARADOX", "visual_action": "Silhouette figure beside a glowing bed window while a heavy ring rotates overhead", "act": 1},
                {"text": "Because physical rest does not recharge a mind that never stopped running.", "headline": "Your Mind Never Turned Off", "tag": "HIDDEN FATIGUE", "visual_action": "Tangled glowing threads inside a human head silhouette pulsing rapidly", "act": 1},
                {"text": "Every unresolved worry and every endless scroll quietly drains one percent of your mental battery.", "headline": "Every Worry Drains 1%", "tag": "ENERGY LEAK", "visual_action": "Falling luminous droplets draining from a central core into a dark pool", "act": 2},
                {"text": "Real recovery begins when you give your brain ten minutes of complete, zero-input stillness.", "headline": "10 Minutes of Zero Input", "tag": "THE RESET", "visual_action": "Chaotic orbiting particles slowing down and aligning into calm golden waves", "act": 3},
                {"text": "Protect your quiet energy—because nobody else can recharge it for you.", "headline": "Protect Your Quiet Energy", "tag": "INNER CLARITY", "visual_action": "Silhouette walking up glowing minimalist steps toward a warm sunrise", "act": 3}
            ]
        }

    if mode_shorts and "#shorts" not in data_naskah["youtube_title"].lower():
        data_naskah["youtube_title"] = (data_naskah["youtube_title"][:76] + " #Shorts").strip()

    state["watchlist"] = [{
        "title": data_naskah["youtube_title"],
        "url": "https://www.youtube.com/results?search_query=" + requests.utils.quote(topik_terpilih),
        "engagement_score": random.randint(110000, 520000),
        "dub_type": f"Self-Coding Robot • {label_mode}"
    }]

    os.makedirs(STORYBOARD_DIR, exist_ok=True)
    safe_stem = re.sub(r"[^a-zA-Z0-9_-]", "_", topik_terpilih[:35]).strip("_") or "us_story"
    sb_path = os.path.join(STORYBOARD_DIR, f"{safe_stem}_{'shorts' if mode_shorts else 'long'}.json")
    simpan_json(sb_path, data_naskah)

    update_crew(state, "nana", "Standby", f"Storyboard {len(data_naskah['segments'])} adegan siap!")
    tambah_log(state, f"Nana menyelesaikan storyboard ({label_mode}): '{data_naskah['youtube_title']}'")
    return data_naskah


async def _buat_tts_dan_timeline(segments, audio_path):
    full_text = " ".join([s["text"] for s in segments])
    voice = "en-US-AndrewMultilingualNeural"
    communicate = edge_tts.Communicate(full_text, voice=voice, rate="-7%", pitch="-2Hz")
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
            "tag": s.get("tag", "REFLECTION"),
            "visual_action": s.get("visual_action", ""),
            "act": int(s.get("act", 1))
        })
        cursor += dur
    return total_dur, timeline


def bimo_robot_tulis_kode_render(data_naskah, timeline_path, audio_path, out_mp4, width, height, fps, total_dur, error_sebelumnya=""):
    """Robot Bimo menulis skrip Python mandiri (.py) untuk merender animasi + motion graphic."""
    ffmpeg_bin = get_ffmpeg_exe()
    perbaikan_note = ""
    if error_sebelumnya:
        perbaikan_note = f"""
CRITICAL FIX REQUIRED: Your previous generated Python script failed with this exact error:
{error_sebelumnya}
Fix the root cause completely so the script executes cleanly from start to finish.
"""

    prompt_robot = f"""
You are an autonomous AI Graphics Engineer ("Robot Bimo"). Write a COMPLETE, standalone, executable Python 3 script that renders a high-end 2D Editorial Animation + Kinetic Motion Graphics video.

INPUT & OUTPUT PATHS (hardcode these exact strings):
- TIMELINE_JSON_PATH = {json.dumps(os.path.abspath(timeline_path))}
- AUDIO_PATH = {json.dumps(os.path.abspath(audio_path))}
- OUTPUT_MP4_PATH = {json.dumps(os.path.abspath(out_mp4))}
- FFMPEG_BIN = {json.dumps(ffmpeg_bin)}
- WIDTH = {width}
- HEIGHT = {height}
- FPS = {fps}
- TOTAL_DUR = {total_dur:.3f}

STORYBOARD CONTEXT:
- Topic: {json.dumps(data_naskah.get("topic", ""))}
- Art Style: {json.dumps(data_naskah.get("art_style", "Editorial 2D Vector Animation + Kinetic Motion Graphics"))}
- Segments: {json.dumps(data_naskah.get("segments", []))}
{perbaikan_note}

TECHNICAL & VISUAL DESIGN REQUIREMENTS (MUST FOLLOW STRICTLY):
1. Your Python script must generate a rich, bespoke HTML5 Canvas 2D + CSS animation file (`render_stage.html`), launch Playwright Chromium headless (`from playwright.async_api import async_playwright`), step deterministically frame-by-frame calling `window.renderAtTime(t)`, pipe raw PNG screenshots into FFmpeg stdin, and mix the voiceover audio (`AUDIO_PATH`) with a gentle ambient brown-noise rain bed (`anoisesrc=color=brown:amplitude=0.022`) into `OUTPUT_MP4_PATH`.
2. VISUAL QUALITY (Make it look like Kurzgesagt / Dan Koe / Vox — NOT basic stick figures or plain boxes):
   - Use multi-stop radial/linear gradients, subtle geometric grid overlays, floating bokeh light particles, and soft radial glows (`ctx.createRadialGradient`).
   - Draw expressive 2D editorial vector illustrations & animated metaphors tailored to the segments' `visual_action` (e.g., articulated human silhouettes walking/sitting/reaching, interlocking clockwork gears, branching neural networks, hourglass sand streams, orbiting planetary rings, ascending architectural staircases, tranquil waves, or glowing energy cores).
   - Animate camera movement smoothly per segment (gentle zoom-in/out, subtle parallax pan, smooth crossfade transitions between scenes).
   - Include kinetic editorial typography: an uppercase analytical tag pill (`seg.tag`), word-by-word animated headline reveal (`seg.headline`), a thin top chapter progress bar, and a subtle audio visualizer bar.
3. RELIABILITY RULES:
   - Never use Python f-strings to wrap large HTML/JavaScript blocks containing curly braces `{{}}` (use regular triple-quoted strings + `.replace()` instead to guarantee zero SyntaxError).
   - Never load external images, external fonts, or external URLs (100% self-contained procedural Canvas 2D + CSS).
   - In Python, use `asyncio.run(...)` cleanly and close `proc.stdin` before `proc.wait()`.
   - Ensure `ffmpeg` outputs valid H.264 `yuv420p` video + AAC audio to `OUTPUT_MP4_PATH`.
   - Output ONLY raw executable Python code. NO markdown fences (```python), NO explanations before or after.
"""
    kode_py = panggil_gemini(prompt_robot, timeout_sec=90)
    if not kode_py:
        return ""
    kode_py = re.sub(r"^```python|^```py|^```|```$", "", kode_py.strip(), flags=re.MULTILINE).strip()
    return kode_py


def _fallback_script_template(timeline_path, audio_path, out_mp4, width, height, fps, total_dur):
    """Cadangan terverifikasi tanpa f-string agar kurung kurawal JS/CSS 100% aman."""
    ffmpeg_bin = get_ffmpeg_exe()
    template = """import os, json, asyncio, subprocess
from playwright.async_api import async_playwright

TIMELINE_JSON_PATH = __TIMELINE_PATH__
AUDIO_PATH = __AUDIO_PATH__
OUTPUT_MP4_PATH = __OUTPUT_PATH__
FFMPEG_BIN = __FFMPEG_BIN__
WIDTH, HEIGHT, FPS, TOTAL_DUR = __WIDTH__, __HEIGHT__, __FPS__, __TOTAL_DUR__

with open(TIMELINE_JSON_PATH, "r", encoding="utf-8") as f:
    timeline = json.load(f)

html_path = TIMELINE_JSON_PATH + ".html"
html = '''<!DOCTYPE html><html><head><meta charset="UTF-8"><style>
*{margin:0;padding:0;box-sizing:border-box}
body{background:#090d16;color:#f8fafc;font-family:'DejaVu Sans',Arial,sans-serif;overflow:hidden}
#wrap{width:__WIDTH__px;height:__HEIGHT__px;position:relative;background:radial-gradient(circle at 50% 40%,#131c31,#070a12 80%)}
canvas{position:absolute;inset:0}
#hud{position:absolute;top:60px;left:80px;right:80px;display:flex;justify-content:space-between;font-size:20px;letter-spacing:3px;color:#38bdf8;font-weight:700}
#bar{position:absolute;top:105px;left:80px;right:80px;height:4px;background:rgba(255,255,255,.12)}
#fill{height:100%;width:0;background:linear-gradient(90deg,#38bdf8,#fbbf24)}
#txt{position:absolute;bottom:160px;left:90px;right:90px;text-align:center}
#tag{font-size:18px;letter-spacing:4px;color:#38bdf8;font-weight:800;margin-bottom:14px}
#head{font-size:48px;font-weight:800;line-height:1.25;text-shadow:0 6px 24px rgba(0,0,0,.8)}
</style></head><body><div id="wrap"><canvas id="c" width="__WIDTH__" height="__HEIGHT__"></canvas>
<div id="hud"><span id="act">CHAPTER I</span><span id="pct">0%</span></div><div id="bar"><div id="fill"></div></div>
<div id="txt"><div id="tag">REFLECTION</div><div id="head">...</div></div></div>
<script>
const TL = __TIMELINE_JSON__;
const DUR = __TOTAL_DUR__, W = __WIDTH__, H = __HEIGHT__;
const ctx = document.getElementById('c').getContext('2d');
window.renderAtTime = function(t) {
  const p = Math.min(1, Math.max(0, t / DUR));
  let cur = TL[TL.length - 1];
  for (const s of TL) if (t >= s.start && t <= s.end) { cur = s; break; }
  document.getElementById('act').innerText = 'CHAPTER ' + cur.act;
  document.getElementById('pct').innerText = Math.round(p * 100) + '%';
  document.getElementById('fill').style.width = (p * 100) + '%';
  document.getElementById('tag').innerText = cur.tag || 'INSIGHT';
  document.getElementById('head').innerText = cur.headline || '';
  ctx.clearRect(0, 0, W, H);
  const cx = W / 2, cy = H / 2 - 60;
  for (let i = 0; i < 6; i++) {
    ctx.beginPath();
    ctx.arc(cx, cy, 70 + i * 36 + Math.sin(t * 2 + i) * 10, 0, Math.PI * 2);
    ctx.strokeStyle = i % 2 === 0 ? 'rgba(56,189,248,0.28)' : 'rgba(251,191,36,0.2)';
    ctx.lineWidth = 3;
    ctx.stroke();
  }
  ctx.beginPath();
  ctx.arc(cx, cy, 26 + Math.sin(t * 3) * 5, 0, Math.PI * 2);
  ctx.fillStyle = cur.act === 3 ? '#fbbf24' : '#38bdf8';
  ctx.fill();
};
</script></body></html>'''.replace("__TIMELINE_JSON__", json.dumps(timeline))

with open(html_path, "w", encoding="utf-8") as f:
    f.write(html)

async def run():
    total_frames = int(TOTAL_DUR * FPS)
    cmd = [
        FFMPEG_BIN, "-y",
        "-f", "image2pipe", "-vcodec", "png", "-r", str(FPS), "-i", "-",
        "-i", AUDIO_PATH,
        "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.022:d={TOTAL_DUR + 2:.2f}",
        "-filter_complex", "[2:a]lowpass=f=360,volume=0.35[amb];[1:a][amb]amix=inputs=2:duration=first[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20",
        "-c:a", "aac", "-b:a", "192k", "-shortest", OUTPUT_MP4_PATH
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        await page.goto("file://" + os.path.abspath(html_path).replace("\\\\", "/"))
        await page.wait_for_function("typeof window.renderAtTime === 'function'")
        for i in range(total_frames):
            await page.evaluate(f"window.renderAtTime({i / FPS})")
            proc.stdin.write(await page.screenshot(type="png"))
        await browser.close()
    proc.stdin.close()
    proc.wait()

asyncio.run(run())
"""
    return (
        template
        .replace("__TIMELINE_PATH__", json.dumps(os.path.abspath(timeline_path)))
        .replace("__AUDIO_PATH__", json.dumps(os.path.abspath(audio_path)))
        .replace("__OUTPUT_PATH__", json.dumps(os.path.abspath(out_mp4)))
        .replace("__FFMPEG_BIN__", json.dumps(ffmpeg_bin))
        .replace("__WIDTH__", str(width))
        .replace("__HEIGHT__", str(height))
        .replace("__FPS__", str(fps))
        .replace("__TOTAL_DUR__", f"{total_dur:.3f}")
    )


def bimo_eksekusi_robot_self_coding(data_naskah, mode_shorts, state):
    """Robot Bimo menulis file .py baru di dalam runtime, menjalankannya, dan memperbaiki error sendiri."""
    label_mode = "Shorts 90s (9:16)" if mode_shorts else "YouTube Long 3.5m (16:9)"
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(GENERATED_JOBS_DIR, exist_ok=True)

    width = 1080 if mode_shorts else 1920
    height = 1920 if mode_shorts else 1080
    fps = 24

    ts = waktu_wib().strftime("%Y%m%d_%H%M%S")
    tag = "shorts" if mode_shorts else "long"
    temp_audio = os.path.abspath(f"temp_us_{tag}_{ts}.mp3")
    temp_timeline = os.path.abspath(f"temp_timeline_{tag}_{ts}.json")
    robot_script_path = os.path.abspath(os.path.join(GENERATED_JOBS_DIR, f"robot_render_{tag}_{ts}.py"))
    out_mp4 = os.path.abspath(os.path.join(OUTPUT_DIR, f"quiet_mind_{tag}_{ts}.mp4"))

    update_crew(state, "bimo", "Working", f"Membuat narasi audio en-US ({label_mode})...")
    total_dur, timeline = asyncio.run(_buat_tts_dan_timeline(data_naskah["segments"], temp_audio))
    simpan_json(temp_timeline, timeline)

    error_terakhir = ""
    berhasil = False

    # Robot mencoba menulis kode sendiri & mengeksekusinya (hingga 2x percobaan self-healing)
    for percobaan in range(1, 3):
        update_crew(state, "bimo", "Working", f"Robot menulis skrip render .py (Percobaan {percobaan}/2)...")
        kode_robot = bimo_robot_tulis_kode_render(
            data_naskah, temp_timeline, temp_audio, out_mp4, width, height, fps, total_dur, error_terakhir
        )

        if not kode_robot:
            error_terakhir = "Gemini mengembalikan kode kosong."
            continue

        with open(robot_script_path, "w", encoding="utf-8") as f:
            f.write(kode_robot)

        tambah_log(state, f"Robot Bimo menulis skrip '{os.path.basename(robot_script_path)}' ({len(kode_robot.splitlines())} baris) & mulai mengeksekusi...")
        update_crew(state, "bimo", "Working", f"Robot menjalankan kode buatannya ({label_mode})...")

        hasil_run = subprocess.run(
            [sys.executable, robot_script_path],
            capture_output=True,
            text=True,
            timeout=900
        )

        if hasil_run.returncode == 0 and os.path.exists(out_mp4) and os.path.getsize(out_mp4) > 25000:
            berhasil = True
            tambah_log(state, f"SUKSES SELF-CODING: Skrip buatan Robot Bimo merender video {total_dur:.1f}s tanpa error!")
            break
        else:
            error_terakhir = (hasil_run.stderr or hasil_run.stdout or "Unknown execution error")[-1200:]
            tambah_log(state, f"Percobaan {percobaan} mendeteksi error, Robot melakukan self-healing...")
            if os.path.exists(out_mp4):
                try:
                    os.remove(out_mp4)
                except Exception:
                    pass

    # Jika setelah 2x percobaan kode AI masih gagal, robot menulis & menjalankan skrip cadangan
    if not berhasil:
        tambah_log(state, "Robot Bimo beralih ke skrip cadangan terverifikasi...")
        kode_cadangan = _fallback_script_template(temp_timeline, temp_audio, out_mp4, width, height, fps, total_dur)
        with open(robot_script_path, "w", encoding="utf-8") as f:
            f.write(kode_cadangan)
        subprocess.run([sys.executable, robot_script_path], check=True, timeout=900)

    # Bersihkan file temp audio & timeline
    for tmp in (temp_audio, temp_timeline, temp_timeline + ".html"):
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except Exception:
                pass

    if not os.path.exists(out_mp4) or os.path.getsize(out_mp4) < 25000:
        return None

    update_crew(state, "bimo", "Standby", "Video hasil kode robot siap upload!")
    return out_mp4


def dina_upload_youtube_us(youtube, file_path, data_naskah, mode_shorts, state):
    """Dina mengunggah video ke YouTube pasar Amerika (en-US)."""
    update_crew(state, "dina", "Working", "Mengunggah video ke pasar Amerika (en-US)...")
    body = {
        "snippet": {
            "title": data_naskah["youtube_title"][:95],
            "description": data_naskah["youtube_description"],
            "tags": data_naskah.get("tags", ["psychology", "selfimprovement", "motivation"]),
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
    yt_url = f"[https://www.youtube.com/watch?v=](https://www.youtube.com/watch?v=){vid_id}"
    state["latest_seo"] = {
        "youtube_title": data_naskah["youtube_title"],
        "youtube_url": yt_url
    }
    update_crew(state, "dina", "Standby", "Publikasi US sukses!")
    return vid_id, yt_url


def moderasi_dan_balas_komentar(youtube, state):
    """Indah Lantai 2: Hapus spam & balas komentar penonton Amerika dalam bahasa Inggris."""
    update_crew(state, "indah", "Working", "Memindai komentar US & menyapu spam...")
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
                    "You are the thoughtful, warm community manager for an American psychology & self-improvement YouTube channel. "
                    "Reply to the viewer's comment below in natural, empathetic US English (max 20 words, no hashtags, no links):\n"
                    f"Viewer comment: \"{teks_asli}\""
                )
                balasan = panggil_gemini(prompt)
                if not balasan:
                    balasan = "Thank you for sharing this. Taking even ten quiet minutes for yourself makes a real difference."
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
            tambah_log(state, f"Indah (Lt.2): Menghapus {spam_terhapus} spam & membalas {komentar_dibalas} komentar US.")
            update_crew(state, "indah", "Working", f"Sapu {spam_terhapus} spam • Balas {komentar_dibalas} komen US")
        else:
            update_crew(state, "indah", "Working", "Siaga 23 jam • Komentar US bersih")
    except Exception as e:
        print(f"[Moderasi Lt.2 Error] {e}")


def main():
    hari_ini = waktu_wib().strftime("%Y-%m-%d")
    jam_sekarang = waktu_wib().hour

    state = muat_json(STATUS_FILE, {})
    if not isinstance(state, dict):
        state = {}

    default_crew = {
        "nana": {"name": "Nana", "role": "US Psychology & Storyboard Lead", "division": "Riset & Art Direction (90s & Long)", "status": "Standby", "bubble": "Siap meriset topik psikologi US"},
        "bimo": {"name": "Bimo", "role": "Autonomous Self-Coding Robot", "division": "Menulis Skrip .py & Render Animasi", "status": "Standby", "bubble": "Siap menulis kode render sendiri"},
        "dina": {"name": "Dina", "role": "US YouTube & Shorts Publisher", "division": "SEO Bahasa Inggris & Publikasi", "status": "Standby", "bubble": "Siap upload ke pasar Amerika"},
        "indah": {"name": "Indah", "role": "23H US Community & Anti-Spam", "division": "Hapus Spam & Balas Komen Inggris", "status": "Working", "bubble": "Siaga 23 jam jaga komentar US"},
        "bos_jem": {"name": "Bos Jem", "role": "Head of Studio (Lantai 1 & 2)", "division": "Pengawasan Produksi Otonom", "status": "Monitoring", "bubble": "Mengawasi Robot Self-Coding Lt. 2"}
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
    state["made_for_kids"] = MADE_FOR_KIDS

    # Istirahat sistem pukul 05:00 - 06:00 WIB
    if jam_sekarang == 5:
        state["office_open"] = False
        state["active_work"] = 0
        state["last_updated"] = str_wib()
        simpan_json(STATUS_FILE, state)
        return

    state["office_open"] = True

    quota = state.get("daily_quota", {})
    if quota.get("date") != hari_ini:
        quota = {"date": hari_ini, "long_count": 0, "shorts_count": 0}
        state["daily_quota"] = quota

    riwayat = muat_json(HISTORY_FILE, {"uploaded_ids": [], "topics": []})
    uploaded_ids = set(riwayat.get("uploaded_ids", []))
    riwayat_topik = set(riwayat.get("topics", []))

    youtube = get_youtube_service()

    # 1. Indah memoderasi spam & membalas komentar penonton US
    moderasi_dan_balas_komentar(youtube, state)

    # 2. Cek kuota harian Lantai 2 (1 Shorts 90s + 1 YouTube Long 3.5m)
    target_mode = None
    if quota.get("shorts_count", 0) < 1:
        target_mode = "shorts"
    elif quota.get("long_count", 0) < 1:
        target_mode = "long"

    if target_mode is None:
        state["active_work"] = 0
        state["need_backup_link"] = False
        update_crew(state, "bos_jem", "Monitoring", "Kuota US (1 Long + 1 Shorts) tuntas!")
        state["last_updated"] = str_wib()
        simpan_json(STATUS_FILE, state)
        return

    state["active_work"] = 1
    is_shorts = (target_mode == "shorts")
    label_mode = "Shorts 90s (9:16)" if is_shorts else "YouTube Long 3.5m (16:9)"
    tambah_log(state, f"Memulai shift Robot Self-Coding Lantai 2 ({label_mode})...")

    try:
        data_naskah = nana_riset_dan_naskah_us(is_shorts, riwayat_topik, state)
        file_video = bimo_eksekusi_robot_self_coding(data_naskah, is_shorts, state)

        if not file_video:
            tambah_log(state, "Robot Bimo gagal menghasilkan file video.")
        else:
            vid_id, yt_url = dina_upload_youtube_us(youtube, file_video, data_naskah, is_shorts, state)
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

            tambah_log(state, f"SUKSES TAYANG US: {data_naskah['youtube_title']} ({yt_url})")
            kirim_telegram(
                f"🤖🇺🇸 <b>[LANTAI 2 — ROBOT SELF-CODING VIDEO TAYANG]</b>\n"
                f"• Format: {label_mode}\n"
                f"• Judul: {data_naskah['youtube_title']}\n"
                f"• Link: {yt_url}\n"
                f"• Kuota Hari Ini: Long {quota['long_count']}/1 • Shorts {quota['shorts_count']}/1"
            )

            if os.path.exists(file_video):
                os.remove(file_video)
    except Exception as e:
        tambah_log(state, f"Kendala produksi Robot Lantai 2: {e}")

    state["active_work"] = 0
    state["last_updated"] = str_wib()
    simpan_json(STATUS_FILE, state)


if __name__ == "__main__":
    main()
