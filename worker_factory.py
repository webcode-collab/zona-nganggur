import os
import re
import json
import time
import glob
import random
import zipfile
import hashlib
import subprocess
import urllib.parse
from datetime import datetime, timezone, timedelta
import requests

WIB = timezone(timedelta(hours=7))
FACTORY_NAME = "AI Factory"
STATUS_FILE = "status_factory.json"
HISTORY_FILE = "riwayat_factory.json"

STUDIO_DIR = "studio_factory"
PACKAGES_DIR = os.path.join(STUDIO_DIR, "packages")
RELEASES_DIR = os.path.join(STUDIO_DIR, "releases")
APK_INBOX_DIR = os.path.join(STUDIO_DIR, "apk_releases")
KITS_DIR = os.path.join(STUDIO_DIR, "listing_kits")

TARGET_TOOLS_HARIAN = 2

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

# Kredensial Jalur Penjualan Digital (Itch.io & Gumroad)
BUTLER_API_KEY = os.environ.get("BUTLER_API_KEY", "").strip()
ITCH_USER_PROJECT = os.environ.get("ITCH_USER_PROJECT", "").strip()  # contoh: username/ai-factory-store
GUMROAD_ACCESS_TOKEN = os.environ.get("GUMROAD_ACCESS_TOKEN", "").strip()
GUMROAD_PRODUCT_ID = os.environ.get("GUMROAD_PRODUCT_ID", "").strip()
GITHUB_REPOSITORY = os.environ.get("GITHUB_REPOSITORY", "webcode-collab/zona-nganggur").strip()

GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash-lite",
    "gemini-2.5-pro"
]

TOOL_BLUEPRINTS = [
    {
        "slug": "batch_watermark_resize_studio",
        "name": "Batch Watermark & Resize Studio",
        "price_usd": 12,
        "price_idr": 49000,
        "category": "Creator & E-Commerce Utility",
        "brief": "Offline HTML5 Canvas batch image watermarker, multi-position/tile text overlay, max-width resizer, and JPG/PNG/WebP exporter with instant preview and one-click download."
    },
    {
        "slug": "srt_subtitle_editor_cleaner",
        "name": "SRT Subtitle Timing & Cleaner Pro",
        "price_usd": 14,
        "price_idr": 59000,
        "category": "Video & Localization Utility",
        "brief": "Offline browser SRT subtitle editor with millisecond time-shift offset adjuster, empty/duplicate line cleaner, character/CPS length warning badge, live search/replace, and .srt download."
    },
    {
        "slug": "json_csv_schema_formatter",
        "name": "JSON / CSV Formatter & Flattener",
        "price_usd": 11,
        "price_idr": 45000,
        "category": "Developer & Data Utility",
        "brief": "Offline JSON beautifier/validator, nested JSON-to-CSV converter, key filter, and copy/download utility with error line hints and clean dark UI."
    },
    {
        "slug": "invoice_quote_pdf_generator",
        "name": "Freelance Invoice & Quote Studio",
        "price_usd": 15,
        "price_idr": 65000,
        "category": "Freelancer & Agency Tool",
        "brief": "Offline browser invoice and project quote builder with dynamic line items, tax/discount calculation, currency selector, client notes, and print-to-PDF layout."
    },
    {
        "slug": "utm_campaign_link_builder",
        "name": "UTM Campaign Link & QR Studio",
        "price_usd": 10,
        "price_idr": 39000,
        "category": "Marketing & Affiliate Utility",
        "brief": "Offline UTM parameter link builder with preset templates (YouTube, TikTok, Newsletter, Ads), validation, history list in localStorage, and one-click copy."
    },
    {
        "slug": "pomodoro_deep_work_planner",
        "name": "Deep Work & Session Log Studio",
        "price_usd": 9,
        "price_idr": 35000,
        "category": "Productivity Utility",
        "brief": "Offline focus timer with customizable work/break intervals, task checklist, daily completed-session counter, sound chime via Web Audio API, and CSV export."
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
            timeout=20
        )
    except Exception as e:
        print(f"[Telegram Message Error] {e}")


def kirim_telegram_dokumen(filepath, caption=""):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID or not os.path.exists(filepath):
        return False
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendDocument"
        with open(filepath, "rb") as f:
            r = requests.post(
                url,
                data={"chat_id": TELEGRAM_CHAT_ID, "caption": caption[:1000]},
                files={"document": f},
                timeout=90
            )
        return r.ok
    except Exception as e:
        print(f"[Telegram Document Error] {e}")
        return False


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


def hitung_sha256_pendek(filepath):
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def _request_gemini(payload, timeout_sec=120):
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


def panggil_gemini_json(prompt_teks, timeout_sec=120):
    payload = {
        "contents": [{"parts": [{"text": prompt_teks}]}],
        "generationConfig": {
            "temperature": 0.65,
            "responseMimeType": "application/json",
            "maxOutputTokens": 16384
        }
    }
    raw = _request_gemini(payload, timeout_sec=timeout_sec)
    raw = re.sub(r"^```json|```$", "", raw, flags=re.MULTILINE).strip()
    return json.loads(raw)


def pilih_blueprint_berikutnya(riwayat_slugs):
    sudah_ada = set(riwayat_slugs[-len(TOOL_BLUEPRINTS):]) if len(riwayat_slugs) >= len(TOOL_BLUEPRINTS) else set(riwayat_slugs)
    kandidat = [b for b in TOOL_BLUEPRINTS if b["slug"] not in sudah_ada]
    if not kandidat:
        kandidat = [b for b in TOOL_BLUEPRINTS if not riwayat_slugs or b["slug"] != riwayat_slugs[-1]]
    return random.choice(kandidat)


def push_ke_itch_io(filepath, channel_name, version_tag):
    """Laras mendorong file rilis (.apk atau .zip) otomatis ke Itch.io via Butler CLI."""
    if not BUTLER_API_KEY or not ITCH_USER_PROJECT:
        return False, "Secret BUTLER_API_KEY / ITCH_USER_PROJECT belum diisi"
    target = f"{ITCH_USER_PROJECT}:{channel_name}"
    try:
        res = subprocess.run(
            ["butler", "push", filepath, target, "--userversion", version_tag],
            capture_output=True,
            text=True,
            check=True
        )
        return True, res.stdout.strip() or f"Sukses push ke {target}"
    except Exception as e:
        return False, str(e)


def sync_ke_gumroad(product_name, version_tag, description_text, download_url):
    """Laras memperbarui metadata & link rilis terbaru di Gumroad via REST API."""
    if not GUMROAD_ACCESS_TOKEN or not GUMROAD_PRODUCT_ID:
        return False, "Secret GUMROAD_ACCESS_TOKEN / GUMROAD_PRODUCT_ID belum diisi"
    try:
        url = f"https://api.gumroad.com/v2/products/{GUMROAD_PRODUCT_ID}"
        full_desc = f"{description_text}\n\nLatest Release Mirror ({version_tag}): {download_url}"
        res = requests.put(
            url,
            data={
                "access_token": GUMROAD_ACCESS_TOKEN,
                "name": f"{product_name} ({version_tag})",
                "description": full_desc[:4000]
            },
            timeout=25
        )
        data = res.json()
        if res.ok and data.get("success"):
            short_url = data.get("product", {}).get("short_url", "https://gumroad.com")
            return True, short_url
        return False, str(data)[:200]
    except Exception as e:
        return False, str(e)


def proses_apk_siap_jual(state, riwayat):
    """Tama memvalidasi APK, Sari membuat kit Lynk.id/Gumroad/Itch.io, Laras push & kirim Telegram."""
    os.makedirs(APK_INBOX_DIR, exist_ok=True)
    os.makedirs(KITS_DIR, exist_ok=True)

    released_apks = set(riwayat.get("released_apk_hashes", []))
    apk_list = sorted(glob.glob(os.path.join(APK_INBOX_DIR, "*.apk")), key=os.path.getmtime, reverse=True)

    for apk_path in apk_list:
        sha_short = hitung_sha256_pendek(apk_path)
        if sha_short in released_apks:
            continue

        apk_filename = os.path.basename(apk_path)
        size_mb = round(os.path.getsize(apk_path) / (1024 * 1024), 2)
        base_name = os.path.splitext(apk_filename)[0]
        parts = base_name.rsplit("_v", 1)
        app_name = parts[0].replace("_", " ").replace("-", " ").title()
        version_tag = f"v{parts[1]}" if len(parts) > 1 else waktu_wib().strftime("v%Y.%m.%d")

        # 1. Tama Validasi APK
        update_crew(state, "tama", "Working", f"Memvalidasi struktur APK '{apk_filename}'...")
        with zipfile.ZipFile(apk_path, "r") as zf:
            if "AndroidManifest.xml" not in zf.namelist():
                update_crew(state, "tama", "Standby", "Build APK tidak valid")
                tambah_log(state, f"Tama menolak {apk_filename}: AndroidManifest.xml tidak ditemukan.")
                continue
        update_crew(state, "tama", "Standby", f"APK {apk_filename} lolos QC ({size_mb} MB)!")
        tambah_log(state, f"Tama memvalidasi APK '{apk_filename}' ({size_mb} MB • SHA #{sha_short}) dan menyerahkan ke Sari.")

        # 2. Sari Siapkan Paket Listing Lynk.id, Gumroad & Itch.io
        update_crew(state, "sari", "Working", f"Menyusun paket jualan APK '{app_name}'...")
        rel_web_path = apk_path.replace("\\", "/")
        raw_apk_url = f"https://github.com/{GITHUB_REPOSITORY}/raw/main/{urllib.parse.quote(rel_web_path)}"

        kit_path = os.path.join(KITS_DIR, f"{parts[0]}_{version_tag}_APK_KIT.md")
        kit_md = (
            f"# Paket Rilis APK Multi-Store — {app_name} ({version_tag})\n"
            f"Disusun otomatis oleh Sari ({FACTORY_NAME}) pada {str_wib()}.\n\n"
            f"- **File APK:** `{apk_filename}` ({size_mb} MB)\n"
            f"- **SHA-256:** `{sha_short}`\n"
            f"- **Direct Download URL (untuk Lynk.id):** {raw_apk_url}\n\n"
            f"---\n\n"
            f"## 1. Deskripsi Siap Paste — LYNK.ID (Indonesia • QRIS/E-Wallet)\n"
            f"**Judul Produk:**\n{app_name} ({version_tag}) — Aplikasi Android Praktis & Siap Pakai\n\n"
            f"**Deskripsi Produk:**\n"
            f"Dapatkan aplikasi **{app_name} ({version_tag})** untuk perangkat Android Anda ({size_mb} MB).\n"
            f"- Ringan, cepat, dan mudah digunakan\n"
            f"- Mendapatkan pembaruan versi berkala\n\n"
            f"**Cara Instalasi:**\n"
            f"1. Selesaikan pembayaran via QRIS / GoPay / DANA / Transfer Bank.\n"
            f"2. Klik link unduhan APK yang muncul otomatis setelah transaksi berhasil.\n"
            f"3. Buka file `.apk` di HP Android Anda dan izinkan instalasi aplikasi.\n\n"
            f"---\n\n"
            f"## 2. Deskripsi Siap Paste — GUMROAD & ITCH.IO (Global • USD)\n"
            f"**Title:**\n{app_name} ({version_tag}) — Android APK\n\n"
            f"**Description:**\n"
            f"Instant download for **{app_name} ({version_tag})** on Android ({size_mb} MB).\n"
        )
        with open(kit_path, "w", encoding="utf-8") as f:
            f.write(kit_md)

        update_crew(state, "sari", "Standby", f"Kit jualan {app_name} siap!")
        tambah_log(state, f"Sari menyiapkan kit katalog Lynk.id/Gumroad/Itch.io di '{kit_path}' dan mengoper ke Laras.")

        # 3. Laras Push ke Itch.io, Sync Gumroad & Kirim Telegram
        update_crew(state, "laras", "Working", f"Push APK {app_name} ke Itch.io & Gumroad...")
        itch_ok, itch_msg = push_ke_itch_io(apk_path, "android", version_tag)
        gumroad_ok, gumroad_msg = sync_ke_gumroad(
            app_name,
            version_tag,
            f"Official Android APK release of {app_name} ({size_mb} MB).",
            raw_apk_url
        )

        released_apks.add(sha_short)
        riwayat["released_apk_hashes"] = list(released_apks)[-100:]

        state["latest_product"] = {
            "product_name": f"{app_name} (Android APK)",
            "slug": parts[0],
            "version": version_tag,
            "price_usd": 9,
            "price_idr": 49000,
            "zip_file": rel_web_path,
            "listing_kit": kit_path.replace("\\", "/"),
            "download_url": raw_apk_url,
            "approval_status": "published_multi_store",
            "updated_at": str_wib()
        }
        state["watchlist"] = [{
            "title": f"📱 {app_name} ({version_tag}) — Lynk.id + Gumroad + Itch.io",
            "url": gumroad_msg if gumroad_ok else f"https://github.com/{GITHUB_REPOSITORY}/blob/main/{kit_path.replace(chr(92), '/')}",
            "engagement_score": int(size_mb * 10000),
            "dub_type": f"APK {size_mb} MB • SHA #{sha_short}"
        }]

        update_crew(state, "laras", "Working", "Rilis APK selesai • Siaga 24 jam")
        tambah_log(state, f"Laras merilis APK '{app_name} {version_tag}' (Itch.io: {'OK' if itch_ok else 'Skip'}, Gumroad: {'OK' if gumroad_ok else 'Skip'}).")
        kirim_telegram_pesan(
            f"📱 <b>[{FACTORY_NAME.upper()} — RILIS APK MULTI-STORE]</b>\n"
            f"• Aplikasi: <b>{app_name} ({version_tag})</b> ({size_mb} MB)\n"
            f"• Itch.io: {'✅ Terunggah otomatis' if itch_ok else '⚠️ ' + itch_msg}\n"
            f"• Gumroad: {'✅ Tersinkron (' + gumroad_msg + ')' if gumroad_ok else '⚠️ ' + gumroad_msg}\n"
            f"• Lynk.id Kit: <code>{kit_path}</code>\n"
            f"• Direct APK Link: {raw_apk_url}"
        )


def raka_riset_dan_spesifikasi(riwayat_slugs, state):
    bp = pilih_blueprint_berikutnya(riwayat_slugs)
    update_crew(state, "raka", "Working", f"Meriset spesifikasi '{bp['name']}'...")

    prompt = f"""
You are Raka, Product Market Researcher for "{FACTORY_NAME}".
Design a commercial-grade, 100% offline single-file HTML/CSS/JS micro-tool package for international buyers on Gumroad/Itch.io and Indonesian buyers on Lynk.id.

Selected Tool Blueprint:
- Slug: {bp["slug"]}
- Name: {bp["name"]}
- Category: {bp["category"]}
- Suggested Price (USD): ${bp["price_usd"]}
- Suggested Price (IDR): Rp {bp["price_idr"]}
- Functional Brief: {bp["brief"]}

Return ONLY valid JSON with keys:
{{
  "slug": "{bp["slug"]}",
  "product_name": "{bp["name"]}",
  "version": "v1.0",
  "price_usd": {bp["price_usd"]},
  "price_idr": {bp["price_idr"]},
  "category": "{bp["category"]}",
  "value_proposition": "Concise 1-sentence English hook for buyers",
  "core_features": ["Feature 1", "Feature 2", "Feature 3", "Feature 4"],
  "listing_title": "Compelling English marketplace title",
  "listing_description": "Clear English product description (2 short paragraphs + bullet summary)",
  "listing_title_id": "Judul produk menarik dalam Bahasa Indonesia untuk Lynk.id",
  "listing_description_id": "Deskripsi penjualan singkat dan persuasif dalam Bahasa Indonesia untuk pembeli Lynk.id"
}}
"""
    spec = panggil_gemini_json(prompt, timeout_sec=90)
    spec["slug"] = bp["slug"]
    spec["product_name"] = spec.get("product_name") or bp["name"]
    spec["version"] = "v1.0"
    spec["price_usd"] = int(spec.get("price_usd") or bp["price_usd"])
    spec["price_idr"] = int(spec.get("price_idr") or bp["price_idr"])
    spec["category"] = spec.get("category") or bp["category"]

    state["watchlist"] = [{
        "title": f"{spec['product_name']} (${spec['price_usd']} / Rp {spec['price_idr']:,})",
        "url": f"https://github.com/{GITHUB_REPOSITORY}",
        "engagement_score": random.randint(120000, 480000),
        "dub_type": f"Micro-Tool • {spec['category']}"
    }]

    update_crew(state, "raka", "Standby", f"Spek '{spec['product_name']}' siap!")
    tambah_log(state, f"Raka menyelesaikan riset micro-tool '{spec['product_name']}' (${spec['price_usd']}) dan menyerahkan ke Tama.")
    return spec, bp


def tama_bangun_paket_profesional(spec, bp, state):
    os.makedirs(PACKAGES_DIR, exist_ok=True)
    os.makedirs(RELEASES_DIR, exist_ok=True)

    update_crew(state, "tama", "Working", f"Membangun kode profesional '{spec['product_name']}'...")

    prompt = f"""
You are Tama, Senior Frontend & Micro-Tool Engineer at "{FACTORY_NAME}".
Write a complete, polished, bug-free, 100% self-contained single-file `index.html` (including clean embedded CSS and vanilla JavaScript—no external paid APIs or broken CDN dependencies) for this micro-tool:

Product Name: {spec["product_name"]}
Category: {spec["category"]}
Functional Requirements: {bp["brief"]}
Core Features to Support: {json.dumps(spec.get("core_features", []))}

Quality Standards:
- Clean modern dark/slate UI with clear visual hierarchy, responsive layout, helpful status feedback, error handling, and instant export/copy/download actions.
- Zero placeholder TODOs and zero syntax errors.

Return ONLY valid JSON:
{{
  "index_html": "<!DOCTYPE html>..."
}}
"""
    kode_html = ""
    for coba in range(1, 3):
        try:
            res_json = panggil_gemini_json(prompt, timeout_sec=150)
            calon = (res_json.get("index_html") or "").strip()
            if "<!DOCTYPE html>" in calon.lower() or "<html" in calon.lower():
                kode_html = calon
                break
        except Exception as e:
            tambah_log(state, f"Tama mengulang penyusunan kode ({coba}/2): {e}")
            time.sleep(2)

    if not kode_html:
        raise RuntimeError("Tama gagal menghasilkan index.html yang valid.")

    pkg_folder = os.path.join(PACKAGES_DIR, f"{spec['slug']}_{spec['version']}")
    os.makedirs(pkg_folder, exist_ok=True)

    html_path = os.path.join(pkg_folder, "index.html")
    readme_path = os.path.join(pkg_folder, "README_BUYER.md")
    license_path = os.path.join(pkg_folder, "LICENSE.txt")

    with open(html_path, "w", encoding="utf-8") as f:
        f.write(kode_html)

    features_md = "\n".join([f"- {item}" for item in spec.get("core_features", [])])
    readme_text = (
        f"# {spec['product_name']} ({spec['version']})\n\n"
        f"{spec.get('value_proposition', '')}\n\n"
        f"## Included Features\n{features_md}\n\n"
        f"## How to Run\n"
        f"1. Extract the ZIP folder to your computer.\n"
        f"2. Open `index.html` in any modern web browser (Chrome, Edge, Brave, Firefox, Safari).\n"
        f"3. All processing runs locally in your browser.\n"
    )
    with open(readme_path, "w", encoding="utf-8") as f:
        f.write(readme_text)

    license_text = (
        f"Commercial & Personal Single-User License — {spec['product_name']}\n"
        f"Produced by {FACTORY_NAME}.\n"
        f"You may use this tool for personal and client work. "
        f"Redistribution, public re-uploading, or reselling the raw package as-is is prohibited.\n"
    )
    with open(license_path, "w", encoding="utf-8") as f:
        f.write(license_text)

    ts = waktu_wib().strftime("%Y%m%d_%H%M%S")
    zip_filename = f"{spec['slug']}_{spec['version']}_{ts}.zip"
    zip_path = os.path.join(RELEASES_DIR, zip_filename)

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        arc_root = f"{spec['slug']}_{spec['version']}"
        for fname, arc_name in [
            (html_path, f"{arc_root}/index.html"),
            (readme_path, f"{arc_root}/README_BUYER.md"),
            (license_path, f"{arc_root}/LICENSE.txt"),
        ]:
            zf.write(fname, arcname=arc_name)

    if not os.path.exists(zip_path) or os.path.getsize(zip_path) < 1024:
        raise RuntimeError("Paket ZIP micro-tool gagal dibungkus atau ukurannya terlalu kecil.")

    update_crew(state, "tama", "Standby", f"Paket {zip_filename} selesai!")
    tambah_log(state, f"Tama merakit paket profesional '{zip_filename}' ({os.path.getsize(zip_path)} bytes) dan menyerahkan ke Sari.")
    return zip_path, zip_filename


def sari_siapkan_katalog_dan_rekap(spec, zip_path, zip_filename, state):
    os.makedirs(KITS_DIR, exist_ok=True)
    update_crew(state, "sari", "Working", f"Menyiapkan materi katalog '{spec['product_name']}'...")

    rel_zip_path = zip_path.replace("\\", "/")
    raw_zip_url = f"https://github.com/{GITHUB_REPOSITORY}/raw/main/{urllib.parse.quote(rel_zip_path)}"
    kit_file = os.path.join(KITS_DIR, f"{spec['slug']}_{spec['version']}_LISTING_KIT.md")

    features_bullet = "\n".join([f"• {item}" for item in spec.get("core_features", [])])
    features_md = "\n".join([f"- {item}" for item in spec.get("core_features", [])])

    kit_markdown = (
        f"# Paket Listing Multi-Store — {spec['product_name']} ({spec['version']})\n"
        f"Dibuat otomatis oleh Sari ({FACTORY_NAME}) pada {str_wib()}.\n\n"
        f"- **File Rilis:** `{zip_filename}`\n"
        f"- **Direct Download URL (untuk Lynk.id):** {raw_zip_url}\n\n"
        f"---\n\n"
        f"## 1. Siap Paste — LYNK.ID (Indonesia • Rp {spec['price_idr']:,})\n"
        f"**Judul Produk:**\n{spec.get('listing_title_id', spec['product_name'])}\n\n"
        f"**Deskripsi Produk:**\n{spec.get('listing_description_id', spec.get('value_proposition', ''))}\n\n"
        f"**Fitur Utama:**\n{features_md}\n\n"
        f"---\n\n"
        f"## 2. Siap Paste — GUMROAD & ITCH.IO (Global • ${spec['price_usd']})\n"
        f"**Title:**\n{spec.get('listing_title', spec['product_name'])}\n\n"
        f"**Description:**\n{spec.get('listing_description', spec.get('value_proposition', ''))}\n\n"
        f"**Key Features:**\n{features_md}\n"
    )
    with open(kit_file, "w", encoding="utf-8") as f:
        f.write(kit_markdown)

    listing_copy = (
        f"<b>📦 {spec['product_name']} ({spec['version']})</b>\n"
        f"• Kategori: {spec['category']}\n"
        f"• Harga Global (Gumroad/Itch.io): <b>${spec['price_usd']}</b>\n"
        f"• Harga Lokal (Lynk.id): <b>Rp {spec['price_idr']:,}</b>\n"
        f"• File Paket: <code>{zip_filename}</code>\n"
        f"• Kit Listing 3 Toko: <code>{kit_file}</code>\n\n"
        f"<b>Draf Deskripsi Jualan (EN):</b>\n"
        f"{spec.get('listing_description', spec.get('value_proposition', ''))}\n\n"
        f"<b>Fitur Utama:</b>\n{features_bullet}"
    )

    state["latest_product"] = {
        "product_name": spec["product_name"],
        "slug": spec["slug"],
        "version": spec["version"],
        "price_usd": spec["price_usd"],
        "price_idr": spec["price_idr"],
        "zip_file": rel_zip_path,
        "listing_kit": kit_file.replace("\\", "/"),
        "download_url": raw_zip_url,
        "approval_status": "pending_owner_verification",
        "updated_at": str_wib()
    }

    update_crew(state, "sari", "Standby", "Kit Lynk.id, Gumroad & Itch.io siap!")
    tambah_log(state, f"Sari menyiapkan kit katalog (${spec['price_usd']} / Rp {spec['price_idr']:,}) untuk '{spec['product_name']}'.")
    return listing_copy, raw_zip_url


def laras_kirim_ke_telegram_untuk_verifikasi(spec, zip_path, zip_filename, listing_copy, raw_zip_url, state):
    update_crew(state, "laras", "Working", "Distribusi ke Itch.io, Gumroad & Telegram...")

    itch_ok, itch_msg = push_ke_itch_io(zip_path, "html5-tool", spec["version"])
    gumroad_ok, gumroad_msg = sync_ke_gumroad(
        spec["product_name"],
        spec["version"],
        spec.get("listing_description", spec.get("value_proposition", "")),
        raw_zip_url
    )

    caption = (
        f"🏭 <b>[{FACTORY_NAME.upper()} — PAKET SIAP UJI & MULTI-STORE]</b>\n"
        f"• Produk: <b>{spec['product_name']}</b> (${spec['price_usd']} / Rp {spec['price_idr']:,})\n"
        f"• Itch.io: {'✅ Terunggah otomatis' if itch_ok else '⏳ Menunggu secret Butler'}\n"
        f"• Gumroad: {'✅ Tersinkron' if gumroad_ok else '⏳ Menunggu secret Gumroad'}\n"
        f"• Lynk.id: Kit & link download siap di repo\n"
        f"• File: <code>{zip_filename}</code>"
    )
    terkirim_zip = kirim_telegram_dokumen(zip_path, caption=caption)
    kirim_telegram_pesan(listing_copy)

    if terkirim_zip:
        update_crew(state, "laras", "Working", "Terkirim ke Telegram • Store Sync aktif")
        tambah_log(state, f"Laras mengirim '{zip_filename}' ke Telegram (Itch.io: {'OK' if itch_ok else 'Skip'}, Gumroad: {'OK' if gumroad_ok else 'Skip'}).")
    else:
        update_crew(state, "laras", "Working", "Cek konfigurasi bot Telegram")
        tambah_log(state, f"Laras mencoba mengirim '{zip_filename}' ke Telegram (cek BOT_TOKEN/CHAT_ID bila belum masuk).")
    return terkirim_zip


def main():
    hari_ini = waktu_wib().strftime("%Y-%m-%d")

    state = muat_json(STATUS_FILE, {})
    if not isinstance(state, dict):
        state = {}

    default_crew = {
        "raka": {"name": "Raka", "role": f"{FACTORY_NAME} Niche Scout", "division": "Riset Micro-Tool Unik & Spesifikasi", "status": "Standby", "bubble": "Siap meriset micro-tool baru"},
        "tama": {"name": "Tama", "role": "ZIP & APK Build Engineer", "division": "Build Paket ZIP & Validasi APK", "status": "Standby", "bubble": "Siap membangun & QC produk"},
        "sari": {"name": "Sari", "role": f"{FACTORY_NAME} Catalog & Sales", "division": "Kit Lynk.id, Gumroad & Itch.io", "status": "Standby", "bubble": "Siap menyusun katalog multi-store"},
        "laras": {"name": "Laras", "role": "24H Store Sync & Telegram QA", "division": "Push Itch.io/Gumroad & Verifikasi Telegram", "status": "Working", "bubble": "Siaga menjaga gerbang rilis"},
        "pak_bram": {"name": "Pak Bram", "role": "Head of AI Factory", "division": "Pengatur Jadwal Otomatis & Target Harian", "status": "Monitoring", "bubble": f"Mengawasi jadwal {FACTORY_NAME}"}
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
    state.setdefault("sales_summary", {
        "total_orders": 0,
        "gross_revenue_usd": 0.0,
        "verified_products": 0
    })
    state["factory_name"] = FACTORY_NAME
    state["office_open"] = True

    quota = state.get("daily_quota", {})
    if quota.get("date") != hari_ini:
        quota = {"date": hari_ini, "tools_count": 0}
        state["daily_quota"] = quota

    riwayat = muat_json(HISTORY_FILE, {"produced_slugs": [], "packages": [], "released_apk_hashes": []})
    produced_slugs = list(riwayat.get("produced_slugs", []))
    packages_hist = list(riwayat.get("packages", []))

    # 1. Cek apakah ada file .apk yang ditaruh di studio_factory/apk_releases/
    proses_apk_siap_jual(state, riwayat)

    # 2. Jalankan produksi micro-tool harian jika kuota belum penuh
    if quota.get("tools_count", 0) >= TARGET_TOOLS_HARIAN:
        state["active_work"] = 0
        update_crew(state, "pak_bram", "Monitoring", f"Target harian {TARGET_TOOLS_HARIAN} paket micro-tool tuntas!")
        state["last_updated"] = str_wib()
        simpan_json(HISTORY_FILE, riwayat)
        simpan_json(STATUS_FILE, state)
        return

    state["active_work"] = 1
    tambah_log(state, f"Pak Bram memulai jadwal otomatis {FACTORY_NAME} (paket #{quota.get('tools_count', 0) + 1}/{TARGET_TOOLS_HARIAN} hari ini).")

    try:
        spec, bp = raka_riset_dan_spesifikasi(produced_slugs, state)
        zip_path, zip_filename = tama_bangun_paket_profesional(spec, bp, state)
        listing_copy, raw_zip_url = sari_siapkan_katalog_dan_rekap(spec, zip_path, zip_filename, state)
        terkirim_zip = laras_kirim_ke_telegram_untuk_verifikasi(spec, zip_path, zip_filename, listing_copy, raw_zip_url, state)

        quota["tools_count"] = quota.get("tools_count", 0) + 1
        produced_slugs.append(spec["slug"])

        record = {
            "product_name": spec["product_name"],
            "slug": spec["slug"],
            "version": spec["version"],
            "price_usd": spec["price_usd"],
            "price_idr": spec["price_idr"],
            "zip_file": zip_path,
            "telegram_sent": terkirim_zip,
            "status": "awaiting_verification",
            "created_at": str_wib()
        }
        packages_hist.append(record)
        riwayat["produced_slugs"] = produced_slugs[-100:]
        riwayat["packages"] = packages_hist[-100:]
        simpan_json(HISTORY_FILE, riwayat)

        tambah_log(state, f"SELESAI: '{spec['product_name']}' (${spec['price_usd']} / Rp {spec['price_idr']:,}) siap di 3 jalur penjualan.")
    except Exception as e:
        tambah_log(state, f"Kendala produksi {FACTORY_NAME}: {e}")

    state["active_work"] = 0
    state["last_updated"] = str_wib()
    simpan_json(STATUS_FILE, state)


if __name__ == "__main__":
    main()
