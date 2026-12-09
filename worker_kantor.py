import os
import json
import time
import random
import re
import hashlib
import subprocess
import urllib.request
import urllib.parse
from datetime import datetime, timezone, timedelta
import yt_dlp
from deep_translator import GoogleTranslator
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

WIB = timezone(timedelta(hours=7))
STATE_FILE = "status_kantor.json"
QUEUE_FILE = "antrean_link.json"
TEMP_DIR = "temp_produksi"
COOKIES_FILE = "yt_cookies.txt"

PENANDA_BONUS_AI = [
    "ai drama", "ai short drama", "ai micro drama", "ai movie", "ai film",
    "ai animation", "aidrama", "aivideo", "ai generated", "made with ai",
    "sora", "kling", "runway", "hailuo", "vidu", "seedance", "veo",
    "midjourney", "realistic ai", "ai短剧", "ai微短剧", "ai漫剧", "写实ai"
]

BLACKLIST_OTT_DAN_ASING = [
    "behind the scenes", "bts", "netflix", "wetv", "iqiyi",
    "youku", "tencent video", "mango tv", "viki", "dramabox", "reelshort",
    "shortmax", "flextv", "goodshort", "moboreels", "kalostv",
    "official mv", "official music video", "español", "espanol",
    "capitulo", "capítulo", "telenovela", "latino", "castellano",
    "pelicula", "película", "telemundo", "univision",
    "hindi", "urdu", "tamil", "telugu", "arabic", "français", "francais", "português"
]

KATA_KUNCI_JUDOL = [
    "slot", "gacor", "maxwin", "zeus", "pragmatic", "togel", "judi",
    "bandar", "depo", "deposit", "withdraw", "wd", "rtp", "scatter",
    "jackpot", "betting", "casino", "kasino", "poker", "sbobet",
    "situs resmi", "link alternatif", "daftar sekarang", "bonus new member",
    "mahjong ways", "olympus", "spadegaming", "habanero", "pg soft",
    "88", "777", "138", "303", "99", "toto"
]

DURASI_SHORTS_MIN = 30
DURASI_SHORTS_MAX = 170
DURASI_PANJANG_MIN = 300    # Minimal 5 menit
DURASI_PANJANG_MAX = 10800  # Maksimal 3 jam (180 menit)

MIN_VIEWS_PANJANG = 1500
MIN_VIEWS_SHORTS = 3000
MIN_RESOLUSI_HD = 720


def waktu_wib():
    return datetime.now(WIB)


def ekstrak_id_sumber(url):
    u = str(url or "").strip()
    m_yt = re.search(r'(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})', u)
    if m_yt:
        return m_yt.group(1)
    m_fb = re.search(r'(?:videos/|reel/|v=)(\d{8,20})', u)
    if m_fb:
        return f"fb_{m_fb.group(1)}"
    return "ext_" + hashlib.md5(u.encode("utf-8")).hexdigest()[:10]


def muat_antrean_link():
    if not os.path.exists(QUEUE_FILE):
        with open(QUEUE_FILE, "w", encoding="utf-8") as f:
            json.dump({"queue": []}, f, indent=2)
        return []
    try:
        with open(QUEUE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return [str(x).strip() for x in data.get("queue", []) if str(x).strip()]
    except Exception:
        return []


def simpan_antrean_link(daftar_url):
    with open(QUEUE_FILE, "w", encoding="utf-8") as f:
        json.dump({"queue": daftar_url}, f, ensure_ascii=False, indent=2)


def normalisasi_judul(teks):
    bersih = re.sub(r'[^a-z0-9\s]', ' ', str(teks or "").lower())
    kata_buang = {"sub", "indo", "shorts", "full", "episode", "movie", "drama", "pendek", "hd", "ai", "ep", "eps"}
    kata = [k for k in bersih.split() if k not in kata_buang and len(k) > 1]
    return " ".join(kata[:6])


def apakah_judul_duplikat(judul_baru, daftar_judul_lama):
    norm_baru = normalisasi_judul(judul_baru)
    if not norm_baru:
        return False
    set_baru = set(norm_baru.split())
    for lama in daftar_judul_lama:
        norm_lama = normalisasi_judul(lama)
        if not norm_lama:
            continue
        if norm_baru == norm_lama:
            return True
        set_lama = set(norm_lama.split())
        if len(set_baru) >= 3 and len(set_lama) >= 3:
            irisan = len(set_baru.intersection(set_lama))
            rasio = irisan / min(len(set_baru), len(set_lama))
            if rasio >= 0.75:
                return True
    return False


def deteksi_komentar_judol(teks):
    if not teks:
        return False
    t_lower = teks.lower()
    ada_unicode_aneh = any(0x1D400 <= ord(ch) <= 0x1D7FF or 0x24B6 <= ord(ch) <= 0x24E9 for ch in teks)
    bersih = re.sub(r'[^a-z0-9\s]', '', t_lower)

    skor_judol = 0
    for kw in KATA_KUNCI_JUDOL:
        if kw in t_lower or kw in bersih:
            skor_judol += 1

    if ada_unicode_aneh and (skor_judol >= 1 or "http" in t_lower or ".com" in t_lower or ".vip" in t_lower or ".xyz" in t_lower):
        return True
    if skor_judol >= 2:
        return True
    if any(p in t_lower for p in ["slot gacor", "situs gacor", "anti rungkad", "auto maxwin", "link bio", "cek profil"]):
        return True
    return False


def push_live_status():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    try:
        subprocess.run(["git", "config", "user.name", "Bos Jem AI"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["git", "config", "user.email", "bosjem@zonanganggur.local"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["git", "add", STATE_FILE, QUEUE_FILE], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        diff = subprocess.run(["git", "diff", "--staged", "--quiet"], check=False)
        if diff.returncode != 0:
            subprocess.run(["git", "commit", "-m", "Live update status kantor"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["git", "fetch", "origin", "main"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            rb = subprocess.run(["git", "rebase", "-X", "ours", "origin/main"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if rb.returncode != 0:
                subprocess.run(["git", "rebase", "--abort"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                subprocess.run(["git", "pull", "-X", "ours", "origin", "main"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["git", "push", "origin", "main"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


def siapkan_cookies_youtube():
    cookies_raw = os.environ.get("YOUTUBE_COOKIES_TXT", "").strip()
    if cookies_raw:
        with open(COOKIES_FILE, "w", encoding="utf-8") as f:
            f.write(cookies_raw + "\n")
        return COOKIES_FILE
    return None


def opsi_dasar_ytdlp(cookies_path=None, gunakan_cookies=True):
    opts = {
        "quiet": True,
        "no_warnings": True,
        "nocheckcertificate": True,
        "geo_bypass": True,
        "socket_timeout": 30,
        "retries": 2,
        "js_runtimes": {"deno": {}, "node": {}},
        "remote_components": ["ejs:github"],
    }
    if gunakan_cookies and cookies_path and os.path.exists(cookies_path):
        opts["cookiefile"] = cookies_path
    return opts


def cek_resolusi_fisik_ffprobe(video_path):
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height",
        "-of", "json", video_path
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    info = json.loads(res.stdout or "{}")
    streams = info.get("streams", [])
    if not streams:
        raise RuntimeError("Stream video tidak terbaca oleh ffprobe")

    w = int(streams[0].get("width") or 0)
    h = int(streams[0].get("height") or 0)
    sisi_pendek = min(w, h)
    if sisi_pendek < MIN_RESOLUSI_HD:
        raise RuntimeError(f"Resolusi fisik file hanya {w}x{h} (wajib HD >= 720p)")
    return w, h


def load_state():
    hari_ini = waktu_wib().strftime("%Y-%m-%d")
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            data.setdefault("uploaded_ids", [])
            data.setdefault("uploaded_titles", [])
            data.setdefault("published_history", [])
            data.setdefault("blocked_videos", [])
            data.setdefault("alerted_videos", [])
            data.setdefault("replied_comment_ids", [])
            data.setdefault("deleted_judol_count", 0)
            data.setdefault("need_backup_link", False)
            quota = data.get("daily_quota", {})
            if quota.get("date") != hari_ini:
                data["daily_quota"] = {"date": hari_ini, "long_count": 0, "shorts_count": 0}
                data["deleted_judol_count"] = 0
            if "rara" not in data.get("crew", {}):
                data["crew"] = default_crew()
            return data
    return {
        "office_open": True,
        "last_updated": "",
        "active_work": 1,
        "need_backup_link": False,
        "tokens_used": 0,
        "daily_quota": {"date": hari_ini, "long_count": 0, "shorts_count": 0},
        "deleted_judol_count": 0,
        "uploaded_ids": [],
        "uploaded_titles": [],
        "published_history": [],
        "blocked_videos": [],
        "alerted_videos": [],
        "replied_comment_ids": [],
        "watchlist": [],
        "latest_seo": {},
        "logs": [],
        "crew": default_crew()
    }


def default_crew():
    return {
        "rara": {
            "name": "Rara",
            "role": "AI Drama China & Barat Analyst",
            "division": "Riset & Analisis Tren YouTube",
            "status": "Working",
            "bubble": "Menganalisis drama China & Barat AI HD (>=720p)"
        },
        "riko": {
            "name": "Riko",
            "role": "Copyright Analyst & Downloader (YT/FB)",
            "division": "Audit Hak Cipta & Unduhan",
            "status": "Working",
            "bubble": "Siap audit hak cipta & unduh video HD"
        },
        "putri": {
            "name": "Putri",
            "role": "YouTube SEO & Publishing Expert",
            "division": "Optimasi SEO & Publikasi",
            "status": "Working",
            "bubble": "Menyiapkan metadata SEO & jadwal tayang"
        },
        "indah": {
            "name": "Indah",
            "role": "23H Community & Anti-Judol Moderator",
            "division": "Moderasi Judol & Balas Komen (1-5 mnt)",
            "status": "Working",
            "bubble": "Siaga 23 jam hapus judol & balas komen"
        },
        "bos_jem": {
            "name": "Bos Jem",
            "role": "Head of Studio & Telegram Reporter",
            "division": "Pengawasan & Laporan Telegram",
            "status": "Monitoring",
            "bubble": "Mengawasi seluruh tim & laporan Telegram"
        }
    }


def save_state(state, sync_github=False):
    state["last_updated"] = waktu_wib().strftime("%Y-%m-%d %H:%M:%S WIB")
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    if sync_github:
        push_live_status()


def tambah_log(state, pesan, sync_github=False):
    jam_str = waktu_wib().strftime("%H:%M:%S WIB")
    state["logs"].insert(0, f"[{jam_str}] {pesan}")
    state["logs"] = state["logs"][:35]
    print(f"[{jam_str}] {pesan}", flush=True)
    save_state(state, sync_github=sync_github)


def set_staf(state, key, status, bubble, sync_github=False):
    state["crew"][key]["status"] = status
    state["crew"][key]["bubble"] = bubble
    save_state(state, sync_github=sync_github)


def kirim_laporan_telegram_bos_jem(pesan_teks):
    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if tg_token and tg_chat_id:
        try:
            url = f"https://api.telegram.org/bot{tg_token}/sendMessage"
            data = urllib.parse.urlencode({"chat_id": tg_chat_id, "text": pesan_teks}).encode("utf-8")
            with urllib.request.urlopen(url, data=data, timeout=15) as resp:
                print("SUKSES Telegram Bos Jem:", resp.status, flush=True)
        except Exception as e:
            print("GAGAL Telegram Bos Jem:", repr(e), flush=True)


def panggil_gemini_api(prompt, temperature=0.8, max_tokens=450, timeout=15):
    """Mencoba memanggil Gemini API secara berurutan dengan fallback model aktif."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    for model_name in ["gemini-2.5-flash", "gemini-2.0-flash"]:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
            payload = json.dumps({
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens}
            }).encode("utf-8")
            req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                hasil = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                if hasil:
                    return hasil
        except Exception:
            continue
    return None


def get_youtube_service():
    token_raw = os.environ.get("YOUTUBE_TOKEN_JSON", "").strip()
    if not token_raw:
        return None
    info = json.loads(token_raw)
    creds = Credentials.from_authorized_user_info(info)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)


def ambil_daftar_judul_channel_live(youtube, state):
    semua_judul = list(state.get("uploaded_titles", []))
    for h in state.get("published_history", []):
        if h.get("title"):
            semua_judul.append(h["title"])
    try:
        ch_res = youtube.channels().list(part="contentDetails", mine=True).execute()
        items = ch_res.get("items", [])
        if items:
            uploads_id = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
            pl_res = youtube.playlistItems().list(part="snippet", playlistId=uploads_id, maxResults=50).execute()
            for it in pl_res.get("items", []):
                t = it["snippet"].get("title", "")
                if t and t not in semua_judul:
                    semua_judul.append(t)
    except Exception:
        pass
    state["uploaded_titles"] = list(dict.fromkeys(semua_judul))[-300:]
    return state["uploaded_titles"]


def ambil_kunci_seri(judul):
    kata_bersih = "".join(c if c.isalnum() or c.isspace() else " " for c in judul.lower()).split()
    return " ".join(kata_bersih[:2]) if kata_bersih else judul[:15].lower()


def hitung_skor_engagement(views, likes=0, comments=0, created_ts=0, skor_bonus=0):
    skor = float(views)
    if likes > 0:
        skor += likes * 15.0
    if comments > 0:
        skor += comments * 40.0
    if created_ts and created_ts > 0:
        umur_hari = max(1.0, (time.time() - created_ts) / 86400.0)
        kecepatan_harian = views / umur_hari
        skor += kecepatan_harian * 5.0
    pengali_ai = 1.4 if skor_bonus >= 2 else 1.0
    return int(skor * pengali_ai)


def evaluasi_kandidat_ai(judul, deskripsi="", tags=None, uploader="", bahasa=""):
    bahasa_low = (bahasa or "").lower().strip()
    if bahasa_low and bahasa_low not in ["en", "en-us", "en-gb", "zh", "zh-cn", "zh-tw", "zh-hans", "zh-hant", "id", "cmn"]:
        return False, 0

    gabungan = f"{judul} {deskripsi} {' '.join(tags or [])} {uploader}".lower()
    if any(b in gabungan for b in BLACKLIST_OTT_DAN_ASING):
        return False, 0

    skor_bonus = sum(2 for p in PENANDA_BONUS_AI if p in gabungan)
    return True, skor_bonus


def format_srt_time(detik):
    ms = int((detik % 1) * 1000)
    s = int(detik)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def terjemahkan_srt_ke_indo(srt_sumber, srt_tujuan):
    with open(srt_sumber, "r", encoding="utf-8", errors="ignore") as f:
        konten = f.read()

    blok = re.split(r'\n\s*\n', konten.strip())
    entries = []
    for b in blok:
        lines = [ln.strip() for ln in b.splitlines() if ln.strip()]
        if len(lines) >= 3 and "-->" in lines[1]:
            entries.append((lines[0], lines[1], " ".join(lines[2:])))

    if not entries:
        return False

    translator = GoogleTranslator(source="auto", target="id")
    hasil_terjemahan = []
    for i in range(0, len(entries), 25):
        potongan = [e[2] for e in entries[i:i + 25]]
        try:
            hasil_terjemahan.extend(translator.translate_batch(potongan))
        except Exception:
            hasil_terjemahan.extend(potongan)

    with open(srt_tujuan, "w", encoding="utf-8") as f:
        for idx, ((_, waktu_tc, _), teks_id) in enumerate(zip(entries, hasil_terjemahan), start=1):
            f.write(f"{idx}\n{waktu_tc}\n{teks_id or ''}\n\n")
    return True


def buat_subtitel_indo_cadangan(video_path, srt_path):
    from faster_whisper import WhisperModel
    model = WhisperModel("tiny", device="cpu", compute_type="int8")
    segments, info = model.transcribe(video_path, beam_size=1, vad_filter=True)

    bahasa_audio = getattr(info, "language", "")
    if bahasa_audio and bahasa_audio not in ["zh", "en", "id"]:
        raise RuntimeError(f"Audio terdeteksi bahasa '{bahasa_audio.upper()}' (bukan China/Barat)")

    daftar_segmen = [(seg.start, seg.end, seg.text.strip()) for seg in segments if seg.text.strip()]
    translator = GoogleTranslator(source="auto", target="id")
    hasil_terjemahan = []
    for i in range(0, len(daftar_segmen), 25):
        potongan = [item[2] for item in daftar_segmen[i:i + 25]]
        try:
            hasil_terjemahan.extend(translator.translate_batch(potongan))
        except Exception:
            hasil_terjemahan.extend(potongan)

    with open(srt_path, "w", encoding="utf-8") as f:
        for idx, ((mulai, selesai, _), teks_id) in enumerate(zip(daftar_segmen, hasil_terjemahan), start=1):
            f.write(f"{idx}\n{format_srt_time(mulai)} --> {format_srt_time(selesai)}\n{teks_id or ''}\n\n")


def unduh_video_dan_sub_riko(url, video_path, srt_path, cookies_path, state):
    """
    Riko mengunduh video HD (>=720p) & subtitle:
    - Jika URL berasal dari YouTube: mencoba https://app.ytdown.to/en38/ lalu yt-dlp.
    - Jika URL berasal dari Facebook (watch/reel/videos): langsung mengunduh via yt-dlp.
    """
    raw_srt_path = srt_path.replace("_id.srt", "_raw.srt")
    is_yt = ("youtube.com" in url.lower()) or ("youtu.be" in url.lower())
    is_fb = ("facebook.com" in url.lower()) or ("fb.watch" in url.lower())
    berhasil_ytdown = False

    if is_yt:
        try:
            from playwright.sync_api import sync_playwright
            tambah_log(state, "Riko membuka https://app.ytdown.to/en38/ untuk mengunduh video & subtitle...")
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
                context = browser.new_context(
                    accept_downloads=True,
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
                )
                page = context.new_page()
                page.goto("https://app.ytdown.to/en38/", wait_until="domcontentloaded", timeout=35000)

                input_box = page.locator("input[type='text'], input[type='url'], input[name*='url']").first
                input_box.fill(url)

                btn_submit = page.locator("button[type='submit'], button:has-text('Download'), button:has-text('Start'), button:has-text('Get')").first
                btn_submit.click()

                page.wait_for_timeout(7000)

                tombol_hd = page.locator("a:has-text('1080'), button:has-text('1080'), a:has-text('720'), button:has-text('720')").first
                if tombol_hd.count() > 0:
                    with page.expect_download(timeout=300000) as dl_info:
                        tombol_hd.click()
                    download = dl_info.value
                    download.save_as(video_path)
                    if os.path.exists(video_path) and os.path.getsize(video_path) > 50000:
                        berhasil_ytdown = True
                        tambah_log(state, "Riko berhasil mengunduh video HD dari app.ytdown.to/en38/!")

                tombol_sub = page.locator("a:has-text('SRT'), a:has-text('Subtitle'), button:has-text('SRT'), button:has-text('Subtitle')").first
                if berhasil_ytdown and tombol_sub.count() > 0:
                    try:
                        with page.expect_download(timeout=30000) as sub_info:
                            tombol_sub.click()
                        sub_dl = sub_info.value
                        sub_dl.save_as(raw_srt_path)
                        if os.path.exists(raw_srt_path) and os.path.getsize(raw_srt_path) > 20:
                            terjemahkan_srt_ke_indo(raw_srt_path, srt_path)
                            tambah_log(state, "Riko berhasil mengunduh & menerjemahkan subtitle dari ytdown.to!")
                    except Exception:
                        pass

                browser.close()
        except Exception as err_pw:
            tambah_log(state, f"Info browser ytdown.to ({str(err_pw)[:65]}), Riko melanjutkan jalur cadangan...")

    if not berhasil_ytdown:
        if is_fb:
            tambah_log(state, "Riko mendeteksi sumber Facebook — mengunduh langsung kualitas HD via yt-dlp...")
            format_hd_wajib = "bestvideo[height>=720]+bestaudio/best[height>=720]/best"
            percobaan_opsi = [{"extractor_args": None, "use_cookies": False}]
        else:
            format_hd_wajib = (
                "bestvideo[height>=720][height<=1080][ext=mp4]+bestaudio[ext=m4a]/"
                "bestvideo[width>=720][width<=1080][ext=mp4]+bestaudio[ext=m4a]/"
                "bestvideo[height>=720]+bestaudio/"
                "bestvideo[width>=720]+bestaudio/"
                "best[height>=720]/best[width>=720]"
            )
            percobaan_opsi = [
                {"extractor_args": {"youtube": {"player_client": ["web", "mweb"]}}, "use_cookies": True},
                {"extractor_args": {"youtube": {"player_client": ["tv_embedded", "android_vr"]}}, "use_cookies": True},
                {"extractor_args": {"youtube": {"player_client": ["tv_embedded", "android_vr"]}}, "use_cookies": False},
            ]

        error_terakhir = "Gagal mengunduh HD >= 720p"
        for cfg in percobaan_opsi:
            ydl_opts = opsi_dasar_ytdlp(cookies_path=cookies_path, gunakan_cookies=(cfg["use_cookies"] and is_yt))
            ydl_opts["outtmpl"] = video_path
            ydl_opts["merge_output_format"] = "mp4"
            ydl_opts["format"] = format_hd_wajib
            ydl_opts["writesubtitles"] = True
            ydl_opts["writeautomaticsub"] = True
            ydl_opts["subtitleslangs"] = ["id", "en", "zh-Hans", "zh"]
            ydl_opts["subtitlesformat"] = "srt"
            if cfg["extractor_args"]:
                ydl_opts["extractor_args"] = cfg["extractor_args"]

            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])
                if os.path.exists(video_path) and os.path.getsize(video_path) > 50000:
                    base_no_ext = video_path.replace(".mp4", "")
                    for lang_code in ["id", "en", "zh-Hans", "zh"]:
                        kandidat_sub = f"{base_no_ext}.{lang_code}.srt"
                        if os.path.exists(kandidat_sub):
                            if lang_code == "id":
                                os.replace(kandidat_sub, srt_path)
                            else:
                                terjemahkan_srt_ke_indo(kandidat_sub, srt_path)
                                os.remove(kandidat_sub)
                            break
                    break
            except Exception as e:
                if os.path.exists(video_path):
                    os.remove(video_path)
                error_terakhir = str(e).replace("\n", " ")[:100]

        if not (os.path.exists(video_path) and os.path.getsize(video_path) > 50000):
            raise RuntimeError(error_terakhir)

    w, h = cek_resolusi_fisik_ffprobe(video_path)

    if not (os.path.exists(srt_path) and os.path.getsize(srt_path) > 20):
        tambah_log(state, "Subtitle bawaan kosong, Riko menyusun takarir Bahasa Indonesia dari dialog...")
        buat_subtitel_indo_cadangan(video_path, srt_path)

    if os.path.exists(raw_srt_path):
        os.remove(raw_srt_path)

    return w, h


def susun_balasan_ramah_indah(penulis, teks_komen, judul_video=""):
    nama_raw = re.sub(r'[^a-zA-Z0-9\s]', '', str(penulis or "")).strip()
    nama = nama_raw.split()[0].capitalize() if nama_raw else "Kak"
    if len(nama) <= 2 or nama.lower() in ["user", "akun", "channel"]:
        nama = "Kak"

    prompt = (
        f"Kamu adalah Indah, moderator & admin komunitas channel YouTube 'Zona Nganggur' (tayangan drama AI China & Barat sub Indo).\n"
        f"Balas komentar penonton di bawah ini dengan bahasa Indonesia yang hangat, ramah, santai, dan sopan.\n"
        f"Aturan:\n"
        f"- Maksimal 1-2 kalimat singkat (maksimal 180 karakter) dengan 1-2 emoji yang sesuai.\n"
        f"- Panggil penonton dengan nama '{nama}'.\n"
        f"- Jangan gunakan tanda kutip di awal/akhir balasan.\n\n"
        f"Judul Video: {judul_video}\n"
        f"Komentar dari {nama}: {teks_komen}"
    )
    hasil_ai = panggil_gemini_api(prompt, temperature=0.85, max_tokens=120, timeout=12)
    if hasil_ai:
        return hasil_ai.strip('"').strip("'")

    t = teks_komen.lower().strip()
    if any(k in t for k in ["lanjut", "part 2", "episode", "eps", "kelanjutan", "mana lagi", "upload lagi", "gantung"]):
        return random.choice([
            f"Sabar ya {nama}, tim kita lagi siapkan kelanjutannya! Nyalakan lonceng notifikasi biar gak ketinggalan 🔔",
            f"Siap {nama}! Dukungan kamu bikin tim makin semangat rilis episode berikutnya ✨"
        ])
    elif any(k in t for k in ["seru", "keren", "bagus", "mantap", "gokil", "pecah", "plot twist", "suka banget"]):
        return random.choice([
            f"Seru banget ya alurnya {nama} 🔥 Makasih banyak sudah menonton sampai selesai!",
            f"Senang banget kalau pilihan ceritanya cocok sama selera kamu {nama} 🙌"
        ])
    else:
        return random.choice([
            f"Terima kasih banyak sudah mampir menonton {nama}! Next mau dibawakan drama tema apa lagi nih? 🙌",
            f"Makasih sudah menemani nonton {nama} ✨ Jangan lupa cek episode seru lainnya di playlist ya!"
        ])


def jalankan_moderasi_judol_dan_balas_indah(youtube, state):
    set_staf(state, "indah", "Working", "Siaga 23 jam: Menyaring judol & cek jeda komen 1-5 mnt...", sync_github=True)
    balasan_baru = 0
    judol_dihapus = 0
    temuan_klaim_penonton = []

    try:
        ch_res = youtube.channels().list(part="id,contentDetails", mine=True).execute()
        items = ch_res.get("items", [])
        if not items:
            tambah_log(state, "Indah: Channel YouTube tidak ditemukan pada token.")
            return 0, 0, []

        my_channel_id = items[0]["id"]
        uploads_id = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
        pl_res = youtube.playlistItems().list(part="snippet", playlistId=uploads_id, maxResults=20).execute()

        sekarang_utc = datetime.now(timezone.utc)

        for item in pl_res.get("items", []):
            vid_id = item["snippet"]["resourceId"]["videoId"]
            judul_video = item["snippet"].get("title", "Drama Pilihan")
            try:
                th_res = youtube.commentThreads().list(
                    part="snippet,replies", videoId=vid_id, maxResults=30, textFormat="plainText"
                ).execute()
                for th in th_res.get("items", []):
                    top_comment = th["snippet"]["topLevelComment"]
                    cid = top_comment["id"]
                    snip = top_comment["snippet"]
                    author_id = snip.get("authorChannelId", {}).get("value", "")
                    penulis = snip.get("authorDisplayName", "Kak")
                    teks_komen = snip.get("textDisplay", "")
                    published_at_str = snip.get("publishedAt", "")

                    if author_id == my_channel_id:
                        continue

                    if deteksi_komentar_judol(teks_komen):
                        try:
                            youtube.comments().setModerationStatus(
                                id=cid,
                                moderationStatus="rejected",
                                banAuthor=True
                            ).execute()
                            judol_dihapus += 1
                            state["deleted_judol_count"] = state.get("deleted_judol_count", 0) + 1
                            tambah_log(state, f"Indah MENGHAPUS komentar judol dari '{penulis}': '{teks_komen[:45]}...'")
                        except Exception:
                            try:
                                youtube.comments().delete(id=cid).execute()
                                judol_dihapus += 1
                                state["deleted_judol_count"] = state.get("deleted_judol_count", 0) + 1
                                tambah_log(state, f"Indah MENGHAPUS komentar judol dari '{penulis}'")
                            except Exception as e_del:
                                tambah_log(state, f"Indah gagal hapus komen judol: {str(e_del)[:60]}")
                        continue

                    if any(w in teks_komen.lower() for w in ["copyright", "hak cipta", "suara hilang", "muted", "diblokir", "blocked"]):
                        temuan_klaim_penonton.append(f"'{judul_video[:30]}...' ({penulis}: {teks_komen[:40]})")

                    if cid in state["replied_comment_ids"]:
                        continue

                    existing_replies = th.get("replies", {}).get("comments", [])
                    sudah_dibalas_channel = any(
                        rep.get("snippet", {}).get("authorChannelId", {}).get("value") == my_channel_id
                        for rep in existing_replies
                    )
                    if sudah_dibalas_channel:
                        state["replied_comment_ids"].append(cid)
                        continue

                    umur_detik = 999
                    if published_at_str:
                        try:
                            waktu_komen = datetime.fromisoformat(published_at_str.replace("Z", "+00:00"))
                            umur_detik = (sekarang_utc - waktu_komen).total_seconds()
                        except Exception:
                            umur_detik = 180

                    jeda_target_detik = random.randint(60, 300)
                    if umur_detik < 60:
                        sisa_tunggu = int(jeda_target_detik - umur_detik)
                        if sisa_tunggu <= 95:
                            tambah_log(state, f"Indah menunggu jeda alami {sisa_tunggu} dtk sebelum membalas {penulis}...")
                            time.sleep(sisa_tunggu)
                        else:
                            continue

                    balasan = susun_balasan_ramah_indah(penulis, teks_komen, judul_video)
                    youtube.comments().insert(
                        part="snippet",
                        body={"snippet": {"parentId": cid, "textOriginal": balasan}}
                    ).execute()

                    state["replied_comment_ids"].append(cid)
                    state["replied_comment_ids"] = state["replied_comment_ids"][-800:]
                    balasan_baru += 1
                    tambah_log(state, f"Indah membalas {penulis} (jeda alami): '{balasan[:50]}...'")
                    time.sleep(random.uniform(2.0, 4.5))
            except Exception as err_vid:
                pesan_err = str(err_vid)
                if "commentsDisabled" not in pesan_err:
                    tambah_log(state, f"Indah gagal cek komen video {vid_id}: {pesan_err[:70]}")
                continue
    except Exception as e:
        err_msg = str(e)
        if "403" in err_msg:
            tambah_log(state, "Indah ditolak API (403): Perbarui YOUTUBE_TOKEN_JSON dengan scope 'youtube.force-ssl'!")
        else:
            tambah_log(state, f"Indah error akses komentar: {err_msg[:75]}")
    finally:
        ket_selesai = (
            f"Siaga 23 Jam • Hapus {judol_dihapus} judol, balas {balasan_baru} komen"
            if (judol_dihapus > 0 or balasan_baru > 0)
            else "Siaga 23 Jam • Memantau judol & balasan (jeda 1-5 mnt)"
        )
        set_staf(state, "indah", "Working", ket_selesai, sync_github=True)

    return balasan_baru, judol_dihapus, temuan_klaim_penonton


def audit_takedown_bos_jem(youtube, state):
    set_staf(state, "bos_jem", "Working", "Mengaudit status takedown & blokir video...")
    peringatan_baru = []
    riwayat = state.get("published_history", [])
    if not riwayat:
        return []

    hari_ini = waktu_wib().strftime("%Y-%m-%d")
    quota = state["daily_quota"]

    cek_list = riwayat[-15:]
    ids_str = ",".join([v["yt_id"] for v in cek_list if v.get("yt_id")])
    if not ids_str:
        return []

    try:
        res = youtube.videos().list(part="snippet,status,contentDetails", id=ids_str).execute()
        ditemukan_map = {item["id"]: item for item in res.get("items", [])}

        for catatan in cek_list:
            yid = catatan.get("yt_id")
            judul = catatan.get("title", yid)
            if not yid:
                continue

            item = ditemukan_map.get(yid)
            masalah = None

            if not item:
                masalah = "Video hilang / Takedown permanen dari YouTube"
            else:
                st = item.get("status", {})
                cd = item.get("contentDetails", {})
                upload_status = st.get("uploadStatus", "")
                rejection = st.get("rejectionReason", "")
                privacy = st.get("privacyStatus", "")
                region_res = cd.get("regionRestriction", {})
                blocked_regions = region_res.get("blocked", [])

                if upload_status in ["rejected", "deleted", "failed"]:
                    masalah = f"Status {upload_status.upper()} (Alasan: {rejection or 'Pelanggaran/Copyright'})"
                elif privacy == "private" and catatan.get("expected_public", True):
                    masalah = "Video dikunci menjadi Private oleh sistem YouTube"
                elif blocked_regions:
                    masalah = f"Diblokir di {len(blocked_regions)} negara ({', '.join(blocked_regions[:5])})"

            if masalah:
                if yid not in state["blocked_videos"]:
                    state["blocked_videos"].append(yid)
                catatan["status_takedown"] = "takedown"

                pub_date = str(catatan.get("published_at", ""))[:10]
                is_shorts_video = (catatan.get("format") == "Shorts")
                info_reset_kuota = ""

                if pub_date == hari_ini and not catatan.get("quota_refunded", False):
                    catatan["quota_refunded"] = True
                    if is_shorts_video and quota.get("shorts_count", 0) > 0:
                        quota["shorts_count"] -= 1
                        info_reset_kuota = " -> Kuota SHORTS dikembalikan menjadi 0/1 (siap posting ulang)!"
                    elif not is_shorts_video and quota.get("long_count", 0) > 0:
                        quota["long_count"] -= 1
                        info_reset_kuota = " -> Kuota DRAMA PANJANG dikembalikan menjadi 0/1 (siap posting ulang)!"

                if info_reset_kuota or yid not in state.get("alerted_videos", []):
                    state.setdefault("alerted_videos", []).append(yid)
                    pesan_alert = f"• {judul[:45]}... (https://youtu.be/{yid}) -> {masalah}{info_reset_kuota}"
                    peringatan_baru.append(pesan_alert)
                    tambah_log(state, f"ALERT BOS JEM: {pesan_alert}")

    except Exception as e:
        tambah_log(state, f"Bos Jem melewati audit API video: {str(e)[:60]}")

    return peringatan_baru


def durasi_sesuai_target(dur, mode_shorts):
    if mode_shorts:
        return DURASI_SHORTS_MIN <= dur <= DURASI_SHORTS_MAX
    return DURASI_PANJANG_MIN <= dur <= DURASI_PANJANG_MAX


def format_label_durasi(dur):
    menit_total = int(dur // 60)
    if menit_total >= 60:
        jam = menit_total // 60
        sisa_mnt = menit_total % 60
        return f"{jam} jam {sisa_mnt} mnt"
    return f"{round(dur / 60, 1)} mnt"


def riset_drama_ai_rara(state, target_kw_manual, cookies_path, mode_shorts, daftar_judul_lama):
    if mode_shorts:
        kueri_pencarian = [
            "chinese ai short drama eng sub",
            "ai short drama western billionaire",
            "ai micro drama realistic",
            "short drama vertical ai",
            "AI短剧 霸总",
            "ai movie trailer short drama"
        ]
    else:
        kueri_pencarian = [
            "chinese ai short drama full episode eng sub",
            "ai short film full movie western drama",
            "ai generated drama full movie",
            "chinese short drama full compilation eng sub",
            "billionaire ceo short drama full movie",
            "AI短剧 全集 完整版",
            "AI微短剧 完整版"
        ]

    if target_kw_manual and target_kw_manual.lower() != "sang perintis miliarder drama china ai":
        kueri_pencarian.insert(0, target_kw_manual)
    else:
        random.shuffle(kueri_pencarian)

    kandidat_yt = []
    label_mode = "SHORTS (<3 mnt)" if mode_shorts else "DRAMA PANJANG (5 mnt - 3 jam)"

    for percobaan, kueri in enumerate(kueri_pencarian[:6], start=1):
        set_staf(state, "rara", "Working", f"Analisis Drama AI China/Barat #{percobaan}...")
        tambah_log(state, f"Rara menganalisis tren YouTube ({label_mode}) #{percobaan}: '{kueri}'...")
        ydl_opts = opsi_dasar_ytdlp(cookies_path=cookies_path, gunakan_cookies=True)
        ydl_opts["skip_download"] = True
        ydl_opts["ignoreerrors"] = True
        ydl_opts["extract_flat"] = "in_playlist"
        ydl_opts["playlistend"] = 35

        if mode_shorts:
            target_search = f"ytsearch35:{kueri}"
        else:
            filter_durasi_yt = "EgIYAQ%3D%3D" if percobaan % 2 == 1 else "EgIYAg%3D%3D"
            target_search = f"https://www.youtube.com/results?search_query={urllib.parse.quote(kueri)}&sp={filter_durasi_yt}"

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(target_search, download=False)
            for e in (info or {}).get("entries") or []:
                if not e or not e.get("id") or len(e["id"]) != 11 or e["id"] in state["uploaded_ids"] or e.get("is_live"):
                    continue
                dur = e.get("duration") or 0
                if dur <= 0 or not durasi_sesuai_target(dur, mode_shorts):
                    continue
                views = e.get("view_count") or 0
                min_v = MIN_VIEWS_SHORTS if mode_shorts else MIN_VIEWS_PANJANG
                if views > 0 and views < min_v:
                    continue

                judul = e.get("title") or ""
                if apakah_judul_duplikat(judul, daftar_judul_lama):
                    continue

                desk = e.get("description") or ""
                uploader = e.get("uploader") or e.get("channel") or ""
                lolos, skor_bonus = evaluasi_kandidat_ai(judul, desk, [], uploader, "")
                if not lolos:
                    continue

                asal_drama = "Drama China AI" if any(c in judul.lower() for c in ["chinese", "china", "短剧", "霸总", "dracin"]) else "Drama Barat/Global AI"
                eng_score = hitung_skor_engagement(views or 5000, 0, 0, 0, skor_bonus)
                kandidat_yt.append({
                    "id": e["id"],
                    "title": judul,
                    "url": f"https://www.youtube.com/watch?v={e['id']}",
                    "views": views or 5000,
                    "duration": dur,
                    "is_short": mode_shorts,
                    "engagement_score": eng_score,
                    "dub_type": f"{asal_drama} ({format_label_durasi(dur)} • {(views or 5000):,} views)"
                })
        if len(kandidat_yt) >= 15:
            break

    kandidat_yt.sort(key=lambda x: x["engagement_score"], reverse=True)
    kandidat_beragam = []
    seri_terpakai = set()
    for item in kandidat_yt:
        kunci = ambil_kunci_seri(item["title"])
        if kunci in seri_terpakai:
            continue
        seri_terpakai.add(kunci)
        kandidat_beragam.append(item)

    return kandidat_beragam


def analisis_hak_cipta_dan_hd_riko(info_dict, mode_shorts, daftar_judul_lama):
    judul_full = str(info_dict.get("title") or "")
    if apakah_judul_duplikat(judul_full, daftar_judul_lama):
        return False, "Duplikat judul di channel"

    uploader = str(info_dict.get("uploader") or info_dict.get("channel") or "").lower()
    ott_resmi = [
        "wetv", "iqiyi", "youku", "tencent video", "mango tv", "netflix",
        "telemundo", "univision", "reelshort", "dramabox", "shortmax", "hbo", "disney"
    ]
    if any(st in uploader for st in ott_resmi):
        return False, f"Risiko hak cipta tinggi: kanal resmi ({uploader})"

    lisensi = str(info_dict.get("license") or "").lower()
    desk_full = str(info_dict.get("description") or "").lower()
    if any(w in desk_full for w in ["all rights reserved", "copyright claim", "strictly prohibited", "licensed to youtube by"]):
        return False, "Risiko hak cipta: klaim lisensi ketat di deskripsi"

    bahasa = str(info_dict.get("language") or "").lower()
    if bahasa and bahasa not in ["en", "en-us", "en-gb", "zh", "zh-cn", "zh-tw", "zh-hans", "zh-hant", "id", "cmn"]:
        return False, f"Bahasa '{bahasa}' di luar fokus China/Barat"

    tags_full = info_dict.get("tags") or []
    lolos, _ = evaluasi_kandidat_ai(judul_full, desk_full, tags_full, uploader, bahasa)
    if not lolos:
        return False, "Terdeteksi konten OTT berhak cipta"

    dur_asli = info_dict.get("duration") or 0
    if dur_asli <= 0 or not durasi_sesuai_target(dur_asli, mode_shorts):
        return False, f"Durasi ({format_label_durasi(dur_asli)}) di luar target"

    formats = info_dict.get("formats") or []
    resolusi_maks_terpendek = 0
    for fmt in formats:
        w = fmt.get("width") or 0
        h = fmt.get("height") or 0
        if w > 0 and h > 0:
            resolusi_maks_terpendek = max(resolusi_maks_terpendek, min(w, h))

    if resolusi_maks_terpendek == 0:
        w_top = info_dict.get("width") or 0
        h_top = info_dict.get("height") or 0
        if w_top > 0 and h_top > 0:
            resolusi_maks_terpendek = min(w_top, h_top)

    if resolusi_maks_terpendek > 0 and resolusi_maks_terpendek < MIN_RESOLUSI_HD:
        return False, f"Resolusi hanya {resolusi_maks_terpendek}p (Wajib HD >= 720p)"

    return True, f"Aman hak cipta ({lisensi or 'Standard AI'}) & HD {resolusi_maks_terpendek or '>=720'}p"


def bersihkan_dan_terjemahkan_judul(judul_asli):
    """Membersihkan metrik Facebook, embel-embel teknis, dan menerjemahkan judul asing ke Bahasa Indonesia."""
    teks = str(judul_asli or "").strip()

    if re.match(r'^Drama Pilihan \([a-zA-Z0-9_-]+\)$', teks):
        return "Kisah Rahasia Sang Pewaris & Cinta Terlarang"

    # Hapus awalan metrik Facebook: "4.7M views · 155K reactions | " atau "12K views | "
    teks = re.sub(r'^[\d.,]+[KMBkmb]?\s*views.*?(?:\||·|-)\s*', '', teks, flags=re.IGNORECASE)
    teks = re.sub(r'^[\d.,]+[KMBkmb]?\s*reactions\s*\|\s*', '', teks, flags=re.IGNORECASE)

    # Hapus tanda kurung, tagar, label teknis, dan elipsis terpotong "..."
    teks = re.sub(r'\[[^\]]*\]|\([^\)]*\)|【[^】]*】', ' ', teks)
    pola_sampah = [
        r'\b(eng\s*sub|indo\s*sub|sub\s*indo|full\s*episode|full\s*movie|official|trailer|hd|4k|1080p|720p|ai\s*generated|sora|kling|runway|veo|reels?|watch)\b',
        r'#\S+',
        r'\.{2,}$'
    ]
    for pola in pola_sampah:
        teks = re.sub(pola, ' ', teks, flags=re.IGNORECASE)

    teks = re.sub(r'\s+', ' ', teks).strip(" -|•:·….")

    if teks:
        try:
            hasil_trans = GoogleTranslator(source="auto", target="id").translate(teks)
            if hasil_trans and len(hasil_trans.strip()) > 3:
                teks = hasil_trans.strip()
        except Exception:
            pass

    return teks[:70].strip() or "Kisah Cinta & Balas Dendam Sang CEO"


def optimasi_seo_putri(judul_asli, mode_shorts, deskripsi_asli=""):
    judul_indo_dasar = bersihkan_dan_terjemahkan_judul(judul_asli)
    ringkasan_konteks = bersihkan_dan_terjemahkan_judul(str(deskripsi_asli or "")[:300])

    jenis = "YouTube Shorts (vertikal < 3 menit)" if mode_shorts else "Video Drama Panjang Full Episode"
    aturan_format = (
        "Wajib akhiri dengan '#Shorts'. Maksimal 80 karakter."
        if mode_shorts
        else "Gunakan gaya judul alur cerita drama yang mengalir alami (contoh: 'Pulang Membawa Uang 20 Ribu, Pria Ini Malah Dihina Mertuanya! | Drama AI Sub Indo'). Maksimal 90 karakter."
    )
    prompt = (
        f"Kamu adalah Putri, penulis skrip & pakar SEO YouTube Indonesia untuk channel 'Zona Nganggur'.\n"
        f"Tugas: Ubah potongan judul mentah berikut menjadi judul cerita drama Bahasa Indonesia yang UTUH, natural, emosional, enak dibaca manusia, dan memancing rasa penasaran.\n"
        f"Potongan Judul Sumber: '{judul_indo_dasar}'\n"
        f"Konteks Tambahan: '{ringkasan_konteks}'\n"
        f"Format Tayangan: {jenis}\n"
        f"Aturan Ketat:\n"
        f"- JANGAN menyalin angka views/reactions atau kalimat yang terpotong '...'. Lengkapi menjadi kalimat cerita yang utuh dan menarik!\n"
        f"- {aturan_format}\n"
        f"- Dilarang ada huruf Mandarin/asing yang belum diterjemahkan.\n\n"
        f"Balas HANYA dengan JSON valid tanpa markdown:\n"
        f'{{"title": "...", "description": "2 paragraf sinopsis drama yang menggugah emosi mengandung kata kunci SEO + 5 hashtag relevan", "tags": ["tag1", "tag2", "tag3", "tag4", "tag5", "tag6"]}}'
    )

    raw_txt = panggil_gemini_api(prompt, temperature=0.85, max_tokens=450, timeout=15)
    if raw_txt:
        try:
            raw_txt = re.sub(r'^```(?:json)?\s*|\s*```$', '', raw_txt).strip()
            seo_json = json.loads(raw_txt)

            if seo_json.get("title") and seo_json.get("description"):
                t_final = re.sub(r'\s+', ' ', str(seo_json["title"])).strip()[:92]
                if mode_shorts and "#shorts" not in t_final.lower():
                    t_final = f"{t_final[:82].strip()} #Shorts"
                elif not mode_shorts and "sub indo" not in t_final.lower() and len(t_final) <= 78:
                    t_final = f"{t_final} | Sub Indo"

                tags_final = seo_json.get("tags") or ["Drama AI", "Drama China Sub Indo", "Alur Cerita"]
                return t_final, seo_json["description"].strip(), tags_final
        except Exception:
            pass

    if mode_shorts:
        judul_seo = f"{judul_indo_dasar[:62]} — Bikin Nyesek! #Shorts"
        deskripsi_seo = (
            f"Saksikan kisah penuh emosi {judul_indo_dasar} dengan Subtitle Bahasa Indonesia.\n"
            f"Ikuti terus cerita drama pendek pilihan setiap hari di channel Zona Nganggur.\n\n"
            f"#Shorts #DramaAI #DramaPendek #SubIndo #AlurCerita #Dracin"
        )
        tags_seo = ["Shorts", "Drama AI", "Drama Pendek", "Sub Indo", "Alur Cerita", "Drama China Sub Indo"]
    else:
        judul_seo = f"{judul_indo_dasar[:60]} — Kisah Penuh Air Mata | Sub Indo"
        deskripsi_seo = (
            f"Nonton {judul_indo_dasar} — Full Episode kualitas HD jernih lengkap dengan Subtitle Bahasa Indonesia.\n"
            f"Dikurasi oleh tim Zona Nganggur untuk menemani waktu santai Anda.\n\n"
            f"#DramaAI #FullEpisode #SubIndo #AlurCeritaDrama #DramaChinaSubIndo #DramaBarat"
        )
        tags_seo = ["Drama AI", "Full Episode", "Sub Indo", "Alur Cerita Drama", "Drama China Sub Indo", "Drama Barat"]

    return judul_seo[:100], deskripsi_seo, tags_seo


def terapkan_status_akhir_tim(state):
    q = state["daily_quota"]
    belum_panjang = q["long_count"] < 1
    belum_shorts = q["shorts_count"] < 1
    ada_tanggungan = belum_panjang or belum_shorts

    if ada_tanggungan:
        sisa_str = []
        if belum_panjang:
            sisa_str.append("Panjang 0/1")
        if belum_shorts:
            sisa_str.append("Shorts 0/1")
        teks_sisa = " & ".join(sisa_str)

        state["active_work"] = 1
        if state.get("need_backup_link"):
            set_staf(state, "rara", "Working", f"Menunggu link cadangan YT/FB ({teks_sisa})")
            set_staf(state, "riko", "Working", f"Siap unduh link cadangan dari antrean ({teks_sisa})")
            set_staf(state, "putri", "Working", f"Siap publikasi link cadangan ({teks_sisa})")
            set_staf(state, "bos_jem", "Monitoring", f"Butuh link cadangan YT/FB ({teks_sisa})")
        else:
            set_staf(state, "rara", "Working", f"Terus menganalisis drama AI HD ({teks_sisa})")
            set_staf(state, "riko", "Working", f"Siap audit hak cipta & unduh video ({teks_sisa})")
            set_staf(state, "putri", "Working", f"Menyiapkan SEO & publikasi ({teks_sisa})")
            set_staf(state, "bos_jem", "Monitoring", f"Mengawal target belum selesai: {teks_sisa}")
    else:
        state["active_work"] = 0
        state["need_backup_link"] = False
        set_staf(state, "rara", "Standby", "Riset harian 1/1 Panjang & 1/1 Shorts tuntas!")
        set_staf(state, "riko", "Standby", "Unduhan & audit hak cipta hari ini selesai")
        set_staf(state, "putri", "Standby", "Publikasi SEO hari ini terpenuhi (1/1 & 1/1)")
        set_staf(state, "bos_jem", "Monitoring", "Kuota Hari Ini Selesai: Panjang 1/1 • Shorts 1/1")


def proses_satu_kandidat_dan_upload(youtube, state, terpilih, mode_shorts, daftar_judul_lama, cookies_path, alert_takedown, dari_antrean=False):
    video_path = os.path.join(TEMP_DIR, f"{terpilih['id']}.mp4")
    srt_path = os.path.join(TEMP_DIR, f"{terpilih['id']}_id.srt")
    sekarang = waktu_wib()
    hari_ini = sekarang.strftime("%Y-%m-%d")
    jenis_tayangan = "YouTube Shorts (<3 menit)" if mode_shorts else "Drama Panjang (5 mnt - 3 jam)"

    try:
        ydl_check_opts = opsi_dasar_ytdlp(cookies_path=cookies_path, gunakan_cookies=("youtube.com" in terpilih["url"] or "youtu.be" in terpilih["url"]))
        ydl_check_opts["skip_download"] = True
        ydl_check_opts["ignore_no_formats_error"] = True
        if "youtube.com" in terpilih["url"] or "youtu.be" in terpilih["url"]:
            ydl_check_opts["extractor_args"] = {"youtube": {"player_client": ["web", "mweb", "tv_embedded"]}}

        meta_lengkap = {}
        with yt_dlp.YoutubeDL(ydl_check_opts) as ydl_chk:
            meta_lengkap = ydl_chk.extract_info(terpilih["url"], download=False) or {}
            if dari_antrean:
                terpilih["title"] = meta_lengkap.get("title") or terpilih["title"]
                terpilih["duration"] = meta_lengkap.get("duration") or 600
                sumber_label = "Facebook" if ("facebook.com" in terpilih["url"] or "fb.watch" in terpilih["url"]) else "YouTube"
                tambah_log(state, f"Riko memproses link cadangan {sumber_label}: '{terpilih['title'][:45]}...'")
            else:
                lolos_audit, alasan_audit = analisis_hak_cipta_dan_hd_riko(meta_lengkap, mode_shorts, daftar_judul_lama)
                if not lolos_audit:
                    raise RuntimeError(f"Ditolak Riko: {alasan_audit}")
                tambah_log(state, f"Riko loloskan hak cipta ({alasan_audit}) & mulai mengunduh...", sync_github=True)

        set_staf(state, "riko", "Working", "Mengunduh video HD & Sub Indo...")
        lebar_px, tinggi_px = unduh_video_dan_sub_riko(terpilih["url"], video_path, srt_path, cookies_path, state)
        tambah_log(state, f"Riko menyerahkan video HD ({lebar_px}x{tinggi_px}) & Sub Indo ke Putri!", sync_github=True)

        set_staf(state, "putri", "Working", "Meracik SEO & mengunggah ke YouTube...")
        desk_sumber = meta_lengkap.get("description", "")
        judul_seo, deskripsi_seo, tags_seo = optimasi_seo_putri(terpilih["title"], mode_shorts, desk_sumber)
        tambah_log(state, f"Putri mengunggah dengan SEO optimal: '{judul_seo[:55]}...'", sync_github=True)

        body_upload = {
            "snippet": {
                "title": judul_seo[:100],
                "description": deskripsi_seo,
                "tags": tags_seo,
                "categoryId": "24"
            },
            "status": {
                "privacyStatus": "public",
                "selfDeclaredMadeForKids": False,
                "containsSyntheticMedia": True
            }
        }
        media = MediaFileUpload(video_path, mimetype="video/mp4", resumable=True)
        req_up = youtube.videos().insert(part="snippet,status", body=body_upload, media_body=media)
        res_up = req_up.execute()
        yt_new_id = res_up["id"]

        # Isolasi unggah takarir (.srt): jika terkena 403 scope, video tetap dianggap sukses tayang
        if os.path.exists(srt_path):
            try:
                youtube.captions().insert(
                    part="snippet",
                    body={"snippet": {"videoId": yt_new_id, "language": "id", "name": "Bahasa Indonesia"}},
                    media_body=MediaFileUpload(srt_path, mimetype="application/octet-stream")
                ).execute()
                tambah_log(state, "Putri berhasil melampirkan takarir (.srt) Bahasa Indonesia!")
            except Exception as err_sub:
                tambah_log(state, f"Info takarir: Video tayang, upload .srt dilewati ({str(err_sub)[:60]})")

        time.sleep(6)
        cek_post = youtube.videos().list(part="status,contentDetails", id=yt_new_id).execute()
        status_tayang = "Aman & Publik"
        kena_takedown_langsung = False

        if cek_post.get("items"):
            st_item = cek_post["items"][0].get("status", {})
            cd_item = cek_post["items"][0].get("contentDetails", {})
            blocked_now = cd_item.get("regionRestriction", {}).get("blocked", [])
            if st_item.get("uploadStatus") in ["rejected", "deleted", "failed"]:
                kena_takedown_langsung = True
                status_tayang = f"DITOLAK YOUTUBE ({st_item.get('rejectionReason', 'Copyright')})"
                alert_takedown.append(f"• {judul_seo} -> {status_tayang} (Kuota tidak dipotong, mencari pengganti)")
            elif blocked_now:
                status_tayang = f"TERBLOKIR {len(blocked_now)} NEGARA"
                alert_takedown.append(f"• {judul_seo} -> {status_tayang}")

        if terpilih["id"] not in state["uploaded_ids"]:
            state["uploaded_ids"].append(terpilih["id"])
        state["uploaded_titles"].append(terpilih["title"])
        state["uploaded_titles"].append(judul_seo)
        state["uploaded_titles"] = list(dict.fromkeys(state["uploaded_titles"]))[-300:]

        if not kena_takedown_langsung:
            if mode_shorts:
                state["daily_quota"]["shorts_count"] += 1
            else:
                state["daily_quota"]["long_count"] += 1

        state["published_history"].append({
            "yt_id": yt_new_id,
            "source_id": terpilih["id"],
            "title": judul_seo,
            "resolution": f"{lebar_px}x{tinggi_px}",
            "format": "Shorts" if mode_shorts else "Video Panjang",
            "published_at": sekarang.strftime("%Y-%m-%d %H:%M WIB"),
            "expected_public": True,
            "quota_refunded": kena_takedown_langsung
        })
        state["published_history"] = state["published_history"][-80:]

        if kena_takedown_langsung:
            state["blocked_videos"].append(yt_new_id)
            state.setdefault("alerted_videos", []).append(yt_new_id)
            raise RuntimeError(f"Video langsung ditolak/takedown setelah upload ({status_tayang})")

        link_hasil = f"https://www.youtube.com/shorts/{yt_new_id}" if mode_shorts else f"https://www.youtube.com/watch?v={yt_new_id}"
        state["latest_seo"] = {
            "youtube_title": judul_seo,
            "youtube_url": link_hasil
        }
        state["need_backup_link"] = False
        sumber_ket = " [Dari Antrean Cadangan YT/FB]" if dari_antrean else ""
        tambah_log(state, f"Putri sukses memposting {jenis_tayangan}{sumber_ket} ({lebar_px}x{tinggi_px}): {link_hasil} [{status_tayang}]", sync_github=True)
        laporan_video = (
            f"{jenis_tayangan} Tayang{sumber_ket} ({lebar_px}x{tinggi_px}): {judul_seo}\n"
            f"Kuota Hari Ini ({hari_ini}): Panjang {state['daily_quota']['long_count']}/1 • Shorts {state['daily_quota']['shorts_count']}/1\n"
            f"Status Hak Cipta: {status_tayang}\nLink: {link_hasil}"
        )
        return True, laporan_video
    finally:
        for f_tmp in [video_path, srt_path]:
            if os.path.exists(f_tmp):
                os.remove(f_tmp)


def jalankan_shift_kantor():
    state = load_state()
    sekarang = waktu_wib()
    jam = sekarang.hour

    if jam == 5:
        state["office_open"] = False
        state["active_work"] = 0
        for k in state["crew"]:
            set_staf(state, k, "Off-Duty", "Istirahat kantor (05:00 - 06:00 WIB)")
        tambah_log(state, "Kantor tutup istirahat (05:00-06:00 WIB). Jam operasional 23 jam lanjut pukul 06:00 WIB.", sync_github=True)
        return

    state["office_open"] = True
    state["active_work"] = 1
    quota = state["daily_quota"]

    youtube = get_youtube_service()
    if not youtube:
        tambah_log(state, "Peringatan Bos Jem: YOUTUBE_TOKEN_JSON belum dipasang di GitHub Secrets.", sync_github=True)
        terapkan_status_akhir_tim(state)
        save_state(state, sync_github=True)
        return

    alert_takedown = audit_takedown_bos_jem(youtube, state)

    tambah_log(
        state,
        f"Shift kantor 23 jam aktif — Kuota hari ini: Panjang ({quota['long_count']}/1), Shorts ({quota['shorts_count']}/1).",
        sync_github=True
    )

    cookies_path = siapkan_cookies_youtube()
    daftar_judul_lama = ambil_daftar_judul_channel_live(youtube, state)

    event_name = os.environ.get("GITHUB_EVENT_NAME", "")
    is_manual = (event_name == "workflow_dispatch")

    perlu_panjang = (quota["long_count"] < 1) and (jam >= 7 or jam < 5 or is_manual)
    perlu_shorts = (not perlu_panjang) and (quota["shorts_count"] < 1) and (jam >= 15 or jam < 5 or is_manual)

    laporan_video = (
        f"Kuota harian terpenuhi (Panjang {quota['long_count']}/1 • Shorts {quota['shorts_count']}/1). "
        f"Tim fokus menjaga kualitas & moderasi 23 jam Indah."
    )

    if perlu_panjang or perlu_shorts:
        mode_shorts = perlu_shorts
        target_kw = os.environ.get("TARGET_KEYWORD", "").strip()
        jenis_tayangan = "YouTube Shorts (<3 menit)" if mode_shorts else "Drama Panjang (5 mnt - 3 jam)"

        set_staf(state, "bos_jem", "Monitoring", f"Mengawasi produksi wajib: {jenis_tayangan}")
        kandidat = riset_drama_ai_rara(state, target_kw, cookies_path, mode_shorts, daftar_judul_lama)
        os.makedirs(TEMP_DIR, exist_ok=True)
        berhasil_produksi = False

        if not kandidat:
            set_staf(state, "rara", "Working", f"Riset otomatis belum lolos untuk {jenis_tayangan}...")
            tambah_log(state, f"Rara belum menemukan kandidat otomatis HD >=720p untuk {jenis_tayangan}.", sync_github=True)
        else:
            state["watchlist"] = kandidat[:5]
            set_staf(state, "rara", "Working", f"Menyerahkan {len(kandidat)} kandidat hasil analisis ke Riko")
            tambah_log(state, f"Rara selesai menganalisis {len(kandidat)} drama AI & menyerahkan ke Riko.", sync_github=True)

            for urutan, terpilih in enumerate(kandidat[:18], start=1):
                try:
                    set_staf(state, "riko", "Working", f"Analisis hak cipta & HD kandidat #{urutan}...")
                    tambah_log(state, f"Riko menganalisis hak cipta kandidat #{urutan} ({format_label_durasi(terpilih['duration'])}): '{terpilih['title'][:40]}...'")
                    sukses, lap = proses_satu_kandidat_dan_upload(
                        youtube, state, terpilih, mode_shorts, daftar_judul_lama, cookies_path, alert_takedown, dari_antrean=False
                    )
                    if sukses:
                        laporan_video = lap
                        berhasil_produksi = True
                        break
                except Exception as e:
                    pesan_err = str(e).replace("\n", " ")[:110]
                    tambah_log(state, f"Kandidat #{urutan} dilewati ({pesan_err}), Riko lanjut kandidat berikutnya...")

        # =====================================================================
        # JALUR B: FALLBACK OTOMATIS KE ANTREAN LINK CADANGAN (YOUTUBE / FACEBOOK)
        # =====================================================================
        if not berhasil_produksi:
            antrean = muat_antrean_link()
            if antrean:
                tambah_log(state, f"Jalur otomatis terkendala — Riko memeriksa {len(antrean)} link cadangan YT/FB dari antrean...", sync_github=True)
                sisa_antrean = list(antrean)
                for url_cadangan in antrean:
                    sisa_antrean.pop(0)
                    simpan_antrean_link(sisa_antrean)
                    kandidat_manual = {
                        "id": ekstrak_id_sumber(url_cadangan),
                        "title": f"Drama Pilihan ({ekstrak_id_sumber(url_cadangan)})",
                        "url": url_cadangan,
                        "duration": 600,
                        "is_short": mode_shorts
                    }
                    try:
                        sukses, lap = proses_satu_kandidat_dan_upload(
                            youtube, state, kandidat_manual, mode_shorts, daftar_judul_lama, cookies_path, alert_takedown, dari_antrean=True
                        )
                        if sukses:
                            laporan_video = lap
                            berhasil_produksi = True
                            break
                    except Exception as err_cad:
                        tambah_log(state, f"Link cadangan gagal diproses ({str(err_cad)[:90]}), cek antrean berikutnya...", sync_github=True)

            if not berhasil_produksi:
                state["need_backup_link"] = True
                laporan_video = (
                    f"⚠️ TIM TERKENDALA VERIFIKASI / KANDIDAT ({jenis_tayangan}).\n"
                    f"Antrean link cadangan kosong. Silakan tempel link YouTube atau Facebook di Web Kantor 3D!"
                )
                tambah_log(state, "PERHATIAN BOS JEM: Tim butuh bantuan link cadangan YouTube / Facebook di Web Kantor!", sync_github=True)

    total_balasan, total_judol_hapus, laporan_klaim_indah = jalankan_moderasi_judol_dan_balas_indah(youtube, state)

    if cookies_path and os.path.exists(cookies_path):
        os.remove(cookies_path)

    terapkan_status_akhir_tim(state)

    if alert_takedown:
        blok_takedown = "\n\n⚠️ PERINGATAN TAKEDOWN / BLOKIR VIDEO:\n" + "\n".join(alert_takedown)
    else:
        blok_takedown = "\n• Audit Keamanan Channel (Bos Jem): Seluruh video aman, 0 takedown/blokir baru."

    blok_klaim_indah = ""
    if laporan_klaim_indah:
        blok_klaim_indah = "\n• Laporan Komentar Penonton soal Audio/Klaim (Indah): " + "; ".join(laporan_klaim_indah[:3])

    ringkasan = (
        f"LAPORAN BOS JEM — STUDIO ZONA NGANGGUR ({sekarang.strftime('%H:%M WIB')})\n"
        f"• Riset (Rara), Unduh (Riko) & SEO (Putri):\n  {laporan_video}\n"
        f"• Moderasi 23 Jam (Indah): Hapus {total_judol_hapus} spam judol (Total hari ini: {state.get('deleted_judol_count', 0)}), balas {total_balasan} komentar netizen (jeda 1-5 mnt)"
        f"{blok_klaim_indah}"
        f"{blok_takedown}\n"
        f"• Kirim Link Cadangan YT/FB & Pantau 3D: https://webcode-collab.github.io/zona-nganggur/"
    )
    kirim_laporan_telegram_bos_jem(ringkasan)
    tambah_log(state, "Bos Jem mengirim laporan lengkap shift ke Telegram Anda.", sync_github=True)


if __name__ == "__main__":
    jalankan_shift_kantor()
