import os
import re
import json
import time
import shutil
import random
import zipfile
import asyncio
import subprocess
import urllib.parse
from datetime import datetime, timezone, timedelta
import requests
import edge_tts
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

WIB = timezone(timedelta(hours=7))
FACTORY_NAME = "AI Factory Pro v2.0"
STATUS_FILE = "status_factory.json"
HISTORY_FILE = "riwayat_factory.json"

STUDIO_DIR = "studio_factory"
PACKAGES_DIR = os.path.join(STUDIO_DIR, "packages")
RELEASES_DIR = os.path.join(STUDIO_DIR, "releases")
APK_BUILDS_DIR = os.path.join(STUDIO_DIR, "apk_builds")
IOS_BUILDS_DIR = os.path.join(STUDIO_DIR, "ios_builds")
WIN_BUILDS_DIR = os.path.join(STUDIO_DIR, "win_builds")
PROMO_VIDEOS_DIR = os.path.join(STUDIO_DIR, "promo_videos")
KITS_DIR = os.path.join(STUDIO_DIR, "listing_kits")
THUMBS_DIR = os.path.join(STUDIO_DIR, "thumbnails")

TARGET_PRODUK_HARIAN = 2

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
GITHUB_REPOSITORY = os.environ.get("GITHUB_REPOSITORY", "webcode-collab/zona-nganggur").strip()

# Store Credentials from GitHub Repository Secrets
BUTLER_API_KEY = os.environ.get("BUTLER_API_KEY", "").strip()
ITCH_USER_PROJECT = os.environ.get("ITCH_USER_PROJECT", "").strip()
GUMROAD_ACCESS_TOKEN = os.environ.get("GUMROAD_ACCESS_TOKEN", "").strip()
GUMROAD_PRODUCT_ID = os.environ.get("GUMROAD_PRODUCT_ID", "").strip()
GUMROAD_COOKIES_JSON = os.environ.get("GUMROAD_COOKIES_JSON", "").strip()

GEMINI_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-pro",
    "gemini-3.5-flash-lite"
]

PRO_APP_BLUEPRINTS = [
    {
        "slug": "studio_watermark_pro_suite",
        "name": "Watermark & E-Commerce Batch Studio Pro",
        "package_id": "com.aifactory.watermarkpro",
        "price_usd": 19,
        "price_idr": 79000,
        "category": "Creator & Marketplace Suite",
        "accent_rgb": (14, 165, 233),
        "badge_code": "PRO // IMG",
        "brief": (
            "Commercial desktop & mobile batch image watermarking studio in 100% English UI. Must include: "
            "(1) Multi-image drag-and-drop & file picker queue with thumbnail strip and image counter; "
            "(2) Dual watermark modes: Anchored Corner Logo/Text AND Full-Canvas Tiled Diagonal Pattern; "
            "(3) Live sliders for Opacity (5%-100%), Rotation (-45 to +45 deg), Tile Spacing, Font Size, Color, and Shadow; "
            "(4) Social & E-Commerce Smart Resizer presets (Square 1080x1080, YouTube 1280x720, Vertical Reels/TikTok 1080x1920, Original); "
            "(5) Split Before/After interactive comparison slider on HTML5 Canvas; "
            "(6) Saved Brand Presets in localStorage + Sample Demo Image generator button so users can test immediately; "
            "(7) Export processed PNG/JPG individually or batch download all."
        )
    },
    {
        "slug": "srt_localization_workbench_pro",
        "name": "SRT Localization & Subtitle Studio Pro",
        "package_id": "com.aifactory.srtworkbench",
        "price_usd": 22,
        "price_idr": 89000,
        "category": "Video & Localization Suite",
        "accent_rgb": (16, 185, 129),
        "badge_code": "PRO // SRT",
        "brief": (
            "Commercial subtitle localization & timing workstation in 100% English UI. Must include: "
            "(1) Dual-column Source vs Translated subtitle cue table with inline editing; "
            "(2) Real-time Reading Speed (CPS - Characters Per Second) & max-42-chars line validator with green/amber/red badges; "
            "(3) Precision Millisecond Time-Shifter (+/- ms offset for all cues or selected range); "
            "(4) Regex Find & Replace across all cues + One-Click Auto-Fix overlapping timestamps; "
            "(5) Built-in Sample Bilingual SRT Loader button + LocalStorage auto-save + Clean .SRT and .VTT file export."
        )
    },
    {
        "slug": "freelance_erp_invoice_pro",
        "name": "Freelance ERP, CRM & Invoice PDF Pro",
        "package_id": "com.aifactory.freelanceerp",
        "price_usd": 24,
        "price_idr": 99000,
        "category": "Business & Finance Suite",
        "accent_rgb": (245, 158, 11),
        "badge_code": "PRO // ERP",
        "brief": (
            "Commercial agency & freelancer billing ERP in 100% English UI. Must include: "
            "(1) Executive KPI Dashboard (Total Revenue, Paid, Pending, Overdue) with HTML5 Canvas bar chart; "
            "(2) Saved Client Directory CRUD (add/edit/delete clients with tax ID & address); "
            "(3) Dynamic Line-Item Invoice & Quotation Builder with multi-currency switcher (USD, EUR, GBP, SGD), tax %, discount %, and deposit; "
            "(4) Live A4 Paper Invoice Preview pane with custom brand accent & signature block; "
            "(5) One-click Print-to-PDF clean stylesheet + CSV accounting ledger export + Demo Data loader."
        )
    },
    {
        "slug": "affiliate_analytics_utm_pro",
        "name": "Affiliate Vault, UTM & QR Studio Pro",
        "package_id": "com.aifactory.affiliatevault",
        "price_usd": 18,
        "price_idr": 75000,
        "category": "Affiliate & Growth Suite",
        "accent_rgb": (236, 72, 153),
        "badge_code": "PRO // AFF",
        "brief": (
            "Commercial affiliate link manager & campaign profit workstation in 100% English UI. Must include: "
            "(1) Campaign Link Vault with platform badges (Amazon, TikTok, YouTube, Gumroad, Shopify), tags, and instant filter; "
            "(2) UTM Parameter Builder with one-click copy & link health validator; "
            "(3) Interactive Commission, Conversion Rate & Ad-Spend ROI Profit Simulator; "
            "(4) High-resolution custom QR Code Matrix generator rendered on HTML5 Canvas with PNG download; "
            "(5) Full JSON database backup/restore + Preloaded sample affiliate campaigns."
        )
    }
]


def waktu_wib():
    return datetime.now(WIB)


def str_wib():
    return waktu_wib().strftime("%Y-%m-%d %H:%M:%S WIB")


def jam_wib_str():
    return waktu_wib().strftime("%H:%M:%S WIB")


def kirim_telegram_pesan(pesan):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        requests.post(
            url,
            json={"chat_id": TELEGRAM_CHAT_ID, "text": pesan, "parse_mode": "HTML"},
            timeout=25
        )
    except Exception as e:
        print(f"[Telegram Msg Error] {e}")


def kirim_telegram_foto(filepath, caption=""):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID or not os.path.exists(filepath):
        return False
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendPhoto"
        with open(filepath, "rb") as f:
            r = requests.post(
                url,
                data={"chat_id": TELEGRAM_CHAT_ID, "caption": caption[:1000], "parse_mode": "HTML"},
                files={"photo": f},
                timeout=60
            )
        return r.ok
    except Exception as e:
        print(f"[Telegram Photo Error] {e}")
        return False


def kirim_telegram_video(filepath, caption=""):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID or not os.path.exists(filepath):
        return False
    size_mb = os.path.getsize(filepath) / (1024 * 1024)
    if size_mb > 48.0:
        return False
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendVideo"
        with open(filepath, "rb") as f:
            r = requests.post(
                url,
                data={
                    "chat_id": TELEGRAM_CHAT_ID,
                    "caption": caption[:1000],
                    "parse_mode": "HTML",
                    "supports_streaming": True
                },
                files={"video": f},
                timeout=180
            )
        return r.ok
    except Exception as e:
        print(f"[Telegram Video Error] {e}")
        return False


def kirim_telegram_dokumen(filepath, caption=""):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID or not os.path.exists(filepath):
        return False
    size_mb = os.path.getsize(filepath) / (1024 * 1024)
    if size_mb > 48.0:
        return False
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendDocument"
        with open(filepath, "rb") as f:
            r = requests.post(
                url,
                data={"chat_id": TELEGRAM_CHAT_ID, "caption": caption[:1000], "parse_mode": "HTML"},
                files={"document": f},
                timeout=120
            )
        return r.ok
    except Exception as e:
        print(f"[Telegram Doc Error] {e}")
        return False


def unggah_ke_github_release(tag_name, release_title, body_text, file_paths):
    if not GITHUB_TOKEN:
        return {}
    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json"
    }
    api_base = f"https://api.github.com/repos/{GITHUB_REPOSITORY}/releases"
    rel_res = requests.post(
        api_base,
        headers=headers,
        json={"tag_name": tag_name, "name": release_title, "body": body_text, "prerelease": False},
        timeout=30
    )
    if not rel_res.ok:
        return {}
    upload_url = rel_res.json().get("upload_url", "").split("{")[0]
    links = {}
    for fp in file_paths:
        if not os.path.exists(fp):
            continue
        fname = os.path.basename(fp)
        with open(fp, "rb") as f:
            up_res = requests.post(
                f"{upload_url}?name={urllib.parse.quote(fname)}",
                headers={**headers, "Content-Type": "application/octet-stream"},
                data=f.read(),
                timeout=180
            )
        if up_res.ok:
            links[fname] = up_res.json().get("browser_download_url", "")
    return links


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
    state["logs"] = logs[:40]


def update_crew(state, member_id, status, bubble):
    if "crew" not in state:
        state["crew"] = {}
    if member_id in state["crew"]:
        state["crew"][member_id]["status"] = status
        state["crew"][member_id]["bubble"] = bubble


def _muat_font(ukuran, bold=True):
    kandidat = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
    ]
    for fp in kandidat:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, ukuran)
            except Exception:
                pass
    return ImageFont.load_default()


def _bungkus_teks(draw, teks, font, max_lebar):
    kata_list = teks.split()
    baris_list = []
    baris_sekarang = ""
    for kata in kata_list:
        uji = f"{baris_sekarang} {kata}".strip()
        bbox = draw.textbbox((0, 0), uji, font=font)
        if (bbox[2] - bbox[0]) <= max_lebar or not baris_sekarang:
            baris_sekarang = uji
        else:
            baris_list.append(baris_sekarang)
            baris_sekarang = kata
    if baris_sekarang:
        baris_list.append(baris_sekarang)
    return baris_list


def tama_buat_aset_visual(slug, product_name, category, version_tag, price_usd, accent_rgb=(14, 165, 233), badge_code="PRO // APP"):
    os.makedirs(THUMBS_DIR, exist_ok=True)
    cover_path = os.path.join(THUMBS_DIR, f"{slug}_{version_tag}_cover.png")
    square_path = os.path.join(THUMBS_DIR, f"{slug}_{version_tag}_thumb_square.png")
    icon_512_path = os.path.join(THUMBS_DIR, f"{slug}_{version_tag}_icon512.png")
    icon_ico_path = os.path.join(THUMBS_DIR, f"{slug}_{version_tag}_app.ico")

    r_acc, g_acc, b_acc = accent_rgb

    # 1. Cover 1280x720
    W, H = 1280, 720
    img = Image.new("RGB", (W, H), (10, 15, 28))
    draw = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        draw.line([(0, y), (W, y)], fill=(int(10 + 8 * t), int(15 + 14 * t), int(28 + 24 * t)))
    for gx in range(0, W, 64):
        draw.line([(gx, 0), (gx, H)], fill=(22, 33, 54), width=1)
    for gy in range(0, H, 64):
        draw.line([(0, gy), (W, gy)], fill=(22, 33, 54), width=1)

    draw.rounded_rectangle([52, 52, W - 52, H - 52], radius=28, fill=(15, 23, 42), outline=(r_acc, g_acc, b_acc), width=3)
    draw.rounded_rectangle([52, 52, 72, H - 52], radius=8, fill=(r_acc, g_acc, b_acc))

    draw.rounded_rectangle([110, 102, 580, 154], radius=12, fill=(24, 38, 66), outline=(r_acc, g_acc, b_acc), width=2)
    draw.text((132, 114), category.upper()[:30], font=_muat_font(25, True), fill=(r_acc, g_acc, b_acc))

    draw.rounded_rectangle([W - 490, 102, W - 102, 154], radius=12, fill=(r_acc, g_acc, b_acc))
    draw.text((W - 468, 114), f"{version_tag.upper()} • WIN EXE + APK + iOS", font=_muat_font(21, True), fill=(10, 15, 28))

    font_title = _muat_font(56, True)
    y_text = 198
    for baris in _bungkus_teks(draw, product_name, font_title, 760)[:3]:
        draw.text((110, y_text), baris, font=font_title, fill=(248, 250, 252))
        y_text += 72

    draw.text((110, y_text + 22), "Windows Installer (.EXE) • Android (.APK) • iOS Swift • Pro Web Suite", font=_muat_font(24, False), fill=(148, 163, 184))

    bx1, by1, bx2, by2 = 910, 215, 1175, 485
    draw.rounded_rectangle([bx1, by1, bx2, by2], radius=24, fill=(20, 30, 52), outline=(r_acc, g_acc, b_acc), width=3)
    draw.text((bx1 + 28, by1 + 68), badge_code, font=_muat_font(40, True), fill=(r_acc, g_acc, b_acc))
    draw.text((bx1 + 28, by1 + 142), "ALL PLATFORMS", font=_muat_font(21, True), fill=(226, 232, 240))
    draw.text((bx1 + 28, by1 + 184), f"PRO SUITE ${price_usd}", font=_muat_font(22, True), fill=(148, 163, 184))

    draw.line([(110, H - 130), (W - 102, H - 130)], fill=(30, 41, 59), width=2)
    draw.text((110, H - 105), "AI FACTORY PRO  •  COMMERCIAL DESKTOP & MOBILE SOFTWARE", font=_muat_font(22, True), fill=(100, 116, 139))
    img.save(cover_path, "PNG", optimize=True)

    # 2. Square 600x600
    S = 600
    sq = Image.new("RGB", (S, S), (12, 18, 34))
    sdraw = ImageDraw.Draw(sq)
    sdraw.rounded_rectangle([24, 24, S - 24, S - 24], radius=32, fill=(17, 25, 46), outline=(r_acc, g_acc, b_acc), width=4)
    sdraw.rounded_rectangle([52, 52, 295, 104], radius=12, fill=(r_acc, g_acc, b_acc))
    sdraw.text((70, 64), badge_code, font=_muat_font(26, True), fill=(10, 15, 28))
    sdraw.text((S - 155, 64), version_tag.upper(), font=_muat_font(28, True), fill=(r_acc, g_acc, b_acc))

    sy = 160
    for baris in _bungkus_teks(sdraw, product_name, _muat_font(42, True), 490)[:4]:
        sdraw.text((52, sy), baris, font=_muat_font(42, True), fill=(248, 250, 252))
        sy += 54

    sdraw.rounded_rectangle([52, S - 125, S - 52, S - 52], radius=16, fill=(24, 36, 62))
    sdraw.text((70, S - 103), "WIN EXE • ANDROID APK • iOS", font=_muat_font(22, True), fill=(148, 163, 184))
    sq.save(square_path, "PNG", optimize=True)

    # 3. Launcher Icon 512x512 & Windows .ICO
    ic = Image.new("RGBA", (512, 512), (15, 23, 42, 255))
    idraw = ImageDraw.Draw(ic)
    idraw.rounded_rectangle([20, 20, 492, 492], radius=96, fill=(20, 32, 56, 255), outline=(r_acc, g_acc, b_acc, 255), width=12)
    idraw.text((72, 185), badge_code.split("//")[0].strip(), font=_muat_font(96, True), fill=(r_acc, g_acc, b_acc, 255))
    idraw.text((76, 305), "PRO APP", font=_muat_font(48, True), fill=(248, 250, 252, 255))
    ic.save(icon_512_path, "PNG")
    ic.save(icon_ico_path, format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (32, 32)])

    return cover_path, square_path, icon_512_path, icon_ico_path


async def _sintesis_suara_edge(teks, out_mp3, voice="en-US-AndrewNeural"):
    comm = edge_tts.Communicate(teks, voice=voice, rate="+5%")
    await comm.save(out_mp3)


def tama_buat_video_iklan_promo(spec, bp, state):
    os.makedirs(PROMO_VIDEOS_DIR, exist_ok=True)
    slug = spec["slug"]
    ver = spec["version"]
    video_out = os.path.join(PROMO_VIDEOS_DIR, f"{slug}_{ver}_PROMO_AD_1080p.mp4")

    tmp_vid = os.path.join("/tmp", f"promo_{slug}")
    if os.path.exists(tmp_vid):
        shutil.rmtree(tmp_vid)
    os.makedirs(tmp_vid, exist_ok=True)

    r_acc, g_acc, b_acc = bp.get("accent_rgb", (14, 165, 233))
    fitur_list = spec.get("core_features", [])[:4]

    narration_en = (
        f"Introducing {spec['product_name']}. "
        f"{spec.get('value_proposition', 'An enterprise-grade software suite built to supercharge your daily workflow.')} "
        f"Packed with professional features including {', '.join(fitur_list[:3])}. "
        f"Get the complete 4-in-1 bundle: Windows Setup Installer, Android APK, iOS Xcode Project, and Offline Pro Web App. "
        f"One-time payment of just {spec['price_usd']} dollars. Download now and upgrade your workflow today!"
    )

    audio_mp3 = os.path.join(tmp_vid, "voiceover.mp3")
    try:
        asyncio.run(_sintesis_suara_edge(narration_en, audio_mp3, voice="en-US-AndrewNeural"))
    except Exception as e:
        tambah_log(state, f"Fallback silent audio for promo video: {e}")
        subprocess.run(
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "16", "-q:a", "9", audio_mp3],
            check=True, capture_output=True
        )

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", audio_mp3],
        capture_output=True, text=True
    )
    try:
        total_dur = max(12.0, float(probe.stdout.strip()) + 0.8)
    except Exception:
        total_dur = 16.0

    W, H = 1920, 1080
    slides_data = [
        {
            "tag": "NEW COMMERCIAL RELEASE • 2026",
            "headline": spec["product_name"],
            "sub": spec.get("value_proposition", "Enterprise Multi-Platform Software Suite"),
            "bullets": ["100% Offline & Blazing Fast", "Zero Monthly Subscriptions", "Full Commercial License Included"]
        },
        {
            "tag": "PROFESSIONAL WORKSPACE",
            "headline": "Built for Creators & Power Users",
            "sub": "Engineered with desktop-class precision and instant export tools",
            "bullets": fitur_list[:3] if fitur_list else ["Batch Processing Engine", "Live Canvas Preview", "Instant Multi-Format Export"]
        },
        {
            "tag": "4-IN-1 MULTI-PLATFORM BUNDLE",
            "headline": "Runs Everywhere You Work",
            "sub": "One license covers every major desktop and mobile operating system",
            "bullets": [
                "Windows Desktop Installer (Setup.exe)",
                "Android Native App (.APK Ready)",
                "iOS Swift/Xcode Project + Offline Web PWA"
            ]
        },
        {
            "tag": "SPECIAL LAUNCH OFFER",
            "headline": f"Only ${spec['price_usd']} USD  •  Lifetime Access",
            "sub": "One-Time Purchase • Instant Download • Free Future Updates",
            "bullets": ["Complete Source & Installers Included", "Step-by-Step Quickstart Guide", "Get Instant Access Today!"]
        }
    ]

    slide_paths = []
    for idx, sd in enumerate(slides_data):
        im = Image.new("RGB", (W, H), (8, 13, 24))
        dr = ImageDraw.Draw(im)
        for y in range(H):
            t = y / H
            dr.line([(0, y), (W, y)], fill=(int(8 + 10 * t), int(13 + 16 * t), int(24 + 28 * t)))
        for gx in range(0, W, 80):
            dr.line([(gx, 0), (gx, H)], fill=(20, 30, 50), width=1)
        for gy in range(0, H, 80):
            dr.line([(0, gy), (W, gy)], fill=(20, 30, 50), width=1)

        dr.rounded_rectangle([80, 75, W - 80, H - 75], radius=36, fill=(15, 23, 42), outline=(r_acc, g_acc, b_acc), width=4)
        dr.rounded_rectangle([140, 135, 760, 200], radius=16, fill=(r_acc, g_acc, b_acc))
        dr.text((170, 150), sd["tag"], font=_muat_font(30, True), fill=(10, 15, 28))

        dr.text((W - 320, 148), f"0{idx + 1} / 04", font=_muat_font(34, True), fill=(r_acc, g_acc, b_acc))

        hy = 245
        for baris in _bungkus_teks(dr, sd["headline"], _muat_font(74, True), W - 300)[:2]:
            dr.text((140, hy), baris, font=_muat_font(74, True), fill=(248, 250, 252))
            hy += 92

        dr.text((140, hy + 18), sd["sub"][:85], font=_muat_font(34, False), fill=(148, 163, 184))

        by = hy + 110
        for b_item in sd["bullets"]:
            dr.rounded_rectangle([140, by, W - 140, by + 84], radius=18, fill=(22, 33, 58), outline=(38, 56, 92), width=2)
            dr.ellipse([172, by + 27, 202, by + 57], fill=(r_acc, g_acc, b_acc))
            dr.text((228, by + 22), str(b_item)[:78], font=_muat_font(32, True), fill=(241, 245, 249))
            by += 106

        dr.text((140, H - 135), f"{FACTORY_NAME.upper()}  •  OFFICIAL PRODUCT PROMO", font=_muat_font(26, True), fill=(100, 116, 139))
        sp = os.path.join(tmp_vid, f"slide_{idx + 1}.png")
        im.save(sp, "PNG")
        slide_paths.append(sp)

    dur_per_slide = total_dur / len(slide_paths)
    concat_txt = os.path.join(tmp_vid, "slides.txt")
    with open(concat_txt, "w", encoding="utf-8") as f:
        for sp in slide_paths:
            f.write(f"file '{sp}'\n")
            f.write(f"duration {dur_per_slide:.3f}\n")
        f.write(f"file '{slide_paths[-1]}'\n")

    cmd = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0", "-i", concat_txt,
        "-i", audio_mp3,
        "-vf", "scale=1920:1080,fps=60,format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        video_out
    ]
    subprocess.run(cmd, check=True, capture_output=True, timeout=180)
    tambah_log(state, f"Tama selesai merender Video Iklan Promo English 1080p 60fps: {os.path.basename(video_out)}.")
    return video_out


def _request_gemini(payload, timeout_sec=180):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY belum diatur di GitHub Secrets!")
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


def panggil_gemini_json(prompt_teks, timeout_sec=210):
    payload = {
        "contents": [{"parts": [{"text": prompt_teks}]}],
        "generationConfig": {
            "temperature": 0.4,
            "responseMimeType": "application/json",
            "maxOutputTokens": 32768
        }
    }
    raw = _request_gemini(payload, timeout_sec=timeout_sec)
    raw = re.sub(r"^```json|```$", "", raw, flags=re.MULTILINE).strip()
    return json.loads(raw)


def validasi_kualitas_kode_pro(index_html, styles_css, app_js):
    if len(index_html) < 5500:
        raise RuntimeError(f"Quality Gate failed: index.html too short ({len(index_html)} chars, min 5500).")
    if len(styles_css) < 3500:
        raise RuntimeError(f"Quality Gate failed: styles.css incomplete ({len(styles_css)} chars, min 3500).")
    if len(app_js) < 7500:
        raise RuntimeError(f"Quality Gate failed: app.js logic too shallow ({len(app_js)} chars, min 7500).")
    terlarang = ["todo:", "placeholder implementation", "coming soon", "lorem ipsum", "// implement here"]
    gabungan = (index_html + styles_css + app_js).lower()
    for kata in terlarang:
        if kata in gabungan:
            raise RuntimeError(f"Quality Gate failed: unfinished placeholder found ('{kata}').")
    if "addeventlistener" not in gabungan:
        raise RuntimeError("Quality Gate failed: missing interactive event listeners in app.js.")


def bangun_windows_installer_exe(slug, app_name, version_tag, web_assets_dir, icon_ico_path, state):
    if not shutil.which("makensis"):
        tambah_log(state, "NSIS (makensis) tidak tersedia di runner; melewati build Setup.exe.")
        return None

    os.makedirs(WIN_BUILDS_DIR, exist_ok=True)
    win_tmp = os.path.join("/tmp", f"win_{slug}")
    if os.path.exists(win_tmp):
        shutil.rmtree(win_tmp)

    app_bundle = os.path.join(win_tmp, "app_files")
    www_dst = os.path.join(app_bundle, "www")
    os.makedirs(www_dst, exist_ok=True)

    for fn in ["index.html", "styles.css", "app.js", "manifest.json", "icon_512.png"]:
        src_f = os.path.join(web_assets_dir, fn)
        if os.path.exists(src_f):
            shutil.copy2(src_f, os.path.join(www_dst, fn))
    shutil.copy2(icon_ico_path, os.path.join(app_bundle, "app.ico"))

    with open(os.path.join(app_bundle, "README_WINDOWS.txt"), "w", encoding="utf-8") as f:
        f.write(
            f"{app_name} ({version_tag}) - Windows Edition\n"
            f"====================================================\n"
            f"1. Launch the application from your Desktop shortcut or Start Menu.\n"
            f"2. Runs 100% offline with automatic local storage persistence.\n"
        )

    installer_exe_name = f"{slug}_{version_tag}_Windows_Setup.exe"
    installer_exe_path = os.path.join(WIN_BUILDS_DIR, installer_exe_name)

    nsi_script = os.path.join(win_tmp, "installer.nsi")
    safe_app_name = app_name.replace('"', '')
    with open(nsi_script, "w", encoding="utf-8") as f:
        f.write(
            'Unicode True\n'
            f'Name "{safe_app_name} ({version_tag})"\n'
            f'OutFile "{installer_exe_path}"\n'
            f'InstallDir "$PROGRAMFILES64\\{safe_app_name}"\n'
            'RequestExecutionLevel admin\n'
            f'Icon "{app_bundle}/app.ico"\n\n'
            'Page directory\n'
            'Page instfiles\n\n'
            'Section "Install"\n'
            '  SetOutPath "$INSTDIR"\n'
            f'  File /r "{app_bundle}/*"\n'
            '  WriteUninstaller "$INSTDIR\\Uninstall.exe"\n'
            f'  CreateDirectory "$SMPROGRAMS\\{safe_app_name}"\n'
            f'  CreateShortcut "$SMPROGRAMS\\{safe_app_name}\\{safe_app_name}.lnk" "$INSTDIR\\www\\index.html" "" "$INSTDIR\\app.ico"\n'
            f'  CreateShortcut "$SMPROGRAMS\\{safe_app_name}\\Uninstall.lnk" "$INSTDIR\\Uninstall.exe"\n'
            f'  CreateShortcut "$DESKTOP\\{safe_app_name}.lnk" "$INSTDIR\\www\\index.html" "" "$INSTDIR\\app.ico"\n'
            'SectionEnd\n\n'
            'Section "Uninstall"\n'
            f'  Delete "$DESKTOP\\{safe_app_name}.lnk"\n'
            f'  RMDir /r "$SMPROGRAMS\\{safe_app_name}"\n'
            '  RMDir /r "$INSTDIR"\n'
            'SectionEnd\n'
        )

    subprocess.run(["makensis", "-V2", nsi_script], check=True, capture_output=True, timeout=120)
    tambah_log(state, f"Tama sukses membungkus Windows Installer EXE: {installer_exe_name}.")
    return installer_exe_path


def bangun_android_apk_native(slug, app_name, package_id, version_tag, web_assets_dir, icon_512_path, state):
    sdk_root = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT") or "/usr/local/lib/android/sdk"
    if not os.path.exists(sdk_root):
        tambah_log(state, "Android SDK tidak terdeteksi di runner; melewati kompilasi APK.")
        return None

    os.makedirs(APK_BUILDS_DIR, exist_ok=True)
    proj_dir = os.path.join("/tmp", f"android_{slug}")
    if os.path.exists(proj_dir):
        shutil.rmtree(proj_dir)

    app_src = os.path.join(proj_dir, "app", "src", "main")
    pkg_rel = package_id.replace(".", "/")
    java_dir = os.path.join(app_src, "java", pkg_rel)
    assets_dir = os.path.join(app_src, "assets", "www")
    mipmap_dir = os.path.join(app_src, "res", "mipmap-xxxhdpi")
    values_dir = os.path.join(app_src, "res", "values")

    os.makedirs(java_dir, exist_ok=True)
    os.makedirs(assets_dir, exist_ok=True)
    os.makedirs(mipmap_dir, exist_ok=True)
    os.makedirs(values_dir, exist_ok=True)

    for fname in ["index.html", "styles.css", "app.js", "manifest.json"]:
        src_f = os.path.join(web_assets_dir, fname)
        if os.path.exists(src_f):
            shutil.copy2(src_f, os.path.join(assets_dir, fname))

    shutil.copy2(icon_512_path, os.path.join(mipmap_dir, "ic_launcher.png"))

    with open(os.path.join(proj_dir, "settings.gradle"), "w", encoding="utf-8") as f:
        f.write(f'rootProject.name = "{slug}"\ninclude ":app"\n')

    with open(os.path.join(proj_dir, "build.gradle"), "w", encoding="utf-8") as f:
        f.write(
            "buildscript {\n"
            "    repositories { google(); mavenCentral() }\n"
            "    dependencies { classpath 'com.android.tools.build:gradle:8.2.2' }\n"
            "}\n"
            "allprojects {\n"
            "    repositories { google(); mavenCentral() }\n"
            "}\n"
        )

    with open(os.path.join(proj_dir, "gradle.properties"), "w", encoding="utf-8") as f:
        f.write("org.gradle.jvmargs=-Xmx2048m -Dfile.encoding=UTF-8\nandroid.useAndroidX=true\n")

    with open(os.path.join(proj_dir, "app", "build.gradle"), "w", encoding="utf-8") as f:
        f.write(
            "plugins { id 'com.android.application' }\n"
            "android {\n"
            f"    namespace '{package_id}'\n"
            "    compileSdk 34\n"
            "    defaultConfig {\n"
            f"        applicationId '{package_id}'\n"
            "        minSdk 24\n"
            "        targetSdk 34\n"
            "        versionCode 1\n"
            f"        versionName '{version_tag.lstrip('v')}'\n"
            "    }\n"
            "    buildTypes {\n"
            "        release {\n"
            "            minifyEnabled false\n"
            "            signingConfig signingConfigs.debug\n"
            "        }\n"
            "    }\n"
            "    compileOptions {\n"
            "        sourceCompatibility JavaVersion.VERSION_17\n"
            "        targetCompatibility JavaVersion.VERSION_17\n"
            "    }\n"
            "}\n"
            "dependencies {\n"
            "    implementation 'androidx.appcompat:appcompat:1.6.1'\n"
            "    implementation 'androidx.webkit:webkit:1.10.0'\n"
            "}\n"
        )

    with open(os.path.join(values_dir, "strings.xml"), "w", encoding="utf-8") as f:
        safe_title = app_name.replace("&", "&amp;").replace("'", "\\'")
        f.write(f'<resources><string name="app_name">{safe_title}</string></resources>\n')

    with open(os.path.join(app_src, "AndroidManifest.xml"), "w", encoding="utf-8") as f:
        f.write(
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<manifest xmlns:android="http://schemas.android.com/apk/res/android">\n'
            '    <uses-permission android:name="android.permission.INTERNET" />\n'
            '    <application\n'
            '        android:allowBackup="true"\n'
            '        android:icon="@mipmap/ic_launcher"\n'
            '        android:label="@string/app_name"\n'
            '        android:hardwareAccelerated="true"\n'
            '        android:theme="@style/Theme.AppCompat.NoActionBar">\n'
            '        <activity\n'
            '            android:name=".MainActivity"\n'
            '            android:exported="true"\n'
            '            android:configChanges="orientation|screenSize|keyboardHidden">\n'
            '            <intent-filter>\n'
            '                <action android:name="android.intent.action.MAIN" />\n'
            '                <category android:name="android.intent.category.LAUNCHER" />\n'
            '            </intent-filter>\n'
            '        </activity>\n'
            '    </application>\n'
            '</manifest>\n'
        )

    main_activity_java = f"""package {package_id};

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.os.Environment;
import android.util.Base64;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;
import androidx.appcompat.app.AppCompatActivity;
import androidx.webkit.WebViewAssetLoader;
import java.io.File;
import java.io.FileOutputStream;

public class MainActivity extends AppCompatActivity {{
    private WebView webView;
    private ValueCallback<Uri[]> filePathCallback;
    private static final int FILE_CHOOSER_REQ = 1001;

    @Override
    protected void onCreate(Bundle savedInstanceState) {{
        super.onCreate(savedInstanceState);
        webView = new WebView(this);
        setContentView(webView);

        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setAllowFileAccess(true);
        settings.setSupportZoom(false);

        final WebViewAssetLoader assetLoader = new WebViewAssetLoader.Builder()
                .addPathHandler("/assets/", new WebViewAssetLoader.AssetsPathHandler(this))
                .build();

        webView.setWebViewClient(new WebViewClient() {{
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {{
                return assetLoader.shouldInterceptRequest(request.getUrl());
            }}
        }});

        webView.setWebChromeClient(new WebChromeClient() {{
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {{
                if (filePathCallback != null) filePathCallback.onReceiveValue(null);
                filePathCallback = callback;
                Intent intent = params.createIntent();
                try {{
                    startActivityForResult(intent, FILE_CHOOSER_REQ);
                }} catch (Exception e) {{
                    filePathCallback = null;
                    return false;
                }}
                return true;
            }}
        }});

        webView.setDownloadListener((url, userAgent, contentDisposition, mimeType, contentLength) -> {{
            if (url != null && url.startsWith("data:")) {{
                try {{
                    String ext = ".dat";
                    if (mimeType != null && mimeType.contains("png")) ext = ".png";
                    else if (mimeType != null && mimeType.contains("jpeg")) ext = ".jpg";
                    else if (mimeType != null && mimeType.contains("csv")) ext = ".csv";
                    else if (mimeType != null && mimeType.contains("json")) ext = ".json";
                    else if (mimeType != null && mimeType.contains("subrip")) ext = ".srt";
                    String base64Data = url.substring(url.indexOf(",") + 1);
                    byte[] decoded = Base64.decode(base64Data, Base64.DEFAULT);
                    File dlDir = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS);
                    File outFile = new File(dlDir, "pro_export_" + System.currentTimeMillis() + ext);
                    try (FileOutputStream fos = new FileOutputStream(outFile)) {{
                        fos.write(decoded);
                    }}
                    Toast.makeText(this, "Saved to Downloads: " + outFile.getName(), Toast.LENGTH_LONG).show();
                }} catch (Exception ignored) {{}}
            }}
        }});

        webView.loadUrl("https://appassets.androidplatform.net/assets/www/index.html");
    }}

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {{
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == FILE_CHOOSER_REQ && filePathCallback != null) {{
            Uri[] results = (resultCode == Activity.RESULT_OK && data != null && data.getData() != null)
                    ? new Uri[]{{data.getData()}} : null;
            filePathCallback.onReceiveValue(results);
            filePathCallback = null;
        }}
    }}

    @Override
    public void onBackPressed() {{
        if (webView != null && webView.canGoBack()) webView.goBack();
        else super.onBackPressed();
    }}
}}
"""
    with open(os.path.join(java_dir, "MainActivity.java"), "w", encoding="utf-8") as f:
        f.write(main_activity_java)

    gradle_cmd = shutil.which("gradle")
    if not gradle_cmd:
        g_zip = "/tmp/gradle-8.5-bin.zip"
        if not os.path.exists("/tmp/gradle-8.5/bin/gradle"):
            subprocess.run(["curl", "-sL", "-o", g_zip, "https://services.gradle.org/distributions/gradle-8.5-bin.zip"], check=True)
            subprocess.run(["unzip", "-q", g_zip, "-d", "/tmp/"], check=True)
        gradle_cmd = "/tmp/gradle-8.5/bin/gradle"

    tambah_log(state, f"Tama mengompilasi Android APK native untuk '{app_name}' via Gradle...")
    res = subprocess.run(
        [gradle_cmd, "assembleRelease", "--no-daemon", "--stacktrace"],
        cwd=proj_dir,
        capture_output=True,
        text=True,
        timeout=420
    )
    if res.returncode != 0:
        raise RuntimeError(f"Gradle APK build failed: {res.stderr[-400:]}")

    built_apk = os.path.join(proj_dir, "app", "build", "outputs", "apk", "release", "app-release.apk")
    if not os.path.exists(built_apk):
        built_apk = os.path.join(proj_dir, "app", "build", "outputs", "apk", "release", "app-release-unsigned.apk")

    if not os.path.exists(built_apk):
        raise RuntimeError("APK output file not found after Gradle build.")

    final_apk_name = f"{slug}_{version_tag}_Android.apk"
    final_apk_path = os.path.join(APK_BUILDS_DIR, final_apk_name)
    shutil.copy2(built_apk, final_apk_path)
    return final_apk_path


def bangun_paket_ios_swift(slug, app_name, package_id, version_tag, web_assets_dir, icon_512_path):
    os.makedirs(IOS_BUILDS_DIR, exist_ok=True)
    ios_tmp = os.path.join("/tmp", f"ios_{slug}")
    if os.path.exists(ios_tmp):
        shutil.rmtree(ios_tmp)

    sources_dir = os.path.join(ios_tmp, "Sources", "App")
    web_dst = os.path.join(sources_dir, "Resources", "www")
    os.makedirs(web_dst, exist_ok=True)

    for fname in ["index.html", "styles.css", "app.js", "manifest.json"]:
        src_f = os.path.join(web_assets_dir, fname)
        if os.path.exists(src_f):
            shutil.copy2(src_f, os.path.join(web_dst, fname))

    shutil.copy2(icon_512_path, os.path.join(sources_dir, "Resources", "AppIcon_512.png"))

    swift_code = f"""import SwiftUI
import WebKit

@main
struct {slug.title().replace('_', '')}App: App {{
    var body: some Scene {{
        WindowGroup {{
            ProWebContainerView()
                .ignoresSafeArea(.container, edges: .bottom)
        }}
    }}
}}

struct ProWebContainerView: UIViewRepresentable {{
    func makeUIView(context: Context) -> WKWebView {{
        let config = WKWebViewConfiguration()
        config.preferences.setValue(true, forKey: "allowFileAccessFromFileURLs")
        let webView = WKWebView(frame: .zero, configuration: config)
        webView.scrollView.bounces = false
        if let url = Bundle.main.url(forResource: "index", withExtension: "html", subdirectory: "www") {{
            webView.loadFileURL(url, allowingReadAccessTo: url.deletingLastPathComponent())
        }}
        return webView
    }}

    func updateUIView(_ uiView: WKWebView, context: Context) {{}}
}}
"""
    with open(os.path.join(sources_dir, "MainApp.swift"), "w", encoding="utf-8") as f:
        f.write(swift_code)

    with open(os.path.join(ios_tmp, "Info.plist"), "w", encoding="utf-8") as f:
        f.write(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
            '<plist version="1.0"><dict>\n'
            f'  <key>CFBundleDisplayName</key><string>{app_name}</string>\n'
            f'  <key>CFBundleIdentifier</key><string>{package_id}</string>\n'
            f'  <key>CFBundleShortVersionString</key><string>{version_tag.lstrip("v")}</string>\n'
            '</dict></plist>\n'
        )

    with open(os.path.join(ios_tmp, "codemagic.yaml"), "w", encoding="utf-8") as f:
        f.write(
            "workflows:\n"
            "  ios-release-ipa:\n"
            f"    name: Build {app_name} iOS IPA\n"
            "    max_build_duration: 30\n"
            "    environment:\n"
            "      xcode: latest\n"
            "    scripts:\n"
            "      - name: Build iOS Archive\n"
            "        script: |\n"
            "          xcodebuild -scheme App -configuration Release -sdk iphoneos archive -archivePath build/App.xcarchive\n"
            "    artifacts:\n"
            "      - build/App.xcarchive\n"
        )

    ios_zip_path = os.path.join(IOS_BUILDS_DIR, f"{slug}_{version_tag}_iOS_Xcode_Project.zip")
    with zipfile.ZipFile(ios_zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for root_dir, _, files in os.walk(ios_tmp):
            for fn in files:
                full_p = os.path.join(root_dir, fn)
                rel_p = os.path.relpath(full_p, ios_tmp)
                zf.write(full_p, arcname=f"{slug}_iOS/{rel_p}")

    return ios_zip_path


def pilih_blueprint_berikutnya(riwayat_slugs):
    sudah = set(riwayat_slugs[-len(PRO_APP_BLUEPRINTS):]) if len(riwayat_slugs) >= len(PRO_APP_BLUEPRINTS) else set(riwayat_slugs)
    kandidat = [b for b in PRO_APP_BLUEPRINTS if b["slug"] not in sudah]
    if not kandidat:
        kandidat = [b for b in PRO_APP_BLUEPRINTS if not riwayat_slugs or b["slug"] != riwayat_slugs[-1]]
    return random.choice(kandidat)


def raka_riset_arsitektur_pro(riwayat_slugs, state):
    bp = pilih_blueprint_berikutnya(riwayat_slugs)
    update_crew(state, "raka", "Working", f"Designing English Pro App architecture '{bp['name']}'...")

    prompt = f"""
You are Raka, Principal Product Architect for "{FACTORY_NAME}".
Design a commercial-grade English-language software suite (Windows Installer EXE + Android APK + iOS Project + Pro Web App).
ALL text, titles, features, and descriptions MUST be in fluent, persuasive, professional American English.

Blueprint:
- Slug: {bp["slug"]}
- Name: {bp["name"]}
- Category: {bp["category"]}
- Price USD: ${bp["price_usd"]}
- Core Brief: {bp["brief"]}

Return ONLY valid JSON:
{{
  "slug": "{bp["slug"]}",
  "product_name": "{bp["name"]}",
  "version": "v1.0",
  "price_usd": {bp["price_usd"]},
  "price_idr": {bp["price_idr"]},
  "category": "{bp["category"]}",
  "value_proposition": "Strong 1-sentence commercial value proposition in fluent English",
  "core_features": ["English Feature 1", "English Feature 2", "English Feature 3", "English Feature 4", "English Feature 5", "English Feature 6"],
  "listing_title": "High-converting English store title for Gumroad & Itch.io",
  "listing_description": "Detailed English commercial sales copy highlighting Windows Setup.exe, Android APK, iOS Xcode Project & Offline Pro Web App"
}}
"""
    spec = panggil_gemini_json(prompt, timeout_sec=120)
    spec["slug"] = bp["slug"]
    spec["product_name"] = spec.get("product_name") or bp["name"]
    spec["version"] = "v1.0"
    spec["price_usd"] = int(spec.get("price_usd") or bp["price_usd"])
    spec["price_idr"] = int(spec.get("price_idr") or bp["price_idr"])
    spec["category"] = spec.get("category") or bp["category"]

    state["watchlist"] = [{
        "title": f"🚀 {spec['product_name']} (English Edition • EXE + APK + iOS + Promo Video)",
        "url": f"https://github.com/{GITHUB_REPOSITORY}",
        "engagement_score": random.randint(350000, 950000),
        "dub_type": f"Global Commercial Bundle • ${spec['price_usd']} USD"
    }]

    update_crew(state, "raka", "Standby", f"English Blueprint '{spec['product_name']}' ready!")
    tambah_log(state, f"Raka merampungkan spesifikasi Bahasa Inggris '{spec['product_name']}' dan menyerahkan ke Tama.")
    return spec, bp


def tama_bangun_pro_web_dan_mobile(spec, bp, state):
    os.makedirs(PACKAGES_DIR, exist_ok=True)
    os.makedirs(RELEASES_DIR, exist_ok=True)

    update_crew(state, "tama", "Working", f"Coding 100% English Pro Suite '{spec['product_name']}'...")

    prompt = f"""
You are Tama, Principal Full-Stack & Desktop/Mobile UI Engineer at "{FACTORY_NAME}".
Build a truly commercial-grade, polished, feature-rich, bug-free multi-file application (`index.html`, `styles.css`, `app.js`) that looks and behaves like a $49 SaaS desktop suite (similar in polish to Figma, Linear, or CapCut Web).

CRITICAL LANGUAGE RULE:
Every single visible UI string—navigation tabs, headings, buttons, placeholders, tooltips, modal dialogs, toast notifications, sample demo data, and exported file headers—MUST be written in 100% fluent, natural English. Do NOT include any Indonesian words anywhere in the code or UI.

Product Name: {spec["product_name"]}
Category: {spec["category"]}
Detailed Engineering Requirements: {bp["brief"]}
Required Features: {json.dumps(spec.get("core_features", []))}

MANDATORY ENGINEERING & UI STANDARDS:
1. `index.html` (minimum 6,000+ characters, `<html lang="en">`):
   - Link `<link rel="stylesheet" href="styles.css">`, `<link rel="manifest" href="manifest.json">`, and `<script src="app.js" defer></script>`.
   - Professional App Shell: Left navigation sidebar with crisp inline SVG icons & workspace tabs, Top command header with search/status/Theme Toggle (Dark/Light)/"Load Sample Demo" button/Primary Export CTA, Main interactive workstation with real HTML5 `<canvas>` or interactive data grid, and Right inspector/properties drawer.
   - Include a Help / Keyboard Shortcuts modal and non-intrusive toast notifications container.
2. `styles.css` (minimum 4,000+ characters):
   - Complete CSS custom properties design tokens (`--bg-app`, `--bg-panel`, `--bg-card`, `--accent`, `--border`, `--shadow`), smooth transitions, elevated card surfaces, custom range sliders, custom scrollbars, responsive breakpoints for both 1920px Windows Desktop and 390px Android/iOS screens, and `@media print` rules.
3. `app.js` (minimum 8,000+ characters / 220+ lines of clean, modular ES6+ JavaScript):
   - Complete state store synced with `localStorage` so user work persists across restarts.
   - Pre-populated realistic English sample dataset + "Load Sample Demo" button so the workspace is immediately alive and functional on first launch.
   - Real, working core algorithms (real HTML5 Canvas image/watermark/QR rendering with real `canvas.toDataURL()` file download, real SRT parser & millisecond shifter, or real invoice/ROI math engine).
   - Keyboard shortcuts (Ctrl+S save, Ctrl+E export) and full error handling.
4. Zero external paid APIs, zero broken CDN links, zero TODO placeholders.

Return ONLY valid JSON:
{{
  "index_html": "<!DOCTYPE html>...",
  "styles_css": ":root {{ ... }}",
  "app_js": "document.addEventListener('DOMContentLoaded', () => {{ ... }});"
}}
"""
    index_html, styles_css, app_js = "", "", ""
    for coba in range(1, 4):
        try:
            res = panggil_gemini_json(prompt, timeout_sec=240)
            index_html = (res.get("index_html") or "").strip()
            styles_css = (res.get("styles_css") or "").strip()
            app_js = (res.get("app_js") or "").strip()
            validasi_kualitas_kode_pro(index_html, styles_css, app_js)
            break
        except Exception as e:
            tambah_log(state, f"Tama memperdalam kualitas & UI aplikasi (percobaan {coba}/3): {e}")
            if coba == 3:
                raise
            time.sleep(3)

    pkg_folder = os.path.join(PACKAGES_DIR, f"{spec['slug']}_{spec['version']}")
    os.makedirs(pkg_folder, exist_ok=True)

    with open(os.path.join(pkg_folder, "index.html"), "w", encoding="utf-8") as f:
        f.write(index_html)
    with open(os.path.join(pkg_folder, "styles.css"), "w", encoding="utf-8") as f:
        f.write(styles_css)
    with open(os.path.join(pkg_folder, "app.js"), "w", encoding="utf-8") as f:
        f.write(app_js)

    manifest_data = {
        "name": spec["product_name"],
        "short_name": spec["product_name"][:18],
        "lang": "en-US",
        "start_url": "./index.html",
        "display": "standalone",
        "background_color": "#0f172a",
        "theme_color": "#0ea5e9",
        "icons": [{"src": "icon_512.png", "sizes": "512x512", "type": "image/png"}]
    }
    with open(os.path.join(pkg_folder, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)

    cover_path, square_path, icon_512_path, icon_ico_path = tama_buat_aset_visual(
        spec["slug"], spec["product_name"], spec["category"], spec["version"],
        spec["price_usd"], accent_rgb=bp.get("accent_rgb", (14, 165, 233)), badge_code=bp.get("badge_code", "PRO // APP")
    )
    shutil.copy2(icon_512_path, os.path.join(pkg_folder, "icon_512.png"))

    promo_video_path = None
    try:
        update_crew(state, "tama", "Working", "Rendering English 1080p 60fps Commercial Promo Video...")
        promo_video_path = tama_buat_video_iklan_promo(spec, bp, state)
    except Exception as e:
        tambah_log(state, f"Catatan render video iklan promo: {e}")

    win_exe_path = None
    try:
        update_crew(state, "tama", "Working", "Packaging Windows Installer Setup.exe...")
        win_exe_path = bangun_windows_installer_exe(
            spec["slug"], spec["product_name"], spec["version"], pkg_folder, icon_ico_path, state
        )
    except Exception as e:
        tambah_log(state, f"Catatan build Windows Setup.exe: {e}")

    apk_path = None
    try:
        update_crew(state, "tama", "Working", "Compiling Native Android APK via Gradle...")
        apk_path = bangun_android_apk_native(
            spec["slug"], spec["product_name"], bp["package_id"], spec["version"], pkg_folder, icon_512_path, state
        )
        tambah_log(state, f"Tama sukses mengompilasi Android APK: {os.path.basename(apk_path)}.")
    except Exception as e:
        tambah_log(state, f"Catatan build Android APK: {e}")

    ios_zip_path = bangun_paket_ios_swift(
        spec["slug"], spec["product_name"], bp["package_id"], spec["version"], pkg_folder, icon_512_path
    )
    tambah_log(state, f"Tama selesai merakit paket proyek iOS Swift/Xcode: {os.path.basename(ios_zip_path)}.")

    ts = waktu_wib().strftime("%Y%m%d_%H%M%S")
    web_zip_name = f"{spec['slug']}_{spec['version']}_PRO_WEB_{ts}.zip"
    web_zip_path = os.path.join(RELEASES_DIR, web_zip_name)
    with zipfile.ZipFile(web_zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        root_arc = f"{spec['slug']}_{spec['version']}"
        for fn in ["index.html", "styles.css", "app.js", "manifest.json", "icon_512.png"]:
            zf.write(os.path.join(pkg_folder, fn), arcname=f"{root_arc}/{fn}")
        zf.write(cover_path, arcname=f"{root_arc}/cover_1280x720.png")
        zf.write(square_path, arcname=f"{root_arc}/thumbnail_600x600.png")

    update_crew(state, "tama", "Standby", "English Promo Video, EXE, APK, iOS & Web ready!")
    return web_zip_path, win_exe_path, apk_path, ios_zip_path, promo_video_path, cover_path, square_path


def sari_siapkan_katalog_pro(spec, web_zip_path, win_exe_path, apk_path, ios_zip_path, promo_video_path, cover_path, square_path, state):
    os.makedirs(KITS_DIR, exist_ok=True)
    update_crew(state, "sari", "Working", f"Preparing English commercial kit for '{spec['product_name']}'...")

    rel_web_zip = web_zip_path.replace("\\", "/")
    rel_square = square_path.replace("\\", "/")
    rel_cover = cover_path.replace("\\", "/")

    raw_web_url = f"https://github.com/{GITHUB_REPOSITORY}/raw/main/{urllib.parse.quote(rel_web_zip)}"
    raw_square_url = f"https://github.com/{GITHUB_REPOSITORY}/raw/main/{urllib.parse.quote(rel_square)}"
    raw_cover_url = f"https://github.com/{GITHUB_REPOSITORY}/raw/main/{urllib.parse.quote(rel_cover)}"

    kit_file = os.path.join(KITS_DIR, f"{spec['slug']}_{spec['version']}_PRO_LISTING_KIT.md")
    features_md = "\n".join([f"- {item}" for item in spec.get("core_features", [])])

    win_info = f"`{os.path.basename(win_exe_path)}` (Windows Setup Installer)" if win_exe_path else "Not compiled"
    apk_info = f"`{os.path.basename(apk_path)}` (Android Native APK)" if apk_path else "Not compiled"
    ios_info = f"`{os.path.basename(ios_zip_path)}` (iOS Xcode + Codemagic)"
    vid_info = f"`{os.path.basename(promo_video_path)}` (1080p 60fps English Commercial Video)" if promo_video_path else "Not available"

    with open(kit_file, "w", encoding="utf-8") as f:
        f.write(
            f"# Commercial Multi-Platform Store Kit — {spec['product_name']} ({spec['version']})\n"
            f"Generated by {FACTORY_NAME} on {str_wib()}.\n\n"
            f"- **Promo Commercial Video:** {vid_info}\n"
            f"- **Windows Installer (.EXE):** {win_info}\n"
            f"- **Android Native (.APK):** {apk_info}\n"
            f"- **iOS Xcode & Codemagic (.ZIP):** {ios_info}\n"
            f"- **Pro Web Suite (.ZIP):** `{os.path.basename(web_zip_path)}`\n"
            f"- **Cover 1280x720:** {raw_cover_url}\n"
            f"- **Thumbnail Square 600x600:** {raw_square_url}\n\n"
            f"---\n\n"
            f"## Store Listing Copy — GUMROAD & ITCH.IO (${spec['price_usd']} USD)\n"
            f"**Product Title:** {spec.get('listing_title', spec['product_name'])}\n\n"
            f"**Product Description:**\n{spec.get('listing_description', '')}\n\n"
            f"**Key Highlights & Features:**\n{features_md}\n"
        )

    state["latest_product"] = {
        "product_name": f"{spec['product_name']} (English • EXE + APK + iOS + Video Ad)",
        "slug": spec["slug"],
        "version": spec["version"],
        "price_usd": spec["price_usd"],
        "price_idr": spec["price_idr"],
        "zip_file": rel_web_zip,
        "cover_image": rel_cover,
        "thumbnail_square": rel_square,
        "listing_kit": kit_file.replace("\\", "/"),
        "download_url": raw_web_url,
        "approval_status": "published_to_stores",
        "updated_at": str_wib()
    }

    update_crew(state, "sari", "Standby", "English store kit ready!")
    tambah_log(state, f"Sari menyelesaikan kit penjualan Bahasa Inggris '${spec['price_usd']} USD' untuk '{spec['product_name']}'.")
    return kit_file


def laras_publish_ke_itchio(spec, win_exe_path, apk_path, web_zip_path, state):
    if not BUTLER_API_KEY or not ITCH_USER_PROJECT:
        tambah_log(state, "Itch.io skip: BUTLER_API_KEY atau ITCH_USER_PROJECT kosong.")
        return []

    butler_bin = shutil.which("butler") or "/usr/local/bin/butler"
    if not os.path.exists(butler_bin):
        tambah_log(state, "Itch.io skip: binary butler tidak ditemukan di runner.")
        return []

    env_butler = {**os.environ, "BUTLER_API_KEY": BUTLER_API_KEY}
    ver_clean = spec["version"].lstrip("v") + "." + waktu_wib().strftime("%Y%m%d%H%M")
    pushed_channels = []

    targets = [
        ("windows", win_exe_path),
        ("android", apk_path),
        ("web", web_zip_path),
    ]
    for channel_name, file_path in targets:
        if not file_path or not os.path.exists(file_path):
            continue
        target_ref = f"{ITCH_USER_PROJECT}:{channel_name}"
        tambah_log(state, f"Laras mengunggah {os.path.basename(file_path)} ke Itch.io ({target_ref})...")
        res = subprocess.run(
            [butler_bin, "push", file_path, target_ref, "--userversion", ver_clean],
            env=env_butler,
            capture_output=True,
            text=True,
            timeout=240
        )
        if res.returncode == 0:
            pushed_channels.append(channel_name)
            tambah_log(state, f"SUKSES Itch.io Butler push -> {target_ref} (v{ver_clean})")
        else:
            tambah_log(state, f"Gagal Itch.io push ({channel_name}): {res.stderr[-250:]}")

    return pushed_channels


def _normalisasi_cookies_playwright(raw_json_str):
    cookies = json.loads(raw_json_str)
    cleaned = []
    for c in cookies:
        item = {
            "name": c["name"],
            "value": c["value"],
            "domain": c.get("domain", ".gumroad.com"),
            "path": c.get("path", "/"),
            "secure": bool(c.get("secure", True)),
            "httpOnly": bool(c.get("httpOnly", False)),
        }
        ss = str(c.get("sameSite", "Lax")).capitalize()
        if ss not in ["Strict", "Lax", "None"]:
            ss = "Lax"
        item["sameSite"] = ss
        if c.get("expirationDate"):
            item["expires"] = float(c["expirationDate"])
        cleaned.append(item)
    return cleaned


def laras_buat_produk_baru_gumroad_playwright(spec, cover_path, square_path, web_zip_path, release_links, state):
    """Creates a brand-new standalone product page on Gumroad via Playwright so old products are never overwritten."""
    if not GUMROAD_COOKIES_JSON:
        return None

    title_text = spec.get("listing_title", spec["product_name"])
    price_str = str(int(spec["price_usd"]))
    dl_section = ""
    if release_links:
        dl_section = "\n\nDirect Download Links (Windows Setup.exe, Android APK, iOS Xcode & Web Suite):\n" + "\n".join(
            [f"- {k}: {v}" for k, v in release_links.items()]
        )
    desc_full = (
        f"{spec.get('listing_description', '')}\n\n"
        f"Key Features:\n" + "\n".join([f"• {x}" for x in spec.get("core_features", [])]) +
        dl_section
    )

    cookies_list = _normalisasi_cookies_playwright(GUMROAD_COOKIES_JSON)
    created_url = ""

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        context.add_cookies(cookies_list)
        page = context.new_page()

        tambah_log(state, f"Laras membuka Gumroad New Product Wizard untuk '{spec['product_name']}'...")
        page.goto("https://app.gumroad.com/products/new", wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(2000)

        if "login" in page.url.lower():
            browser.close()
            raise RuntimeError("GUMROAD_COOKIES_JSON kedaluwarsa (dialihkan ke halaman login).")

        # Step 1: Fill Name & Price on /products/new
        name_input = page.locator('input[placeholder*="Name"], input[name="product[name]"], input[type="text"]').first
        name_input.fill(title_text)
        page.wait_for_timeout(500)

        price_input = page.locator('input[placeholder*="Price"], input[aria-label*="Price"], input[type="number"]').first
        if price_input.count() > 0:
            price_input.fill(price_str)
            page.wait_for_timeout(500)

        next_btn = page.locator('button:has-text("Next: Customize"), button[type="submit"]').first
        next_btn.click()
        page.wait_for_load_state("networkidle", timeout=60000)
        page.wait_for_timeout(2500)

        # Step 2: Product Edit Page - Fill Description & Upload Cover/Thumbnail
        editor_area = page.locator('[contenteditable="true"], textarea').first
        if editor_area.count() > 0:
            editor_area.click()
            page.keyboard.type(desc_full[:3500], delay=2)
            page.wait_for_timeout(800)

        file_inputs = page.locator('input[type="file"]')
        if file_inputs.count() > 0 and os.path.exists(cover_path):
            try:
                file_inputs.first.set_input_files(cover_path)
                page.wait_for_timeout(3000)
            except Exception:
                pass
        if file_inputs.count() > 1 and os.path.exists(square_path):
            try:
                file_inputs.nth(1).set_input_files(square_path)
                page.wait_for_timeout(2500)
            except Exception:
                pass

        # Save changes & click Publish
        save_btn = page.locator('button:has-text("Save changes"), button:has-text("Save and continue")').first
        if save_btn.count() > 0:
            save_btn.click()
            page.wait_for_timeout(2500)

        # Navigate to Content tab if available to attach ZIP & Publish
        content_tab = page.locator('a:has-text("Content"), button:has-text("Content")').first
        if content_tab.count() > 0:
            content_tab.click()
            page.wait_for_timeout(2000)
            content_file_input = page.locator('input[type="file"]').first
            if content_file_input.count() > 0 and os.path.exists(web_zip_path):
                try:
                    content_file_input.set_input_files(web_zip_path)
                    page.wait_for_timeout(5000)
                except Exception:
                    pass

        pub_btn = page.locator('button:has-text("Publish and continue"), button:has-text("Publish")').first
        if pub_btn.count() > 0:
            pub_btn.click()
            page.wait_for_timeout(3500)

        # Extract public product URL
        share_link = page.locator('a[href*=".gumroad.com/l/"], input[value*=".gumroad.com/l/"]').first
        if share_link.count() > 0:
            created_url = share_link.get_attribute("href") or share_link.get_attribute("value") or ""

        browser.close()

    tambah_log(state, f"SUKSES Gumroad New Product Created: '{title_text}' -> {created_url or 'Published in Dashboard'}")
    return {"created": True, "url": created_url}


def laras_sync_ke_gumroad(spec, cover_path, square_path, web_zip_path, release_links, state):
    """Creates a new Gumroad product via Playwright (preserving existing products) & syncs sales stats."""
    result_info = {"updated": False, "url": "", "sales_count": 0, "revenue_usd": 0.0}

    # Priority 1: Create brand-new product via Playwright so existing products stay intact
    if GUMROAD_COOKIES_JSON:
        try:
            pw_res = laras_buat_produk_baru_gumroad_playwright(
                spec, cover_path, square_path, web_zip_path, release_links, state
            )
            if pw_res and pw_res.get("created"):
                result_info["updated"] = True
                result_info["url"] = pw_res.get("url", "")
        except Exception as e:
            tambah_log(state, f"Catatan Gumroad Playwright Auto-Create: {e}")

    # Sync sales & product count via Gumroad REST API
    if GUMROAD_ACCESS_TOKEN:
        headers = {"Authorization": f"Bearer {GUMROAD_ACCESS_TOKEN}"}
        try:
            prods_res = requests.get("https://api.gumroad.com/v2/products", headers=headers, timeout=30)
            prod_count = len(prods_res.json().get("products", [])) if prods_res.ok else 1

            sales_res = requests.get("https://api.gumroad.com/v2/sales", headers=headers, timeout=30)
            if sales_res.ok and sales_res.json().get("success"):
                sales_list = sales_res.json().get("sales", [])
                total_orders = len(sales_list)
                total_rev = sum(float(s.get("price", 0)) / 100.0 for s in sales_list)
                result_info["sales_count"] = total_orders
                result_info["revenue_usd"] = round(total_rev, 2)
                state["sales_summary"] = {
                    "total_orders": total_orders,
                    "gross_revenue_usd": round(total_rev, 2),
                    "verified_products": prod_count
                }
                tambah_log(state, f"Gumroad Store Sync: {prod_count} produk aktif | {total_orders} order (${total_rev:.2f} USD).")
        except Exception as e:
            tambah_log(state, f"Error Gumroad API Sync: {e}")

    return result_info


def laras_publish_dan_lapor_telegram(spec, web_zip_path, win_exe_path, apk_path, ios_zip_path, promo_video_path, cover_path, square_path, kit_file, state):
    update_crew(state, "laras", "Working", "Creating new Gumroad listing, pushing Itch.io & sending to Telegram...")

    # 1. Unggah seluruh biner rilis ke GitHub Releases agar punya link publik permanen
    tag = f"release-{spec['slug']}-{waktu_wib().strftime('%Y%m%d%H%M')}"
    release_files = [p for p in [win_exe_path, apk_path, ios_zip_path, web_zip_path, promo_video_path] if p and os.path.exists(p)]
    release_links = unggah_ke_github_release(
        tag,
        f"{spec['product_name']} ({spec['version']}) — Multi-Platform Release",
        f"Official English commercial release of {spec['product_name']}.\nIncludes Windows Setup.exe, Android APK, iOS Xcode Project, Pro Web App & 1080p Promo Video.",
        release_files
    )

    # 2. Push langsung ke Itch.io via Butler
    itch_channels = laras_publish_ke_itchio(spec, win_exe_path, apk_path, web_zip_path, state)

    # 3. Buat produk BARU di Gumroad (tidak menimpa produk lama) & tarik statistik penjualan
    gumroad_info = laras_sync_ke_gumroad(spec, cover_path, square_path, web_zip_path, release_links, state)

    # 4. Kirim visual & file hasil produksi ke Telegram Owner
    kirim_telegram_foto(
        square_path,
        caption=(
            f"🏭 <b>[{FACTORY_NAME.upper()} — NEW STORE LISTING PUBLISHED]</b>\n"
            f"• App: <b>{spec['product_name']} ({spec['version']})</b>\n"
            f"• Price: <b>${spec['price_usd']} USD</b>\n"
            f"• Itch.io Butler Push: <b>{', '.join(itch_channels) if itch_channels else 'Check Secrets'}</b>\n"
            f"• Gumroad New Listing: <b>{gumroad_info['url'] if gumroad_info and gumroad_info.get('url') else ('Created in Gumroad' if gumroad_info and gumroad_info.get('updated') else 'Add GUMROAD_COOKIES_JSON')}</b>"
        )
    )

    if promo_video_path and os.path.exists(promo_video_path):
        vid_mb = round(os.path.getsize(promo_video_path) / (1024 * 1024), 2)
        kirim_telegram_video(
            promo_video_path,
            caption=f"🎬 <b>ENGLISH COMMERCIAL PROMO VIDEO 1080p 60fps ({vid_mb} MB)</b>\nReady for YouTube Shorts, TikTok, Reels, Gumroad & Itch.io!"
        )

    if win_exe_path and os.path.exists(win_exe_path):
        exe_mb = round(os.path.getsize(win_exe_path) / (1024 * 1024), 2)
        kirim_telegram_dokumen(
            win_exe_path,
            caption=f"🪟 <b>WINDOWS INSTALLER SETUP.EXE ({exe_mb} MB)</b>"
        )

    if apk_path and os.path.exists(apk_path):
        apk_mb = round(os.path.getsize(apk_path) / (1024 * 1024), 2)
        kirim_telegram_dokumen(
            apk_path,
            caption=f"🤖 <b>ANDROID NATIVE APK ({apk_mb} MB)</b>"
        )

    if ios_zip_path and os.path.exists(ios_zip_path):
        ios_mb = round(os.path.getsize(ios_zip_path) / (1024 * 1024), 2)
        kirim_telegram_dokumen(
            ios_zip_path,
            caption=f"🍎 <b>iOS XCODE & CODEMAGIC PROJECT ({ios_mb} MB)</b>"
        )

    if web_zip_path and os.path.exists(web_zip_path):
        web_mb = round(os.path.getsize(web_zip_path) / (1024 * 1024), 2)
        kirim_telegram_dokumen(
            web_zip_path,
            caption=f"🌐 <b>PRO WEB SUITE MULTI-FILE ({web_mb} MB)</b>"
        )

    if release_links:
        daftar_link = "\n".join([f"• <code>{k}</code>: {v}" for k, v in release_links.items()])
        kirim_telegram_pesan(f"🔗 <b>[PERMANENT RELEASE DOWNLOAD LINKS]</b>\n{daftar_link}")

    update_crew(state, "laras", "Standby", "Created new Gumroad listing, pushed Itch.io & notified Telegram!")
    tambah_log(state, f"Laras merampungkan pembuatan produk baru di Gumroad, Itch.io ({itch_channels}), dan Telegram untuk '{spec['product_name']}'.")
    return gumroad_info


def main():
    hari_ini = waktu_wib().strftime("%Y-%m-%d")
    is_manual_run = os.environ.get("GITHUB_EVENT_NAME", "").strip() == "workflow_dispatch"
    state = muat_json(STATUS_FILE, {})
    if not isinstance(state, dict):
        state = {}

    default_crew = {
        "raka": {"name": "Raka", "role": "Principal App Architect", "division": "English Product Specs & Architecture", "status": "Standby", "bubble": "Ready to architect English Pro Apps"},
        "tama": {"name": "Tama", "role": "Full-Stack, EXE, APK & Video Builder", "division": "Pro Coding, Promo Video, Setup.exe, APK & iOS", "status": "Standby", "bubble": "Ready to build Promo Video, EXE, APK & iOS"},
        "sari": {"name": "Sari", "role": "Global Store & Pricing Lead", "division": "Gumroad & Itch.io Commercial Copywriting", "status": "Standby", "bubble": "Ready to prepare global store kits"},
        "laras": {"name": "Laras", "role": "Store Publisher & Telegram Ops", "division": "Gumroad New Product, Itch.io Butler & Telegram", "status": "Working", "bubble": "Connected to Gumroad & Itch.io"},
        "pak_bram": {"name": "Pak Bram", "role": "Head of AI Factory Pro", "division": "Commercial Quality Gate & Daily Quota", "status": "Monitoring", "bubble": "Enforcing global commercial standards"}
    }
    if "crew" not in state or not isinstance(state["crew"], dict):
        state["crew"] = default_crew
    else:
        for k, v in default_crew.items():
            state["crew"].setdefault(k, v)
            state["crew"][k]["name"] = v["name"]
            state["crew"][k]["role"] = v["role"]
            state["crew"][k]["division"] = v["division"]

    state.setdefault("logs", [])
    state.setdefault("watchlist", [])
    state.setdefault("sales_summary", {"total_orders": 0, "gross_revenue_usd": 0.0, "verified_products": 0})
    state["factory_name"] = FACTORY_NAME
    state["office_open"] = True

    quota = state.get("daily_quota", {})
    if quota.get("date") != hari_ini:
        quota = {"date": hari_ini, "tools_count": 0}
        state["daily_quota"] = quota

    riwayat = muat_json(HISTORY_FILE, {"produced_slugs": [], "packages": []})
    produced_slugs = list(riwayat.get("produced_slugs", []))
    packages_hist = list(riwayat.get("packages", []))

    if not is_manual_run and quota.get("tools_count", 0) >= TARGET_PRODUK_HARIAN:
        state["active_work"] = 0
        update_crew(state, "pak_bram", "Monitoring", f"Target {TARGET_PRODUK_HARIAN} aplikasi pro hari ini terpenuhi!")
        state["last_updated"] = str_wib()
        simpan_json(HISTORY_FILE, riwayat)
        simpan_json(STATUS_FILE, state)
        return

    state["active_work"] = 1
    tambah_log(state, f"Pak Bram memulai produksi & auto-publish English #{quota.get('tools_count', 0) + 1}/{TARGET_PRODUK_HARIAN}.")

    try:
        spec, bp = raka_riset_arsitektur_pro(produced_slugs, state)
        web_zip_path, win_exe_path, apk_path, ios_zip_path, promo_video_path, cover_path, square_path = tama_bangun_pro_web_dan_mobile(spec, bp, state)
        kit_file = sari_siapkan_katalog_pro(spec, web_zip_path, win_exe_path, apk_path, ios_zip_path, promo_video_path, cover_path, square_path, state)
        gumroad_info = laras_publish_dan_lapor_telegram(
            spec, web_zip_path, win_exe_path, apk_path, ios_zip_path, promo_video_path, cover_path, square_path, kit_file, state
        )

        quota["tools_count"] = quota.get("tools_count", 0) + 1
        produced_slugs.append(spec["slug"])

        packages_hist.append({
            "product_name": spec["product_name"],
            "slug": spec["slug"],
            "version": spec["version"],
            "price_usd": spec["price_usd"],
            "price_idr": spec["price_idr"],
            "gumroad_url": gumroad_info.get("url", "") if gumroad_info else "",
            "web_zip": web_zip_path,
            "win_exe_built": bool(win_exe_path),
            "apk_built": bool(apk_path),
            "ios_zip": ios_zip_path,
            "promo_video": promo_video_path,
            "status": "published_new_gumroad_and_itch",
            "created_at": str_wib()
        })
        riwayat["produced_slugs"] = produced_slugs[-100:]
        riwayat["packages"] = packages_hist[-100:]
        simpan_json(HISTORY_FILE, riwayat)

        tambah_log(state, f"SELESAI: '{spec['product_name']}' dipublikasikan sebagai produk baru di Gumroad, Itch.io & Telegram.")
    except Exception as e:
        tambah_log(state, f"Kendala produksi {FACTORY_NAME}: {e}")
        kirim_telegram_pesan(f"⚠️ <b>[{FACTORY_NAME.upper()} — BUILD ISSUE]</b>\nDetail: <code>{e}</code>")

    state["active_work"] = 0
    state["last_updated"] = str_wib()
    simpan_json(STATUS_FILE, state)


if __name__ == "__main__":
    main()
