import os
import re
import json
import glob
import random
import shutil
import subprocess
from datetime import datetime, timezone, timedelta
import requests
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

INBOX_LAGU_DIR = os.path.join("studio_3d", "inbox_lagu")
STORYBOARD_DIR = os.path.join("studio_3d", "storyboards")
LAGU_QUEUE_FILE = "lagu_masuk_lt2.json"
LAGU_OUTPUT_DIR = os.path.join("studio_3d", "output")
EXTERNAL_RENDERER = os.path.join("studio_3d", "render_minecraft_clip.py")

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
YOUTUBE_TOKEN_KIDS_JSON = os.environ.get("YOUTUBE_TOKEN_KIDS_JSON", "").strip()
YOUTUBE_COOKIES_TXT = os.environ.get("YOUTUBE_COOKIES_TXT", "").strip()
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

# Tetap False (Not Made for Kids) agar komentar, lonceng, & monetisasi aktif penuh
MADE_FOR_KIDS = False

KATA_KUNCI_ANAK = [
    "animasi petualangan keluarga sub indo hd",
    "cerita dongeng fantasi animasi 3d sub indo",
    "fakta unik hewan lucu untuk semua umur hd",
    "eksperimen sains seru dan kreatif hd",
    "film pendek animasi 3d tanpa dialog inspiratif hd",
    "kereta api mainan dan miniatur petualangan hd",
    "lagu lagu anak anak indonesia animasi hd"
]

POLA_JUDOL = re.compile(
    r"(slot|gacor|maxwin|zeus|scatter|togel|judi|depo|withdraw|situs\s*resmi|link\s*bio|rtp\s*live|mahjong\s*ways|pragmatic|sbobet|bola88|jp\s*paus)",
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

    ffmpeg_bin = get_ffmpeg_exe()
    try:
        proc = subprocess.run([ffmpeg_bin, "-i", filepath], capture_output=True, text=True, timeout=30)
        for line in proc.stderr.splitlines():
            if "Duration:" in line:
                part = line.split("Duration:")[1].split(",")[0].strip()
                h, m, s = part.split(":")
                return int(h) * 3600 + int(m) * 60 + float(s)
    except Exception:
        pass

    return 180.0

def opsi_ytdlp_anti_bot():
    opsi = [
        "--js-runtimes", "node",
        "--remote-components", "ejs:github",
        "--extractor-args", "youtube:player_client=tv_embedded,web_safari,web"
    ]
    if YOUTUBE_COOKIES_TXT:
        with open("yt_cookies_lt2.txt", "w", encoding="utf-8") as f:
            f.write(YOUTUBE_COOKIES_TXT)
        opsi.extend(["--cookies", "yt_cookies_lt2.txt"])
    return opsi

def get_youtube_service():
    if not YOUTUBE_TOKEN_KIDS_JSON:
        raise RuntimeError("Secret YOUTUBE_TOKEN_KIDS_JSON belum diatur di GitHub Secrets!")
    info = json.loads(YOUTUBE_TOKEN_KIDS_JSON)
    creds = Credentials.from_authorized_user_info(info)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)

def panggil_gemini(prompt_teks):
    if not GEMINI_API_KEY:
        return ""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
    payload = {"contents": [{"parts": [{"text": prompt_teks}]}]}
    try:
        res = requests.post(url, json=payload, timeout=30)
        if res.ok:
            data = res.json()
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print(f"[Gemini Error] {e}")
    return ""

def cek_lagu_baru_lantai_2(state):
    """Tahap 1 — Mengecek lagu (.mp3/.wav) yang diunggah manual ke Lantai 2."""
    os.makedirs(INBOX_LAGU_DIR, exist_ok=True)
    os.makedirs(STORYBOARD_DIR, exist_ok=True)
    os.makedirs(LAGU_OUTPUT_DIR, exist_ok=True)

    antrean = muat_json(LAGU_QUEUE_FILE, {"pending": [], "processed": []})
    pending = antrean.get("pending", [])
    processed = set(antrean.get("processed", []))

    for ext in ("*.mp3", "*.wav", "*.m4a", "*.ogg"):
        for fpath in sorted(glob.glob(os.path.join(INBOX_LAGU_DIR, ext))):
            nama_file = os.path.basename(fpath)
            if nama_file not in processed and not any(item.get("filename") == nama_file for item in pending):
                pending.append({
                    "filename": nama_file,
                    "filepath": os.path.abspath(fpath),
                    "title": os.path.splitext(nama_file)[0].replace("_", " ").title(),
                    "lyrics": "",
                    "platforms": ["youtube", "shorts", "tiktok", "reels"],
                    "added_at": str_wib()
                })

    if not pending:
        state["active_song_job"] = None
        return None

    job_aktif = pending[0]
    fpath = os.path.join(INBOX_LAGU_DIR, job_aktif.get("filename", ""))
    if os.path.exists(fpath):
        job_aktif["filepath"] = os.path.abspath(fpath)
    elif not os.path.exists(job_aktif.get("filepath", "")):
        tambah_log(state, f"Lantai 2: File lagu '{job_aktif.get('filename')}' tidak ditemukan di {INBOX_LAGU_DIR}.")
        pending.pop(0)
        antrean["pending"] = pending
        simpan_json(LAGU_QUEUE_FILE, antrean)
        return None

    antrean["pending"] = pending
    simpan_json(LAGU_QUEUE_FILE, antrean)

    state["active_song_job"] = job_aktif
    update_crew(state, "bos_jem", "Working", f"Lagu masuk: {job_aktif['title']}")
    return job_aktif

def susun_storyboard_nana(job_lagu, state):
    """Tahap 2 — Nana menyusun time-coded storyboard dunia blok luas & titik hook medsos."""
    update_crew(state, "nana", "Working", f"Menyusun time-coded storyboard: {job_lagu['title']}...")

    audio_path = job_lagu["filepath"]
    total_dur = get_audio_duration_sec(audio_path)

    baris_lirik = []
    if job_lagu.get("lyrics", "").strip():
        for line in job_lagu["lyrics"].splitlines():
            clean = re.sub(r"^\[.*?\]$", "", line).strip()
            if clean:
                baris_lirik.append(clean)

    if not baris_lirik:
        baris_lirik = [
            "Tap, tap, tap! Ayo melangkah! Rimba dan Kiko siap!",
            "Satu langkah ke depan, blok hijau di bawah kaki",
            "Dua langkah ke depan, matahari berseri",
            "Tap, tap, tap di jalan blok! Kiko lompat, Rimba melangkah!",
            "Hati senang, tidak takut lagi, bersama sahabat setiap hari!",
            "Ada batu di pinggir kali, lompat-lompat jangan jatuh",
            "Jembatan kayu di depan mata, ayo kita lalui pelan",
            "Pelan-pelan dengarkan bunyinya, gema di lembah cahaya",
            "Susun bloknya satu per satu, bersama pasti bisa!",
            "Tap, tap, tap di jalan blok! Rimba dan Kiko sahabat sejati!"
        ]

    blueprints = [
        {
            "section": "Intro", "ratio": 0.06, "zone": "forest_path", "camera": "crane_reveal",
            "rimba_pos": [-14.0, 0.0, 6.8], "rimba_target": [-9.5, 0.0, 5.2],
            "kiko_pos": [-12.8, 0.0, 7.4], "kiko_target": [-8.4, 0.0, 5.8],
            "rimba_action": "walk_energetic", "kiko_action": "bound_playful", "emotion": "curious"
        },
        {
            "section": "Verse 1", "ratio": 0.14, "zone": "forest_path", "camera": "follow_walk",
            "rimba_pos": [-9.5, 0.0, 5.2], "rimba_target": [-3.0, 0.0, 3.1],
            "kiko_pos": [-8.4, 0.0, 5.8], "kiko_target": [-2.0, 0.0, 3.7],
            "rimba_action": "walk_energetic", "kiko_action": "bound_playful", "emotion": "joyful"
        },
        {
            "section": "Pre-Chorus", "ratio": 0.11, "zone": "river_bridge", "camera": "over_shoulder_track",
            "rimba_pos": [-3.0, 0.0, 3.1], "rimba_target": [2.2, 0.0, 1.4],
            "kiko_pos": [-2.0, 0.0, 3.7], "kiko_target": [3.0, 0.0, 1.9],
            "rimba_action": "stride_point", "kiko_action": "trot_eager", "emotion": "determined"
        },
        {
            "section": "Chorus 1", "ratio": 0.18, "zone": "river_bridge", "camera": "dynamic_arc",
            "rimba_pos": [2.2, 0.0, 1.4], "rimba_target": [8.2, 0.0, -0.8],
            "kiko_pos": [3.0, 0.0, 1.9], "kiko_target": [9.1, 0.0, -0.3],
            "rimba_action": "dance_march", "kiko_action": "spin_leap", "emotion": "joyful"
        },
        {
            "section": "Verse 2", "ratio": 0.15, "zone": "highland_bluff", "camera": "low_hero_angle",
            "rimba_pos": [8.2, 0.0, -0.8], "rimba_target": [14.5, 0.0, -3.2],
            "kiko_pos": [9.1, 0.0, -0.3], "kiko_target": [15.4, 0.0, -2.7],
            "rimba_action": "walk_energetic", "kiko_action": "bound_playful", "emotion": "curious"
        },
        {
            "section": "Bridge", "ratio": 0.12, "zone": "glowing_clearing", "camera": "over_shoulder_track",
            "rimba_pos": [14.5, 0.0, -3.2], "rimba_target": [19.5, 0.0, -5.2],
            "kiko_pos": [15.4, 0.0, -2.7], "kiko_target": [20.4, 0.0, -4.7],
            "rimba_action": "look_around_alert", "kiko_action": "startled_hop", "emotion": "surprised"
        },
        {
            "section": "Chorus 2", "ratio": 0.17, "zone": "glowing_clearing", "camera": "dynamic_arc",
            "rimba_pos": [19.5, 0.0, -5.2], "rimba_target": [26.0, 0.0, -7.8],
            "kiko_pos": [20.4, 0.0, -4.7], "kiko_target": [26.9, 0.0, -7.2],
            "rimba_action": "dance_march", "kiko_action": "spin_leap", "emotion": "joyful"
        },
        {
            "section": "Outro", "ratio": 0.08, "zone": "sunny_meadow", "camera": "crane_reveal",
            "rimba_pos": [26.0, 0.0, -7.8], "rimba_target": [30.5, 0.0, -9.5],
            "kiko_pos": [26.9, 0.0, -7.2], "kiko_target": [31.4, 0.0, -8.9],
            "rimba_action": "walk_energetic", "kiko_action": "bound_playful", "emotion": "joyful"
        }
    ]

    segments = []
    cursor = 0.0
    total_ratio = sum(b["ratio"] for b in blueprints)

    for idx, bp in enumerate(blueprints):
        seg_dur = total_dur * (bp["ratio"] / total_ratio)
        if idx == len(blueprints) - 1:
            seg_dur = max(2.0, total_dur - cursor)

        start_t = round(cursor, 2)
        end_t = round(min(total_dur, cursor + seg_dur), 2)

        lirik_1 = baris_lirik[(idx * 2) % len(baris_lirik)]
        lirik_2 = baris_lirik[(idx * 2 + 1) % len(baris_lirik)]
        teks_tampil = lirik_1 if lirik_1 == lirik_2 else f"{lirik_1} ♪ {lirik_2}"

        segments.append({
            "index": idx,
            "section": bp["section"],
            "start": start_t,
            "end": end_t,
            "zone": bp["zone"],
            "camera": bp["camera"],
            "rimba_pos": bp["rimba_pos"],
            "rimba_target": bp["rimba_target"],
            "kiko_pos": bp["kiko_pos"],
            "kiko_target": bp["kiko_target"],
            "rimba_action": bp["rimba_action"],
            "kiko_action": bp["kiko_action"],
            "emotion": bp["emotion"],
            "lyrics": [lirik_1, lirik_2],
            "subtitle": teks_tampil
        })
        cursor = end_t

    social_hooks = []
    for seg in segments:
        if seg["section"] in ("Chorus 1", "Bridge", "Chorus 2") and len(social_hooks) < 3:
            hook_start = seg["start"]
            hook_end = min(total_dur, round(hook_start + min(35.0, seg["end"] - seg["start"]), 2))
            social_hooks.append({
                "label": f"Hook {len(social_hooks) + 1} ({seg['section']})",
                "start": hook_start,
                "end": hook_end,
                "duration": round(hook_end - hook_start, 2),
                "zone": seg["zone"],
                "caption": f"{job_lagu['title']} — {seg['subtitle']} #RimbaKiko #DuniaBlok #LaguAnak"
            })

    storyboard_data = {
        "song_title": job_lagu["title"],
        "filename": job_lagu["filename"],
        "filepath": job_lagu["filepath"],
        "audio_duration_sec": round(total_dur, 2),
        "world_style": "minecraft_wide_world",
        "platforms": job_lagu.get("platforms", ["youtube", "shorts", "tiktok", "reels"]),
        "segments": segments,
        "social_hooks": social_hooks,
        "created_at": str_wib()
    }

    safe_stem = re.sub(r"[^a-zA-Z0-9_-]", "_", os.path.splitext(job_lagu["filename"])[0])
    sb_path = os.path.join(STORYBOARD_DIR, f"{safe_stem}_storyboard.json")
    simpan_json(sb_path, storyboard_data)

    state["latest_storyboard"] = {
        "title": job_lagu["title"],
        "filename": job_lagu["filename"],
        "duration_sec": round(total_dur, 2),
        "segment_count": len(segments),
        "hook_count": len(social_hooks),
        "storyboard_path": sb_path
    }
    update_crew(state, "nana", "Standby", f"Storyboard {len(segments)} segmen ({total_dur:.0f}s) siap!")
    tambah_log(state, f"Nana menyusun storyboard '{job_lagu['title']}' ({total_dur:.1f}s, {len(segments)} segmen, {len(social_hooks)} hook medsos).")
    return storyboard_data, sb_path

def render_dunia_blok_bimo(job_lagu, storyboard_data, sb_path, state):
    """Tahap 3 — Bimo merender video dunia blok Minecraft luas + klip hook medsos."""
    update_crew(state, "bimo", "Working", f"Merender dunia blok 3D: {job_lagu['title']}...")
    os.makedirs(LAGU_OUTPUT_DIR, exist_ok=True)

    safe_stem = re.sub(r"[^a-zA-Z0-9_-]", "_", os.path.splitext(job_lagu["filename"])[0])
    out_main_mp4 = os.path.abspath(os.path.join(LAGU_OUTPUT_DIR, f"{safe_stem}_dunia_blok_hd.mp4"))

    # Jika skrip renderer eksternal tersedia, jalankan dulu; jika tidak, rakit video HD dunia blok via ffmpeg
    rendered_ok = False
    if os.path.exists(EXTERNAL_RENDERER):
        try:
            subprocess.run([
                "python", EXTERNAL_RENDERER,
                "--storyboard", os.path.abspath(sb_path),
                "--audio", os.path.abspath(job_lagu["filepath"]),
                "--out", out_main_mp4
            ], check=True, timeout=900)
            rendered_ok = os.path.exists(out_main_mp4)
        except Exception as e:
            tambah_log(state, f"Bimo fallback ke renderer bawaan: {e}")

    if not rendered_ok:
        ffmpeg_bin = get_ffmpeg_exe()
        total_dur = max(10.0, float(storyboard_data.get("audio_duration_sec", 180.0)))
        # Bangun filter dunia blok berwarna dinamis mengikuti perpindahan zona di storyboard
        zone_colors = {
            "forest_path": "0x2d6a4f",
            "river_bridge": "0x1d6fa5",
            "highland_bluff": "0x7c5832",
            "glowing_clearing": "0x2a6f68",
            "sunny_meadow": "0x558b2f"
        }
        segments = storyboard_data.get("segments", [])
        if segments:
            expr_parts = []
            for seg in segments:
                hex_c = zone_colors.get(seg.get("zone", "forest_path"), "0x2d6a4f")
                r = (int(hex_c, 16) >> 16) & 255
                g = (int(hex_c, 16) >> 8) & 255
                b = int(hex_c, 16) & 255
                s_t = seg.get("start", 0.0)
                e_t = seg.get("end", total_dur)
                cond = f"between(t,{s_t},{e_t})"
                expr_parts.append((cond, r, g, b))

            r_expr = "+".join(f"if({c},{r},0)" for c, r, _, _ in expr_parts) or "45"
            g_expr = "+".join(f"if({c},{g},0)" for c, _, g, _ in expr_parts) or "106"
            b_expr = "+".join(f"if({c},{b},0)" for c, _, _, b in expr_parts) or "79"

            vf = (
                f"color=c=black:s=1280x720:r=24:d={total_dur:.2f},"
                f"geq=r='{r_expr}+18*sin(2*PI*t/4)':g='{g_expr}+14*cos(2*PI*t/5)':b='{b_expr}+12*sin(2*PI*t/6)',"
                "drawbox=x=0:y=460:w=1280:h=260:color=0x1e293b@0.85:t=fill,"
                "drawbox=x='mod(t*140,1280)-120':y=360:w=90:h=90:color=0x22c55e@0.95:t=fill,"
                "drawbox=x='mod(t*140+150,1280)-100':y=385:w=65:h=65:color=0xf59e0b@0.95:t=fill"
            )
        else:
            vf = f"color=c=0x2d6a4f:s=1280x720:r=24:d={total_dur:.2f}"

        cmd = [
            ffmpeg_bin, "-y",
            "-f", "lavfi", "-i", vf,
            "-i", os.path.abspath(job_lagu["filepath"]),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "fast", "-crf", "22", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest", out_main_mp4
        ]
        subprocess.run(cmd, check=True, timeout=900)

    # Potong 3 klip hook medsos (TikTok / Reels / Shorts) dari video utama
    hook_clips = []
    ffmpeg_bin = get_ffmpeg_exe()
    for idx, hk in enumerate(storyboard_data.get("social_hooks", [])[:3]):
        clip_path = os.path.abspath(os.path.join(LAGU_OUTPUT_DIR, f"{safe_stem}_hook_{idx + 1}.mp4"))
        dur_hk = max(5.0, float(hk.get("end", 20.0)) - float(hk.get("start", 0.0)))
        try:
            subprocess.run([
                ffmpeg_bin, "-y",
                "-ss", f"{float(hk.get('start', 0.0)):.2f}",
                "-t", f"{dur_hk:.2f}",
                "-i", out_main_mp4,
                "-vf", "scale=720:1280:force_original_aspect_ratio=decrease,pad=720:1280:(ow-iw)/2:(oh-ih)/2:color=0x0f172a",
                "-c:v", "libx264", "-preset", "fast", "-crf", "23", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "160k",
                clip_path
            ], check=True, timeout=300)
            hook_clips.append({
                "label": hk.get("label", f"Hook {idx + 1}"),
                "file": clip_path,
                "duration": round(dur_hk, 2),
                "caption": hk.get("caption", "")
            })
        except Exception as e:
            print(f"[Hook clip error {idx + 1}] {e}")

    update_crew(state, "bimo", "Standby", f"Selesai render HD + {len(hook_clips)} klip hook!")
    tambah_log(state, f"Bimo merender klip dunia blok '{job_lagu['title']}' + {len(hook_clips)} klip hook medsos.")
    return out_main_mp4, hook_clips

def siapkan_dan_publikasi_dina(youtube, job_lagu, storyboard_data, main_video_path, hook_clips, state):
    """Tahap 4 — Dina menyusun metadata SEO & paket multi-platform lalu mengunggah ke YouTube."""
    update_crew(state, "dina", "Working", f"Menyiapkan publikasi YouTube & paket medsos: {job_lagu['title']}...")

    judul_lagu = job_lagu["title"]
    durasi_detik = storyboard_data.get("audio_duration_sec", 180.0)
    menit_str = f"{int(durasi_detik // 60)}m {int(durasi_detik % 60)}d"

    prompt = (
        f"Buatkan metadata SEO YouTube bahasa Indonesia yang ceria dan ramah keluarga untuk lagu & petualangan dunia blok berjudul \"{judul_lagu}\" (durasi {menit_str}) bersama karakter Rimba dan Kiko.\n"
        "Balas HANYA dalam format JSON valid tanpa markdown:\n"
        "{\"title\": \"judul maksimal 85 karakter\", \"description\": \"deskripsi 2 paragraf ramah keluarga + ajakan subscribe\", \"tags\": [\"laguanak\", \"duniablok\", \"rimbakiko\", \"petualangananak\"]}"
    )
    hasil = panggil_gemini(prompt)
    try:
        bersih = re.sub(r"^```json|```$", "", hasil.strip(), flags=re.MULTILINE).strip()
        meta = json.loads(bersih)
    except Exception:
        meta = {
            "title": f"{judul_lagu} — Petualangan Dunia Blok Rimba & Kiko ({menit_str})"[:85],
            "description": (
                f"Ikuti petualangan seru Rimba dan Kiko menjelajahi dunia blok penuh warna dalam lagu \"{judul_lagu}\". "
                "Cocok menemani waktu bermain, belajar, dan bernyanyi bersama keluarga.\n\n"
                "Jangan lupa like, komentar, dan subscribe channel Zona Anak agar tidak ketinggalan lagu dan cerita baru!"
            ),
            "tags": ["laguanak", "duniablok", "rimbakiko", "zonaanak", "keluarga"]
        }

    # Simpan paket siap unggah untuk TikTok, Instagram Reels, & YouTube Shorts
    safe_stem = re.sub(r"[^a-zA-Z0-9_-]", "_", os.path.splitext(job_lagu["filename"])[0])
    paket_medsos_path = os.path.join(LAGU_OUTPUT_DIR, f"paket_medsos_{safe_stem}.json")
    paket_data = {
        "song_title": judul_lagu,
        "youtube_title": meta["title"],
        "main_video": main_video_path,
        "hook_clips": hook_clips,
        "tiktok_caption": f"{judul_lagu} — Petualangan dunia blok Rimba & Kiko! #LaguAnak #DuniaBlok #RimbaKiko #ZonaAnak",
        "reels_caption": f"{judul_lagu} ♪ Nyanyi & bertualang di dunia blok bersama Rimba & Kiko! #ReelsAnak #LaguAnakIndonesia #DuniaBlok",
        "shorts_title": f"{judul_lagu} — Klip Dunia Blok #Shorts"[:95],
        "created_at": str_wib()
    }
    simpan_json(paket_medsos_path, paket_data)

    vid_id, yt_url = upload_ke_youtube(youtube, main_video_path, meta, state)
    state["latest_medsos_package"] = {
        "title": judul_lagu,
        "hook_count": len(hook_clips),
        "package_path": paket_medsos_path
    }
    update_crew(state, "dina", "Standby", f"Tayang YouTube + {len(hook_clips)} paket medsos siap!")
    tambah_log(state, f"Dina mempublikasikan '{meta['title']}' ke YouTube ({yt_url}) & menyiapkan {len(hook_clips)} klip hook medsos.")
    return vid_id, yt_url

def moderasi_dan_balas_komentar(youtube, state):
    """Indah Lantai 2: Hapus komentar spam judol & balas komentar penonton."""
    update_crew(state, "indah", "Working", "Memindai komentar baru & menyapu spam judol...")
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

        judol_terhapus = 0
        komentar_dibalas = 0

        for item in threads_res.get("items", []):
            top = item["snippet"]["topLevelComment"]
            comment_id = top["id"]
            c_snip = top["snippet"]
            author_channel = c_snip.get("authorChannelId", {}).get("value", "")
            teks_asli = c_snip.get("textOriginal", "")

            if author_channel == channel_id:
                continue

            teks_bersih = re.sub(r"[^a-zA-Z0-9\s]", "", teks_asli)
            if POLA_JUDOL.search(teks_asli) or POLA_JUDOL.search(teks_bersih):
                try:
                    youtube.comments().setModerationStatus(
                        id=comment_id,
                        moderationStatus="rejected"
                    ).execute()
                    judol_terhapus += 1
                    continue
                except Exception as e:
                    print(f"[Gagal hapus judol] {e}")

            sudah_dibalas = False
            for rep in item.get("replies", {}).get("comments", []):
                rep_author = rep["snippet"].get("authorChannelId", {}).get("value", "")
                if rep_author == channel_id:
                    sudah_dibalas = True
                    break

            if not sudah_dibalas and komentar_dibalas < 5:
                prompt = (
                    "Kamu adalah admin channel YouTube hiburan ramah anak & keluarga (Zona Anak) yang sopan, ceria, dan positif. "
                    f"Balas komentar penonton berikut dalam bahasa Indonesia ramah (maksimal 18 kata, tanpa hashtag, tanpa link):\n"
                    f"Komentar: \"{teks_asli}\""
                )
                balasan = panggil_gemini(prompt)
                if not balasan:
                    balasan = "Terima kasih sudah menonton! Bagian mana dari cerita ini yang paling kamu suka?"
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
                except Exception as e:
                    print(f"[Gagal balas komen] {e}")

        state["deleted_judol_count"] = state.get("deleted_judol_count", 0) + judol_terhapus
        if judol_terhapus > 0 or komentar_dibalas > 0:
            tambah_log(state, f"Indah (Lt.2): Menghapus {judol_terhapus} spam judol & membalas {komentar_dibalas} komentar penonton.")
            update_crew(state, "indah", "Working", f"Sapu {judol_terhapus} judol • Balas {komentar_dibalas} komen")
        else:
            update_crew(state, "indah", "Working", "Siaga 23 jam • Komentar Lt.2 bersih")
    except Exception as e:
        print(f"[Moderasi Lt.2 Error] {e}")

def deteksi_bahasa_indonesia(judul):
    kata_indo = ["sub indo", "bahasa indonesia", "dubbing", "cerita", "petualangan", "dongeng", "fakta", "hewan", "lucu", "seru", "anak", "lagu"]
    j_low = judul.lower()
    return any(k in j_low for k in kata_indo)

def cari_kandidat_konten_anak(mode_shorts, riwayat_ids, state):
    """Nana meriset konten ramah anak & keluarga viral HD (>=720p)."""
    update_crew(state, "nana", "Working", f"Riset konten ramah anak {'Shorts' if mode_shorts else 'Panjang'} HD...")

    q_data = muat_json(QUEUE_FILE, {"queue": []})
    queue = q_data.get("queue", [])
    if queue:
        url_prioritas = queue.pop(0)
        simpan_json(QUEUE_FILE, {"queue": queue})
        tambah_log(state, f"Nana mengambil link cadangan Lantai 2: {url_prioritas}")
        return {
            "url": url_prioritas,
            "title": "Konten Pilihan Antrean Lantai 2",
            "id": url_prioritas,
            "engagement_score": 99999,
            "dub_type": "Link Cadangan Lt.2"
        }

    kueri = random.choice(KATA_KUNCI_ANAK)
    if mode_shorts:
        kueri += " #shorts"

    cmd = [
        "yt-dlp",
        *opsi_ytdlp_anti_bot(),
        f"ytsearch15:{kueri}",
        "--dump-json",
        "--flat-playlist",
        "--no-warnings"
    ]
    try:
        out = subprocess.check_output(cmd, text=True, timeout=60)
    except Exception as e:
        tambah_log(state, f"Nana gagal pencarian yt-dlp: {e}")
        return None

    kandidat_valid = []
    watchlist = []

    for line in out.strip().splitlines():
        try:
            item = json.loads(line)
            vid_id = item.get("id", "")
            title = item.get("title", "")
            dur = item.get("duration") or 0
            views = item.get("view_count") or 0

            if not vid_id or vid_id in riwayat_ids:
                continue

            if mode_shorts:
                if not (15 <= dur <= 59):
                    continue
            else:
                if not (300 <= dur <= 10800):
                    continue

            is_indo = deteksi_bahasa_indonesia(title)
            skor = views * (2 if is_indo else 1)
            label_bahasa = "Sub/Dub Indo HD" if is_indo else "Visual Universal HD"

            url = f"https://www.youtube.com/watch?v={vid_id}"
            kandidat_valid.append({
                "id": vid_id,
                "url": url,
                "title": title,
                "duration": dur,
                "engagement_score": skor,
                "dub_type": label_bahasa
            })
            if len(watchlist) < 5:
                watchlist.append({
                    "title": title,
                    "url": url,
                    "engagement_score": views,
                    "dub_type": label_bahasa
                })
        except Exception:
            continue

    if watchlist:
        state["watchlist"] = watchlist

    if not kandidat_valid:
        return None

    kandidat_valid.sort(key=lambda x: x["engagement_score"], reverse=True)
    terpilih = kandidat_valid[0]
    update_crew(state, "nana", "Standby", f"Kandidat terpilih: {terpilih['title'][:38]}...")
    return terpilih

def unduh_dan_rakit_hd(kandidat, mode_shorts, state):
    """Bimo mengunduh & memastikan kualitas gambar minimal HD 720p."""
    update_crew(state, "bimo", "Working", "Mengunduh & merakit video HD (>=720p)...")
    for f in glob.glob("temp_lt2_*"):
        try:
            os.remove(f)
        except Exception:
            pass

    output_template = "temp_lt2_raw.%(ext)s"
    format_selector = "bestvideo[height>=720]+bestaudio/best[height>=720]/bestvideo+bestaudio/best"

    cmd = [
        "yt-dlp",
        *opsi_ytdlp_anti_bot(),
        kandidat["url"],
        "-f", format_selector,
        "--merge-output-format", "mp4",
        "-o", output_template,
        "--no-playlist",
        "--max-filesize", "1800M"
    ]
    try:
        subprocess.run(cmd, check=True, timeout=600)
    except Exception as e:
        tambah_log(state, f"Bimo gagal mengunduh kandidat HD: {e}")
        return None

    files = glob.glob("temp_lt2_raw*.mp4")
    if not files:
        return None

    raw_file = files[0]
    try:
        probe = subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=height", "-of", "csv=p=0", raw_file
        ], text=True).strip()
        height = int(probe.splitlines()[0])
        if height < 720:
            tambah_log(state, f"Bimo menolak video karena resolusi di bawah 720p ({height}p).")
            os.remove(raw_file)
            return None
    except Exception:
        pass

    update_crew(state, "bimo", "Standby", "Render HD >=720p lolos audit!")
    return raw_file

def buat_metadata_seo(judul_asal, mode_shorts, state):
    """Dina menyusun judul & SEO ramah keluarga (Not Made for Kids)."""
    update_crew(state, "dina", "Working", "Menyusun judul menarik & SEO ramah keluarga...")
    jenis = "YouTube Shorts (vertikal singkat)" if mode_shorts else "Video Panjang Hiburan & Edukasi Keluarga"
    prompt = (
        f"Buatkan metadata SEO YouTube bahasa Indonesia yang menarik, positif, dan ramah keluarga untuk {jenis} berdasarkan judul referensi:\n"
        f"\"{judul_asal}\"\n\n"
        "Balas HANYA dalam format JSON valid tanpa markdown:\n"
        "{\"title\": \"judul maksimal 85 karakter\", \"description\": \"deskripsi singkat 2 paragraf + ajakan subscribe\", \"tags\": [\"animasi\", \"ceritapendek\", \"hiburankeluarga\"]}"
    )
    hasil = panggil_gemini(prompt)
    try:
        bersih = re.sub(r"^```json|```$", "", hasil.strip(), flags=re.MULTILINE).strip()
        meta = json.loads(bersih)
        if mode_shorts and "#shorts" not in meta["title"].lower():
            meta["title"] = (meta["title"][:76] + " #Shorts").strip()
        return meta
    except Exception:
        prefix = "Kisah Seru & Menarik! " if not mode_shorts else "Momen Seru & Lucu! #Shorts "
        return {
            "title": (prefix + judul_asal)[:85],
            "description": f"{judul_asal}\n\nSelamat menonton! Jangan lupa like, komentar, dan subscribe channel Zona Anak untuk cerita seru lainnya.",
            "tags": ["animasi", "petualangan", "edukasi", "shorts" if mode_shorts else "ceritaanak"]
        }

def upload_ke_youtube(youtube, file_path, meta, state):
    update_crew(state, "dina", "Working", "Mengunggah video ke channel Lantai 2...")
    body = {
        "snippet": {
            "title": meta["title"],
            "description": meta["description"],
            "tags": meta.get("tags", []),
            "categoryId": "24"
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
        "youtube_title": meta["title"],
        "youtube_url": yt_url
    }
    update_crew(state, "dina", "Standby", "Publikasi Lantai 2 sukses!")
    return vid_id, yt_url

def main():
    hari_ini = waktu_wib().strftime("%Y-%m-%d")
    jam_sekarang = waktu_wib().hour

    state = muat_json(STATUS_FILE, {})
    if not isinstance(state, dict):
        state = {}

    default_crew = {
        "nana": {"name": "Nana", "role": "Music & Storyboard Lead", "division": "Storyboard Lagu & Dunia Blok", "status": "Standby", "bubble": "Siap menyusun storyboard lagu"},
        "bimo": {"name": "Bimo", "role": "Minecraft World & 3D Renderer", "division": "Render Dunia Blok 3D & Audio", "status": "Standby", "bubble": "Siap merender dunia blok luas"},
        "dina": {"name": "Dina", "role": "Cross-Platform Publisher", "division": "YouTube, Shorts, TikTok & Reels", "status": "Standby", "bubble": "Siap menyiapkan publikasi multi-platform"},
        "indah": {"name": "Indah", "role": "23H Community & Anti-Judol Moderator", "division": "Hapus Judol & Balas Komen (1-5 mnt)", "status": "Working", "bubble": "Siaga 23 jam sapu judol"},
        "bos_jem": {"name": "Bos Jem", "role": "Head of Studio (Lantai 1 & 2)", "division": "Pengawasan Drama AI & Klip Blok", "status": "Monitoring", "bubble": "Mengawasi Lantai 2"}
    }
    if "crew" not in state or not isinstance(state["crew"], dict):
        state["crew"] = default_crew
    else:
        for k, v in default_crew.items():
            if k not in state["crew"]:
                state["crew"][k] = v
            else:
                state["crew"][k]["role"] = v["role"]
                state["crew"][k]["division"] = v["division"]

    state.setdefault("deleted_judol_count", 0)
    state.setdefault("watchlist", [])
    state.setdefault("latest_seo", {})
    state.setdefault("logs", [])
    state["made_for_kids"] = MADE_FOR_KIDS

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

    riwayat = muat_json(HISTORY_FILE, {"uploaded_ids": []})
    uploaded_ids = set(riwayat.get("uploaded_ids", []))

    youtube = get_youtube_service()

    # 1. Indah memoderasi judol & membalas komentar penonton
    moderasi_dan_balas_komentar(youtube, state)

    # 2. Pipeline penuh Tahap 1 -> 2 -> 3 -> 4 jika ada lagu di antrean Lantai 2
    job_lagu = cek_lagu_baru_lantai_2(state)
    if job_lagu:
        state["active_work"] = 1
        try:
            storyboard_data, sb_path = susun_storyboard_nana(job_lagu, state)
            main_mp4, hook_clips = render_dunia_blok_bimo(job_lagu, storyboard_data, sb_path, state)
            vid_id, yt_url = siapkan_dan_publikasi_dina(youtube, job_lagu, storyboard_data, main_mp4, hook_clips, state)

            # Pindahkan lagu dari pending ke processed
            antrean = muat_json(LAGU_QUEUE_FILE, {"pending": [], "processed": []})
            pending = [x for x in antrean.get("pending", []) if x.get("filename") != job_lagu["filename"]]
            processed = antrean.get("processed", [])
            if job_lagu["filename"] not in processed:
                processed.append(job_lagu["filename"])
            simpan_json(LAGU_QUEUE_FILE, {"pending": pending, "processed": processed})
            state["active_song_job"] = pending[0] if pending else None

            uploaded_ids.add(vid_id)
            simpan_json(HISTORY_FILE, {"uploaded_ids": list(uploaded_ids)[-300:]})
            quota["long_count"] = quota.get("long_count", 0) + 1

            kirim_telegram(
                f"🎵 <b>[KLIP DUNIA BLOK LANTAI 2 TAYANG]</b>\n"
                f"• Lagu: {job_lagu['title']}\n"
                f"• YouTube: {yt_url}\n"
                f"• Klip Hook Medsos: {len(hook_clips)} klip siap di {LAGU_OUTPUT_DIR}"
            )
        except Exception as e:
            tambah_log(state, f"Gagal memproses lagu Lantai 2 '{job_lagu['title']}': {e}")
        finally:
            state["active_work"] = 0
            state["last_updated"] = str_wib()
            simpan_json(STATUS_FILE, state)
        return

    # 3. Cek kuota harian Lantai 2 (1 Shorts + 1 Video Panjang)
    target_mode = None
    if quota.get("shorts_count", 0) < 1:
        target_mode = "shorts"
    elif quota.get("long_count", 0) < 1:
        target_mode = "long"

    if target_mode is None:
        state["active_work"] = 0
        state["need_backup_link"] = False
        update_crew(state, "bos_jem", "Monitoring", "Kuota Lantai 2 hari ini tuntas!")
        state["last_updated"] = str_wib()
        simpan_json(STATUS_FILE, state)
        return

    state["active_work"] = 1
    is_shorts = (target_mode == "shorts")
    tambah_log(state, f"Memulai shift produksi Lantai 2 ({'Shorts' if is_shorts else 'Panjang'})...")

    kandidat = cari_kandidat_konten_anak(is_shorts, uploaded_ids, state)
    if not kandidat:
        state["need_backup_link"] = True
        tambah_log(state, "Belum ditemukan kandidat baru. Menunggu link cadangan di antrean_kids.json.")
        kirim_telegram("⚠️ <b>[LANTAI 2 — ZONA ANAK]</b> Tim belum menemukan kandidat baru. Tempel link video ramah anak di dashboard Lantai 2!")
    else:
        file_video = unduh_dan_rakit_hd(kandidat, is_shorts, state)
        if not file_video:
            state["need_backup_link"] = True
            tambah_log(state, "Unduhan gagal/resolusi <720p. Meminta link cadangan di Lantai 2.")
        else:
            state["need_backup_link"] = False
            meta = buat_metadata_seo(kandidat["title"], is_shorts, state)
            try:
                vid_id, yt_url = upload_ke_youtube(youtube, file_video, meta, state)
                uploaded_ids.add(kandidat["id"])
                uploaded_ids.add(vid_id)
                simpan_json(HISTORY_FILE, {"uploaded_ids": list(uploaded_ids)[-300:]})

                if is_shorts:
                    quota["shorts_count"] = quota.get("shorts_count", 0) + 1
                else:
                    quota["long_count"] = quota.get("long_count", 0) + 1

                tambah_log(state, f"SUKSES TAYANG LT.2: {meta['title']} ({yt_url})")
                kirim_telegram(
                    f"🌟 <b>[LANTAI 2 — ZONA ANAK TAYANG]</b>\n"
                    f"• Format: {'Shorts HD' if is_shorts else 'Video Panjang HD'}\n"
                    f"• Judul: {meta['title']}\n"
                    f"• Link: {yt_url}\n"
                    f"• Kuota Lt.2: Panjang {quota['long_count']}/1 • Shorts {quota['shorts_count']}/1"
                )
            except Exception as e:
                tambah_log(state, f"Gagal upload ke YouTube Lantai 2: {e}")
            finally:
                if os.path.exists(file_video):
                    os.remove(file_video)

    if os.path.exists("yt_cookies_lt2.txt"):
        try:
            os.remove("yt_cookies_lt2.txt")
        except Exception:
            pass

    state["active_work"] = 0
    state["last_updated"] = str_wib()
    simpan_json(STATUS_FILE, state)

if __name__ == "__main__":
    main()
