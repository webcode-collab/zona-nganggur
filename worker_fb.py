import os
import re
import sys
import json
import time
import math
import hashlib
import random
import shutil
import asyncio
import subprocess
from datetime import datetime, timezone, timedelta
import requests
import edge_tts
from gtts import gTTS

try:
    import imageio_ffmpeg
except ImportError:
    imageio_ffmpeg = None

WIB = timezone(timedelta(hours=7))
CHANNEL_NAME = "Motion Pulse"
FB_PAGE_NAME = "Motion Pulse"
STATUS_FILE = "status_fb.json"
HISTORY_FILE = "riwayat_fb.json"
LEARNING_FILE = "memori_fb.json"

TARGET_REELS_HARIAN = 5

STORYBOARD_DIR = os.path.join("studio_3d", "storyboards_fb")
GENERATED_JOBS_DIR = os.path.join("studio_3d", "generated_jobs_fb")
OUTPUT_DIR = os.path.join("studio_3d", "output_fb")

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
FB_PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
FB_PAGE_ACCESS_TOKEN = os.environ.get("FB_PAGE_ACCESS_TOKEN", "").strip()
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

GRAPH_API_VERSION = "v27.0"
GRAPH_BASE_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}"

FALLBACK_GEMINI_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.8-pro",
    "gemini-3.5-flash",
    "gemini-3.5-pro"
]

VISUAL_SYSTEMS = [
    {
        "name": "Swiss Editorial Split",
        "layout_mode": "editorial_split",
        "bg_mode": "paper_grid",
        "font_heading": "Impact, 'Arial Black', sans-serif",
        "bg_dark": "#090A0F",
        "bg_mid": "#141824",
        "accent": "#F97316",
        "highlight": "#FACC15",
        "host_suit": "#1E293B"
    },
    {
        "name": "Cyber Telemetry Blueprint",
        "layout_mode": "hud_frame",
        "bg_mode": "radial_radar",
        "font_heading": "'Courier New', monospace",
        "bg_dark": "#030B14",
        "bg_mid": "#081C2E",
        "accent": "#06B6D4",
        "highlight": "#22C55E",
        "host_suit": "#0F172A"
    },
    {
        "name": "Minimalist Monochrome Pop",
        "layout_mode": "full_bleed_minimal",
        "bg_mode": "clean_void",
        "font_heading": "Inter, Helvetica, Arial, sans-serif",
        "bg_dark": "#050505",
        "bg_mid": "#141414",
        "accent": "#E2E8F0",
        "highlight": "#38BDF8",
        "host_suit": "#18181B"
    },
    {
        "name": "Warm Studio Explainer",
        "layout_mode": "card_stack",
        "bg_mode": "diagonal_lines",
        "font_heading": "Georgia, serif",
        "bg_dark": "#110E0C",
        "bg_mid": "#211A15",
        "accent": "#34D399",
        "highlight": "#FBBF24",
        "host_suit": "#27272A"
    },
    {
        "name": "Neon Kinetic Stage",
        "layout_mode": "floating_stage",
        "bg_mode": "starfield_drift",
        "font_heading": "Inter, Arial, sans-serif",
        "bg_dark": "#080514",
        "bg_mid": "#160D33",
        "accent": "#C084FC",
        "highlight": "#22D3EE",
        "host_suit": "#1E1B4B"
    }
]

CHARACTER_MOODS = ["explaining", "thinking", "alert", "confident", "pointing", "celebrate"]

POLA_SPAM = re.compile(
    r"(slot|gacor|maxwin|zeus|scatter|togel|judi|depo|withdraw|situs\s*resmi|link\s*bio|crypto\s*signals|whatsapp\s*me|telegram\s*me|free\s*money|sugar\s*daddy)",
    re.IGNORECASE
)

_CACHED_ACTIVE_MODELS = []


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


def get_audio_duration_sec(filepath, ffmpeg_bin):
    ffprobe_bin = shutil.which("ffprobe")
    if ffprobe_bin:
        try:
            out = subprocess.check_output([
                ffprobe_bin, "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", filepath
            ], text=True, timeout=30).strip()
            val = float(out)
            if val > 0.5:
                return val
        except Exception:
            pass

    try:
        proc = subprocess.run([ffmpeg_bin, "-i", filepath], capture_output=True, text=True, timeout=20)
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", proc.stderr)
        if m:
            h, mn, sec = int(m.group(1)), int(m.group(2)), float(m.group(3))
            total = h * 3600 + mn * 60 + sec
            if total > 0.5:
                return total
    except Exception:
        pass
    return 4.5


# ==========================================
# MODUL SELF-LEARNING & EVOLUSI KARYAWAN
# ==========================================

def muat_memori_learning():
    default_mem = {
        "xp": {"raka": 0, "tari": 0, "maya": 0, "lia": 0},
        "angle_scores": {},
        "style_scores": {},
        "winning_hooks": [],
        "tari_lessons": [
            "Keep all coordinates inside [-340, 340] X and [-300, 300] Y.",
            "Always guard divisions with Math.max(0.001, ...).",
            "Never use roundRect inside drawCustomScene."
        ],
        "evaluated_reels": {},
        "total_custom_renders": 0,
        "total_fallback_renders": 0,
        "last_reflection": "Belum ada refleksi."
    }
    mem = muat_json(LEARNING_FILE, default_mem)
    for k, v in default_mem.items():
        mem.setdefault(k, v)
    return mem


def tambah_xp(memori, member_id, amount):
    memori["xp"][member_id] = memori["xp"].get(member_id, 0) + amount
    level = 1 + (memori["xp"][member_id] // 100)
    return level


def bos_jem_evaluasi_performa(memori, state):
    """Bos Jem menarik data engagement Reel terbaru dari Graph API untuk melatih Raka & Tari."""
    if not FB_PAGE_ID or not FB_PAGE_ACCESS_TOKEN:
        return

    update_crew(state, "bos_jem", "Monitoring", "Mengevaluasi performa Reel terbaru untuk self-learning...")
    try:
        url = f"{GRAPH_BASE_URL}/{FB_PAGE_ID}/video_reels"
        res = requests.get(
            url,
            params={
                "fields": "id,description,likes.summary(true),comments.summary(true)",
                "limit": 10,
                "access_token": FB_PAGE_ACCESS_TOKEN
            },
            timeout=20
        )
        if not res.ok:
            return

        reels = res.json().get("data", [])
        baru_dievaluasi = 0
        for r in reels:
            rid = r.get("id", "")
            likes = r.get("likes", {}).get("summary", {}).get("total_count", 0)
            comments = r.get("comments", {}).get("summary", {}).get("total_count", 0)
            score = likes + (comments * 3)
            desc = (r.get("description") or "").split("\n")[0][:90]

            prev = memori["evaluated_reels"].get(rid, {})
            if prev.get("score") != score and score > 0:
                memori["evaluated_reels"][rid] = {
                    "score": score,
                    "likes": likes,
                    "comments": comments,
                    "hook": desc
                }
                if score >= 5 and desc and desc not in memori["winning_hooks"]:
                    memori["winning_hooks"].append(desc)
                    memori["winning_hooks"] = memori["winning_hooks"][-15:]
                baru_dievaluasi += 1

        if baru_dievaluasi > 0:
            tambah_xp(memori, "raka", 15)
            tambah_log(state, f"Self-Learning: Bos Jem mengevaluasi {baru_dievaluasi} metrik Reel terbaru untuk meningkatkan insting Raka.")
    except Exception as e:
        print(f"[Learning Eval Warning] {e}")


def dapatkan_model_gemini_aktif(force_refresh=False):
    global _CACHED_ACTIVE_MODELS
    if _CACHED_ACTIVE_MODELS and not force_refresh:
        return _CACHED_ACTIVE_MODELS

    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models?key={GEMINI_API_KEY}"
        res = requests.get(url, timeout=15)
        if res.ok:
            models = res.json().get("models", [])
            kandidat = []
            for m in models:
                if "generateContent" not in m.get("supportedGenerationMethods", []):
                    continue
                nama = m.get("name", "").replace("models/", "")
                if not nama.startswith("gemini-"):
                    continue
                if any(skip in nama for skip in ("embedding", "tts", "audio", "vision", "1.0", "1.5", "2.0")):
                    continue
                if "flash" in nama or "pro" in nama:
                    kandidat.append(nama)

            def skor_model(n):
                nums = [int(x) for x in re.findall(r"\d+", n)]
                major = nums[0] if len(nums) > 0 else 0
                minor = nums[1] if len(nums) > 1 else 0
                is_flash = 1 if "flash" in n else 0
                is_exp = -1 if ("exp" in n or "preview" in n) else 0
                return (major, minor, is_flash, is_exp, n)

            kandidat.sort(key=skor_model, reverse=True)
            if kandidat:
                _CACHED_ACTIVE_MODELS = kandidat[:5]
                print(f"[Gemini Discovery] Model aktif terdeteksi: {_CACHED_ACTIVE_MODELS}")
                return _CACHED_ACTIVE_MODELS
    except Exception as e:
        print(f"[Gemini Discovery Warning] {e}")

    return list(FALLBACK_GEMINI_MODELS)


def _request_gemini(payload, timeout_sec=110):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY belum diatur!")

    kandidat_model = dapatkan_model_gemini_aktif()
    sudah_dicoba = set()
    last_err = ""

    for fase in range(2):
        for model_name in kandidat_model:
            if model_name in sudah_dicoba:
                continue
            sudah_dicoba.add(model_name)

            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={GEMINI_API_KEY}"
            for attempt in range(2):
                try:
                    res = requests.post(url, json=payload, timeout=timeout_sec)
                    if res.ok:
                        data = res.json()
                        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
                    last_err = f"[{model_name}] HTTP {res.status_code}: {res.text[:220]}"
                    if res.status_code in (429, 503):
                        time.sleep(4)
                        continue
                    break
                except Exception as e:
                    last_err = f"[{model_name}] {e}"
                    time.sleep(2)

        if fase == 0:
            kandidat_model = dapatkan_model_gemini_aktif(force_refresh=True)

    raise RuntimeError(last_err)


def panggil_gemini_json(prompt_teks, timeout_sec=100):
    payload = {
        "contents": [{"parts": [{"text": prompt_teks}]}],
        "generationConfig": {
            "temperature": 0.92,
            "responseMimeType": "application/json",
            "maxOutputTokens": 16384
        }
    }
    raw = _request_gemini(payload, timeout_sec=timeout_sec)
    raw = re.sub(r"^```json|```$", "", raw, flags=re.MULTILINE).strip()
    return json.loads(raw)


def panggil_gemini_text(prompt_teks, timeout_sec=90, temp=0.75):
    payload = {
        "contents": [{"parts": [{"text": prompt_teks}]}],
        "generationConfig": {"temperature": temp, "maxOutputTokens": 16384}
    }
    return _request_gemini(payload, timeout_sec=timeout_sec)


def perintahkan_raka_buat_konsep(riwayat_topik, riwayat_gaya, memori, state):
    raka_lvl = 1 + (memori["xp"].get("raka", 0) // 100)
    update_crew(state, "raka", "Working", f"[Lvl.{raka_lvl}] Merancang konsep unik + koreografi karakter...")

    jumlah_segmen = random.choice([7, 8, 9])
    kandidat_gaya = [g for g in VISUAL_SYSTEMS if g["name"] not in riwayat_gaya[-2:]] or VISUAL_SYSTEMS
    chosen_style = random.choice(kandidat_gaya)
    seed_acak = f"FB Session {waktu_wib().strftime('%Y-%m-%d %H:%M:%S')} | Seed #{random.randint(10000, 99999)}"

    angles = [
        "Cognitive Bias & Hidden Decision Traps",
        "Stoic & Tactical Emotional Control Under Pressure",
        "Deep Work, Attention & Dopamine Mechanics",
        "Systems Thinking & Second-Order Consequences",
        "Habit Architecture & Identity Transformation",
        "Negotiation, Leverage & Social Dynamics",
        "Mental Clarity, Overthinking & Decision Velocity"
    ]
    chosen_angle = random.choice(angles)

    winning_context = ""
    if memori.get("winning_hooks"):
        winning_context = f"\nSELF-LEARNING INSIGHTS (Hooks that performed well in past videos):\n{json.dumps(memori['winning_hooks'][-5:])}\n"

    prompt = f"""
You are RAKA (Level {raka_lvl}), the evolving creative director & motion storyboarder for "{CHANNEL_NAME}" Facebook Reels.
Create a completely original US English visual metaphor story in the domain: "{chosen_angle}".
Every post MUST feel like a brand-new video—never reuse past structures or clichés.
{winning_context}
Visual System: "{chosen_style['name']}" (Layout: {chosen_style['layout_mode']})
Randomizer seed: {seed_acak}
STRICT RULE: NEVER repeat or closely resemble ANY of these past topics:
{json.dumps(list(riwayat_topik)[-45:])}

Requirements:
- Format: Facebook Reels (9:16 vertical, {jumlah_segmen} scenes).
- Exact number of segments: {jumlah_segmen}
- Each segment "text": 10 to 13 words in crisp, natural US English voiceover narration (~4.5 seconds spoken).
- Each segment "headline": 3 to 5 punchy uppercase words (ASCII only, no emojis) with 1 "highlight_word" taken directly from the headline.
- Each segment "tag": 2-word stage label (e.g., "01 // TRAP", "02 // MECHANISM", "08 // SHIFT").
- Each segment "metric_label": short 2-3 word HUD telemetry label (e.g., "FOCUS: 14%", "SIGNAL: 99%").
- Each segment "character_mood": Choose ONE mood for our animated host character from: {json.dumps(CHARACTER_MOODS)}.
- Each segment "custom_visual_brief": Concrete geometric/vector motion choreography instructions for an HTML5 Canvas animator (specify exact shapes, physics, trajectories, counters, graphs, or object transformations).

Return ONLY a valid JSON object:
{{
  "topic": "Fresh psychological/mental-model metaphor title",
  "angle": {json.dumps(chosen_angle)},
  "art_direction": {json.dumps(chosen_style['name'])},
  "fb_caption": "2 punchy paragraphs in US English for Facebook Reels ending with an engaging question CTA + 6 hashtags including #MotionPulse #MentalModels #Psychology",
  "segments": [
    {{
      "text": "10-13 words spoken voiceover narration...",
      "headline": "3-5 PUNCHY WORDS",
      "highlight_word": "PUNCHY",
      "tag": "01 // STAGE",
      "metric_label": "SIGNAL: 98%",
      "character_mood": "explaining",
      "custom_visual_brief": "Concrete HTML5 Canvas geometric animation choreography for this exact scene..."
    }}
  ]
}}
"""
    data_naskah = None
    for coba in range(1, 4):
        try:
            data_naskah = panggil_gemini_json(prompt, timeout_sec=100)
            if data_naskah and len(data_naskah.get("segments", [])) >= 6:
                break
        except Exception as e:
            tambah_log(state, f"Raka mengulang penyusunan konsep ({coba}/3): {e}")
            time.sleep(3)

    if not data_naskah or not data_naskah.get("segments"):
        raise RuntimeError("Raka gagal membuat konsep Motion Graphic baru dari Gemini.")

    data_naskah["visual_system"] = chosen_style

    page_link = f"https://www.facebook.com/{FB_PAGE_ID}" if FB_PAGE_ID else "https://www.facebook.com/"
    state["watchlist"] = [{
        "title": data_naskah["topic"],
        "url": page_link,
        "engagement_score": random.randint(280000, 920000),
        "dub_type": f"{chosen_style['layout_mode'].upper()} • {len(data_naskah['segments'])} Scenes + Host"
    }]

    os.makedirs(STORYBOARD_DIR, exist_ok=True)
    safe_stem = re.sub(r"[^a-zA-Z0-9_-]", "_", data_naskah["topic"][:35]).strip("_") or "motionpulse_reel"
    simpan_json(os.path.join(STORYBOARD_DIR, f"{safe_stem}_fb.json"), data_naskah)

    update_crew(state, "raka", "Standby", f"[Lvl.{raka_lvl}] Konsep '{data_naskah['topic'][:18]}...' siap!")
    tambah_log(state, f"Raka (Lvl.{raka_lvl}) menyerahkan storyboard '{data_naskah['topic']}' ({chosen_style['name']}, {len(data_naskah['segments'])} scene).")
    return data_naskah


async def _sintesis_satu_segmen(teks, out_mp3, ffmpeg_bin):
    kandidat_suara = [
        "en-US-GuyNeural",
        "en-US-ChristopherNeural",
        "en-US-EricNeural",
        "en-US-AriaNeural",
        "en-US-AndrewNeural"
    ]
    random.shuffle(kandidat_suara)

    for voice in kandidat_suara[:3]:
        try:
            communicate = edge_tts.Communicate(teks, voice=voice, rate="-2%", pitch="-2Hz")
            await communicate.save(out_mp3)
            if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 1000:
                return
        except Exception as e:
            print(f"[TTS Retry] Voice {voice} gagal ({e}), mencoba fallback...")
            await asyncio.sleep(1.5)

    raw_gtts = f"{out_mp3}_raw.mp3"
    tts = gTTS(text=teks, lang="en", tld="com", slow=False)
    tts.save(raw_gtts)

    subprocess.run(
        [
            ffmpeg_bin, "-y", "-loglevel", "error",
            "-i", raw_gtts,
            "-af", "asetrate=24000*0.92,aresample=24000,atempo=1.08",
            "-c:a", "libmp3lame", "-q:a", "2",
            out_mp3
        ],
        check=True
    )
    if os.path.exists(raw_gtts):
        os.remove(raw_gtts)


async def _buat_audio_dan_timeline(segments, audio_path, ffmpeg_bin):
    temp_parts = []
    timeline = []
    cursor = 0.0

    for idx, s in enumerate(segments):
        part_mp3 = f"{audio_path}_part_{idx}.mp3"
        await _sintesis_satu_segmen(s["text"], part_mp3, ffmpeg_bin)
        dur = get_audio_duration_sec(part_mp3, ffmpeg_bin)
        temp_parts.append(part_mp3)

        mood = s.get("character_mood", "explaining")
        if mood not in CHARACTER_MOODS:
            mood = "explaining"

        timeline.append({
            "index": idx,
            "total": len(segments),
            "start": round(cursor, 3),
            "end": round(cursor + dur, 3),
            "text": s.get("text", ""),
            "headline": s.get("headline", ""),
            "highlight_word": s.get("highlight_word", ""),
            "tag": s.get("tag", f"0{idx + 1} // STAGE"),
            "metric_label": s.get("metric_label", "FOCUS: 100%"),
            "character_mood": mood,
            "custom_visual_brief": s.get("custom_visual_brief", "")
        })
        cursor += dur
        await asyncio.sleep(0.4)

    concat_list = f"{audio_path}_list.txt"
    with open(concat_list, "w", encoding="utf-8") as cf:
        for p in temp_parts:
            safe_p = p.replace("\\", "/").replace("'", "'\\''")
            cf.write(f"file '{safe_p}'\n")

    subprocess.run(
        [ffmpeg_bin, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", concat_list, "-c:a", "libmp3lame", "-q:a", "2", audio_path],
        check=True
    )

    for p in temp_parts + [concat_list]:
        if os.path.exists(p):
            os.remove(p)

    total_dur = get_audio_duration_sec(audio_path, ffmpeg_bin)
    if timeline:
        timeline[-1]["end"] = round(total_dur, 3)
    return total_dur, timeline


def _validasi_sintaks_js(js_code):
    if not js_code or "function drawCustomScene" not in js_code:
        return False, "Missing function drawCustomScene"
    if js_code.count("{") != js_code.count("}") or js_code.count("(") != js_code.count(")"):
        return False, "Unbalanced braces or parentheses"

    node_bin = shutil.which("node")
    if not node_bin:
        return True, "OK"

    tmp_js = os.path.abspath(f"tmp_check_{random.randint(10000, 99999)}.js")
    try:
        with open(tmp_js, "w", encoding="utf-8") as f:
            f.write(js_code)
        res = subprocess.run([node_bin, "--check", tmp_js], capture_output=True, text=True, timeout=15)
        if res.returncode == 0:
            return True, "OK"
        return False, (res.stderr or "Syntax error").strip()[:160]
    except Exception as e:
        return False, str(e)[:120]
    finally:
        if os.path.exists(tmp_js):
            try:
                os.remove(tmp_js)
            except Exception:
                pass


def _tari_tulis_kode_visual_unik(data_naskah, timeline, memori):
    tari_lvl = 1 + (memori["xp"].get("tari", 0) // 100)
    briefs = [
        {
            "scene_index": item["index"],
            "headline": item["headline"],
            "metric": item["metric_label"],
            "visual_brief": item["custom_visual_brief"]
        }
        for item in timeline
    ]

    lessons_text = "\n".join(f"- {l}" for l in memori.get("tari_lessons", [])[-8:])

    prompt = f"""
You are TARI (Level {tari_lvl}), an evolving HTML5 Canvas 2D motion graphics engineer.
Write ONLY a rock-solid, bug-free JavaScript function named `drawCustomScene(ctx, seg, p, t, cx, cy, cw, ch, PALETTE)` that draws bespoke vector motion graphics for EACH scene of this video.

Topic: {json.dumps(data_naskah.get("topic"))}
Visual System: {json.dumps(data_naskah.get("visual_system"))}
Scenes:
{json.dumps(briefs, indent=2)}

LEARNED ENGINEERING LESSONS FROM PAST RENDERS:
{lessons_text}

CRITICAL ANTI-BUG RULES:
1. Output ONLY raw JavaScript code defining `function drawCustomScene(ctx, seg, p, t, cx, cy, cw, ch, PALETTE) {{ ... }}`. NO markdown fences, NO backticks, NO explanations.
2. `seg.index` goes from 0 to {len(timeline) - 1}. Implement `switch (seg.index)` with a distinct case for EVERY scene index (0..{len(timeline) - 1}) plus a `default:` case.
3. Always start with `ctx.save(); ctx.translate(cx, cy);` and end with `ctx.restore();`. Draw within `[-340, 340]` on X and `[-300, 300]` on Y.
4. Use ONLY standard Canvas 2D methods (`beginPath`, `moveTo`, `lineTo`, `arc`, `rect`, `stroke`, `fill`, `rotate`, `scale`, `fillText`). Avoid `roundRect` inside `drawCustomScene`.
5. Guard all divisions (`Math.max(0.001, ...)`), declare all variables with `const`/`let`, and NEVER reference external images or DOM APIs.
6. Make animations rich, geometric, smooth (`const ease = 1 - Math.pow(1 - Math.max(0, Math.min(1, p)), 3);`), using `PALETTE.accent`, `PALETTE.highlight`, and `#FFFFFF`.
"""
    last_err = ""
    for attempt in range(2):
        raw_js = panggil_gemini_text(prompt, timeout_sec=95, temp=0.72)
        raw_js = re.sub(r"^```(?:javascript|js)?|```$", "", raw_js, flags=re.MULTILINE).strip()
        ok, err_detail = _validasi_sintaks_js(raw_js)
        if ok:
            return raw_js
        last_err = err_detail

    # Simpan pelajaran baru dari kegagalan agar Tari semakin pintar
    lesson = f"Avoid JS syntax issue: {last_err}"
    if lesson not in memori["tari_lessons"]:
        memori["tari_lessons"].append(lesson)
        memori["tari_lessons"] = memori["tari_lessons"][-12:]
    raise ValueError(f"JS buatan AI gagal lolos pemeriksaan sintaks Node.js ({last_err}).")


def _bangun_html_motion_engine(html_path, data_naskah, timeline, custom_js_code):
    vsys = data_naskah["visual_system"]
    vsys_json = json.dumps(vsys)
    timeline_json = json.dumps(timeline)
    topic_seed = int(hashlib.sha256(data_naskah.get("topic", "seed").encode("utf-8")).hexdigest()[:8], 16)

    procedural_js = f"""
function drawCustomScene(ctx, seg, p, t, cx, cy, cw, ch, PALETTE) {{
  ctx.save();
  ctx.translate(cx, cy);
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const ease = 1 - Math.pow(1 - clamp(p, 0, 1), 3);
  const smooth = p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2;
  const seed = ({topic_seed} + seg.index * 7919) >>> 0;
  const mode = (seed + seg.index) % 6;

  if (mode === 0) {{
    const rings = 3 + (seed % 3);
    ctx.fillStyle = PALETTE.highlight;
    ctx.beginPath(); ctx.arc(0, 0, 26 + Math.sin(t * 5) * 4, 0, Math.PI * 2); ctx.fill();
    for (let r = 1; r <= rings; r++) {{
      const rad = r * 72;
      ctx.strokeStyle = 'rgba(255,255,255,0.16)';
      ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.arc(0, 0, rad, 0, Math.PI * 2); ctx.stroke();
      const startA = (seed % 6) + r * 1.3 + t * (1.8 - r * 0.25);
      const ang = startA * (1 - smooth);
      ctx.fillStyle = r % 2 === 0 ? PALETTE.highlight : PALETTE.accent;
      ctx.beginPath(); ctx.arc(Math.cos(ang) * rad, Math.sin(ang) * rad, 14, 0, Math.PI * 2); ctx.fill();
    }}
  }} else if (mode === 1) {{
    const cols = 6 + (seed % 4);
    const barW = 46;
    const gap = 22;
    const totalW = cols * barW + (cols - 1) * gap;
    for (let i = 0; i < cols; i++) {{
      const ratio = ((i + 1) / cols);
      const targetH = 60 + Math.pow(ratio, 1.5) * 320;
      const curH = targetH * ease;
      const bx = -totalW / 2 + i * (barW + gap);
      ctx.fillStyle = i === cols - 1 ? PALETTE.highlight : PALETTE.accent;
      ctx.globalAlpha = 0.35 + 0.65 * ratio;
      ctx.fillRect(bx, 180 - curH, barW, curH);
    }}
    ctx.globalAlpha = 1;
  }} else if (mode === 2) {{
    ctx.strokeStyle = PALETTE.accent;
    ctx.lineWidth = 7;
    ctx.beginPath();
    const freq = 0.018 + (seed % 5) * 0.004;
    for (let x = -310; x <= 310; x += 6) {{
      const clean = Math.sin(x * freq - t * 5) * 110;
      const noise = Math.sin(x * 0.11 + t * 12) * 65 * (1 - smooth);
      const y = clean + noise;
      if (x === -310) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }}
    ctx.stroke();
  }} else if (mode === 3) {{
    const sides = 3 + ((seed + seg.index) % 6);
    for (let layer = 0; layer < 4; layer++) {{
      ctx.save();
      ctx.rotate(t * (layer % 2 === 0 ? 0.55 : -0.4) * (1 - smooth * 0.7) + layer * 0.35);
      ctx.strokeStyle = layer === 0 ? PALETTE.highlight : PALETTE.accent;
      ctx.globalAlpha = 1 - layer * 0.2;
      ctx.lineWidth = 5;
      const rad = (75 + layer * 55) * (0.4 + 0.6 * ease);
      ctx.beginPath();
      for (let s = 0; s <= sides; s++) {{
        const a = (s / sides) * Math.PI * 2;
        const px = Math.cos(a) * rad, py = Math.sin(a) * rad;
        if (s === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
      }}
      ctx.closePath(); ctx.stroke();
      ctx.restore();
    }}
  }} else if (mode === 4) {{
    const rays = 5 + (seed % 4);
    for (let i = 0; i < rays; i++) {{
      const off = (i - (rays - 1) / 2) * 58;
      ctx.strokeStyle = 'rgba(255,255,255,0.32)';
      ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(-310, off); ctx.lineTo(-30, off * 0.2); ctx.stroke();
    }}
    ctx.strokeStyle = PALETTE.accent;
    ctx.lineWidth = 5;
    ctx.beginPath(); ctx.moveTo(0, -110); ctx.lineTo(95, 80); ctx.lineTo(-95, 80); ctx.closePath(); ctx.stroke();
    ctx.strokeStyle = PALETTE.highlight;
    ctx.lineWidth = 12;
    ctx.beginPath(); ctx.moveTo(45, 0); ctx.lineTo(45 + 275 * ease, 0); ctx.stroke();
  }} else {{
    const count = 6;
    const pts = [];
    for (let i = 0; i < count; i++) {{
      const x = -260 + (i / (count - 1)) * 520;
      const y = Math.sin(i * 1.7 + (seed % 5)) * 120 - i * 22;
      pts.push({{ x, y }});
    }}
    const prog = ease * (count - 1);
    ctx.strokeStyle = PALETTE.accent;
    ctx.lineWidth = 6;
    ctx.beginPath();
    for (let i = 0; i < count; i++) {{
      if (i === 0) ctx.moveTo(pts[i].x, pts[i].y);
      else if (i <= prog) ctx.lineTo(pts[i].x, pts[i].y);
    }}
    ctx.stroke();
    for (let i = 0; i < count; i++) {{
      const on = prog >= i - 0.1;
      ctx.fillStyle = on ? PALETTE.highlight : 'rgba(255,255,255,0.25)';
      ctx.beginPath(); ctx.arc(pts[i].x, pts[i].y, on ? 18 : 11, 0, Math.PI * 2); ctx.fill();
    }}
  }}
  ctx.restore();
}}
"""

    active_scene_js = custom_js_code if custom_js_code else procedural_js

    html_code = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { background: #050810; overflow: hidden; }
  canvas { width: 1080px; height: 1920px; display: block; }
</style>
</head>
<body>
<canvas id="stage" width="1080" height="1920"></canvas>
<script>
const canvas = document.getElementById('stage');
const ctx = canvas.getContext('2d');
const W = 1080, H = 1920;

const PALETTE = __VSYS_JSON__;
const TIMELINE = __TIMELINE_JSON__;

const clamp = (v, min, max) => Math.max(min, Math.min(max, v));
const easeOutBack = t => {
  t = clamp(t, 0, 1);
  const c1 = 1.70158, c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
};

function wrapLines(text, maxWidth, font) {
  ctx.font = font;
  const words = text.split(' ');
  const lines = [];
  let current = '';
  for (const w of words) {
    const test = current ? current + ' ' + w : w;
    if (ctx.measureText(test).width > maxWidth && current) {
      lines.push(current);
      current = w;
    } else {
      current = test;
    }
  }
  if (current) lines.push(current);
  return lines;
}

// ==========================================
// KARAKTER HOST ANIMASI (Selalu tampil di tiap video)
// ==========================================
function drawHostCharacter(ctx, x, y, scale, mood, t, isSpeaking, PALETTE) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale, scale);

  const bob = Math.sin(t * 3.8) * 5;
  const headTilt = mood === 'thinking' ? -0.14 : (mood === 'pointing' ? 0.08 : Math.sin(t * 1.9) * 0.04);
  const blink = (t % 3.6) > 3.45;
  const talkAmt = isSpeaking ? (0.35 + Math.abs(Math.sin(t * 18)) * 0.65) : 0.12;

  // Aura lingkaran latar belakang karakter
  ctx.fillStyle = PALETTE.accent;
  ctx.globalAlpha = 0.14 + Math.sin(t * 4) * 0.03;
  ctx.beginPath(); ctx.arc(0, -10, 128, 0, Math.PI * 2); ctx.fill();
  ctx.globalAlpha = 1;

  // Bahu / Jaket Host
  ctx.fillStyle = PALETTE.host_suit || '#1E293B';
  ctx.strokeStyle = PALETTE.accent;
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.moveTo(-78, 118 + bob * 0.4);
  ctx.quadraticCurveTo(-82, 34 + bob, -30, 22 + bob);
  ctx.lineTo(30, 22 + bob);
  ctx.quadraticCurveTo(82, 34 + bob, 78, 118 + bob * 0.4);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // Aksen Kerah / Dasi
  ctx.fillStyle = PALETTE.highlight;
  ctx.beginPath();
  ctx.moveTo(-18, 22 + bob);
  ctx.lineTo(18, 22 + bob);
  ctx.lineTo(0, 62 + bob);
  ctx.closePath();
  ctx.fill();

  // Leher
  ctx.fillStyle = '#F2C9A5';
  ctx.fillRect(-15, -2 + bob, 30, 30);

  // Kepala dengan tilt dinamis
  ctx.save();
  ctx.translate(0, -48 + bob);
  ctx.rotate(headTilt);

  // Rambut belakang
  ctx.fillStyle = '#0F172A';
  ctx.beginPath(); ctx.arc(0, -10, 58, Math.PI, Math.PI * 2); ctx.fill();

  // Wajah
  ctx.fillStyle = '#F5D0B0';
  ctx.beginPath();
  ctx.ellipse(0, 2, 48, 54, 0, 0, Math.PI * 2);
  ctx.fill();

  // Kacamata / Visor Khas Motion Pulse
  ctx.strokeStyle = PALETTE.highlight;
  ctx.lineWidth = 4;
  ctx.fillStyle = 'rgba(255,255,255,0.12)';
  ctx.beginPath(); ctx.roundRect(-42, -16, 36, 26, 8); ctx.fill(); ctx.stroke();
  ctx.beginPath(); ctx.roundRect(6, -16, 36, 26, 8); ctx.fill(); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(-6, -4); ctx.lineTo(6, -4); ctx.stroke();

  // Mata + Kedipan Alami
  ctx.fillStyle = '#0F172A';
  if (blink) {
    ctx.fillRect(-32, -3, 18, 3);
    ctx.fillRect(14, -3, 18, 3);
  } else {
    const eyeY = mood === 'thinking' ? -6 : -3;
    ctx.beginPath(); ctx.arc(-24, eyeY, 5.5, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.arc(24, eyeY, 5.5, 0, Math.PI * 2); ctx.fill();
  }

  // Alis Ekspresif
  ctx.strokeStyle = '#0F172A';
  ctx.lineWidth = 4;
  ctx.beginPath();
  if (mood === 'alert') {
    ctx.moveTo(-36, -24); ctx.lineTo(-14, -30);
    ctx.moveTo(14, -30); ctx.lineTo(36, -24);
  } else if (mood === 'confident' || mood === 'celebrate') {
    ctx.moveTo(-36, -26); ctx.lineTo(-14, -22);
    ctx.moveTo(14, -22); ctx.lineTo(36, -26);
  } else {
    ctx.moveTo(-36, -23); ctx.lineTo(-14, -23);
    ctx.moveTo(14, -23); ctx.lineTo(36, -23);
  }
  ctx.stroke();

  // Mulut Lip-Sync Sederhana
  ctx.fillStyle = mood === 'alert' ? '#991B1B' : '#7C2D12';
  ctx.beginPath();
  if (mood === 'confident' || mood === 'celebrate') {
    ctx.arc(0, 22, 16, 0, Math.PI);
    ctx.fill();
  } else {
    ctx.ellipse(0, 25, 13, 4 + talkAmt * 8, 0, 0, Math.PI * 2);
    ctx.fill();
  }

  // Gaya Rambut Atas
  ctx.fillStyle = '#0F172A';
  ctx.beginPath();
  ctx.arc(0, -14, 52, Math.PI * 1.05, Math.PI * 1.95);
  ctx.lineTo(48, -28);
  ctx.quadraticCurveTo(0, -68, -48, -28);
  ctx.closePath();
  ctx.fill();

  ctx.restore();

  // Gestur Tangan Berdasarkan Mood
  ctx.fillStyle = '#F5D0B0';
  ctx.strokeStyle = PALETTE.accent;
  ctx.lineWidth = 3;
  if (mood === 'pointing' || mood === 'explaining') {
    const wave = Math.sin(t * 7) * 10;
    ctx.beginPath(); ctx.arc(82, 22 + wave + bob, 16, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  } else if (mood === 'thinking') {
    ctx.beginPath(); ctx.arc(28, -2 + bob, 15, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  } else if (mood === 'celebrate') {
    const jump = Math.abs(Math.sin(t * 9)) * 18;
    ctx.beginPath(); ctx.arc(-84, -18 - jump, 15, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.beginPath(); ctx.arc(84, -18 - jump, 15, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  } else if (mood === 'alert') {
    ctx.beginPath(); ctx.arc(84, -12 + Math.sin(t * 14) * 5, 15, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.fillStyle = PALETTE.highlight;
    ctx.font = '900 42px Arial, sans-serif';
    ctx.fillText('!', 76, -42 + Math.sin(t * 10) * 6);
  }

  ctx.restore();
}

__CUSTOM_SCENE_JS__

function drawDynamicBackground(t) {
  const grad = ctx.createRadialGradient(W * 0.5, H * 0.42, 80, W * 0.5, H * 0.5, 1180);
  grad.addColorStop(0, PALETTE.bg_mid);
  grad.addColorStop(1, PALETTE.bg_dark);
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, W, H);

  ctx.save();
  const mode = PALETTE.bg_mode || 'paper_grid';
  if (mode === 'radial_radar') {
    ctx.strokeStyle = 'rgba(255,255,255,0.07)';
    ctx.lineWidth = 1.5;
    for (let r = 140; r < 1100; r += 140) {
      ctx.beginPath(); ctx.arc(W / 2, H / 2, r + ((t * 25) % 140), 0, Math.PI * 2); ctx.stroke();
    }
  } else if (mode === 'diagonal_lines') {
    ctx.strokeStyle = 'rgba(255,255,255,0.06)';
    ctx.lineWidth = 2;
    const step = 64;
    const shift = (t * 24) % step;
    for (let i = -H; i < W + H; i += step) {
      ctx.beginPath(); ctx.moveTo(i + shift, 0); ctx.lineTo(i - H * 0.5 + shift, H); ctx.stroke();
    }
  } else if (mode === 'starfield_drift') {
    for (let i = 0; i < 36; i++) {
      const px = ((i * 197 + Math.sin(t * 0.4 + i) * 65) % W + W) % W;
      const py = ((i * 311 - t * (22 + (i % 4) * 8)) % H + H) % H;
      ctx.fillStyle = i % 2 === 0 ? PALETTE.accent : PALETTE.highlight;
      ctx.globalAlpha = 0.22;
      ctx.beginPath(); ctx.arc(px, py, 2 + (i % 3) * 1.5, 0, Math.PI * 2); ctx.fill();
    }
  } else if (mode === 'paper_grid') {
    ctx.strokeStyle = 'rgba(255,255,255,0.07)';
    ctx.lineWidth = 1.5;
    const step = 72;
    const offY = (t * 16) % step;
    for (let x = 0; x <= W; x += step) {
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke();
    }
    for (let y = -step + offY; y <= H; y += step) {
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke();
    }
  }
  ctx.restore();
}

window.renderAtTime = function(t) {
  ctx.clearRect(0, 0, W, H);

  let seg = TIMELINE[TIMELINE.length - 1];
  for (let i = 0; i < TIMELINE.length; i++) {
    if (t >= TIMELINE[i].start && t <= TIMELINE[i].end) {
      seg = TIMELINE[i];
      break;
    }
  }

  const dur = Math.max(0.1, seg.end - seg.start);
  const p = clamp((t - seg.start) / dur, 0, 1);
  const popIn = easeOutBack(clamp(p / 0.16, 0, 1));
  const layout = PALETTE.layout_mode || 'floating_stage';

  drawDynamicBackground(t);

  // Top Segmented Progress Bar
  const barTotalW = 920, barGap = 10;
  const segW = (barTotalW - barGap * (seg.total - 1)) / seg.total;
  const barStartX = (W - barTotalW) / 2;
  for (let i = 0; i < seg.total; i++) {
    const bx = barStartX + i * (segW + barGap);
    ctx.fillStyle = 'rgba(255,255,255,0.18)';
    ctx.beginPath(); ctx.roundRect(bx, 85, segW, 8, 4); ctx.fill();
    if (i < seg.index) {
      ctx.fillStyle = PALETTE.accent;
      ctx.beginPath(); ctx.roundRect(bx, 85, segW, 8, 4); ctx.fill();
    } else if (i === seg.index) {
      ctx.fillStyle = PALETTE.highlight;
      ctx.beginPath(); ctx.roundRect(bx, 85, segW * p, 8, 4); ctx.fill();
    }
  }

  let headY = 330;
  let cardX = 90, cardY = 520, cardW = 900, cardH = 810;
  let subY = 1445;

  if (layout === 'editorial_split') {
    cardY = 180; cardH = 740;
    headY = 1030;
    subY = 1260;
  } else if (layout === 'full_bleed_minimal') {
    cardX = 40; cardY = 470; cardW = 1000; cardH = 880;
  } else if (layout === 'hud_frame') {
    cardX = 75; cardY = 500; cardW = 930; cardH = 830;
  }

  if (layout !== 'editorial_split') {
    ctx.save();
    ctx.font = '700 25px Inter, Arial, sans-serif';
    const tagText = (seg.tag || 'STAGE').toUpperCase();
    const tagW = ctx.measureText(tagText).width + 52;
    ctx.fillStyle = 'rgba(255,255,255,0.08)';
    ctx.strokeStyle = PALETTE.accent;
    ctx.lineWidth = 2;
    ctx.beginPath(); ctx.roundRect(W / 2 - tagW / 2, 175, tagW, 48, 24); ctx.fill(); ctx.stroke();
    ctx.fillStyle = PALETTE.accent;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(tagText, W / 2, 200);
    ctx.restore();
  }

  ctx.save();
  ctx.translate(W / 2, headY + (1 - popIn) * 22);
  ctx.globalAlpha = clamp(p / 0.12, 0, 1);
  const headFont = `800 62px ${PALETTE.font_heading || 'Inter, Arial, sans-serif'}`;
  const headLines = wrapLines((seg.headline || '').toUpperCase(), 920, headFont);
  const hlWord = (seg.highlight_word || '').toUpperCase().replace(/[^A-Z0-9]/g, '');

  headLines.slice(0, 2).forEach((line, lIdx) => {
    const words = line.split(' ');
    ctx.font = headFont;
    const spaceW = ctx.measureText(' ').width;
    const totalLineW = words.reduce((acc, w, idx) => acc + ctx.measureText(w).width + (idx > 0 ? spaceW : 0), 0);
    let curX = -totalLineW / 2;
    const ly = lIdx * 82;

    words.forEach(w => {
      const cleanW = w.replace(/[^A-Z0-9]/g, '');
      const ww = ctx.measureText(w).width;
      if (hlWord && cleanW === hlWord) {
        ctx.fillStyle = PALETTE.highlight;
        ctx.beginPath(); ctx.roundRect(curX - 14, ly - 50, ww + 28, 68, 12); ctx.fill();
        ctx.fillStyle = '#070B14';
      } else {
        ctx.fillStyle = '#FFFFFF';
      }
      ctx.textAlign = 'left';
      ctx.textBaseline = 'alphabetic';
      ctx.fillText(w, curX, ly);
      curX += ww + spaceW;
    });
  });
  ctx.restore();

  ctx.save();
  if (layout !== 'full_bleed_minimal') {
    ctx.fillStyle = 'rgba(13, 20, 38, 0.72)';
    ctx.strokeStyle = layout === 'hud_frame' ? PALETTE.accent : 'rgba(255, 255, 255, 0.16)';
    ctx.lineWidth = layout === 'hud_frame' ? 3 : 2;
    const rad = layout === 'hud_frame' ? 12 : 36;
    ctx.beginPath(); ctx.roundRect(cardX, cardY, cardW, cardH, rad); ctx.fill(); ctx.stroke();
    ctx.beginPath(); ctx.roundRect(cardX, cardY, cardW, cardH, rad); ctx.clip();
  }

  drawCustomScene(ctx, seg, p, t, cardX + cardW / 2, cardY + cardH / 2, cardW, cardH, PALETTE);

  ctx.font = '600 22px monospace';
  ctx.fillStyle = 'rgba(255,255,255,0.55)';
  ctx.textAlign = 'left';
  ctx.fillText(`0${seg.index + 1}/0${seg.total} // ${PALETTE.layout_mode.toUpperCase()}`, cardX + 34, cardY + 46);
  ctx.textAlign = 'right';
  ctx.fillStyle = PALETTE.accent;
  ctx.fillText((seg.metric_label || 'SIGNAL: 100%').toUpperCase(), cardX + cardW - 34, cardY + 46);
  ctx.restore();

  // Render Karakter Host di pojok kiri bawah panggung (selalu hadir & lip-sync)
  const isSpeaking = p < 0.94;
  drawHostCharacter(ctx, 185, 1690, 0.95, seg.character_mood || 'explaining', t, isSpeaking, PALETTE);

  ctx.save();
  const subFont = '600 38px Inter, Arial, sans-serif';
  const subLines = wrapLines(seg.text || '', 680, subFont);
  const allWords = (seg.text || '').split(' ');
  const activeWordIdx = Math.floor(p * allWords.length);
  let globalWordCounter = 0;

  subLines.slice(0, 3).forEach((line, lIdx) => {
    const words = line.split(' ');
    ctx.font = subFont;
    const spW = ctx.measureText(' ').width;
    const lineW = words.reduce((acc, w, idx) => acc + ctx.measureText(w).width + (idx > 0 ? spW : 0), 0);
    let wx = 640 - lineW / 2;
    const wy = subY + lIdx * 54;

    words.forEach(w => {
      const isSpoken = globalWordCounter <= activeWordIdx;
      const isCurrent = globalWordCounter === activeWordIdx;
      ctx.fillStyle = isCurrent ? PALETTE.highlight : (isSpoken ? '#FFFFFF' : 'rgba(255,255,255,0.42)');
      ctx.textAlign = 'left';
      ctx.fillText(w, wx, wy);
      wx += ctx.measureText(w).width + spW;
      globalWordCounter++;
    });
  });
  ctx.restore();

  ctx.save();
  ctx.font = '700 25px Inter, Arial, sans-serif';
  ctx.fillStyle = 'rgba(255,255,255,0.42)';
  ctx.textAlign = 'center';
  ctx.fillText('@MotionPulse  •  MENTAL MODELS', 640, 1790);
  ctx.restore();
};
</script>
</body>
</html>"""

    html_code = (
        html_code
        .replace("__VSYS_JSON__", vsys_json)
        .replace("__TIMELINE_JSON__", timeline_json)
        .replace("__CUSTOM_SCENE_JS__", active_scene_js)
    )
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_code)


def _bangun_runner_tari(runner_path, html_path, audio_path, out_mp4, ffmpeg_bin, total_dur, fps=30):
    runner_code = f"""import os
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

HTML_URI = Path({json.dumps(html_path)}).as_uri()
AUDIO_PATH = {json.dumps(audio_path)}
OUTPUT_MP4 = {json.dumps(out_mp4)}
FFMPEG_BIN = {json.dumps(ffmpeg_bin)}
FPS = {fps}
TOTAL_DUR = {total_dur:.3f}
TOTAL_FRAMES = max(1, int(round(TOTAL_DUR * FPS)))
WIDTH = 1080
HEIGHT = 1920

def main():
    ffmpeg_cmd = [
        FFMPEG_BIN,
        "-y",
        "-loglevel", "error",
        "-f", "image2pipe",
        "-vcodec", "mjpeg",
        "-r", str(FPS),
        "-i", "-",
        "-i", AUDIO_PATH,
        "-f", "lavfi",
        "-i", f"aevalsrc=0.015*sin(2*PI*110*t)+0.010*sin(2*PI*165*t)+0.008*sin(2*PI*220*t):s=44100:d={{TOTAL_DUR + 1.0:.2f}}",
        "-filter_complex", "[2:a]lowpass=f=320,volume=0.35[pad];[1:a][pad]amix=inputs=2:duration=first:dropout_transition=2[aout]",
        "-map", "0:v",
        "-map", "[aout]",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        OUTPUT_MP4
    ]

    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)
    page_errors = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
            )
            page = browser.new_page(viewport={{"width": WIDTH, "height": HEIGHT}}, device_scale_factor=1)
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.goto(HTML_URI, wait_until="load")
            canvas = page.locator("#stage")

            for test_t in (0.5, TOTAL_DUR * 0.5):
                page.evaluate("t => window.renderAtTime(t)", test_t)
                if page_errors:
                    raise RuntimeError(f"JS Runtime Error: {{page_errors[0]}}")
                sample = canvas.screenshot(type="jpeg", quality=85, animations="disabled")
                assert len(sample) > 15000, "Canvas render kosong!"

            for idx in range(TOTAL_FRAMES):
                t = idx / FPS
                page.evaluate("t => window.renderAtTime(t)", t)
                frame_bytes = canvas.screenshot(type="jpeg", quality=92, animations="disabled")
                proc.stdin.write(frame_bytes)

            browser.close()
    finally:
        if proc.stdin:
            proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg keluar dengan kode {{ret}}")

if __name__ == "__main__":
    main()
"""
    with open(runner_path, "w", encoding="utf-8") as f:
        f.write(runner_code)


def perintahkan_tari_render_reel(data_naskah, memori, state):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(GENERATED_JOBS_DIR, exist_ok=True)

    tari_lvl = 1 + (memori["xp"].get("tari", 0) // 100)
    fps = 30
    ts = waktu_wib().strftime("%Y%m%d_%H%M%S")
    temp_audio = os.path.abspath(f"temp_fb_audio_{ts}.mp3")
    temp_html = os.path.abspath(os.path.join(GENERATED_JOBS_DIR, f"stage_fb_{ts}.html"))
    tari_script_path = os.path.abspath(os.path.join(GENERATED_JOBS_DIR, f"tari_fb_job_{ts}.py"))
    out_mp4 = os.path.abspath(os.path.join(OUTPUT_DIR, f"motion_pulse_reel_{ts}.mp4"))
    ffmpeg_bin = get_ffmpeg_exe()

    update_crew(state, "tari", "Working", f"[Lvl.{tari_lvl}] Merekam vocal AI per-scene...")
    total_dur, timeline = asyncio.run(_buat_audio_dan_timeline(data_naskah["segments"], temp_audio, ffmpeg_bin))

    update_crew(state, "tari", "Working", f"[Lvl.{tari_lvl}] Tari menulis kode Canvas 2D unik + karakter...")
    custom_js = ""
    try:
        custom_js = _tari_tulis_kode_visual_unik(data_naskah, timeline, memori)
        tambah_log(state, f"Tari (Lvl.{tari_lvl}) berhasil menulis & memvalidasi sintaks animasi Canvas 2D khusus.")
    except Exception as e:
        tambah_log(state, f"Tari memakai mesin prosedural parametrik ({e}).")

    used_fallback = False
    for mode_render in ("custom", "fallback"):
        use_js = custom_js if (mode_render == "custom" and custom_js) else ""
        if mode_render == "fallback" and not custom_js:
            used_fallback = True
            break

        _bangun_html_motion_engine(temp_html, data_naskah, timeline, use_js)
        _bangun_runner_tari(tari_script_path, temp_html, temp_audio, out_mp4, ffmpeg_bin, total_dur, fps=fps)

        tambah_log(state, f"Tari merender '{data_naskah['topic']}' ({total_dur:.1f}s @ {fps}fps, mode={mode_render})...")
        hasil = subprocess.run([sys.executable, tari_script_path], capture_output=True, text=True, timeout=600)

        if hasil.returncode == 0 and os.path.exists(out_mp4) and os.path.getsize(out_mp4) >= 50000:
            used_fallback = (mode_render == "fallback")
            break
        elif mode_render == "custom":
            tambah_log(state, "Animasi custom ditolak saat pre-check browser, beralih ke mesin prosedural parametrik...")
        else:
            err_msg = (hasil.stderr or hasil.stdout or "Unknown render error")[-600:]
            raise RuntimeError(f"Render gagal: {err_msg}")

    if used_fallback:
        memori["total_fallback_renders"] = memori.get("total_fallback_renders", 0) + 1
        tambah_xp(memori, "tari", 10)
    else:
        memori["total_custom_renders"] = memori.get("total_custom_renders", 0) + 1
        tambah_xp(memori, "tari", 35)

    for tmp in (temp_audio, temp_html):
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except Exception:
                pass

    new_lvl = 1 + (memori["xp"].get("tari", 0) // 100)
    tambah_log(state, f"BERHASIL! Tari (Lvl.{new_lvl}) merender Motion Graphic Reel {total_dur:.1f}s ({len(timeline)} scene + karakter).")
    update_crew(state, "tari", "Standby", f"[Lvl.{new_lvl}] Video + karakter siap upload!")
    return out_mp4


def lia_moderasi_komentar_graph_api(riwayat, memori, state):
    if not FB_PAGE_ID or not FB_PAGE_ACCESS_TOKEN:
        return

    lia_lvl = 1 + (memori["xp"].get("lia", 0) // 100)
    update_crew(state, "lia", "Working", f"[Lvl.{lia_lvl}] Memeriksa komentar Graph API {FB_PAGE_NAME}...")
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
                        tambah_xp(memori, "lia", 10)
                        tambah_log(state, f"Lia menghapus komentar spam/judol di {FB_PAGE_NAME} via Graph API.")
                    replied_ids.add(cid)
                    continue

                if moderated_count < 2:
                    reply_prompt = (
                        f"You are Lia (Level {lia_lvl}), community manager for the motivational Facebook Reels page '{FB_PAGE_NAME}'. "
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
                            tambah_xp(memori, "lia", 15)
                            tambah_log(state, f"Lia membalas komentar audiens di {FB_PAGE_NAME}: \"{reply_text[:60]}...\"")
                    except Exception:
                        pass
                replied_ids.add(cid)

        riwayat["replied_comment_ids"] = list(replied_ids)[-300:]
    except Exception as e:
        tambah_log(state, f"Lia melewati pengecekan komentar: {e}")

    update_crew(state, "lia", "Working", f"[Lvl.{1 + (memori['xp'].get('lia', 0) // 100)}] Siaga 24 jam • Graph API aman")


def maya_upload_reel_graph_api(file_path, caption_text, memori, state):
    if not FB_PAGE_ID or not FB_PAGE_ACCESS_TOKEN:
        raise RuntimeError("Secret FB_PAGE_ID atau FB_PAGE_ACCESS_TOKEN belum diatur di GitHub Secrets!")

    if not os.path.exists(file_path):
        raise RuntimeError(f"File video tidak ditemukan: {file_path}")

    maya_lvl = 1 + (memori["xp"].get("maya", 0) // 100)
    file_size = os.path.getsize(file_path)
    update_crew(state, "maya", "Working", f"[Lvl.{maya_lvl}] Menginisiasi sesi Graph API Reels ({FB_PAGE_NAME})...")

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

    tambah_xp(memori, "maya", 25)
    fb_reel_url = f"https://www.facebook.com/reel/{video_id}"
    update_crew(state, "maya", "Standby", f"[Lvl.{1 + (memori['xp'].get('maya', 0) // 100)}] Reel tayang via Graph API!")
    return fb_reel_url, video_id


def main():
    hari_ini = waktu_wib().strftime("%Y-%m-%d")

    state = muat_json(STATUS_FILE, {})
    if not isinstance(state, dict):
        state = {}

    memori = muat_memori_learning()

    default_crew = {
        "raka": {"name": "Raka", "role": f"{CHANNEL_NAME} Motion Art Director", "division": "Riset Problem Solving & Storyboard MG", "status": "Standby", "bubble": "Siap meriset konsep Motion Graphic"},
        "tari": {"name": "Tari", "role": "Autonomous Motion Graphic Coder", "division": "Studio Vector Motion Engine, Host & Vocal AI", "status": "Standby", "bubble": "Menunggu storyboard dari Raka"},
        "maya": {"name": "Maya", "role": f"{CHANNEL_NAME} Graph API Publisher", "division": "Caption English & Publish FB Graph API", "status": "Standby", "bubble": f"Siap publish ke {CHANNEL_NAME}"},
        "lia": {"name": "Lia", "role": "24H Graph API Community Guard", "division": "Moderasi & Balas Komentar FB API", "status": "Working", "bubble": f"Siaga 24 jam jaga {CHANNEL_NAME}"},
        "bos_jem": {"name": "Bos Jem", "role": "Head of Studio (Lantai 1, 2 & 3)", "division": "Mandor Produksi & Self-Learning", "status": "Monitoring", "bubble": f"Mengawasi Tim FB {CHANNEL_NAME}"}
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

    riwayat = muat_json(HISTORY_FILE, {"topics": [], "styles": [], "published_files": [], "replied_comment_ids": []})
    riwayat_topik = set(riwayat.get("topics", []))
    riwayat_gaya = riwayat.get("styles", [])

    # Jalankan evaluasi self-learning & moderasi komentar
    bos_jem_evaluasi_performa(memori, state)
    lia_moderasi_komentar_graph_api(riwayat, memori, state)

    if quota.get("reels_count", 0) >= TARGET_REELS_HARIAN:
        state["active_work"] = 0
        update_crew(state, "bos_jem", "Monitoring", f"Kuota FB {CHANNEL_NAME} ({TARGET_REELS_HARIAN}/{TARGET_REELS_HARIAN} Reels) tuntas!")
        state["last_updated"] = str_wib()
        simpan_json(LEARNING_FILE, memori)
        simpan_json(HISTORY_FILE, riwayat)
        simpan_json(STATUS_FILE, state)
        return

    state["active_work"] = 1
    reel_ke = quota.get("reels_count", 0) + 1
    tambah_log(state, f"Bos Jem memerintahkan Raka & Tari memproduksi Motion Graphic Reel #{reel_ke}/{TARGET_REELS_HARIAN} (Karakter + Self-Learning)...")

    try:
        data_naskah = perintahkan_raka_buat_konsep(riwayat_topik, riwayat_gaya, memori, state)
        file_video = perintahkan_tari_render_reel(data_naskah, memori, state)

        fb_url, video_id = maya_upload_reel_graph_api(file_video, data_naskah["fb_caption"], memori, state)

        tambah_xp(memori, "raka", 20)
        memori["last_reflection"] = f"Berhasil menerbitkan '{data_naskah['topic']}' ({data_naskah.get('art_direction', '-')}) pada {str_wib()}"

        riwayat_topik.add(data_naskah["topic"])
        riwayat_gaya.append(data_naskah.get("art_direction", ""))
        pub_files = riwayat.get("published_files", [])
        pub_files.append(f"{os.path.basename(file_video)} (ID:{video_id})")
        simpan_json(HISTORY_FILE, {
            "topics": list(riwayat_topik)[-200:],
            "styles": riwayat_gaya[-50:],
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
            f"• Gaya Visual: {data_naskah.get('art_direction', '-')}\n"
            f"• Level Tim: Raka Lvl.{1 + memori['xp']['raka']//100} | Tari Lvl.{1 + memori['xp']['tari']//100} | Maya Lvl.{1 + memori['xp']['maya']//100}\n"
            f"• Link Resmi: {fb_url}\n"
            f"• Kuota Hari Ini: Reels {quota['reels_count']}/{TARGET_REELS_HARIAN}"
        )

        if os.path.exists(file_video):
            os.remove(file_video)
    except Exception as e:
        tambah_log(state, f"Kendala produksi Lantai 3 [{CHANNEL_NAME}]: {e}")

    state["active_work"] = 0
    state["last_updated"] = str_wib()
    simpan_json(LEARNING_FILE, memori)
    simpan_json(STATUS_FILE, state)


if __name__ == "__main__":
    main()
