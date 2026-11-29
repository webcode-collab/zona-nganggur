import os
import json
import time
import random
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
TEMP_DIR = "temp_produksi"
COOKIES_FILE = "yt_cookies.txt"

PENANDA_KREATOR_AI = [
    "ai", "sora", "kling", "runway", "hailuo", "vidu", "luma", "seedance",
    "veo", "midjourney", "manhua", "漫剧", "短剧", "aivideo", "aidrama",
    "animation", "anime", "3d", "cg", "virtual", "synthetic"
]

BLACKLIST_MANUSIA_TV_COPYRIGHT = [
    "behind the scenes", "bts", "cast", "actor", "actress", "pemeran",
    "artis", "sinetron", "tv series", "netflix", "wetv", "iqiyi",
    "youku", "tencent", "mango tv", "viki", "dramabox", "reelshort",
    "official mv", "official music video", "live action", "trailer"
]

def waktu_wib():
    return datetime.now(WIB)

def siapkan_cookies_youtube():
    cookies_raw = os.environ.get("YOUTUBE_COOKIES_TXT", "").strip()
    if cookies_raw:
        with open(COOKIES_FILE, "w", encoding="utf-8") as f:
            f.write(cookies_raw + "\n")
        return COOKIES_FILE
    return None

def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            data.setdefault("published_history", [])
            data.setdefault("blocked_videos", [])
            return data
    return {
        "office_open": True,
        "last_updated": "",
        "active_work": 0,
        "tokens_used": 0,
        "uploaded_ids": [],
        "published_history": [],
        "blocked_videos": [],
        "replied_comment_ids": [],
        "watchlist": [],
        "latest_seo": {},
        "logs": [],
        "crew": {
            "nara": {"name": "Nara", "role": "AI Drama & Copyright Scout", "division": "Riset Long-Form & Shorts", "status": "Standby", "bubble": "Siap berburu drama AI"},
            "raka": {"name": "Raka", "role": "Copyright Audit & Batch Sub ID", "division": "Produksi Media AI", "status": "Standby", "bubble": "Siap audit & sub Indo cepat"},
            "sari": {"name": "Sari", "role": "YouTube SEO & Shorts Router", "division": "Distribusi & Cek Status", "status": "Standby", "bubble": "Siap publikasi reguler & Shorts"},
            "kira": {"name": "Kira", "role": "Community & Claim Monitor", "division": "Interaksi & Laporan Klaim", "status": "Standby", "bubble": "Memantau komentar & klaim"},
            "damar": {"name": "Damar", "role": "Head of Production & Auditor", "division": "Audit Takedown & Laporan", "status": "Monitoring", "bubble": "Mengawasi keamanan channel"}
        }
    }

def save_state(state):
    state["last_updated"] = waktu_wib().strftime("%Y-%m-%d %H:%M:%S WIB")
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

def tambah_log(state, pesan):
    jam_str = waktu_wib().strftime("%H:%M:%S WIB")
    state["logs"].insert(0, f"[{jam_str}] {pesan}")
    state["logs"] = state["logs"][:30]
    print(f"[{jam_str}] {pesan}", flush=True)
    save_state(state)

def set_staf(state, key, status, bubble):
    state["crew"][key]["status"] = status
    state["crew"][key]["bubble"] = bubble
    save_state(state)

def kirim_laporan_bos(pesan_teks):
    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if tg_token and tg_chat_id:
        try:
            url = f"https://api.telegram.org/bot{tg_token}/sendMessage"
            data = urllib.parse.urlencode({"chat_id": tg_chat_id, "text": pesan_teks}).encode("utf-8")
            with urllib.request.urlopen(url, data=data, timeout=15) as resp:
                print("SUKSES Telegram:", resp.status, flush=True)
        except Exception as e:
            print("GAGAL Telegram:", repr(e), flush=True)

def get_youtube_service():
    token_raw = os.environ.get("YOUTUBE_TOKEN_JSON", "").strip()
    if not token_raw:
        return None
    info = json.loads(token_raw)
    creds = Credentials.from_authorized_user_info(info)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)

def evaluasi_kandidat_ai(judul, deskripsi="", tags=None, uploader="", dari_kueri_ai=False):
    gabungan = f"{judul} {deskripsi} {' '.join(tags or [])} {uploader}".lower()
    if any(b in gabungan for b in BLACKLIST_MANUSIA_TV_COPYRIGHT):
        return False, 0

    skor_ai = 0
    if dari_kueri_ai:
        skor_ai += 1
    if any(p in gabungan for p in PENANDA_KREATOR_AI):
        skor_ai += 2

    return (skor_ai >= 1), skor_ai

def format_srt_time(detik):
    ms = int((detik % 1) * 1000)
    s = int(detik)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def buat_subtitel_indo_cepat(video_path, srt_path):
    from faster_whisper import WhisperModel
    model = WhisperModel("tiny", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(video_path, beam_size=1, vad_filter=True)
    daftar_segmen = [(seg.start, seg.end, seg.text.strip()) for seg in segments if seg.text.strip()]
    print(f"Raka menyelesaikan transkripsi suara ({len(daftar_segmen)} baris dialog), mulai menerjemahkan massal...", flush=True)

    translator = GoogleTranslator(source="auto", target="id")
    hasil_terjemahan = []
    ukuran_batch = 25

    for i in range(0, len(daftar_segmen), ukuran_batch):
        potongan = [item[2] for item in daftar_segmen[i:i + ukuran_batch]]
        try:
            terjemah_batch = translator.translate_batch(potongan)
        except Exception:
            terjemah_batch = potongan
        hasil_terjemahan.extend(terjemah_batch)

    with open(srt_path, "w", encoding="utf-8") as f:
        for idx, ((mulai, selesai, _), teks_id) in enumerate(zip(daftar_segmen, hasil_terjemahan), start=1):
            f.write(f"{idx}\n{format_srt_time(mulai)} --> {format_srt_time(selesai)}\n{teks_id or ''}\n\n")

def susun_balasan_kontekstual_kira(nama_penonton, komentar_asli, judul_video):
    teks = komentar_asli.lower().strip()
    nama_sapaan = nama_penonton.split()[0] if nama_penonton else "Kak"
    judul_ringkas = judul_video[:45] + "..." if len(judul_video) > 45 else judul_video

    if any(k in teks for k in ["part", "lanjut", "eps", "episode", "kelanjutan", "mana lagi", "sambungan"]):
        return random.choice([
            f"Halo {nama_sapaan}! Kelanjutan ceritanya sedang diracik tim produksi kami ya. Pantau terus channel ini biar nggak ketinggalan episode berikutnya! 🎬",
            f"Siap {nama_sapaan}, bagian lanjutannya sudah masuk antrean tayang studio kami. Jangan lupa nyalakan loncengnya ya! 🔔"
        ])
    if any(k in teks for k in ["ai", "buat pakai apa", "aplikasi", "sora", "kling", "animasi", "realistis"]):
        return random.choice([
            f"Halo {nama_sapaan}! Betul sekali, tayangan '{judul_ringkas}' ini merupakan drama visual AI yang kami kurasi dan lengkapi Sub Indonesia. Terima kasih sudah menyimak! ✨",
            f"Terima kasih apresiasinya {nama_sapaan}! Visual drama cerita sekarang memang makin seru untuk diikuti alurnya. 😊"
        ])
    if any(k in teks for k in ["sub", "terjemah", "bahasa", "suara", "audio", "bisu", "hilang", "blokir"]):
        return random.choice([
            f"Terima kasih infonya {nama_sapaan}! Tim produksi dan audit kami langsung memeriksa kualitas audio serta takarir tayangan ini. 🙏",
            f"Halo {nama_sapaan}, masukan soal takarir dan audio langsung kami catat untuk peningkatan episode berikutnya ya! 🎬"
        ])
    return random.choice([
        f"Terima kasih banyak sudah menonton di channel kami, {nama_sapaan}! Ditunggu pendapatnya di episode berikutnya ya. 😊",
        f"Halo {nama_sapaan}! Senang banget kamu mampir ke tayangan '{judul_ringkas}'. Semoga terhibur! 🙌"
    ])

def jalankan_balas_komentar_dan_pantau_klaim_kira(youtube, state):
    set_staf(state, "kira", "Working", "Membaca komentar & mendeteksi laporan klaim...")
    balasan_baru = 0
    temuan_klaim_penonton = []
    try:
        ch_res = youtube.channels().list(part="contentDetails", mine=True).execute()
        items = ch_res.get("items", [])
        if not items:
            return 0, []
        uploads_id = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
        pl_res = youtube.playlistItems().list(part="snippet", playlistId=uploads_id, maxResults=8).execute()

        for item in pl_res.get("items", []):
            vid_id = item["snippet"]["resourceId"]["videoId"]
            judul_video = item["snippet"].get("title", "Drama Pilihan")
            try:
                th_res = youtube.commentThreads().list(
                    part="snippet", videoId=vid_id, maxResults=15, textFormat="plainText"
                ).execute()
                for th in th_res.get("items", []):
                    top_comment = th["snippet"]["topLevelComment"]
                    cid = top_comment["id"]
                    penulis = top_comment["snippet"].get("authorDisplayName", "Penonton")
                    teks_komen = top_comment["snippet"].get("textDisplay", "")

                    if any(w in teks_komen.lower() for w in ["copyright", "hak cipta", "suara hilang", "muted", "diblokir", "blocked"]):
                        temuan_klaim_penonton.append(f"'{judul_video[:30]}...' ({penulis}: {teks_komen[:40]})")

                    if cid in state["replied_comment_ids"]:
                        continue

                    balasan = susun_balasan_kontekstual_kira(penulis, teks_komen, judul_video)
                    youtube.comments().insert(
                        part="snippet",
                        body={"snippet": {"parentId": cid, "textOriginal": balasan}}
                    ).execute()
                    state["replied_comment_ids"].append(cid)
                    state["replied_comment_ids"] = state["replied_comment_ids"][-500:]
                    balasan_baru += 1
                    tambah_log(state, f"Kira membalas komentar {penulis} secara kontekstual.")
                    time.sleep(2)
            except Exception:
                continue
    except Exception as e:
        tambah_log(state, f"Kira melewati pengecekan komentar: {str(e)[:60]}")
    set_staf(state, "kira", "Standby", "Memantau komentar & keamanan tayangan")
    return balasan_baru, temuan_klaim_penonton

def audit_takedown_damar(youtube, state):
    set_staf(state, "damar", "Working", "Mengaudit status takedown & blokir video...")
    peringatan_baru = []
    riwayat = state.get("published_history", [])
    if not riwayat:
        return []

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

            if masalah and yid not in state["blocked_videos"]:
                state["blocked_videos"].append(yid)
                pesan_alert = f"• {judul[:45]}... (https://youtu.be/{yid}) -> {masalah}"
                peringatan_baru.append(pesan_alert)
                tambah_log(state, f"ALERT DAMAR: {pesan_alert}")

    except Exception as e:
        tambah_log(state, f"Damar melewati audit API video: {str(e)[:60]}")

    return peringatan_baru

def durasi_sesuai_target(dur, mode_shorts):
    if mode_shorts:
        # Shorts YouTube: 30 detik s/d 170 detik (< 3 menit)
        return 30 <= dur <= 170
    else:
        # Video Reguler Panjang: 4 menit (240 detik) s/d 35 menit (2100 detik)
        return 240 <= dur <= 2100

def cari_kandidat_ai_dailymotion(kueri, uploaded_ids, mode_shorts):
    hasil = []
    try:
        q = urllib.parse.quote(kueri)
        api_url = f"https://api.dailymotion.com/videos?search={q}&fields=id,title,description,tags,duration,views_total,url,owner.screenname&limit=25&sort=relevance"
        req = urllib.request.Request(api_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            for v in data.get("list", []):
                vid_id = f"dm_{v['id']}"
                if vid_id in uploaded_ids:
                    continue
                dur = v.get("duration") or 0
                if not durasi_sesuai_target(dur, mode_shorts):
                    continue
                judul = v.get("title") or ""
                desk = v.get("description") or ""
                tags = v.get("tags") or []
                uploader = v.get("owner.screenname") or ""

                lolos, skor_ai = evaluasi_kandidat_ai(judul, desk, tags, uploader, dari_kueri_ai=True)
                if not lolos:
                    continue

                views = v.get("views_total") or 1000
                menit = round(dur / 60, 1)
                hasil.append({
                    "id": vid_id,
                    "title": judul,
                    "url": v.get("url") or f"https://www.dailymotion.com/video/{v['id']}",
                    "views": views,
                    "duration": dur,
                    "is_short": mode_shorts,
                    "engagement_score": int(views * (1.5 if skor_ai >= 3 else 1.1)),
                    "dub_type": f"AI {'Shorts' if mode_shorts else 'Full Episode'} ({menit} mnt)"
                })
    except Exception as e:
        print("Info Dailymotion AI Search:", repr(e), flush=True)
    return hasil

def riset_drama_ai_nara(state, target_kw_manual, punya_cookies, mode_shorts):
    if mode_shorts:
        kueri_ai = [
            "AI short drama clip",
            "AI animation story short",
            "AI vertical drama",
            "Sora AI short story",
            "Kling AI short drama"
        ]
    else:
        kueri_ai = [
            "AI short drama full episode",
            "AI chinese drama full",
            "AI micro drama full movie",
            "AI animation story full",
            "AI manhua drama full",
            "AI短剧 全集",
            "AI漫剧 完整版",
            "drama china AI full"
        ]

    if target_kw_manual and target_kw_manual != "Sang Perintis Miliarder drama china ai":
        kueri_ai.insert(0, target_kw_manual)
    else:
        random.shuffle(kueri_ai)

    kandidat = []
    label_mode = "SHORTS (<3 mnt)" if mode_shorts else "EPISODE PANJANG (4-35 mnt)"

    if punya_cookies:
        for percobaan, kueri in enumerate(kueri_ai[:3], start=1):
            set_staf(state, "nara", "Working", f"Riset {label_mode} YT #{percobaan}...")
            tambah_log(state, f"Nara memindai drama AI {label_mode} di YouTube #{percobaan}: '{kueri}'...")
            ydl_opts = {"quiet": True, "no_warnings": True, "skip_download": True, "ignoreerrors": True, "extract_flat": "in_playlist"}
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(f"ytsearch20:{kueri}", download=False)
                for e in (info or {}).get("entries") or []:
                    if not e or not e.get("id") or e["id"] in state["uploaded_ids"] or e.get("is_live"):
                        continue
                    dur = e.get("duration") or 0
                    if dur > 0 and not durasi_sesuai_target(dur, mode_shorts):
                        continue
                    judul = e.get("title") or ""
                    desk = e.get("description") or ""
                    uploader = e.get("uploader") or e.get("channel") or ""
                    lolos, skor_ai = evaluasi_kandidat_ai(judul, desk, [], uploader, dari_kueri_ai=True)
                    if not lolos:
                        continue
                    views = e.get("view_count") or 5000
                    menit = round(dur / 60, 1) if dur else 0
                    kandidat.append({
                        "id": e["id"],
                        "title": judul,
                        "url": f"https://www.youtube.com/watch?v={e['id']}",
                        "views": views,
                        "duration": dur,
                        "is_short": mode_shorts,
                        "engagement_score": int(views * (1.5 if skor_ai >= 3 else 1.1)),
                        "dub_type": f"AI {'Shorts' if mode_shorts else 'Full Episode'} ({menit} mnt)"
                    })
            if len(kandidat) >= 5:
                break

    for percobaan, kueri in enumerate(kueri_ai, start=1):
        set_staf(state, "nara", "Working", f"Riset {label_mode} Cloud #{percobaan}...")
        tambah_log(state, f"Nara memindai drama AI {label_mode} #{percobaan}: '{kueri}'...")
        dm_list = cari_kandidat_ai_dailymotion(kueri, state["uploaded_ids"], mode_shorts)
        for item in dm_list:
            if not any(k["id"] == item["id"] for k in kandidat):
                kandidat.append(item)
        if len(kandidat) >= 8:
            break

    kandidat.sort(key=lambda x: x["engagement_score"], reverse=True)
    return kandidat

def audit_copyright_raka(info_dict, mode_shorts):
    if info_dict.get("track") or info_dict.get("artist") or info_dict.get("album"):
        return False, "Terdeteksi metadata rekaman musik komersial berhak cipta"
    uploader = str(info_dict.get("uploader") or info_dict.get("channel") or "").lower()
    if any(st in uploader for st in ["official", "records", "music", "entertainment", "tv", "wetv", "iqiyi", "tencent"]):
        if "ai" not in uploader and "漫" not in uploader:
            return False, f"Channel sumber terindikasi studio TV/label resmi ({uploader})"
    dur_asli = info_dict.get("duration") or 0
    if dur_asli > 0 and not durasi_sesuai_target(dur_asli, mode_shorts):
        return False, f"Durasi aktual ({dur_asli} dtk) tidak sesuai slot {'Shorts' if mode_shorts else 'Drama Panjang'}"
    return True, "Lolos audit AI, durasi & bebas klaim metadata"

def jalankan_shift_kantor():
    state = load_state()
    sekarang = waktu_wib()
    jam = sekarang.hour

    if jam < 6 or jam >= 21:
        state["office_open"] = False
        state["active_work"] = 0
        for k in state["crew"]:
            set_staf(state, k, "Off-Duty", "Kantor tutup (21:00 - 06:00 WIB)")
        tambah_log(state, "Kantor tutup (di luar jam kerja 06:00-21:00 WIB). Seluruh tim beristirahat.")
        return

    state["office_open"] = True
    state["active_work"] = 1
    save_state(state)

    youtube = get_youtube_service()
    if not youtube:
        tambah_log(state, "Peringatan: YOUTUBE_TOKEN_JSON belum dipasang di GitHub Secrets.")
        state["active_work"] = 0
        save_state(state)
        return

    cookies_path = siapkan_cookies_youtube()

    alert_takedown = audit_takedown_damar(youtube, state)
    total_balasan, laporan_klaim_kira = jalankan_balas_komentar_dan_pantau_klaim_kira(youtube, state)

    event_name = os.environ.get("GITHUB_EVENT_NAME", "")
    # Slot Drama AI Panjang (Video Reguler): jam 07:05, 15:05, atau saat dijalankan manual
    is_slot_panjang = (jam in [7, 15]) or (event_name == "workflow_dispatch")
    # Slot Drama AI Pendek (YouTube Shorts): jam 11:05 dan 19:05 WIB
    is_slot_shorts = (jam in [11, 19]) and not is_slot_panjang

    laporan_video = "Tidak ada jadwal unggah video pada jam ini (Fokus audit keamanan & interaksi)."

    if is_slot_panjang or is_slot_shorts:
        mode_shorts = is_slot_shorts
        target_kw = os.environ.get("TARGET_KEYWORD", "").strip()
        jenis_tayangan = "YouTube Shorts (<3 menit)" if mode_shorts else "Drama AI Panjang (Video Reguler 4-35 menit)"

        set_staf(state, "damar", "Monitoring", f"Mengawasi produksi {jenis_tayangan}")
        kandidat = riset_drama_ai_nara(state, target_kw, bool(cookies_path), mode_shorts)

        if not kandidat:
            set_staf(state, "nara", "Standby", f"Belum ada kandidat {jenis_tayangan}")
            tambah_log(state, f"Nara belum menemukan kandidat baru untuk {jenis_tayangan}.")
        else:
            state["watchlist"] = kandidat[:5]
            set_staf(state, "nara", "Standby", f"Mengunci {len(kandidat)} kandidat {jenis_tayangan}")
            tambah_log(state, f"Nara mengunci {len(kandidat)} kandidat {jenis_tayangan} dan menyerahkan ke Raka.")

            os.makedirs(TEMP_DIR, exist_ok=True)
            berhasil_produksi = False

            for urutan, terpilih in enumerate(kandidat[:10], start=1):
                video_path = os.path.join(TEMP_DIR, f"{terpilih['id']}.mp4")
                srt_path = os.path.join(TEMP_DIR, f"{terpilih['id']}_id.srt")

                try:
                    set_staf(state, "raka", "Working", f"Audit hak cipta & durasi kandidat #{urutan}...")
                    tambah_log(state, f"Raka mengaudit kandidat #{urutan}: '{terpilih['title'][:42]}...'")

                    ydl_check_opts = {"quiet": True, "no_warnings": True, "skip_download": True}
                    if cookies_path and "youtube.com" in terpilih["url"]:
                        ydl_check_opts["cookiefile"] = cookies_path

                    with yt_dlp.YoutubeDL(ydl_check_opts) as ydl_chk:
                        meta_lengkap = ydl_chk.extract_info(terpilih["url"], download=False)
                        lolos_hak_cipta, alasan_audit = audit_copyright_raka(meta_lengkap or {}, mode_shorts)
                        if not lolos_hak_cipta:
                            raise RuntimeError(f"Ditolak audit Raka: {alasan_audit}")

                    set_staf(state, "raka", "Working", f"Mengunduh kandidat #{urutan} & Sub Indo cepat...")
                    ydl_dl_opts = {
                        "format": "best[height<=720][ext=mp4]/bestvideo[height<=720]+bestaudio/best",
                        "outtmpl": video_path,
                        "merge_output_format": "mp4",
                        "quiet": True,
                        "no_warnings": True,
                        "nocheckcertificate": True,
                        "geo_bypass": True
                    }
                    if cookies_path and "youtube.com" in terpilih["url"]:
                        ydl_dl_opts["cookiefile"] = cookies_path

                    with yt_dlp.YoutubeDL(ydl_dl_opts) as ydl_dl:
                        ydl_dl.download([terpilih["url"]])

                    if not os.path.exists(video_path):
                        raise RuntimeError("File video gagal tersimpan setelah unduhan.")

                    tambah_log(state, "Raka menyusun takarir Bahasa Indonesia massal (0 token)...")
                    buat_subtitel_indo_cepat(video_path, srt_path)
                    set_staf(state, "raka", "Standby", "Lolos audit & Sub Indo siap")

                    # Sari: Mengarahkan ke Video Reguler (Panjang) atau Shorts (< 3 menit)
                    set_staf(state, "sari", "Working", f"Mengunggah ke {'Shorts' if mode_shorts else 'Video Reguler'}...")
                    judul_bersih = terpilih["title"][:62]

                    if mode_shorts:
                        judul_seo = f"{judul_bersih} | Sub Indo #Shorts"
                        deskripsi_seo = (
                            f"{judul_bersih} (Subtitle Bahasa Indonesia)\n\n"
                            f"#Shorts #DramaPendek #ShortDrama #SubIndo #AlurCerita"
                        )
                        tags_seo = ["Shorts", "Drama Pendek", "Short Drama", "Sub Indo", "Alur Cerita"]
                    else:
                        judul_seo = f"{judul_bersih} | Drama Pendek Full Episode Sub Indo"
                        deskripsi_seo = (
                            f"Nonton {judul_bersih} — Full Episode dengan terjemahan Subtitle Bahasa Indonesia.\n"
                            f"Tayangan drama visual berbasis kecerdasan buatan yang dikurasi dengan takarir Bahasa Indonesia.\n\n"
                            f"Diproduksi otomatis oleh Studio Zona Nganggur.\n"
                            f"#DramaPendek #ShortDrama #FullEpisode #SubIndo #DramaChina #AlurCerita"
                        )
                        tags_seo = ["Drama Pendek", "Full Episode", "Short Drama", "Sub Indo", "Drama China", "Alur Cerita Drama"]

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

                    if os.path.exists(srt_path):
                        youtube.captions().insert(
                            part="snippet",
                            body={"snippet": {"videoId": yt_new_id, "language": "id", "name": "Bahasa Indonesia"}},
                            media_body=MediaFileUpload(srt_path, mimetype="application/octet-stream")
                        ).execute()

                    time.sleep(5)
                    cek_post = youtube.videos().list(part="status,contentDetails", id=yt_new_id).execute()
                    status_tayang = "Aman & Publik"
                    if cek_post.get("items"):
                        st_item = cek_post["items"][0].get("status", {})
                        if st_item.get("uploadStatus") == "rejected":
                            status_tayang = f"DITOLAK YOUTUBE ({st_item.get('rejectionReason', 'Copyright')})"
                            alert_takedown.append(f"• {judul_seo} -> {status_tayang}")

                    state["uploaded_ids"].append(terpilih["id"])
                    state["published_history"].append({
                        "yt_id": yt_new_id,
                        "title": judul_seo,
                        "format": "Shorts" if mode_shorts else "Video Panjang",
                        "published_at": sekarang.strftime("%Y-%m-%d %H:%M WIB"),
                        "expected_public": True
                    })
                    state["published_history"] = state["published_history"][-50:]

                    link_hasil = f"https://www.youtube.com/shorts/{yt_new_id}" if mode_shorts else f"https://www.youtube.com/watch?v={yt_new_id}"
                    state["latest_seo"] = {
                        "youtube_title": judul_seo,
                        "youtube_url": link_hasil
                    }
                    set_staf(state, "sari", "Standby", f"Tayang di {'Shorts' if mode_shorts else 'Video Reguler'}")
                    tambah_log(state, f"Sari menerbitkan {jenis_tayangan}: {link_hasil} [{status_tayang}]")
                    laporan_video = f"{jenis_tayangan} Tayang: {judul_seo}\nStatus Hak Cipta: {status_tayang}\nLink: {link_hasil}"
                    berhasil_produksi = True
                    break

                except Exception as e:
                    pesan_err = str(e).replace("\n", " ")[:75]
                    tambah_log(state, f"Kandidat #{urutan} dilewati ({pesan_err}), lanjut berikutnya...")
                finally:
                    for f_tmp in [video_path, srt_path]:
                        if os.path.exists(f_tmp):
                            os.remove(f_tmp)

            if not berhasil_produksi:
                set_staf(state, "raka", "Standby", "Menunggu shift berikutnya")
                set_staf(state, "sari", "Standby", "Menunggu bahan lolos audit")
                laporan_video = f"Belum ada kandidat {jenis_tayangan} yang lolos audit pada shift ini; akan diulang shift berikutnya."

    if cookies_path and os.path.exists(cookies_path):
        os.remove(cookies_path)

    state["active_work"] = 0
    set_staf(state, "damar", "Monitoring", "Audit selesai & laporan terkirim ke HP Bos")

    if alert_takedown:
        blok_takedown = "\n\n⚠️ PERINGATAN TAKEDOWN / BLOKIR VIDEO:\n" + "\n".join(alert_takedown)
    else:
        blok_takedown = "\n• Audit Keamanan Channel (Damar): Seluruh video aman, 0 takedown/blokir baru."

    blok_klaim_kira = ""
    if laporan_klaim_kira:
        blok_klaim_kira = "\n• Laporan Penonton soal Audio/Klaim (Kira): " + "; ".join(laporan_klaim_kira[:3])

    ringkasan = (
        f"LAPORAN SHIFT ZONA NGANGGUR ({sekarang.strftime('%H:%M WIB')})\n"
        f"• Produksi: {laporan_video}\n"
        f"• Komentar Dibalas Kira: {total_balasan} komentar"
        f"{blok_klaim_kira}"
        f"{blok_takedown}\n"
        f"• Pantau Ruang 3D: https://webcode-collab.github.io/zona-nganggur/"
    )
    kirim_laporan_bos(ringkasan)
    tambah_log(state, "Damar mengirim laporan operasional & audit keamanan ke HP Bos.")

if __name__ == "__main__":
    jalankan_shift_kantor()
