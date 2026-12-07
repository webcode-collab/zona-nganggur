import os
import re
import json
import time
import glob
import shutil
import random
import zipfile
import hashlib
import subprocess
import urllib.parse
from datetime import datetime, timezone, timedelta
import requests
from PIL import Image, ImageDraw, ImageFont

WIB = timezone(timedelta(hours=7))
FACTORY_NAME = "AI Factory Pro"
STATUS_FILE = "status_factory.json"
HISTORY_FILE = "riwayat_factory.json"

STUDIO_DIR = "studio_factory"
PACKAGES_DIR = os.path.join(STUDIO_DIR, "packages")
RELEASES_DIR = os.path.join(STUDIO_DIR, "releases")
APK_BUILDS_DIR = os.path.join(STUDIO_DIR, "apk_builds")
IOS_BUILDS_DIR = os.path.join(STUDIO_DIR, "ios_builds")
KITS_DIR = os.path.join(STUDIO_DIR, "listing_kits")
THUMBS_DIR = os.path.join(STUDIO_DIR, "thumbnails")

TARGET_PRODUK_HARIAN = 2

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
GITHUB_REPOSITORY = os.environ.get("GITHUB_REPOSITORY", "webcode-collab/zona-nganggur").strip()

BUTLER_API_KEY = os.environ.get("BUTLER_API_KEY", "").strip()
ITCH_USER_PROJECT = os.environ.get("ITCH_USER_PROJECT", "").strip()
GUMROAD_ACCESS_TOKEN = os.environ.get("GUMROAD_ACCESS_TOKEN", "").strip()
GUMROAD_PRODUCT_ID = os.environ.get("GUMROAD_PRODUCT_ID", "").strip()

GEMINI_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-pro",
    "gemini-3.5-flash-lite"
]

PRO_APP_BLUEPRINTS = [
    {
        "slug": "studio_watermark_pro_suite",
        "name": "Batch Watermark & E-Commerce Image Studio Pro",
        "platform_target": "PRO_WEB_AND_ANDROID",
        "package_id": "com.aifactory.watermarkpro",
        "price_usd": 19,
        "price_idr": 79000,
        "category": "Creator & Marketplace Suite",
        "accent_rgb": (14, 165, 233),
        "badge_code": "PRO // IMG",
        "brief": (
            "Enterprise-grade offline batch image processor with multi-file drag-and-drop queue, "
            "tiled & anchored diagonal watermarks, custom opacity/rotation/font controls, marketplace preset resizer "
            "(1080x1080, 1280x720, 1080x1920), live before/after canvas zoom preview, preset saving in localStorage, "
            "and single or batch download."
        )
    },
    {
        "slug": "srt_localization_workbench_pro",
        "name": "SRT Localization & Subtitle Timing Workbench Pro",
        "platform_target": "PRO_WEB_AND_ANDROID",
        "package_id": "com.aifactory.srtworkbench",
        "price_usd": 22,
        "price_idr": 89000,
        "category": "Video & Localization Suite",
        "accent_rgb": (16, 185, 129),
        "badge_code": "PRO // SRT",
        "brief": (
            "Professional subtitle studio with dual-column source/translation editor, millisecond global/selection time-shift, "
            "reading-speed (CPS) and line-length validator with color alerts, regex find-and-replace, auto-merge short cues, "
            "session auto-save in localStorage, and clean .SRT / .VTT export."
        )
    },
    {
        "slug": "freelance_erp_invoice_pro",
        "name": "Freelance ERP, Client & Invoice PDF Pro",
        "platform_target": "PRO_WEB_AND_ANDROID",
        "package_id": "com.aifactory.freelanceerp",
        "price_usd": 24,
        "price_idr": 99000,
        "category": "Business & Finance App",
        "accent_rgb": (245, 158, 11),
        "badge_code": "PRO // ERP",
        "brief": (
            "Complete offline client CRM, project tracker, and multi-currency invoice/quote generator with saved client directory, "
            "tax/discount/deposit calculator, payment status dashboard, CSV ledger export, and crisp print-ready PDF invoice layout."
        )
    },
    {
        "slug": "affiliate_analytics_utm_pro",
        "name": "Affiliate Link Vault, QR & Campaign Tracker Pro",
        "platform_target": "PRO_WEB_AND_ANDROID",
        "package_id": "com.aifactory.affiliatevault",
        "price_usd": 18,
        "price_idr": 75000,
        "category": "Affiliate & Growth App",
        "accent_rgb": (236, 72, 153),
        "badge_code": "PRO // AFF",
        "brief": (
            "Offline affiliate link manager & UTM campaign studio with folder tagging (Shopee, TikTok, YouTube, Gumroad), "
            "commission rate & ROI profit calculator, built-in HTML5 QR matrix generator (PNG export), JSON backup/restore, "
            "and instant search."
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
    """Cadangan jika file APK/ZIP > 48 MB: unggah ke GitHub Releases dan kembalikan link unduhan."""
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
        json={"tag_name": tag_name, "name": release_title, "body": body_text, "prerelease": True},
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
    """Membuat Cover 1280x720, Square Thumbnail 600x600, dan App Icon 512x512 (untuk Android & iOS)."""
    os.makedirs(THUMBS_DIR, exist_ok=True)
    cover_path = os.path.join(THUMBS_DIR, f"{slug}_{version_tag}_cover.png")
    square_path = os.path.join(THUMBS_DIR, f"{slug}_{version_tag}_thumb_square.png")
    icon_512_path = os.path.join(THUMBS_DIR, f"{slug}_{version_tag}_icon512.png")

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

    draw.rounded_rectangle([W - 430, 102, W - 102, 154], radius=12, fill=(r_acc, g_acc, b_acc))
    draw.text((W - 408, 114), f"{version_tag.upper()} • WEB + APK + iOS", font=_muat_font(22, True), fill=(10, 15, 28))

    font_title = _muat_font(58, True)
    y_text = 198
    for baris in _bungkus_teks(draw, product_name, font_title, 760)[:3]:
        draw.text((110, y_text), baris, font=font_title, fill=(248, 250, 252))
        y_text += 74

    draw.text((110, y_text + 22), "Multi-Platform Suite: Pro Web PWA • Android APK • iOS Xcode Project", font=_muat_font(26, False), fill=(148, 163, 184))

    bx1, by1, bx2, by2 = 910, 215, 1175, 485
    draw.rounded_rectangle([bx1, by1, bx2, by2], radius=24, fill=(20, 30, 52), outline=(r_acc, g_acc, b_acc), width=3)
    draw.text((bx1 + 30, by1 + 68), badge_code, font=_muat_font(42, True), fill=(r_acc, g_acc, b_acc))
    draw.text((bx1 + 30, by1 + 142), "WEB + APK + iOS", font=_muat_font(22, True), fill=(226, 232, 240))
    draw.text((bx1 + 30, by1 + 184), f"PRO EDITION ${price_usd}", font=_muat_font(22, True), fill=(148, 163, 184))

    draw.line([(110, H - 130), (W - 102, H - 130)], fill=(30, 41, 59), width=2)
    draw.text((110, H - 105), "AI FACTORY PRO  •  ENTERPRISE WEB & MOBILE STUDIO", font=_muat_font(23, True), fill=(100, 116, 139))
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
    sdraw.text((74, S - 103), "WEB PWA • ANDROID APK • iOS", font=_muat_font(22, True), fill=(148, 163, 184))
    sq.save(square_path, "PNG", optimize=True)

    # 3. Launcher Icon 512x512 (untuk Android res/mipmap & iOS AppIcon)
    ic = Image.new("RGBA", (512, 512), (15, 23, 42, 255))
    idraw = ImageDraw.Draw(ic)
    idraw.rounded_rectangle([20, 20, 492, 492], radius=96, fill=(20, 32, 56, 255), outline=(r_acc, g_acc, b_acc, 255), width=12)
    idraw.text((72, 185), badge_code.split("//")[0].strip(), font=_muat_font(96, True), fill=(r_acc, g_acc, b_acc, 255))
    idraw.text((76, 305), "PRO APP", font=_muat_font(48, True), fill=(248, 250, 252, 255))
    ic.save(icon_512_path, "PNG")

    return cover_path, square_path, icon_512_path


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


def panggil_gemini_json(prompt_teks, timeout_sec=180):
    payload = {
        "contents": [{"parts": [{"text": prompt_teks}]}],
        "generationConfig": {
            "temperature": 0.45,
            "responseMimeType": "application/json",
            "maxOutputTokens": 32768
        }
    }
    raw = _request_gemini(payload, timeout_sec=timeout_sec)
    raw = re.sub(r"^```json|```$", "", raw, flags=re.MULTILINE).strip()
    return json.loads(raw)


def validasi_kualitas_kode_pro(index_html, styles_css, app_js):
    """Quality Gate Ketat: memastikan aplikasi bukan template kosong/murahan."""
    if len(index_html) < 2500:
        raise RuntimeError(f"Quality Gate gagal: index.html terlalu tipis ({len(index_html)} karakter).")
    if len(styles_css) < 1200:
        raise RuntimeError(f"Quality Gate gagal: styles.css kurang lengkap ({len(styles_css)} karakter).")
    if len(app_js) < 3500:
        raise RuntimeError(f"Quality Gate gagal: app.js logika terlalu dangkal ({len(app_js)} karakter).")
    terlarang = ["TODO:", "placeholder implementation", "coming soon", "lorem ipsum"]
    gabungan = (index_html + app_js).lower()
    for kata in terlarang:
        if kata in gabungan:
            raise RuntimeError(f"Quality Gate gagal: ditemukan teks belum selesai ('{kata}').")
    if "addeventlistener" not in gabungan and "onclick" not in gabungan:
        raise RuntimeError("Quality Gate gagal: tidak ditemukan event handler interaktif di app.js.")


def bangun_android_apk_native(slug, app_name, package_id, version_tag, web_assets_dir, icon_512_path, state):
    """Merakit proyek Android Gradle + WebView Hybrid berfitur penuh lalu mengompilasinya menjadi file .apk."""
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

    # Salin seluruh modul web ke assets/www/
    for fname in ["index.html", "styles.css", "app.js", "manifest.json"]:
        src_f = os.path.join(web_assets_dir, fname)
        if os.path.exists(src_f):
            shutil.copy2(src_f, os.path.join(assets_dir, fname))

    shutil.copy2(icon_512_path, os.path.join(mipmap_dir, "ic_launcher.png"))

    # settings.gradle & build.gradle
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

    # MainActivity.java lengkap dengan WebViewAssetLoader, File Chooser & Download Handler
    main_activity_java = f"""package {package_id};

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.util.Base64;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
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
                    String base64Data = url.substring(url.indexOf(",") + 1);
                    byte[] decoded = Base64.decode(base64Data, Base64.DEFAULT);
                    File outFile = new File(getExternalFilesDir(null), "export_" + System.currentTimeMillis() + ".bin");
                    try (FileOutputStream fos = new FileOutputStream(outFile)) {{
                        fos.write(decoded);
                    }}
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

    # Unduh Gradle Wrapper atau gunakan gradle sistem untuk build APK
    gradle_cmd = shutil.which("gradle")
    if not gradle_cmd:
        g_zip = "/tmp/gradle-8.5-bin.zip"
        if not os.path.exists("/tmp/gradle-8.5/bin/gradle"):
            subprocess.run(["curl", "-sL", "-o", g_zip, "https://services.gradle.org/distributions/gradle-8.5-bin.zip"], check=True)
            subprocess.run(["unzip", "-q", g_zip, "-d", "/tmp/"], check=True)
        gradle_cmd = "/tmp/gradle-8.5/bin/gradle"

    tambah_log(state, f"Tama sedang mengompilasi Android APK native untuk '{app_name}' via Gradle...")
    res = subprocess.run(
        [gradle_cmd, "assembleRelease", "--no-daemon", "--stacktrace"],
        cwd=proj_dir,
        capture_output=True,
        text=True,
        timeout=420
    )
    if res.returncode != 0:
        raise RuntimeError(f"Gradle APK build gagal: {res.stderr[-400:]}")

    built_apk = os.path.join(proj_dir, "app", "build", "outputs", "apk", "release", "app-release.apk")
    if not os.path.exists(built_apk):
        built_apk = os.path.join(proj_dir, "app", "build", "outputs", "apk", "release", "app-release-unsigned.apk")

    if not os.path.exists(built_apk):
        raise RuntimeError("File output APK tidak ditemukan setelah Gradle selesai.")

    final_apk_name = f"{slug}_{version_tag}.apk"
    final_apk_path = os.path.join(APK_BUILDS_DIR, final_apk_name)
    shutil.copy2(built_apk, final_apk_path)
    return final_apk_path


def bangun_paket_ios_swift(slug, app_name, package_id, version_tag, web_assets_dir, icon_512_path):
    """Menyusun paket proyek iOS SwiftUI + WKWebView siap build di Xcode / Codemagic."""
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

    with open(os.path.join(ios_tmp, "BUILD_IOS_GUIDE.md"), "w", encoding="utf-8") as f:
        f.write(
            f"# Panduan Build iOS (.IPA) — {app_name} ({version_tag})\n\n"
            f"1. Buka folder ini di **Xcode (macOS)** atau unggah ke **Codemagic CI/CD**.\n"
            f"2. Gunakan Bundle Identifier: `{package_id}`.\n"
            f"3. Seluruh aset web pro (`index.html`, `styles.css`, `app.js`) dan ikon 512x512 sudah terpasang di `Sources/App/Resources/`.\n"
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
    update_crew(state, "raka", "Working", f"Merancang arsitektur Pro App '{bp['name']}'...")

    prompt = f"""
You are Raka, Principal Product Architect for "{FACTORY_NAME}".
Design an enterprise-grade, deeply functional software suite (Web PWA + Android APK + iOS Project).

Blueprint:
- Slug: {bp["slug"]}
- Name: {bp["name"]}
- Category: {bp["category"]}
- Price USD: ${bp["price_usd"]} | Price IDR: Rp {bp["price_idr"]}
- Core Brief: {bp["brief"]}

Return ONLY valid JSON:
{{
  "slug": "{bp["slug"]}",
  "product_name": "{bp["name"]}",
  "version": "v1.0",
  "price_usd": {bp["price_usd"]},
  "price_idr": {bp["price_idr"]},
  "category": "{bp["category"]}",
  "value_proposition": "Strong 1-sentence commercial value proposition",
  "core_features": ["Feature 1", "Feature 2", "Feature 3", "Feature 4", "Feature 5", "Feature 6"],
  "listing_title": "Professional English store title",
  "listing_description": "Detailed English commercial description highlighting multi-platform & offline power",
  "listing_title_id": "Judul profesional Bahasa Indonesia untuk Lynk.id",
  "listing_description_id": "Deskripsi penjualan profesional Bahasa Indonesia untuk Lynk.id"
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
        "title": f"🚀 {spec['product_name']} (Web + Android APK + iOS)",
        "url": f"https://github.com/{GITHUB_REPOSITORY}",
        "engagement_score": random.randint(250000, 750000),
        "dub_type": f"Pro Suite • ${spec['price_usd']} / Rp {spec['price_idr']:,}"
    }]

    update_crew(state, "raka", "Standby", f"Blueprint Pro '{spec['product_name']}' siap!")
    tambah_log(state, f"Raka merampungkan arsitektur aplikasi pro '{spec['product_name']}' dan menyerahkan ke Tama.")
    return spec, bp


def tama_bangun_pro_web_dan_mobile(spec, bp, state):
    os.makedirs(PACKAGES_DIR, exist_ok=True)
    os.makedirs(RELEASES_DIR, exist_ok=True)

    update_crew(state, "tama", "Working", f"Coding multi-modul Pro Web + Android APK '{spec['product_name']}'...")

    prompt = f"""
You are Tama, Lead Full-Stack & Mobile Engineer at "{FACTORY_NAME}".
Build a genuinely complex, complete, bug-free, commercial-grade multi-file web application (`index.html`, `styles.css`, `app.js`) that runs both in desktop browsers AND inside Android/iOS WebView wrappers.

Product Name: {spec["product_name"]}
Category: {spec["category"]}
Detailed Engineering Requirements: {bp["brief"]}
Required Features: {json.dumps(spec.get("core_features", []))}

Strict Engineering Rules:
1. Split cleanly into 3 files:
  - `index.html`: Semantic layout linking `<link rel="stylesheet" href="styles.css">` and `<script src="app.js" defer></script>`, plus `<link rel="manifest" href="manifest.json">`. Include a professional sidebar/topbar, workspace panels, live metrics, modal/toast feedback, and mobile-responsive layout.
  - `styles.css`: Complete custom dark/slate design system using CSS variables, grid/flexbox layouts, custom scrollbars, responsive breakpoints for mobile Android/iOS screens, and print styles.
  - `app.js`: Deep, real-world working business logic (minimum 150+ lines of clean JavaScript) with state management, localStorage persistence, sample demo data loader button, real calculations/canvas/parsers, keyboard shortcuts, and real file export/download.
2. Zero external paid APIs, zero broken CDN links, zero TODO placeholders.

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
            res = panggil_gemini_json(prompt, timeout_sec=210)
            index_html = (res.get("index_html") or "").strip()
            styles_css = (res.get("styles_css") or "").strip()
            app_js = (res.get("app_js") or "").strip()
            validasi_kualitas_kode_pro(index_html, styles_css, app_js)
            break
        except Exception as e:
            tambah_log(state, f"Tama memperdalam kualitas kode (percobaan {coba}/3): {e}")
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
        "start_url": "./index.html",
        "display": "standalone",
        "background_color": "#0f172a",
        "theme_color": "#0ea5e9",
        "icons": [{"src": "icon_512.png", "sizes": "512x512", "type": "image/png"}]
    }
    with open(os.path.join(pkg_folder, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)

    cover_path, square_path, icon_512_path = tama_buat_aset_visual(
        spec["slug"], spec["product_name"], spec["category"], spec["version"],
        spec["price_usd"], accent_rgb=bp.get("accent_rgb", (14, 165, 233)), badge_code=bp.get("badge_code", "PRO // APP")
    )
    shutil.copy2(icon_512_path, os.path.join(pkg_folder, "icon_512.png"))

    # Kompilasi Android APK Native (.apk)
    apk_path = None
    try:
        apk_path = bangun_android_apk_native(
            spec["slug"], spec["product_name"], bp["package_id"], spec["version"], pkg_folder, icon_512_path, state
        )
        tambah_log(state, f"Tama sukses mengompilasi Android APK: {os.path.basename(apk_path)}.")
    except Exception as e:
        tambah_log(state, f"Catatan build Android APK: {e}")

    # Bangun Paket iOS Swift/Xcode Project (.zip)
    ios_zip_path = bangun_paket_ios_swift(
        spec["slug"], spec["product_name"], bp["package_id"], spec["version"], pkg_folder, icon_512_path
    )
    tambah_log(state, f"Tama selesai merakit paket proyek iOS Swift/Xcode: {os.path.basename(ios_zip_path)}.")

    # Bungkus Paket Pro Web Suite (.zip)
    ts = waktu_wib().strftime("%Y%m%d_%H%M%S")
    web_zip_name = f"{spec['slug']}_{spec['version']}_PRO_WEB_{ts}.zip"
    web_zip_path = os.path.join(RELEASES_DIR, web_zip_name)
    with zipfile.ZipFile(web_zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        root_arc = f"{spec['slug']}_{spec['version']}"
        for fn in ["index.html", "styles.css", "app.js", "manifest.json", "icon_512.png"]:
            zf.write(os.path.join(pkg_folder, fn), arcname=f"{root_arc}/{fn}")
        zf.write(cover_path, arcname=f"{root_arc}/cover_1280x720.png")
        zf.write(square_path, arcname=f"{root_arc}/thumbnail_600x600.png")

    update_crew(state, "tama", "Standby", "Pro Web + Android APK + iOS siap QC!")
    return web_zip_path, apk_path, ios_zip_path, cover_path, square_path


def sari_siapkan_katalog_pro(spec, web_zip_path, apk_path, ios_zip_path, cover_path, square_path, state):
    os.makedirs(KITS_DIR, exist_ok=True)
    update_crew(state, "sari", "Working", f"Menyusun kit penjualan Pro '{spec['product_name']}'...")

    rel_web_zip = web_zip_path.replace("\\", "/")
    rel_square = square_path.replace("\\", "/")
    rel_cover = cover_path.replace("\\", "/")

    raw_web_url = f"https://github.com/{GITHUB_REPOSITORY}/raw/main/{urllib.parse.quote(rel_web_zip)}"
    raw_square_url = f"https://github.com/{GITHUB_REPOSITORY}/raw/main/{urllib.parse.quote(rel_square)}"
    raw_cover_url = f"https://github.com/{GITHUB_REPOSITORY}/raw/main/{urllib.parse.quote(rel_cover)}"

    kit_file = os.path.join(KITS_DIR, f"{spec['slug']}_{spec['version']}_PRO_LISTING_KIT.md")
    features_md = "\n".join([f"- {item}" for item in spec.get("core_features", [])])

    apk_info = f"`{os.path.basename(apk_path)}` (Dikirim ke Telegram untuk QA Owner)" if apk_path else "Belum terkompilasi"
    ios_info = f"`{os.path.basename(ios_zip_path)}` (Dikirim ke Telegram untuk QA Owner)"

    with open(kit_file, "w", encoding="utf-8") as f:
        f.write(
            f"# Paket Komersial Multi-Platform — {spec['product_name']} ({spec['version']})\n"
            f"Disusun oleh Sari ({FACTORY_NAME}) pada {str_wib()}.\n\n"
            f"- **Pro Web Suite ZIP:** `{os.path.basename(web_zip_path)}`\n"
            f"- **Android APK Build:** {apk_info}\n"
            f"- **iOS Xcode Project:** {ios_info}\n"
            f"- **Cover 1280x720:** {raw_cover_url}\n"
            f"- **Thumbnail Square 600x600:** {raw_square_url}\n\n"
            f"---\n\n"
            f"## 1. Copywriting Siap Paste — LYNK.ID (Indonesia • Rp {spec['price_idr']:,})\n"
            f"**Judul:** {spec.get('listing_title_id', spec['product_name'])}\n\n"
            f"**Deskripsi:**\n{spec.get('listing_description_id', '')}\n\n"
            f"**Fitur Utama:**\n{features_md}\n\n"
            f"---\n\n"
            f"## 2. Copywriting Siap Paste — GUMROAD & ITCH.IO (Global • ${spec['price_usd']})\n"
            f"**Title:** {spec.get('listing_title', spec['product_name'])}\n\n"
            f"**Description:**\n{spec.get('listing_description', '')}\n\n"
            f"**Key Features:**\n{features_md}\n"
        )

    state["latest_product"] = {
        "product_name": f"{spec['product_name']} (Web + Android + iOS)",
        "slug": spec["slug"],
        "version": spec["version"],
        "price_usd": spec["price_usd"],
        "price_idr": spec["price_idr"],
        "zip_file": rel_web_zip,
        "cover_image": rel_cover,
        "thumbnail_square": rel_square,
        "listing_kit": kit_file.replace("\\", "/"),
        "download_url": raw_web_url,
        "approval_status": "awaiting_owner_mobile_qa",
        "updated_at": str_wib()
    }

    update_crew(state, "sari", "Standby", "Kit komersial siap, menunggu QA Mobile!")
    tambah_log(state, f"Sari menyelesaikan kit komersial '${spec['price_usd']} / Rp {spec['price_idr']:,}' untuk '{spec['product_name']}'.")
    return kit_file, raw_web_url, raw_square_url


def laras_kirim_mobile_ke_telegram_dulu(spec, web_zip_path, apk_path, ios_zip_path, square_path, kit_file, state):
    """Khusus Android APK & iOS Project: dikirimkan ke Telegram Owner terlebih dahulu untuk pengecekan langsung!"""
    update_crew(state, "laras", "Working", "Mengirim Android APK, iOS & Web Suite ke Telegram untuk QA...")

    kirim_telegram_foto(
        square_path,
        caption=(
            f"🏭 <b>[{FACTORY_NAME.upper()} — HASIL PRODUKSI BARU]</b>\n"
            f"• Aplikasi: <b>{spec['product_name']} ({spec['version']})</b>\n"
            f"• Kategori: {spec['category']}\n"
            f"• Target Harga: <b>${spec['price_usd']}</b> / <b>Rp {spec['price_idr']:,}</b>\n"
            f"• Status: <b>Menunggu Pengecekan Anda di HP</b>"
        )
    )

    large_files_to_release = []

    # 1. Kirim Android APK langsung ke Telegram (atau fallback GitHub Release jika > 48 MB)
    if apk_path and os.path.exists(apk_path):
        apk_mb = round(os.path.getsize(apk_path) / (1024 * 1024), 2)
        sent_apk = kirim_telegram_dokumen(
            apk_path,
            caption=f"🤖 <b>ANDROID APK SIAP TES ({apk_mb} MB)</b>\nSilakan instal & cek langsung di HP Android Anda sebelum dipublikasikan ke toko."
        )
        if not sent_apk:
            large_files_to_release.append(apk_path)

    # 2. Kirim Paket Proyek iOS Swift/Xcode ke Telegram
    if ios_zip_path and os.path.exists(ios_zip_path):
        ios_mb = round(os.path.getsize(ios_zip_path) / (1024 * 1024), 2)
        sent_ios = kirim_telegram_dokumen(
            ios_zip_path,
            caption=f"🍎 <b>PAKET iOS SWIFT/XCODE ({ios_mb} MB)</b>\nStruktur SwiftUI + WKWebView + Asset siap kompilasi IPA."
        )
        if not sent_ios:
            large_files_to_release.append(ios_zip_path)

    # 3. Kirim Paket Pro Web Suite
    if web_zip_path and os.path.exists(web_zip_path):
        web_mb = round(os.path.getsize(web_zip_path) / (1024 * 1024), 2)
        sent_web = kirim_telegram_dokumen(
            web_zip_path,
            caption=f"🌐 <b>PRO WEB SUITE MULTI-MODUL ({web_mb} MB)</b>\nBerisi index.html + styles.css + app.js + manifest.json."
        )
        if not sent_web:
            large_files_to_release.append(web_zip_path)

    # Jika ada file besar (>48 MB), unggah ke GitHub Releases dan kirim link unduhannya ke Telegram
    if large_files_to_release:
        tag = f"qa-{spec['slug']}-{waktu_wib().strftime('%Y%m%d%H%M')}"
        links = unggah_ke_github_release(
            tag,
            f"QA Build: {spec['product_name']} ({spec['version']})",
            "Build besar di atas 48 MB diunggah otomatis untuk inspeksi Owner.",
            large_files_to_release
        )
        if links:
            daftar_link = "\n".join([f"• <code>{k}</code>: {v}" for k, v in links.items()])
            kirim_telegram_pesan(
                f"📦 <b>[LINK UNDUHAN FILE BESAR (>48 MB)]</b>\n"
                f"Karena ukuran file melewati batas bot Telegram, unduh langsung dari GitHub Release:\n{daftar_link}"
            )

    kirim_telegram_pesan(
        f"📋 <b>[RINGKASAN QA & KIT LISTING]</b>\n"
        f"• Kit Copywriting 3 Toko: <code>{kit_file}</code>\n"
        f"• Catatan: Rilis ke toko publik ditahan sampai Anda selesai memeriksa file APK/iOS di atas."
    )

    update_crew(state, "laras", "Working", "APK, iOS & Web terkirim ke Telegram • Menunggu QA")
    tambah_log(state, f"Laras mengirimkan paket Android APK, proyek iOS, dan Pro Web '{spec['product_name']}' ke Telegram untuk pengecekan Owner.")


def main():
    hari_ini = waktu_wib().strftime("%Y-%m-%d")
    is_manual_run = os.environ.get("GITHUB_EVENT_NAME", "").strip() == "workflow_dispatch"
    state = muat_json(STATUS_FILE, {})
    if not isinstance(state, dict):
        state = {}

    default_crew = {
        "raka": {"name": "Raka", "role": "Principal App Architect", "division": "Riset & Spesifikasi Aplikasi Pro", "status": "Standby", "bubble": "Siap merancang arsitektur aplikasi pro"},
        "tama": {"name": "Tama", "role": "Full-Stack, APK & iOS Builder", "division": "Coding Multi-Modul, Compile APK & iOS", "status": "Standby", "bubble": "Siap build Pro Web, APK & iOS"},
        "sari": {"name": "Sari", "role": "Commercial Kit & Pricing", "division": "Katalog Lynk.id, Gumroad & Itch.io", "status": "Standby", "bubble": "Siap menyusun kit komersial"},
        "laras": {"name": "Laras", "role": "Telegram QA Gate & Store Ops", "division": "Kirim APK/iOS ke Telegram & Sync Toko", "status": "Working", "bubble": "Siaga mengirim build ke Telegram"},
        "pak_bram": {"name": "Pak Bram", "role": "Head of AI Factory Pro", "division": "Quality Gate & Target Produksi Harian", "status": "Monitoring", "bubble": "Mengawasi standar kualitas Lantai 4"}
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
    tambah_log(state, f"Pak Bram memulai produksi aplikasi pro #{quota.get('tools_count', 0) + 1}/{TARGET_PRODUK_HARIAN} (Web + Android APK + iOS).")

    try:
        spec, bp = raka_riset_arsitektur_pro(produced_slugs, state)
        web_zip_path, apk_path, ios_zip_path, cover_path, square_path = tama_bangun_pro_web_dan_mobile(spec, bp, state)
        kit_file, _, _ = sari_siapkan_katalog_pro(spec, web_zip_path, apk_path, ios_zip_path, cover_path, square_path, state)
        laras_kirim_mobile_ke_telegram_dulu(spec, web_zip_path, apk_path, ios_zip_path, square_path, kit_file, state)

        quota["tools_count"] = quota.get("tools_count", 0) + 1
        produced_slugs.append(spec["slug"])

        packages_hist.append({
            "product_name": spec["product_name"],
            "slug": spec["slug"],
            "version": spec["version"],
            "price_usd": spec["price_usd"],
            "price_idr": spec["price_idr"],
            "web_zip": web_zip_path,
            "apk_built": bool(apk_path),
            "ios_zip": ios_zip_path,
            "status": "sent_to_telegram_for_qa",
            "created_at": str_wib()
        })
        riwayat["produced_slugs"] = produced_slugs[-100:]
        riwayat["packages"] = packages_hist[-100:]
        simpan_json(HISTORY_FILE, riwayat)

        tambah_log(state, f"SELESAI: '{spec['product_name']}' (Web + APK + iOS) sudah dikirim ke Telegram Anda untuk pengecekan.")
    except Exception as e:
        tambah_log(state, f"Kendala produksi {FACTORY_NAME}: {e}")
        kirim_telegram_pesan(f"⚠️ <b>[{FACTORY_NAME.upper()} — KENDALA BUILD]</b>\nDetail: <code>{e}</code>")

    state["active_work"] = 0
    state["last_updated"] = str_wib()
    simpan_json(STATUS_FILE, state)


if __name__ == "__main__":
    main()
