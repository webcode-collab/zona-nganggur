import os
import json
import time
import urllib.request
import urllib.parse
from datetime import datetime, timezone, timedelta
import yt_dlp
from faster_whisper import WhisperModel
from deep_translator import GoogleTranslator
from moviepy import VideoFileClip
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

WIB = timezone(timedelta(hours=7))
STATUS_FILE = "status_kantor.json"
TMP_DIR = "/tmp/zona_nganggur_work"
os.makedirs(TMP_DIR, exist_ok=True)

def waktu_wib():
    return datetime.now(WIB)

def muat_status():
    if os.path.exists(STATUS_FILE):
        with open(STATUS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "office_open": True,
        "last_updated": "",
        "active_work": 0,
        "tokens_used": 0,
        "uploaded_ids": [],
        "replied_comment_ids": [],
        "watchlist": [],
        "latest_seo": {},
        "logs": [],
        "crew": {
            "nara": {"name": "Nara", "role": "Viral Engagement Analyst", "division": "Riset & Kurasi", "status": "Standby", "bubble": "Siap memindai tren"},
            "raka": {"name": "Raka", "role": "Cloud Acquisition & Sub ID", "division": "Produksi Media", "status": "Standby", "bubble": "Siap unduh & sub Indo"},
            "sari": {"name": "Sari", "role": "YouTube SEO & Publisher", "division": "Distribusi Channel", "status": "Standby", "bubble": "Siap posting & SEO"},
            "kira": {"name": "Kira", "role": "Community & Comment Specialist", "division": "Interaksi Penonton", "status": "Standby", "bubble": "Memantau komentar"},
            "damar": {"name": "Damar", "role": "Head of Production & Reporter", "division": "Manajemen Eksekutif", "status": "Monitoring", "bubble": "Mengawasi shift"}
        }
    }

def simpan_status(state):
    state["last_updated"] = waktu_wib().strftime("%Y-%m-%d %H:%M:%S WIB")
    with open(STATUS_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

def tambah_log(state, pesan):
    jam = waktu_wib().strftime("%H:%M:%S")
    state["logs"].insert(0, f"[{jam} WIB] {pesan}")
    state["logs"] = state["logs"][:45]
    print(f"[{jam} WIB] {pesan}")
    simpan_status(state)

def set_staf(state, kode, status, bubble):
    state["crew"][kode]["status"] = status
    state["crew"][kode]["bubble"] = bubble
    simpan_status(state)

def kirim_laporan_bos(pesan_teks):
    # 1. Jalur Telegram Bot (100% Gratis & Instan)
    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if tg_token and tg_chat_id:
        try:
            url = f"https://api.telegram.org/bot{tg_token}/sendMessage"
            data = urllib.parse.urlencode({"chat_id": tg_chat_id, "text": pesan_teks}).encode("utf-8")
            urllib.request.urlopen(url, data=data, timeout=10)
        except Exception as e:
            print("Gagal kirim Telegram:", e)

    # 2. Jalur WhatsApp API (Fonnte / CallMeBot)
    wa_token = os.environ.get("WA_API_TOKEN", "").strip()
    wa_target = os.environ.get("WA_TARGET_NUMBER", "").strip()
    if wa_token and wa_target:
        try:
            req = urllib.request.Request(
                "https://api.fonnte.com/send",
                data=urllib.parse.urlencode({"target": wa_target, "message": pesan_teks}).encode("utf-8"),
                headers={"Authorization": wa_token}
            )
            urllib.request.urlopen(req, timeout=10)
        except Exception as e:
            print("Gagal kirim WhatsApp:", e)

def dapatkan_youtube_service():
    token_raw = os.environ.get("YOUTUBE_TOKEN_JSON", "").strip()
    if not token_raw:
        return None
    info = json.loads(token_raw)
    creds = Credentials.from_authorized_user_info(info)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)

def buat_sub_indonesia_0_token(video_path, srt_path, region_dub="china"):
    lang_src = "zh" if region_dub == "china" else "en"
    trans_src = "zh-CN" if region_dub == "china" else "en"

    model = WhisperModel("small", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(video_path, language=lang_src, task="transcribe")
    seg_list = list(segments)

    translator = GoogleTranslator(source=trans_src, target="id")

    def fmt(detik):
        jam = int(detik // 3600)
        menit = int((detik % 3600) // 60)
        sisa = int(detik % 60)
        ms = int((detik - int(detik)) * 1000)
        return f"{jam:02}:{menit:02}:{sisa:02},{ms:03}"

    with open(srt_path, "w", encoding="utf-8") as f:
        for idx, seg in enumerate(seg_list, start=1):
            teks_asli = seg.text.strip()
            try:
                teks_id = translator.translate(teks_asli) if teks_asli else ""
            except Exception:
                teks_id = teks_asli
            f.write(f"{idx}\n{fmt(seg.start)} --> {fmt(seg.end)}\n{teks_id}\n\n")
            if idx % 25 == 0:
                time.sleep(0.4)

def balas_komentar_otomatis(youtube, state):
    set_staf(state, "kira", "Working", "Mengecek komentar baru penonton...")
    balasan_baru = 0
    try:
        res = youtube.commentThreads().list(
            part="snippet,replies",
            allThreadsRelatedToChannelId="mine" if False else None,
            moderationStatus="published",
            maxResults=15
        )
    except Exception:
        pass

    # Ambil daftar video terbaru milik channel sendiri lalu periksa komentarnya
    ch_res = youtube.channels().list(part="contentDetails", mine=True).execute()
    items = ch_res.get("items", [])
    if not items:
        set_staf(state, "kira", "Standby", "Belum ada video di channel")
        return 0

    uploads_id = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    pl_items = youtube.playlistItems().list(part="snippet", playlistId=uploads_id, maxResults=5).execute()

    template_balasan = [
        "Terima kasih sudah menonton sampai habis! Jangan lupa subscribe agar tidak ketinggalan kelanjutan episode berikutnya 🙏🔥",
        "Seru banget ya alurnya! Menurutmu bagian mana yang paling bikin geregetan di episode ini? 😊🎬",
        "Terima kasih dukungannya untuk channel Zona Nganggur! Episode viral berikutnya segera tayang 🚀"
    ]

    for v in pl_items.get("items", []):
        vid_id = v["snippet"]["resourceId"]["videoId"]
        try:
            threads = youtube.commentThreads().list(part="snippet,replies", videoId=vid_id, maxResults=10).execute()
            for th in threads.get("items", []):
                cid = th["id"]
                total_reply = th["snippet"]["totalReplyCount"]
                komentar_teks = th["snippet"]["topLevelComment"]["snippet"]["textDisplay"]
                if total_reply == 0 and cid not in state["replied_comment_ids"]:
                    jawaban = template_balasan[balasan_baru % len(template_balasan)]
                    youtube.comments().insert(
                        part="snippet",
                        body={"snippet": {"parentId": cid, "textOriginal": jawaban}}
                    ).execute()
                    state["replied_comment_ids"].append(cid)
                    state["replied_comment_ids"] = state["replied_comment_ids"][-200:]
                    balasan_baru += 1
                    tambah_log(state, f"Kira membalas komentar ('{komentar_teks[:30]}...')")
        except Exception:
            continue

    set_staf(state, "kira", "Standby", f"Selesai ({balasan_baru} komentar dibalas)")
    return balasan_baru

def jalankan_shift_kantor():
    now = waktu_wib()
    jam = now.hour
    state = muat_status()

    # Cek Jam Operasional Manusia: 06:00 - 21:00 WIB
    if jam < 6 or jam >= 21:
        state["office_open"] = False
        state["active_work"] = 0
        for k in state["crew"]:
            set_staf(state, k, "Off-Duty", "Kantor tutup (21:00 - 06:00 WIB)")
        tambah_log(state, "Kantor tutup (di luar jam kerja 06:00-21:00 WIB). Seluruh tim beristirahat.")
        return

    state["office_open"] = True
    state["active_work"] = 1
    laporan_poin = [f"📊 *LAPORAN STUDIO ZONA NGANGGUR*\n🕒 Shift: {now.strftime('%d/%m/%Y %H:%M WIB')}"]

    youtube = dapatkan_youtube_service()

    # 1. KIRA: Selalu cek & balas komentar penonton setiap jam
    if youtube:
        jml_balas = balas_komentar_otomatis(youtube, state)
        laporan_poin.append(f"💬 *Kira (Community):* {jml_balas} komentar baru dibalas.")
    else:
        tambah_log(state, "Peringatan: YOUTUBE_TOKEN_JSON belum diset di GitHub Secrets.")

    # 2. PRODUKSI & UPLOAD VIDEO (Hanya pada jam produksi pagi 07:00 & sore 15:00 WIB, atau saat dipicu manual)
    event_name = os.environ.get("GITHUB_EVENT_NAME", "")
    is_slot_produksi = (jam in [7, 15]) or (event_name == "workflow_dispatch")

    if is_slot_produksi:
        keyword = os.environ.get("TARGET_KEYWORD", "Sang Perintis Miliarder drama china ai")
        region_dub = os.environ.get("REGION_DUB", "china")

        set_staf(state, "damar", "Monitoring", "Mengawasi produksi & kurasi viral")
        set_staf(state, "nara", "Working", "Mencari drama AI engagement tertinggi...")
        tambah_log(state, f"Nara memindai tren '{keyword}' (Dub: {region_dub.upper()})...")

        kandidat = []
        with yt_dlp.YoutubeDL({"quiet": True, "skip_download": True, "ignoreerrors": True}) as ydl:
            info = ydl.extract_info(f"ytsearch10:{keyword}", download=False)
            for e in info.get("entries", []):
                if not e or not e.get("id"):
                    continue
                if e["id"] in state["uploaded_ids"]:
                    continue
                judul = e.get("title", "")
                if any(x in judul.lower() for x in ["dub indo", "dubbing indo"]):
                    continue
                dur = e.get("duration") or 0
                if dur < 300 or dur > 3600:
                    continue
                views = e.get("view_count") or 0
                likes = e.get("like_count") or 0
                skor = views + (likes * 25)
                kandidat.append({
                    "id": e["id"],
                    "title": judul,
                    "url": e["webpage_url"],
                    "views": views,
                    "duration": dur,
                    "engagement_score": skor,
                    "dub_type": "Dub China Original" if region_dub == "china" else "Dub Amerika Original"
                })

        kandidat.sort(key=lambda x: x["engagement_score"], reverse=True)
        state["watchlist"] = kandidat[:5]
        set_staf(state, "nara", "Standby", "Daftar engagement diserahkan ke Raka")

        if kandidat:
            pilihan = kandidat[0]
            tambah_log(state, f"Nara memilih video top engagement: {pilihan['title'][:45]}...")

            # RAKA: Download sementara ke /tmp & Buat Sub Indonesia (0 Token)
            set_staf(state, "raka", "Working", "Mengunduh ke cloud & membuat Sub Indo...")
            raw_path = os.path.join(TMP_DIR, "raw_video.mp4")
            final_path = os.path.join(TMP_DIR, "final_upload.mp4")
            srt_path = os.path.join(TMP_DIR, "sub_indonesia.srt")

            ydl_dl = {
                "format": "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                "outtmpl": raw_path,
                "merge_output_format": "mp4",
                "quiet": True
            }
            with yt_dlp.YoutubeDL(ydl_dl) as ydl:
                ydl.download([pilihan["url"]])

            buat_sub_indonesia_0_token(raw_path, srt_path, region_dub)

            clip = VideoFileClip(raw_path)
            w, h = clip.size
            edited = clip.resized(1.03).cropped(x_center=w * 1.03 / 2, y_center=h * 1.03 / 2, width=w, height=h)
            edited.write_videofile(final_path, codec="libx264", audio_codec="aac", threads=4, logger=None)
            edited.close()
            clip.close()
            set_staf(state, "raka", "Standby", "File siap di cloud sementara")

            # SARI: Posting ke YouTube dengan SEO & Takarir Sub Indonesia
            set_staf(state, "sari", "Working", "Mengunggah ke YouTube + optimasi SEO...")
            label_dub = "Dub China Asli • Sub Indonesia" if region_dub == "china" else "Dub Amerika Asli • Sub Indonesia"
            seo_title = f"{pilihan['title'][:72]} ({label_dub})"
            seo_desc = (
                f"Nonton kisah lengkap: {pilihan['title']}\n"
                f"Audio: {label_dub} | Kualitas HD 1080p\n\n"
                f"Jangan lupa LIKE, KOMEN, dan SUBSCRIBE channel Zona Nganggur untuk update drama AI viral setiap hari!\n"
                f"#DramaChinaAI #SubIndo #DramaPendekViral #ZonaNganggur"
            )
            seo_tags = ["drama china ai", "sang perintis miliarder", "sub indo", "drama viral", "Zona Nganggur"]
            state["latest_seo"] = {"youtube_title": seo_title}

            if youtube and os.path.exists(final_path):
                body_meta = {
                    "snippet": {
                        "title": seo_title,
                        "description": seo_desc,
                        "tags": seo_tags,
                        "categoryId": "24"
                    },
                    "status": {"privacyStatus": "public"}
                }
                media = MediaFileUpload(final_path, chunksize=5 * 1024 * 1024, resumable=True, mimetype="video/mp4")
                req_up = youtube.videos().insert(part="snippet,status", body=body_meta, media_body=media)
                resp_up = None
                while resp_up is None:
                    _, resp_up = req_up.next_chunk()

                uploaded_vid_id = resp_up.get("id")
                state["uploaded_ids"].append(pilihan["id"])

                # Unggah file Subtitel Bahasa Indonesia (.srt) ke video YouTube tersebut
                if os.path.exists(srt_path):
                    youtube.captions().insert(
                        part="snippet",
                        body={"snippet": {"videoId": uploaded_vid_id, "language": "id", "name": "Bahasa Indonesia"}},
                        media_body=MediaFileUpload(srt_path, mimetype="application/octet-stream")
                    ).execute()

                link_yt = f"https://youtu.be/{uploaded_vid_id}"
                tambah_log(state, f"Sari berhasil memposting video ke YouTube: {link_yt}")
                laporan_poin.append(f"🎬 *Sari (Upload Baru):* Berhasil tayang!\nJudul: {seo_title}\nLink: {link_yt}")
            else:
                tambah_log(state, "Simulasi upload selesai (hubungkan YOUTUBE_TOKEN_JSON untuk publish nyata).")

            # Hapus file sementara di /tmp agar penyimpanan cloud selalu bersih
            for f_tmp in [raw_path, final_path, srt_path]:
                if os.path.exists(f_tmp):
                    os.remove(f_tmp)
            set_staf(state, "sari", "Standby", "Video tayang & SEO aktif")
        else:
            tambah_log(state, "Nara tidak menemukan video baru yang belum pernah diunggah.")

    if jam == 20:
        laporan_poin.append("🌙 *Info Damar:* Shift hari ini segera selesai pukul 21:00 WIB. Seluruh tim bersiap pulang.")

    state["active_work"] = 0
    set_staf(state, "damar", "Monitoring", "Laporan terkirim ke Bos")
    kirim_laporan_bos("\n\n".join(laporan_poin))
    tambah_log(state, "Damar mengirim laporan operasional ke HP Bos.")

if __name__ == "__main__":
    jalankan_shift_kantor()