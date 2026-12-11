#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════╗
║        👻  GHOST DOWNLOADER  ·  غوست للتحميل                    ║
║        النسخة الاحترافية — Premium Edition (Hardened)            ║
║        TikTok · Instagram · YouTube · Facebook + 6 منصات إضافية  ║
║        المطور: احمد  ·  @P2_N7                                   ║
╚══════════════════════════════════════════════════════════════════╝

تحسينات هذه النسخة:
  · تحميل تلقائي فوري بأفضل جودة — بدون قوائم اختيار، الرابط بس وهيوصلك الفيديو.
  · زر واحد تحت كل فيديو: "🎵 تحميل الصوت فقط" — الفصل بيتم محلياً عبر ffmpeg
    (مجاني 100%، فوري، وبدون أي موقع خارجي أو إعلانات).
  · محرك تحميل موحّد بسلسلة "صيغ احتياطية" (fallback formats) لكل منصة
    بدل صيغة واحدة فقط — فهذا هو السبب الأكبر لفشل أغلب المنصات.
  · دعم اختياري لملف كوكيز (cookies.txt) لكل منصة — ضروري جداً لـ
    Instagram / Facebook / Twitter حيث يحجب الموقع الزوار بدون تسجيل دخول.
  · رؤوس HTTP مخصّصة لكل منصة (TikTok/Instagram تحجب الـ User-Agent العام).
  · geo_bypass + nocheckcertificate + إعادة محاولات أعلى.
  · رسائل خطأ أوضح، وتلميح لتحديث yt-dlp أو رفع كوكيز عند الفشل المتكرر.
"""

# ── تحديث المكاتب قبل أي import (بيشتغل مرة واحدة عند كل تشغيل) ──
import os as _os, sys as _sys, subprocess as _sp
if not _os.environ.get("GHOST_SELF_UPDATED"):
    print("🔄 جاري تحديث المكاتب قبل التشغيل...", flush=True)
    _pkgs = ["yt-dlp", "pyTelegramBotAPI", "requests", "imageio-ffmpeg", "curl_cffi"]
    for _extra in (["--user"], []):
        try:
            _r = _sp.run([_sys.executable, "-m", "pip", "install", "--upgrade", *_extra,
                          "--quiet", "--disable-pip-version-check", *_pkgs],
                         timeout=300, check=False)
            if _r.returncode == 0:
                break
        except Exception as _e:
            print(f"تعذّر تحديث المكاتب: {_e}", flush=True)
    _os.environ["GHOST_SELF_UPDATED"] = "1"
    _os.execv(_sys.executable, [_sys.executable] + _sys.argv)

import os, re, time, json, sqlite3, logging, threading, hashlib, subprocess, sys, html as _html
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple, List
from contextlib import contextmanager
from functools import wraps
from urllib.parse import quote

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import telebot
from telebot.types import (
    Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, InputMediaPhoto,
    ReplyKeyboardMarkup, KeyboardButton, WebAppInfo
)

# ── أزرار ملوّنة (Bot API 9.4+) ─────────────────────────────────
# الألوان المتاحة: primary (أزرق) · success (أخضر) · danger (أحمر)
STYLE_SUPPORTED = True  # بيتحدد وقت التشغيل بالتجربة (_probe_button_style)
_STYLE_BY_ACTION = {"voice": "success", "best": "success", "vip": "success",
                    "check_sub": "success", "adm_cache": "danger"}

class StyledButton(InlineKeyboardButton):
    def __init__(self, text, *args, style=None, **kwargs):
        super().__init__(text, *args, **kwargs)
        if style is None:
            action = (kwargs.get("callback_data") or "").split("|")[0]
            style = _STYLE_BY_ACTION.get(action, "primary")
        self.style = style

    def to_dict(self):
        d = super().to_dict()
        if STYLE_SUPPORTED:
            d["style"] = self.style
        return d

# ffmpeg بدون تثبيت على مستوى النظام — imageio-ffmpeg بيجيب نسخة جاهزة عن طريق pip
# بس (من غير sudo/apt)، فبيشتغل حتى لو الاستضافة مش بتسمح بتثبيت برامج على السيرفر.
try:
    import imageio_ffmpeg
    FFMPEG_BIN = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG_BIN = "ffmpeg"  # احتياطي لو مثبت على مستوى النظام أصلاً

# ══════════════════════════════════════════════════════════════
#  ⚙️  الإعدادات
# ══════════════════════════════════════════════════════════════
# رقم بيتغيّر مع كل تحديث بعتهولك — لو ظهر في اللوج تحت "GHOST is live" يبقى
# التحديث اتنزّل فعلاً وبيشتغل؛ لو ظهر رقم قديم، الملف على السيرفر لسه مش متبدّل.
BUILD_VERSION = "2026-12-11-app1"

BOT_TOKEN        = "8551384753:AAFTkujuNYYxboKmdjSMRnVRbdZXGT9tIwg"
# ⚠️ التوكن ده كان مكتوب صريح في الملف اللي رفعته. اعمل /revoke من BotFather
# وهات توكن جديد أول ما تشتغل بالبوت، عشان أي حد شاف الملف القديم يقدر يتحكم فيه.

ADMIN_IDS_RAW    = "5636624569"   # لأكتر من أدمن افصل بينهم بفاصلة: "111,222,333"
ADMIN_IDS        = {int(x.strip()) for x in ADMIN_IDS_RAW.split(",") if x.strip()}

CHANNEL_USERNAME = "@P2_N7"       # قناة الاشتراك الإجباري — سيبها "" لإلغاء الشرط
BOT_DISPLAY_NAME = "Ghost"
BOT_HANDLE       = "@P2_N7"
DEV_NAME         = "احمد"
DEV_USERNAME     = "@P2_N7"
BOT_NAME         = BOT_DISPLAY_NAME

FREE_DAILY       = 10
VIP_DAILY        = 200
# ⚠️ تيليجرام نفسه بيرفض أي ملف أكبر من 50MB يترفع عن طريق الـ Bot API العادي
# (api.telegram.org) — ده حد من تيليجرام مش من الكود، مفيش رقم أكتب هنا يغيّره.
# كان الرقم القديم (100) فوق الحد الحقيقي، يعني فيديوهات بين 50-100MB كانت
# ره.
# كا بنجاح وبعدين ترفض من تيليجرام في آخر لحظة من غير رسالة واضحة.
# ده أعلى رقم آمن فعلياً:
# بروكسي اختياري (سكني أو موبايل) — لو تيك توك ويوتيوب بيحجبوا IP السيرفر.
# مثال: "http://user:pass@host:port"  — سيبه "" لو مش محتاجه.
PROXY_URL = ""
# رابط الواجهة على GitHub Pages (لازم https). مثال: "https://username.github.io/ghost-app/"
MINI_APP_URL = ""
MAX_MB           = 48
SPAM_SEC         = 4

# إعدادات yt-dlp
YTDL_TIMEOUT      = 120
YTDL_RETRIES      = 10
YTDL_FRAG_RETRIES = 10

# مجلد الكوكيز — بيتكتب تلقائي من الثوابت اللي تحت (INSTAGRAM_COOKIES) وقت تشغيل
# البوت، فمش محتاج تدير ملف منفصل؛ لو عايز منصة تانية بنفس الطريقة زوّد قاموس
# جديد واستدعيه في main() زي ما هو مكتوب تحت.
COOKIES_DIR = "cookies"

# كوكيز انستجرام — حدّثها هنا وشغّل البوت تاني لو الحساب خرج أو الكوكيز انتهت.
# مهم: sessionid لازم يفضل زي ما هو بالظبط (حتى لو فيه %3A) من غير ما تعدله.
INSTAGRAM_COOKIES = {
    "sessionid":  "62894789975%3AAIArtc9nrmY8Zo%3A8%3AAYhzKup1IMLIu3Xi6DzBpgwxAl8wLlXcd709UEb4fQ",
    "ds_user_id": "62894789975",
    "csrftoken":  "vVetiC6JnUfXNeLJiUT6lwEmuOjH4brw",
    "mid":        "aXwoqQABAAEEKI29hYd1BqcToVR6",
}

# كوكيز يوتيوب — سيبها فاضية دلوقتي، الحل الافتراضي (تغيير الـ player client)
# بيتخطى فحص "Sign in to confirm you're not a bot" في أغلب الحالات بدون حساب.
# لو استمر يطلع بعد التحديث، جيب SID و __Secure-1PSID من حساب جوجل مسجل
# دخول (F12 → Application → Cookies → youtube.com) وحطهم هنا بنفس شكل انستجرام.
YOUTUBE_COOKIES = {
}

# كوكيز تيك توك — لو الفيديوهات لسه بتطلع "Video not available" بعد التحديث،
# جيب sessionid من متصفح مسجل دخول على tiktok.com وحطه هنا.
TIKTOK_COOKIES = {
}

DB_PATH    = "data/ghost.db"
DL_DIR     = "downloads"
LOG_DIR    = "logs"
for d in ["data", DL_DIR, LOG_DIR, COOKIES_DIR]:
    os.makedirs(d, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s │ %(levelname)s │ %(message)s",
    handlers=[
        logging.FileHandler(f"{LOG_DIR}/ghost_{datetime.now():%Y%m%d}.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)
log = logging.getLogger("GHOST")

# ══════════════════════════════════════════════════════════════
#  🎨  نظام التصميم الفاخر
# ══════════════════════════════════════════════════════════════
class UI:
    PLATFORM = {
        "tiktok":      "⬛",
        "instagram":   "🟣",
        "youtube":     "🔴",
        "twitter":     "🔵",
        "facebook":    "🟦",
        "vimeo":       "🟢",
        "dailymotion": "🟠",
        "reddit":      "🔶",
        "twitch":      "🟪",
        "soundcloud":  "🎵",
        "pinterest":   "📌",
    }
    PLATFORM_NAME = {
        "tiktok":      "TikTok",
        "instagram":   "Instagram",
        "youtube":     "YouTube",
        "twitter":     "Twitter · X",
        "facebook":    "Facebook",
        "vimeo":       "Vimeo",
        "dailymotion": "Dailymotion",
        "reddit":      "Reddit",
        "twitch":      "Twitch",
        "soundcloud":  "SoundCloud",
        "pinterest":   "Pinterest",
    }

    SUCCESS  = "✅"
    ERROR    = "❌"
    LOADING  = "⏳"
    UPLOAD   = "📤"
    CACHE    = "⚡"
    PREMIUM  = "💎"
    FREE     = "🆓"
    LOCK     = "🔒"
    STAR     = "⭐"
    ARROW    = "›"
    LINE     = "─"
    DIAMOND  = "🔹"

    DIV_THIN  = "┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄"
    DIV_THICK = "━━━━━━━━━━━━━━━━━━━━━━━━"
    DIV_DOT   = "·  ·  ·  ·  ·  ·  ·  ·"

    @staticmethod
    def progress_bar(used: int, total: int, length: int = 10) -> str:
        filled = int((used / total) * length) if total else 0
        bar    = "█" * filled + "░" * (length - filled)
        pct    = int((used / total) * 100) if total else 0
        return f"[{bar}] {pct}%"

    @staticmethod
    def size_str(mb: float) -> str:
        if mb >= 1000:
            return f"{mb/1000:.1f} GB"
        return f"{mb:.1f} MB"

    @staticmethod
    def duration_str(sec: int) -> str:
        m, s = divmod(sec, 60)
        h, m = divmod(m, 60)
        if h:
            return f"{h:02d}:{m:02d}:{s:02d}"
        return f"{m:02d}:{s:02d}"

# ══════════════════════════════════════════════════════════════
#  🗄️  قاعدة البيانات
# ══════════════════════════════════════════════════════════════
@contextmanager
def db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            user_id     INTEGER PRIMARY KEY,
            username    TEXT DEFAULT '',
            full_name   TEXT DEFAULT '',
            is_vip      INTEGER DEFAULT 0,
            is_banned   INTEGER DEFAULT 0,
            ban_reason  TEXT DEFAULT '',
            downloads   INTEGER DEFAULT 0,
            daily_used  INTEGER DEFAULT 0,
            last_reset  TEXT DEFAULT (date('now')),
            last_active TEXT DEFAULT CURRENT_TIMESTAMP,
            joined_at   TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS downloads (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER,
            platform    TEXT,
            url         TEXT,
            title       TEXT,
            size_mb     REAL DEFAULT 0,
            quality     TEXT,
            took_sec    REAL DEFAULT 0,
            from_cache  INTEGER DEFAULT 0,
            created_at  TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS cache (
            url_hash    TEXT PRIMARY KEY,
            file_id     TEXT,
            platform    TEXT,
            title       TEXT,
            size_mb     REAL DEFAULT 0,
            quality     TEXT,
            hits        INTEGER DEFAULT 0,
            saved_at    TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS settings (
            k TEXT PRIMARY KEY,
            v TEXT
        );
        CREATE TABLE IF NOT EXISTS links (
            url_hash    TEXT PRIMARY KEY,
            url         TEXT,
            platform    TEXT,
            audio_path  TEXT DEFAULT '',
            audio_fid   TEXT DEFAULT '',
            created_at  TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """)
        for k, v in [("enabled","1"), ("maintenance","البوت في صيانة قصيرة")]:
            c.execute("INSERT OR IGNORE INTO settings VALUES (?,?)", (k,v))
    log.info("Database ready ✓")

init_db()

def get_user(uid: int) -> Optional[dict]:
    with db() as c:
        r = c.execute("SELECT * FROM users WHERE user_id=?", (uid,)).fetchone()
        return dict(r) if r else None

def resolve_user(text: str) -> Optional[int]:
    """يحدد آيدي العميل سواء اتبعت رقم آيدي أو @يوزر — لازم يكون العميل
    بدأ محادثة مع البوت قبل كده عشان يوزره يبقى محفوظ في القاعدة."""
    text = (text or "").strip().lstrip("@")
    if text.isdigit():
        return int(text)
    with db() as c:
        r = c.execute("SELECT user_id FROM users WHERE LOWER(username)=LOWER(?)", (text,)).fetchone()
        return r["user_id"] if r else None

def _ltr(s) -> str:
    """يعزل النص (يوزر/أرقام/روابط) عشان العربي ما يخربطش ترتيبه في تيليجرام."""
    return "\u2066" + str(s) + "\u2069"

def _excluded_ids() -> str:
    """الأدمنز + البوت نفسه: مش بيظهروا في قائمة العملاء أو العدادات."""
    ids = set(ADMIN_IDS) | ({BOT_ID} if BOT_ID else set())
    return ",".join(str(i) for i in ids) or "0"

def upsert_user(user) -> dict:
    if getattr(user, "is_bot", False):
        return get_user(user.id) or {}
    with db() as c:
        c.execute("""INSERT OR IGNORE INTO users (user_id, username, full_name)
                     VALUES (?,?,?)""",
                  (user.id, user.username or "", user.first_name or ""))
        c.execute("""UPDATE users SET username=?, full_name=?, last_active=CURRENT_TIMESTAMP
                     WHERE user_id=?""",
                  (user.username or "", user.first_name or "", user.id))
    return get_user(user.id)

def reset_daily(uid: int):
    today = datetime.now().strftime("%Y-%m-%d")
    with db() as c:
        u = c.execute("SELECT last_reset FROM users WHERE user_id=?", (uid,)).fetchone()
        if u and u["last_reset"] != today:
            c.execute("UPDATE users SET daily_used=0, last_reset=? WHERE user_id=?", (today, uid))

def can_download(uid: int) -> Tuple[bool, int, int]:
    reset_daily(uid)
    u = get_user(uid)
    if not u:
        return False, 0, FREE_DAILY
    limit = VIP_DAILY if u["is_vip"] else FREE_DAILY
    return u["daily_used"] < limit, u["daily_used"], limit

def log_download(uid, platform, url, title, size_mb, quality, took, cached=False):
    with db() as c:
        c.execute("UPDATE users SET downloads=downloads+1, daily_used=daily_used+1 WHERE user_id=?", (uid,))
        c.execute("""INSERT INTO downloads (user_id,platform,url,title,size_mb,quality,took_sec,from_cache)
                     VALUES (?,?,?,?,?,?,?,?)""",
                  (uid, platform, url, title, size_mb, quality, took, int(cached)))

def url_hash(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:32]

def from_cache(url: str) -> Optional[dict]:
    h = url_hash(url)
    with db() as c:
        r = c.execute("""SELECT * FROM cache WHERE url_hash=?
                         AND datetime(saved_at) > datetime('now','-48 hours')""", (h,)).fetchone()
        if r:
            c.execute("UPDATE cache SET hits=hits+1 WHERE url_hash=?", (h,))
        return dict(r) if r else None

def to_cache(url, file_id, platform, title, size_mb, quality):
    h = url_hash(url)
    with db() as c:
        c.execute("""INSERT OR REPLACE INTO cache
                     (url_hash,file_id,platform,title,size_mb,quality)
                     VALUES (?,?,?,?,?,?)""",
                  (h, file_id, platform, title, size_mb, quality))

def save_link(url: str, platform: str) -> str:
    """يحفظ الرابط مربوطاً بهاشه — نفس الهاش ده بيبقى معرّف زر 'تحميل الصوت فقط'."""
    h = url_hash(url)
    with db() as c:
        c.execute("INSERT OR IGNORE INTO links (url_hash,url,platform) VALUES (?,?,?)", (h, url, platform))
    return h

def get_link(h: str) -> Optional[dict]:
    with db() as c:
        r = c.execute("SELECT * FROM links WHERE url_hash=?", (h,)).fetchone()
        return dict(r) if r else None

def set_audio_path(h: str, path: str):
    with db() as c:
        c.execute("UPDATE links SET audio_path=? WHERE url_hash=?", (path, h))

def set_audio_fid(h: str, fid: str):
    with db() as c:
        c.execute("UPDATE links SET audio_fid=? WHERE url_hash=?", (fid, h))

_cooldowns: Dict[int, float] = {}
_lock = threading.Lock()

def is_spam(uid: int) -> bool:
    now = time.time()
    with _lock:
        if now - _cooldowns.get(uid, 0) < SPAM_SEC:
            return True
        _cooldowns[uid] = now
        return False

# ══════════════════════════════════════════════════════════════
#  📝  رسائل التصميم الفاخر
# ══════════════════════════════════════════════════════════════
class Messages:

    @staticmethod
    def welcome(name: str, uid: int, is_vip: bool, used: int, limit: int) -> str:
        tier = "💎 Premium" if is_vip else "🆓 Free"
        bar  = UI.progress_bar(used, limit)
        return (
            f"<b>👻 Ghost</b>  ·  <i>Downloader</i>\n"
            f"━━━━━━━━━━━━━━━\n"
            f"مرحباً <b>{_html.escape(name)}</b> 👋\n\n"
            f"🆔 <code>{uid}</code>\n"
            f"{tier}   ·   {used}/{limit} اليوم\n"
            f"<code>{bar}</code>\n"
            f"━━━━━━━━━━━━━━━\n"
            f"📥 ابعت أي رابط — فيديو، صور، أو صوت\n"
            f"<i>TikTok · Instagram · YouTube · Pinterest · X · Facebook</i>\n\n"
            f"👨‍💻 المطور {DEV_NAME}  ·  {DEV_USERNAME}"
        )

    @staticmethod
    def downloading(platform: str, quality: str) -> str:
        icon = UI.PLATFORM.get(platform, "▪")
        return f"{icon} جاري التحميل...  <code>{quality}</code>"

    @staticmethod
    def uploading(platform: str, quality: str) -> str:
        icon = UI.PLATFORM.get(platform, "▪")
        return f"{icon} جاري الرفع..."

    @staticmethod
    def _footer() -> str:
        return f"<i>via {BOT_DISPLAY_NAME}  ·  {DEV_USERNAME}</i>"

    @staticmethod
    def success_caption(platform, title, author, size_mb, quality, duration) -> str:
        icon = UI.PLATFORM.get(platform, "▪")
        name = UI.PLATFORM_NAME.get(platform, platform.capitalize())
        head = f"{icon} <b>{_html.escape((title or name)[:60])}</b>"
        meta = [UI.size_str(size_mb), str(quality)]
        if duration:
            meta.append(UI.duration_str(duration))
        return f"{head}\n<i>{'  ·  '.join(meta)}</i>\n\n{Messages._footer()}"

    @staticmethod
    def cache_caption(platform, title, size_mb, quality) -> str:
        icon = UI.PLATFORM.get(platform, "▪")
        name = UI.PLATFORM_NAME.get(platform, platform.capitalize())
        head = f"{icon} <b>{_html.escape((title or name)[:60])}</b>"
        meta = f"{UI.size_str(size_mb)}  ·  {quality}  ·  ⚡ من الكاش"
        return f"{head}\n<i>{meta}</i>\n\n{Messages._footer()}"

    @staticmethod
    def audio_caption(platform: str) -> str:
        return f"🎵 <b>ملف الصوت</b>\n\n{Messages._footer()}"

    @staticmethod
    def photo_caption(platform: str, title: str) -> str:
        icon = UI.PLATFORM.get(platform, "▪")
        name = UI.PLATFORM_NAME.get(platform, platform.capitalize())
        return f"{icon} <b>{_html.escape((title or name)[:60])}</b>\n\n{Messages._footer()}"

    @staticmethod
    def error(msg: str) -> str:
        return f"{UI.ERROR} {msg}"

    @staticmethod
    def limit_reached(used: int, limit: int, is_vip: bool) -> str:
        bar   = UI.progress_bar(used, limit)
        extra = "" if is_vip else f"\n\nترقّ لـ Premium لحد {VIP_DAILY} تحميل يومياً"
        return f"{UI.LOCK} وصلت للحد اليومي\n{bar} {used}/{limit}{extra}"

    @staticmethod
    def stats(user: dict, platform_rows: list, global_users: int, global_total: int) -> str:
        limit  = VIP_DAILY if user["is_vip"] else FREE_DAILY
        bar    = UI.progress_bar(user["daily_used"], limit)
        tier   = f"{UI.PREMIUM} Premium" if user["is_vip"] else f"{UI.FREE} Free"
        joined = (user["joined_at"] or "")[:10]

        plat_lines = ""
        for p in platform_rows[:5]:
            icon = UI.PLATFORM.get(p["platform"], "▪")
            plat_lines += f"  {icon}  {UI.PLATFORM_NAME.get(p['platform'], p['platform'])}   {p['cnt']}\n"
        if not plat_lines:
            plat_lines = "  لا يوجد بعد\n"

        return (
            f"<b>الإحصائيات</b>\n"
            f"{UI.DIV_THICK}\n"
            f"\n"
            f"<b>{user['full_name'] or 'مستخدم'}</b>  ·  {tier}\n"
            f"\n"
            f"{UI.DIV_THIN}\n"
            f"اليوم       {bar}  {user['daily_used']}/{limit}\n"
            f"الإجمالي    {user['downloads']:,} تحميل\n"
            f"عضو منذ     {joined}\n"
            f"{UI.DIV_THIN}\n"
            f"\n"
            f"<b>حسب المنصة</b>\n"
            f"{plat_lines}"
            f"\n"
            f"{UI.DIV_THIN}\n"
            f"مستخدمو البوت   {global_users:,}\n"
            f"إجمالي التحميلات   {global_total:,}\n"
        )

    @staticmethod
    def admin_panel(stats: dict) -> str:
        return (
            f"<b>لوحة التحكم</b>\n"
            f"{UI.DIV_THICK}\n"
            f"\n"
            f"<b>اليوم</b>\n"
            f"  مستخدمون جدد     {stats['new_today']}\n"
            f"  تحميلات اليوم    {stats['dl_today']}\n"
            f"\n"
            f"{UI.DIV_THIN}\n"
            f"<b>الإجمالي</b>\n"
            f"  المستخدمون       {stats['users']:,}\n"
            f"  التحميلات        {stats['total_dl']:,}\n"
            f"  Premium          {stats['vip']}\n"
            f"  محظورون          {stats['banned']}\n"
            f"  الكاش            {stats['cache']} رابط\n"
            f"\n"
            f"{UI.DIV_THIN}\n"
            f"<b>أكثر المنصات</b>\n"
            f"{stats['top_platforms']}\n"
        )

# ══════════════════════════════════════════════════════════════
#  🎛️  لوحات المفاتيح الفاخرة
# ══════════════════════════════════════════════════════════════
class Keyboards:

    @staticmethod
    def main_menu(is_vip: bool, uid: int = 0, username: str = "") -> InlineKeyboardMarkup:
        kb = InlineKeyboardMarkup(row_width=2)
        kb.add(
            StyledButton("📊 إحصائياتي", callback_data="stats"),
            StyledButton(f"{'💎 Premium' if is_vip else '⭐ ترقية'}", callback_data="vip"),
        )
        if uid in ADMIN_IDS:
            kb.add(StyledButton("⚙️ لوحة التحكم", callback_data="open_admin"))
        else:
            kb.add(StyledButton("❓ كيفية الاستخدام", callback_data="guide"))
            if uid:
                msg = quote(f"مرحباً، آيدي: {uid}" + (f" (@{username})" if username else ""))
                kb.add(StyledButton("📩 تواصل مع الإدارة",
                                            url=f"https://t.me/{DEV_USERNAME.lstrip('@')}?text={msg}"))
        return kb

    @staticmethod
    def post_download(h: str) -> InlineKeyboardMarkup:
        kb = InlineKeyboardMarkup(row_width=2)
        kb.add(
            StyledButton("🎵 الصوت فقط", callback_data=f"audio|{h}"),
            StyledButton("🎙 بصمة", callback_data=f"voice|{h}"),
        )
        kb.add(StyledButton("⬆️ جودة أعلى", callback_data=f"best|{h}"))
        return kb

    @staticmethod
    def subscribe(channel: str) -> InlineKeyboardMarkup:
        kb = InlineKeyboardMarkup()
        kb.add(StyledButton("📢 اشترك في القناة",
                                     url=f"https://t.me/{channel.replace('@','')}"))
        kb.add(StyledButton("✅ تحققت", callback_data="check_sub"))
        return kb

    @staticmethod
    def admin_panel() -> InlineKeyboardMarkup:
        kb = InlineKeyboardMarkup(row_width=2)
        kb.add(
            StyledButton("⬆️ ترقية عميل",   callback_data="adm_upgrade"),
            StyledButton("🔗 رابط ترقية",   callback_data="adm_invite"),
            StyledButton("👥 العملاء",       callback_data="adm_users"),
            StyledButton("🧾 آخر التحميلات", callback_data="adm_links"),
            StyledButton("📢 بث رسالة",     callback_data="adm_broadcast"),
            StyledButton("🗑️ مسح كاش",      callback_data="adm_cache"),
            StyledButton("📈 تقرير",         callback_data="adm_report"),
            StyledButton("🔄 تحديث المكاتب", callback_data="adm_update"),
        )
        return kb

# ══════════════════════════════════════════════════════════════
#  ⬇️  محرك التحميل — جميع المنصات عبر yt-dlp (مُقوّى)
# ══════════════════════════════════════════════════════════════

# رؤوس خاصة لكل منصة — بعض المواقع تحجب الـ UA العام (سطح مكتب) وتسمح فقط لـ UA موبايل
PLATFORM_HEADERS = {
    "default": {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "Accept-Language": "ar,en;q=0.9",
    },
    "tiktok": {
        "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1",
        "Accept-Language": "ar,en;q=0.9",
        "Referer": "https://www.tiktok.com/",
    },
    "instagram": {
        "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1",
        "Accept-Language": "ar,en;q=0.9",
    },
    "facebook": {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "Accept-Language": "ar,en;q=0.9",
    },
    "twitter": {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "Accept-Language": "ar,en;q=0.9",
    },
}

def _headers_for(platform: str) -> dict:
    return {**PLATFORM_HEADERS["default"], **PLATFORM_HEADERS.get(platform, {})}

def _cookiefile_for(platform: str) -> Optional[str]:
    p = os.path.join(COOKIES_DIR, f"{platform}.txt")
    return p if os.path.exists(p) else None

def _write_cookie_file(platform: str, cookies: dict):
    """يحوّل قاموس الكوكيز المكتوب فوق في الملف نفسه لملف Netscape يفهمه
    yt-dlp — بيتنفذ تلقائي عند تشغيل البوت، فمفيش داعي لملف كوكيز منفصل."""
    if not cookies:
        return
    os.makedirs(COOKIES_DIR, exist_ok=True)
    lines = ["# Netscape HTTP Cookie File — يتولّد تلقائي من ghost_bot.py، لا تعدّله يدوياً"]
    for name, value in cookies.items():
        lines.append(f".{platform}.com\tTRUE\t/\tTRUE\t1893456000\t{name}\t{value}")
    with open(os.path.join(COOKIES_DIR, f"{platform}.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")

# سلاسل صيغ احتياطية لكل منصة (من الأفضل إلى أبسط) — هذا أهم تغيير لرفع نسبة النجاح
# عملاء يوتيوب اللي بيتم تجربتهم بالترتيب عبر محاولات التحميل الخمس — لو عميل
# محجوب، باقي المحاولات بتستخدم عميل مختلف بدل تكرار نفس المحجوب. tv بيتعارض
# مع الكوكيز فمش بيتستخدم لو فيه كوكيز مضافة.
YOUTUBE_CLIENTS_NO_COOKIES   = [["tv", "web_safari"], ["ios"], ["android"], ["web_safari"], ["mweb"]]
YOUTUBE_CLIENTS_WITH_COOKIES = [["web", "android"], ["android"], ["web"]]

def _format_chain(platform: str, quality: str, audio_only: bool) -> List[str]:
    if audio_only:
        return ["bestaudio[ext=m4a]/bestaudio/best"]

    height_map = {"1080p": "1080", "720p": "720", "480p": "480",
                  "hd": "1080", "sd": "480"}
    h = height_map.get(quality, "")

    chains = []
    if h:
        chains.append(f"bestvideo[height<={h}][ext=mp4]+bestaudio[ext=m4a]/best[height<={h}][ext=mp4]")
        chains.append(f"bestvideo[height<={h}]+bestaudio/best[height<={h}]")
    chains += [
        "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]",
        "bestvideo+bestaudio/best",
        "best",
    ]
    # إزالة التكرار مع الحفاظ على الترتيب
    seen, out = set(), []
    for c in chains:
        if c not in seen:
            seen.add(c); out.append(c)
    return out

def _ytdlp_download(url: str, platform: str, quality: str,
                     audio_only: bool = False) -> Dict:
    """دالة موحدة لـ yt-dlp لجميع المنصات — تجرب عدة صيغ احتياطية تلقائياً"""
    try:
        import yt_dlp
    except ImportError:
        return {"success": False, "message": "yt-dlp غير مثبت\nشغّل: pip install -U yt-dlp"}

    headers    = _headers_for(platform)
    cookiefile = _cookiefile_for(platform)
    ext_out    = "mp3" if audio_only else "mp4"
    chain      = _format_chain(platform, quality, audio_only)

    last_msg = ""
    for attempt, fmt in enumerate(chain):
        ts = int(time.time() * 1000) + attempt  # فريد لكل محاولة لتفادي تضارب الملفات
        fname_tmpl = f"{DL_DIR}/{platform}_{ts}.%(ext)s"

        ydl_opts = {
            "outtmpl":             fname_tmpl,
            "quiet":               True,
            "no_warnings":         False,
            "format":              fmt,
            "merge_output_format": ext_out,
            "socket_timeout":      YTDL_TIMEOUT,
            "retries":             YTDL_RETRIES,
            "fragment_retries":    YTDL_FRAG_RETRIES,
            "file_access_retries": 5,
            "http_headers":        headers,
            "extractor_retries":   2,
            "ignoreerrors":        False,
            "geo_bypass":          True,
            "nocheckcertificate":  True,
            "concurrent_fragment_downloads": 16,
            "http_chunk_size": 10485760,
            "ffmpeg_location":     FFMPEG_BIN,
            "proxy":              PROXY_URL or None,
            "postprocessors": ([{
                "key":            "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "320",
            }] if audio_only else []),
        }
        if cookiefile:
            ydl_opts["cookiefile"] = cookiefile

        if platform == "tiktok":
            # مفيش تحديد لـ API host (يوت-دي-إل-بي بيختاره). وإعادة المحاولات قليلة
            # عشان الفشل ما ياخدش دقايق.
            ydl_opts["retries"] = 2
            ydl_opts["extractor_retries"] = 0
        elif platform == "youtube":
            # حل مشكلة "Sign in to confirm you're not a bot" — يوتيوب بيحجب
            # أغلب سيرفرات الاستضافة افتراضياً، وبيفرّق أحياناً بين أنواع
            # الفيديو (شورتس أسهل من الفيديوهات العادية الطويلة). بدل ما الكود
            # يجرب نفس الـ client 5 مرات (لو محجوب، كل المحاولات هتفشل بنفس
            # الشكل زي ما شفنا في اللوج)، بندوّر على عملاء مختلفين مع كل محاولة
            # عشان لو واحد محجوب، واحد تاني يعدّي.
            rotation = YOUTUBE_CLIENTS_WITH_COOKIES if cookiefile else YOUTUBE_CLIENTS_NO_COOKIES
            clients  = rotation[attempt % len(rotation)]
            ydl_opts["extractor_args"] = {"youtube": {"player_client": clients}}
            log.info(f"youtube [محاولة {attempt+1}/{len(chain)}]: player_client={clients} "
                     f"cookies={'نعم' if cookiefile else 'لا'}")

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)

            fpath = fname_tmpl.replace("%(ext)s", ext_out)
            if not os.path.exists(fpath):
                for f in sorted(os.listdir(DL_DIR), reverse=True):
                    if str(ts) in f:
                        fpath = os.path.join(DL_DIR, f)
                        break

            if not os.path.exists(fpath):
                last_msg = "تعذّر إيجاد الملف بعد التحميل"
                continue

            size_mb = os.path.getsize(fpath) / 1024**2
            if size_mb > MAX_MB:
                os.remove(fpath)
                return {"success": False,
                        "message": f"حجم الملف كبير جداً ({size_mb:.0f}MB)\nالحد {MAX_MB}MB"}

            title  = (info.get("title") or (info.get("description") or "")[:50] or platform).strip()
            author = (info.get("uploader") or info.get("channel") or "").strip()

            return {
                "success":  True,
                "file":     fpath,
                "title":    title,
                "author":   author,
                "platform": platform,
                "size_mb":  size_mb,
                "duration": int(info.get("duration") or 0),
                "quality":  quality,
                "ext":      ext_out,
            }

        except Exception as e:
            err = str(e)
            log.warning(f"yt-dlp {platform} [fmt {attempt+1}/{len(chain)}]: {err[:200]}")
            last_msg = _classify_error(err, cookiefile)
            # خطأ استخراج (فيديو مش موجود / محجوب / خاص) مش هيتصلح بتغيير الصيغة — نوقف فوراً
            # يوتيوب مستثنى لأن تدوير الـ player clients بيعتمد على تكرار المحاولات
            if "requested format" not in err.lower() and platform != "youtube":
                break
            continue

    return {"success": False, "message": last_msg or "فشلت جميع محاولات التحميل"}

def _classify_error(err: str, has_cookies: bool) -> str:
    e = err.lower()
    needs_login = ("private" in e or "login" in e
                   or "requires authentication" in e or "rate-limit" in e)
    if needs_login:
        if has_cookies:
            return "الكوكيز منتهية أو غير صالحة — جدّدها"
        return "المحتوى يحتاج تسجيل دخول — ضيف ملف كوكيز للمنصة دي في مجلد cookies/"
    if "unsupported url" in e:
        return "الرابط ده مش رابط فيديو مدعوم"
    if "not available" in e or "unavailable" in e:
        return "الفيديو مش متاح أو اتحذف"
    if "no video" in e or "unable to extract" in e:
        return "مفيش فيديو في الرابط ده"
    if "403" in err or "forbidden" in e:
        return "الرابط محظور من المنصة، جرّب تاني بعد شوية"
    if "429" in err or "too many requests" in e:
        return "المنصة قيّدت الطلبات مؤقتاً، انتظر شوية وجرّب تاني"
    if "timeout" in e or "timed out" in e:
        return "انتهت المهلة، جرّب تاني"
    if "connection" in e and "aborted" in e:
        return "انقطع الاتصال بالنت"
    return "تعذّر تحميل الرابط ده"

# ─── دوال التحميل لكل منصة (كلها تستفيد من سلسلة الصيغ الاحتياطية) ──

IMAGE_EXTS = {"jpg", "jpeg", "png", "webp"}

def _entry_has_video(entry: dict) -> bool:
    """هل العنصر ده فيه فيديو فعلي شغال (مش مجرد صوت أو صورة عليها موسيقى)."""
    if not entry:
        return False
    if entry.get("vcodec") not in (None, "none"):
        return True
    for f in entry.get("formats") or []:
        if f.get("vcodec") not in (None, "none"):
            return True
    return False

def _entry_image_url(entry: dict) -> Optional[str]:
    """أفضل رابط صورة متاح للعنصر. الثمبنيل بيتفضّل دايماً لأنه مضمون إنه
    صورة فعلية — أما 'url' أو 'formats' العادية فممكن تكون صوت مش صورة
    لو الإكستنشن مش واضح، فبناخدها بس لو صريحة إنها jpg/png/webp."""
    if not entry:
        return None
    thumbs = entry.get("thumbnails") or []
    if thumbs:
        return thumbs[-1].get("url")
    if entry.get("url") and (entry.get("ext") or "").lower() in IMAGE_EXTS:
        return entry["url"]
    for f in reversed(entry.get("formats") or []):
        if (f.get("ext") or "").lower() in IMAGE_EXTS and f.get("url"):
            return f["url"]
    return None

def _download_images(urls: List[str], platform: str) -> List[str]:
    """يحمل الصور محلياً بنفس هيدرز المنصة (أضمن من تمرير الروابط مباشرة
    لتيليجرام لأن بعض المنصات بتمنع الروابط لغير متصفح حقيقي)."""
    headers = _headers_for(platform) or {"User-Agent": "Mozilla/5.0"}
    paths = []
    for idx, u in enumerate(urls):
        try:
            ts   = int(time.time() * 1000) + idx
            path = f"{DL_DIR}/{platform}_{ts}_img.jpg"
            with requests.get(u, headers=headers, timeout=YTDL_TIMEOUT, stream=True) as resp:
                if resp.status_code != 200:
                    continue
                with open(path, "wb") as f:
                    for chunk in resp.iter_content(8192):
                        f.write(chunk)
            if os.path.exists(path) and os.path.getsize(path) > 0:
                paths.append(path)
        except Exception as e:
            log.warning(f"تحميل صورة فشل: {str(e)[:100]}")
    return paths

def _download_photos_ytdlp(url: str, platform: str) -> Dict:
    """يكتشف لو الرابط منشور صور/كاروسيل (مش فيديو) عبر yt-dlp ويحمل الصور مباشرة.
    الفيصل: مفيش فيديو فعلي — حتى لو المنشور عليه موسيقى خلفية (شائع جداً في
    منشورات الصور المتحركة على انستجرام وتيك توك)، لسه بيتعامل معاه كصورة."""
    try:
        import yt_dlp
    except ImportError:
        return {"success": False, "message": "yt-dlp غير مثبت"}

    headers    = _headers_for(platform)
    cookiefile = _cookiefile_for(platform)
    opts = {
        "quiet": True, "no_warnings": True, "skip_download": True,
        "http_headers": headers, "socket_timeout": 20, "retries": 0, "extractor_retries": 0,
        "geo_bypass": True, "nocheckcertificate": True,
        "ffmpeg_location": FFMPEG_BIN,
    }
    if cookiefile:
        opts["cookiefile"] = cookiefile

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as e:
        log.warning(f"photo-probe {platform}: extract_info فشل — {str(e)[:200]}")
        return {"success": False, "message": _classify_error(str(e), bool(cookiefile))}

    if not info:
        log.warning(f"photo-probe {platform}: extract_info رجّع None")
        return {"success": False, "message": "مفيش بيانات للمنشور ده"}

    entries = info.get("entries") if info.get("_type") == "playlist" else [info]
    entries = [e for e in (entries or []) if e]

    urls = []
    for e in entries:
        has_vid = _entry_has_video(e)
        log.info(f"photo-probe {platform}: entry id={e.get('id')} has_video={has_vid} "
                 f"vcodec={e.get('vcodec')} ext={e.get('ext')} "
                 f"n_formats={len(e.get('formats') or [])} n_thumbs={len(e.get('thumbnails') or [])}")
        if has_vid:
            continue  # فيه فيديو فعلي — سيبه للمسار العادي
        u = _entry_image_url(e)
        if u:
            urls.append(u)

    if not urls:
        log.warning(f"photo-probe {platform}: {len(entries)} عنصر، صفر صور صالحة للتحميل")
        return {"success": False, "message": "مفيش صور في المنشور ده"}

    paths = _download_images(urls[:35], platform)
    if not paths:
        return {"success": False, "message": "تعذّر تحميل الصور"}

    return {
        "success":  True,
        "images":   paths,
        "title":    (info.get("title") or "").strip(),
        "author":   (info.get("uploader") or info.get("channel") or "").strip(),
        "platform": platform,
    }

def _tiktok_via_tikwm(url: str, quality: str) -> Optional[Dict]:
    """طريقة أساسية لتحميل TikTok بدون علامة مائية عبر خدمة tikwm.com
    (نفس الطريقة اللي بتستخدمها أغلب بوتات التيك توك الجاهزة).
    لو فشلت، نرجع None ليتم اللجوء لـ yt-dlp كخطة ثانية."""
    try:
        r = requests.post(
            "https://www.tikwm.com/api/",
            data={"url": url, "hd": 1},
            headers={"User-Agent": PLATFORM_HEADERS["tiktok"]["User-Agent"]},
            timeout=8,
        )
        data = r.json()
        if data.get("code") != 0 or not data.get("data"):
            return None

        d = data["data"]

        # منشور صور (Photo Mode / Slideshow) بدل فيديو عادي
        images = d.get("images")
        if images and isinstance(images, list):
            paths = _download_images(images, "tiktok")
            if paths:
                return {
                    "success":  True,
                    "images":   paths,
                    "title":    (d.get("title") or "tiktok").strip(),
                    "author":   (d.get("author", {}) or {}).get("nickname", "") if isinstance(d.get("author"), dict) else "",
                    "platform": "tiktok",
                }

        video_url = d.get("hdplay") or d.get("play")
        if not video_url:
            return None

        ts    = int(time.time() * 1000)
        fpath = f"{DL_DIR}/tiktok_{ts}.mp4"
        with requests.get(video_url, headers={"User-Agent": "Mozilla/5.0"},
                          timeout=YTDL_TIMEOUT, stream=True) as resp:
            if resp.status_code != 200:
                return None
            with open(fpath, "wb") as f:
                for chunk in resp.iter_content(8192):
                    f.write(chunk)

        if not os.path.exists(fpath) or os.path.getsize(fpath) == 0:
            return None

        size_mb = os.path.getsize(fpath) / 1024**2
        if size_mb > MAX_MB:
            os.remove(fpath)
            return {"success": False,
                    "message": f"حجم الملف كبير جداً ({size_mb:.0f}MB)\nالحد {MAX_MB}MB"}

        return {
            "success":  True,
            "file":     fpath,
            "title":    (d.get("title") or "tiktok").strip(),
            "author":   (d.get("author", {}) or {}).get("nickname", "") if isinstance(d.get("author"), dict) else "",
            "platform": "tiktok",
            "size_mb":  size_mb,
            "duration": int(d.get("duration") or 0),
            "quality":  quality,
            "ext":      "mp4",
        }
    except Exception as e:
        log.warning(f"tikwm fallback failed: {str(e)[:150]}")
        return None

def _discard_result(res):
    """يمسح ملفات نتيجة ما اتبعتتش (الطريقة الخاسرة في السباق)."""
    if not isinstance(res, dict):
        return
    paths = list(res.get("images") or [])
    if res.get("file"):
        paths.append(res["file"])
    for p in paths:
        try:
            os.remove(p)
        except Exception:
            pass

def _discard_future(fut):
    try:
        _discard_result(fut.result())
    except Exception:
        pass

TIKTOK_RACE_TIMEOUT = 20  # أقصى وقت للسباق قبل ما نعتبره فشل

def dl_tiktok(url: str, quality="hd") -> Dict:
    t0 = time.time()
    log.info(f"tiktok: ملف الكوكيز {'موجود ✓' if _cookiefile_for('tiktok') else 'مش موجود ✗'}")
    ex = ThreadPoolExecutor(max_workers=2)
    futs = {
        ex.submit(_ytdlp_download, url, "tiktok", quality): "yt-dlp",
        ex.submit(_tiktok_via_tikwm, url, quality): "tikwm",
    }
    winner_fut, fail_msg = None, None
    try:
        for f in as_completed(futs, timeout=TIKTOK_RACE_TIMEOUT):
            try:
                r = f.result()
            except Exception:
                r = None
            if r and r.get("success"):
                winner_fut = f
                break
            if futs[f] == "yt-dlp" and r:
                fail_msg = r.get("message")
    except TimeoutError:
        log.warning(f"⏱ tiktok: السباق خلص بعد {TIKTOK_RACE_TIMEOUT}s من غير نتيجة")
    ex.shutdown(wait=False)
    for f in futs:
        if f is not winner_fut:
            f.add_done_callback(_discard_future)

    if winner_fut is not None:
        log.info(f"⏱ tiktok: فاز {futs[winner_fut]} في {time.time()-t0:.1f}s")
        return winner_fut.result()

    photos = _download_photos_ytdlp(url, "tiktok")
    if photos["success"]:
        log.info(f"⏱ tiktok: صور في {time.time()-t0:.1f}s")
        return photos
    log.info(f"⏱ tiktok: فشلت كل الطرق في {time.time()-t0:.1f}s")
    return {"success": False, "message": fail_msg or "تعذّر تحميل الرابط ده"}

def dl_instagram(url: str, quality="hd") -> Dict:
    url = url.split("?")[0].rstrip("/") + "/"
    # فحص خفيف الأول (بدون تحميل) يحدد فيديو ولا صور — عشان منشورات الصور
    # متعملش 5 محاولات فيديو فاشلة الأول (كانت بتستهلك حد الطلبات بسرعة)
    photos = _download_photos_ytdlp(url, "instagram")
    if photos["success"]:
        return photos
    return _ytdlp_download(url, "instagram", quality)

def dl_youtube(url: str, quality="720p") -> Dict:
    return _ytdlp_download(url, "youtube", quality, audio_only=(quality == "audio"))

def dl_twitter(url: str, quality="hd") -> Dict:
    url = url.replace("x.com", "twitter.com")
    photos = _download_photos_ytdlp(url, "twitter")
    if photos["success"]:
        return photos
    return _ytdlp_download(url, "twitter", quality)

def dl_facebook(url: str, quality="hd") -> Dict:
    url = url.split("?")[0].strip()
    return _ytdlp_download(url, "facebook", quality)

def dl_vimeo(url: str, quality="720p") -> Dict:
    return _ytdlp_download(url, "vimeo", quality, audio_only=(quality == "audio"))

def dl_dailymotion(url: str, quality="720p") -> Dict:
    return _ytdlp_download(url, "dailymotion", quality, audio_only=(quality == "audio"))

def dl_reddit(url: str, quality="hd") -> Dict:
    return _ytdlp_download(url, "reddit", quality)

def dl_twitch(url: str, quality="720p") -> Dict:
    return _ytdlp_download(url, "twitch", quality, audio_only=(quality == "audio"))

def dl_soundcloud(url: str, quality="audio") -> Dict:
    return _ytdlp_download(url, "soundcloud", quality, audio_only=True)

def dl_pinterest(url: str, quality="hd") -> Dict:
    # فيديو الـ pin الأول، ولو مفيش فيديو نجرب الصور
    result = _ytdlp_download(url, "pinterest", quality)
    if not result["success"]:
        photos = _download_photos_ytdlp(url, "pinterest")
        if photos["success"]:
            return photos
    return result

DL_MAP = {
    "tiktok":      dl_tiktok,
    "instagram":   dl_instagram,
    "youtube":     dl_youtube,
    "twitter":     dl_twitter,
    "facebook":    dl_facebook,
    "vimeo":       dl_vimeo,
    "dailymotion": dl_dailymotion,
    "reddit":      dl_reddit,
    "twitch":      dl_twitch,
    "soundcloud":  dl_soundcloud,
    "pinterest":   dl_pinterest,
}

# جودة تلقائية عالية لكل منصة — تحميل فوري بدون قائمة اختيار
DEFAULT_QUALITY = {
    "tiktok": "hd", "instagram": "hd", "twitter": "hd",
    "facebook": "hd", "reddit": "hd",
    "youtube": "720p", "vimeo": "720p", "dailymotion": "720p", "twitch": "720p",
    "soundcloud": "audio", "pinterest": "hd",
}

def _download_best(url: str, platform: str) -> Dict:
    """لزر 'جودة أعلى' — يجيب أعلى جودة متاحة فعلياً بدون سقف ارتفاع.
    لـ TikTok بيتخطى tikwm (ثابت دايماً على HD) وبيروح لـ yt-dlp مباشرة
    عشان الزر يجيب حاجة مختلفة فعلاً مش نفس الفيديو التاني."""
    if platform == "tiktok":
        return _ytdlp_download(url, "tiktok", "best")
    return DL_MAP.get(platform, lambda u, q: {"success": False, "message": "منصة غير مدعومة"})(url, "best")

def _extract_audio_ffmpeg(video_path: str) -> Optional[str]:
    """يفصل الصوت عن الفيديو محلياً عبر ffmpeg — مجاني 100%، فوري، وبدون أي
    موقع خارجي أو إعلانات. أسرع وأوثق من أي خدمة تحويل أونلاين لأنه بيشتغل
    على نفس السيرفر بدون رفع/تنزيل زيادة من الإنترنت."""
    try:
        base, _ = os.path.splitext(video_path)
        audio_path = f"{base}_audio.mp3"
        cmd = [FFMPEG_BIN, "-y", "-i", video_path, "-vn",
               "-acodec", "libmp3lame", "-b:a", "320k", audio_path]
        proc = subprocess.run(cmd, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=YTDL_TIMEOUT)
        if proc.returncode == 0 and os.path.exists(audio_path) and os.path.getsize(audio_path) > 0:
            return audio_path
        return None
    except Exception as e:
        log.warning(f"ffmpeg audio extract failed: {str(e)[:150]}")
        return None

def detect(url: str) -> str:
    u = url.lower()
    if any(x in u for x in ["tiktok.com","vm.tiktok","vt.tiktok"]): return "tiktok"
    if any(x in u for x in ["pinterest.com", "pin.it"]):               return "pinterest"
    if any(x in u for x in ["instagram.com","instagr.am"]):           return "instagram"
    if any(x in u for x in ["youtube.com","youtu.be"]):               return "youtube"
    if any(x in u for x in ["twitter.com","x.com","t.co"]):           return "twitter"
    if any(x in u for x in ["facebook.com","fb.watch","fb.com"]):     return "facebook"
    if any(x in u for x in ["vimeo.com", "player.vimeo"]):            return "vimeo"
    if any(x in u for x in ["dailymotion.com", "dai.ly"]):            return "dailymotion"
    if any(x in u for x in ["reddit.com/r/", "redd.it"]):             return "reddit"
    if any(x in u for x in ["twitch.tv", "clips.twitch"]):            return "twitch"
    if any(x in u for x in ["soundcloud.com"]):                       return "soundcloud"
    return "unknown"

# ══════════════════════════════════════════════════════════════
#  🤖  البوت
# ══════════════════════════════════════════════════════════════
def _resilient_session() -> requests.Session:
    s = requests.Session()
    retry = Retry(
        total=7,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET", "POST"],
        raise_on_status=False,
    )
    adapter = HTTPAdapter(
        max_retries=retry,
        pool_connections=20,
        pool_maxsize=30,
    )
    s.mount("https://", adapter)
    s.mount("http://",  adapter)
    return s

import telebot.apihelper as _tapi
_tapi.SESSION = _resilient_session()

from telebot import apihelper
# لو تيليجرام محجوب عندك ومحتاج بروكسي، فعّل السطر ده بعد ما تشغّل Tor أو أي SOCKS proxy محلي.
# سايبها متعطلة افتراضياً عشان البوت يشتغل ويتصل على طول من غير ما يحتاج أي إعداد إضافي.
# apihelper.proxy = {"https": "socks5h://127.0.0.1:9050"}
bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML", num_threads=8)
BOT_ID = 0  # يتجهز في main()
BOT_USERNAME = ""  # يتجهز تلقائياً في main() وقت التشغيل — يُستخدم في رابط الترقية

def guard(fn):
    @wraps(fn)
    def wrapper(m, *a, **kw):
        obj  = m if hasattr(m, "from_user") else m.message
        user = obj.from_user
        upsert_user(user)
        u = get_user(user.id)
        if u and u.get("is_banned"):
            bot.reply_to(obj, f"{UI.LOCK}  حسابك موقوف\n{UI.DIV_THIN}\n\n{u.get('ban_reason','') or 'تواصل مع الدعم'}")
            return
        return fn(m, *a, **kw)
    return wrapper

def admin_only(fn):
    @wraps(fn)
    def wrapper(m, *a, **kw):
        uid = m.from_user.id if hasattr(m,"from_user") else m.message.from_user.id
        if uid not in ADMIN_IDS:
            bot.reply_to(m if hasattr(m,"from_user") else m.message,
                         f"{UI.LOCK}  أوامر الإدارة فقط")
            return
        return fn(m, *a, **kw)
    return wrapper

def check_sub(uid: int) -> bool:
    if not CHANNEL_USERNAME:
        return True
    try:
        s = bot.get_chat_member(CHANNEL_USERNAME, uid).status
        return s in ["member","administrator","creator"]
    except:
        return True

# ── الأوامر ────────────────────────────────────────────────────

@bot.message_handler(commands=["start"])
@guard
def cmd_start(m: Message):
    uid     = m.from_user.id
    parts   = m.text.split(maxsplit=1)
    payload = parts[1].strip() if len(parts) > 1 else ""

    if payload == "vip":
        with db() as c:
            c.execute("UPDATE users SET is_vip=1 WHERE user_id=?", (uid,))

    u   = get_user(uid)
    txt = Messages.welcome(
        m.from_user.first_name or "مستخدم",
        uid,
        bool(u.get("is_vip")),
        u.get("daily_used", 0),
        VIP_DAILY if u.get("is_vip") else FREE_DAILY
    )
    bot.send_message(m.chat.id, txt,
                     reply_markup=Keyboards.main_menu(bool(u.get("is_vip")), uid, m.from_user.username or ""))

@bot.message_handler(commands=["stats"])
@guard
def cmd_stats(m: Message):
    uid = m.from_user.id
    reset_daily(uid)
    u = get_user(uid)
    with db() as c:
        plats   = c.execute("SELECT platform, COUNT(*) as cnt FROM downloads WHERE user_id=? GROUP BY platform ORDER BY cnt DESC", (uid,)).fetchall()
        g_users = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        g_total = c.execute("SELECT COALESCE(SUM(downloads),0) FROM users").fetchone()[0]
    bot.reply_to(m, Messages.stats(u, [dict(p) for p in plats], g_users, g_total))

def _send_admin_panel(chat_id: int):
    admin_list = _excluded_ids()
    with db() as c:
        stats = {
            "users":     c.execute(f"SELECT COUNT(*) FROM users WHERE user_id NOT IN ({admin_list})").fetchone()[0],
            "total_dl":  c.execute("SELECT COALESCE(SUM(downloads),0) FROM users").fetchone()[0],
            "vip":       c.execute("SELECT COUNT(*) FROM users WHERE is_vip=1").fetchone()[0],
            "banned":    c.execute("SELECT COUNT(*) FROM users WHERE is_banned=1").fetchone()[0],
            "cache":     c.execute("SELECT COUNT(*) FROM cache").fetchone()[0],
            "new_today": c.execute(f"SELECT COUNT(*) FROM users WHERE date(joined_at)=date('now') AND user_id NOT IN ({admin_list})").fetchone()[0],
            "dl_today":  c.execute("SELECT COUNT(*) FROM downloads WHERE date(created_at)=date('now')").fetchone()[0],
            "top_platforms": "",
        }
        plats = c.execute("SELECT platform, COUNT(*) as n FROM downloads GROUP BY platform ORDER BY n DESC LIMIT 5").fetchall()
        stats["top_platforms"] = "\n".join(
            f"  {UI.PLATFORM.get(p['platform'],'▪')}  {UI.PLATFORM_NAME.get(p['platform'],p['platform'])}   {p['n']:,}"
            for p in plats
        ) or "  لا يوجد بعد"
    bot.send_message(chat_id, Messages.admin_panel(stats), reply_markup=Keyboards.admin_panel())

@bot.message_handler(commands=["admin"])
@admin_only
def cmd_admin(m: Message):
    _send_admin_panel(m.chat.id)

@bot.message_handler(commands=["broadcast"])
@admin_only
def cmd_broadcast(m: Message):
    text = m.text.replace("/broadcast","",1).strip()
    if not text:
        bot.reply_to(m, f"<code>/broadcast نص الرسالة</code>")
        return
    with db() as c:
        users = c.execute("SELECT user_id FROM users WHERE is_banned=0").fetchall()
    smsg = bot.reply_to(m, f"{UI.UPLOAD}  جاري الإرسال لـ {len(users)} مستخدم...")
    sent = fail = 0
    for u in users:
        try:
            bot.send_message(u["user_id"], f"<b>إعلان</b>\n{UI.DIV_THIN}\n\n{text}")
            sent += 1
        except:
            fail += 1
        time.sleep(0.04)
    bot.edit_message_text(
        f"{UI.SUCCESS}  اكتمل الإرسال\n{UI.DIV_THIN}\n\nوصل   {sent:,}\nفشل   {fail:,}",
        smsg.chat.id, smsg.message_id
    )

@bot.message_handler(commands=["ban","unban","vip","unvip"])
@admin_only
def cmd_mod(m: Message):
    cmd   = m.text.split()[0][1:]
    parts = m.text.split(maxsplit=2)
    if len(parts) < 2:
        bot.reply_to(m, f"<code>/{cmd} آيدي_أو_يوزر_العميل [سبب]</code>")
        return
    tid = resolve_user(parts[1])
    if not tid:
        bot.reply_to(m, f"{UI.ERROR}  معرفتش ألاقي العميل ده — لازم يكون بدأ محادثة مع البوت قبل كده")
        return
    reason = parts[2] if len(parts) > 2 else ""
    actions = {
        "ban":   ("is_banned=1, ban_reason=?", reason or "مخالفة القواعد"),
        "unban": ("is_banned=0, ban_reason=''", ""),
        "vip":   ("is_vip=1", ""),
        "unvip": ("is_vip=0", ""),
    }
    field, val = actions[cmd]
    with db() as c:
        if val:
            c.execute(f"UPDATE users SET {field} WHERE user_id=?", (val, tid))
        else:
            c.execute(f"UPDATE users SET {field} WHERE user_id=?", (tid,))
    labels = {"ban":"حظر","unban":"رفع حظر","vip":"ترقية VIP","unvip":"إلغاء VIP"}
    bot.reply_to(m, f"{UI.SUCCESS}  {labels[cmd]} العميل {tid}")

# ── استقبال ردود لوحة تحكم المالك (ترقية عميل / بث رسالة) ───────

def _admin_upgrade_receive(m: Message):
    if m.from_user.id not in ADMIN_IDS:
        return
    tid = resolve_user(m.text or "")
    if not tid:
        bot.reply_to(m, f"{UI.ERROR}  معرفتش ألاقي العميل ده — لازم يكون بدأ محادثة مع البوت قبل كده")
        return
    with db() as c:
        c.execute("UPDATE users SET is_vip=1 WHERE user_id=?", (tid,))
    bot.reply_to(m, f"{UI.SUCCESS}  اترقّى العميل <code>{tid}</code> لـ Premium ({VIP_DAILY} تحميل يومياً)")

def _admin_broadcast_receive(m: Message):
    if m.from_user.id not in ADMIN_IDS:
        return
    text = (m.text or "").strip()
    if not text:
        bot.reply_to(m, "الرسالة فاضية، جرب تاني.")
        return
    with db() as c:
        users = c.execute("SELECT user_id FROM users WHERE is_banned=0").fetchall()
    smsg = bot.reply_to(m, f"{UI.UPLOAD}  جاري الإرسال لـ {len(users)} مستخدم...")
    sent = fail = 0
    for u in users:
        try:
            bot.send_message(u["user_id"], f"<b>إعلان</b>\n{UI.DIV_THIN}\n\n{text}")
            sent += 1
        except:
            fail += 1
        time.sleep(0.04)
    bot.edit_message_text(
        f"{UI.SUCCESS}  اكتمل الإرسال\n{UI.DIV_THIN}\n\nوصل   {sent:,}\nفشل   {fail:,}",
        smsg.chat.id, smsg.message_id
    )

# ── معالج الروابط ─────────────────────────────────────────────

@bot.message_handler(func=lambda m: m.text and re.search(r"https?://", m.text))
@guard
def handle_url(m: Message):
    uid      = m.from_user.id
    url      = m.text.strip().split()[0]
    platform = detect(url)

    if CHANNEL_USERNAME and not check_sub(uid):
        bot.reply_to(m, f"{UI.LOCK}  الاشتراك مطلوب\n{UI.DIV_THIN}\n\nاشترك في قناتنا للاستمرار",
                     reply_markup=Keyboards.subscribe(CHANNEL_USERNAME))
        return

    if platform == "unknown":
        bot.reply_to(m, f"{UI.ERROR}  منصة غير مدعومة\n{UI.DIV_THIN}\n\nالمدعوم: TikTok · Instagram · YouTube · Twitter · Facebook · Vimeo · Dailymotion · Reddit · Twitch · SoundCloud")
        return

    ok, used, limit = can_download(uid)
    if not ok:
        u = get_user(uid)
        kb = InlineKeyboardMarkup()
        kb.add(StyledButton("◈ ترقية إلى Premium", callback_data="vip"))
        bot.reply_to(m, Messages.limit_reached(used, limit, bool(u.get("is_vip"))), reply_markup=kb)
        return

    if is_spam(uid):
        bot.reply_to(m, f"⏳  انتظر {SPAM_SEC} ثوانٍ بين كل طلب")
        return

    h = save_link(url, platform)

    cached = from_cache(url)
    if cached:
        try:
            cap = Messages.cache_caption(platform, cached.get("title",""),
                                          cached.get("size_mb",0), cached.get("quality",""))
            if cached.get("quality") == "audio":
                bot.send_audio(m.chat.id, cached["file_id"], caption=cap)
            else:
                bot.send_video(m.chat.id, cached["file_id"], caption=cap,
                               reply_markup=Keyboards.post_download(h))
            log_download(uid, platform, url, cached.get("title",""),
                         cached.get("size_mb",0), cached.get("quality",""), 0, cached=True)
        except:
            pass
        return

    start_download(m, uid, url, platform, h)

# ── تحميل تلقائي فوري (بدون قائمة جودة) ─────────────────────────

def _send_photo_album(chat_id: int, local_paths: List[str], caption: str):
    """يرسل الصور كألبوم واحد (بحد أقصى 10 لكل رسالة زي حد تيليجرام) وينظف الملفات بعدها."""
    opened = []
    try:
        for i in range(0, len(local_paths), 10):
            batch = local_paths[i:i + 10]
            media = []
            for j, p in enumerate(batch):
                f = open(p, "rb")
                opened.append(f)
                media.append(InputMediaPhoto(f, caption=caption) if (i == 0 and j == 0) else InputMediaPhoto(f))
            bot.send_media_group(chat_id, media)
    finally:
        for f in opened:
            try:
                f.close()
            except:
                pass
        for p in local_paths:
            try:
                os.remove(p)
            except:
                pass

def start_download(m: Message, uid: int, url: str, platform: str, h: str):
    quality = DEFAULT_QUALITY.get(platform, "hd")
    smsg = bot.reply_to(m, Messages.downloading(platform, quality))

    def run():
        t0 = time.time()
        try:
            result = DL_MAP.get(platform, lambda u, q: {"success":False,"message":"منصة غير مدعومة"})(url, quality)
            took   = time.time() - t0

            if not result["success"]:
                bot.edit_message_text(Messages.error(result["message"]), smsg.chat.id, smsg.message_id)
                return

            # منشور صور (كاروسيل/سلايدشو) بدل فيديو عادي
            if result.get("images"):
                try:
                    bot.edit_message_text(Messages.uploading(platform, quality), smsg.chat.id, smsg.message_id)
                except:
                    pass
                cap = Messages.photo_caption(platform, result.get("title", ""))
                _send_photo_album(m.chat.id, result["images"], cap)
                log_download(uid, platform, url, result.get("title",""), 0, "صور", took)
                try:
                    bot.delete_message(smsg.chat.id, smsg.message_id)
                except:
                    pass
                log.info(f"✓ {uid} {platform} صور {took:.1f}s")
                return


            cap = Messages.success_caption(
                platform, result.get("title",""), result.get("author",""),
                result.get("size_mb",0), quality, result.get("duration",0)
            )
            fpath         = result["file"]
            is_audio_only = result.get("ext") == "mp3"
            sent          = None

            with open(fpath, "rb") as f:
                if is_audio_only:
                    sent = bot.send_audio(m.chat.id, f, caption=cap, title=result.get("title",""))
                else:
                    sent = bot.send_video(m.chat.id, f, caption=cap, supports_streaming=True,
                                          reply_markup=Keyboards.post_download(h))

            fid = None
            if sent:
                if getattr(sent, "video", None):
                    fid = sent.video.file_id
                elif getattr(sent, "audio", None):
                    fid = sent.audio.file_id
            if fid:
                to_cache(url, fid, platform, result.get("title",""), result.get("size_mb",0), quality)

            log_download(uid, platform, url, result.get("title",""), result.get("size_mb",0), quality, took)

            # فصل الصوت محلياً عبر ffmpeg وتجهيزه مقدماً لزر "تحميل الصوت فقط"
            if not is_audio_only:
                apath = _extract_audio_ffmpeg(fpath)
                if apath:
                    set_audio_path(h, apath)

            try:
                os.remove(fpath)
            except:
                pass
            try:
                bot.delete_message(smsg.chat.id, smsg.message_id)
            except:
                pass

            log.info(f"✓ {uid} {platform} {quality} {took:.1f}s")

        except Exception as e:
            log.error(f"start_download error: {e}")
            try:
                bot.edit_message_text(Messages.error(str(e)[:100]), smsg.chat.id, smsg.message_id)
            except:
                pass

    threading.Thread(target=run, daemon=True).start()

# ── callback: زر تحميل الصوت فقط ────────────────────────────────

@bot.callback_query_handler(func=lambda c: c.data.startswith("audio|"))
def cb_audio_only(c: CallbackQuery):
    h    = c.data.split("|", 1)[1]
    link = get_link(h)

    if not link:
        bot.answer_callback_query(c.id, "انتهت صلاحية الرابط، أرسله مجدداً", show_alert=True)
        return

    bot.answer_callback_query(c.id, "🎵 جاري تجهيز الصوت...")

    def run():
        try:
            # 1) صوت متكاش من قبل على سيرفرات تيليجرام — إرسال فوري بدون أي معالجة
            if link.get("audio_fid"):
                bot.send_audio(c.message.chat.id, link["audio_fid"],
                               caption=Messages.audio_caption(link["platform"]))
                return

            # 2) ملف صوت محلي لسه موجود من التحميل الأخير (تم فصله وقت تحميل الفيديو)
            apath = link.get("audio_path") or ""
            if apath and os.path.exists(apath):
                with open(apath, "rb") as f:
                    sent = bot.send_audio(c.message.chat.id, f,
                                          caption=Messages.audio_caption(link["platform"]))
                if sent and getattr(sent, "audio", None):
                    set_audio_fid(h, sent.audio.file_id)
                try:
                    os.remove(apath)
                except:
                    pass
                return

            # 3) لا كاش ولا ملف محلي (مثلاً فيديو جه من كاش قديم) — نجيب الصوت من المصدر مباشرة
            result = _ytdlp_download(link["url"], link["platform"], "audio", audio_only=True)
            if not result.get("success"):
                bot.send_message(c.message.chat.id, Messages.error(result.get("message","تعذّر استخراج الصوت")))
                return

            with open(result["file"], "rb") as f:
                sent = bot.send_audio(c.message.chat.id, f,
                                      caption=Messages.audio_caption(link["platform"]),
                                      title=result.get("title",""))
            if sent and getattr(sent, "audio", None):
                set_audio_fid(h, sent.audio.file_id)
            try:
                os.remove(result["file"])
            except:
                pass

        except Exception as e:
            log.error(f"cb_audio_only error: {e}")
            try:
                bot.send_message(c.message.chat.id, Messages.error(str(e)[:100]))
            except:
                pass

    threading.Thread(target=run, daemon=True).start()

# ── callback: زر جودة أعلى ──────────────────────────────────────

@bot.callback_query_handler(func=lambda c: c.data.startswith("voice|"))
def cb_voice(c: CallbackQuery):
    h    = c.data.split("|", 1)[1]
    link = get_link(h)
    uid  = c.from_user.id
    chat = c.message.chat.id

    if not link:
        bot.answer_callback_query(c.id, "انتهت صلاحية الرابط، أرسله مجدداً", show_alert=True)
        return

    ok, used, limit = can_download(uid)
    if not ok:
        bot.answer_callback_query(c.id, f"وصلت للحد اليومي ({limit})", show_alert=True)
        return

    bot.answer_callback_query(c.id, "🎙 جاري تجهيز البصمة...")

    def run():
        src, src_is_temp, ogg = None, False, None
        try:
            apath = link.get("audio_path") or ""
            if apath and os.path.exists(apath):
                src = apath
            else:
                res = _ytdlp_download(link["url"], link["platform"], "audio", audio_only=True)
                if not res.get("success"):
                    bot.send_message(chat, Messages.error(res.get("message", "تعذّر تجهيز الصوت")))
                    return
                src, src_is_temp = res["file"], True

            # تيليجرام بتعرض البصمة بصيغة OGG/Opus بس، فبنحول بـ Opus 192kbps (جودة عالية جداً)
            ogg = os.path.splitext(src)[0] + "_voice.ogg"
            cmd = [FFMPEG_BIN, "-y", "-i", src, "-vn",
                   "-c:a", "libopus", "-b:a", "192k", "-application", "audio", ogg]
            proc = subprocess.run(cmd, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL, timeout=YTDL_TIMEOUT)
            if proc.returncode != 0 or not os.path.exists(ogg) or os.path.getsize(ogg) == 0:
                bot.send_message(chat, Messages.error("تعذّر تحويل الصوت لبصمة"))
                return

            with open(ogg, "rb") as f:
                bot.send_voice(chat, f, caption=Messages.audio_caption(link["platform"]))
            log_download(uid, link["platform"], link["url"], "بصمة", 0, "voice", 0)

        except Exception as e:
            log.error(f"cb_voice error: {e}")
            try:
                bot.send_message(chat, Messages.error(str(e)[:100]))
            except:
                pass
        finally:
            for p in [ogg] + ([src] if src_is_temp else []):
                if p and os.path.exists(p):
                    try:
                        os.remove(p)
                    except:
                        pass

    threading.Thread(target=run, daemon=True).start()

@bot.callback_query_handler(func=lambda c: c.data.startswith("best|"))
def cb_best_quality(c: CallbackQuery):
    h    = c.data.split("|", 1)[1]
    link = get_link(h)
    uid  = c.from_user.id

    if not link:
        bot.answer_callback_query(c.id, "انتهت صلاحية الرابط، أرسله مجدداً", show_alert=True)
        return

    ok, used, limit = can_download(uid)
    if not ok:
        bot.answer_callback_query(c.id, f"وصلت للحد اليومي ({limit})", show_alert=True)
        return

    bot.answer_callback_query(c.id, "⬆️ جاري تحميل أعلى جودة متاحة...")
    platform = link["platform"]
    url      = link["url"]
    smsg     = bot.send_message(c.message.chat.id, Messages.downloading(platform, "أعلى جودة"))

    def run():
        t0 = time.time()
        try:
            result = _download_best(url, platform)
            took   = time.time() - t0

            if not result["success"]:
                bot.edit_message_text(Messages.error(result["message"]), smsg.chat.id, smsg.message_id)
                return

            try:
                bot.edit_message_text(Messages.uploading(platform, "أعلى جودة"), smsg.chat.id, smsg.message_id)
            except:
                pass

            cap = Messages.success_caption(
                platform, result.get("title",""), result.get("author",""),
                result.get("size_mb",0), "أعلى جودة متاحة", result.get("duration",0)
            )
            fpath = result["file"]
            with open(fpath, "rb") as f:
                bot.send_video(c.message.chat.id, f, caption=cap, supports_streaming=True)

            log_download(uid, platform, url, result.get("title",""), result.get("size_mb",0), "best", took)

            try:
                os.remove(fpath)
            except:
                pass
            try:
                bot.delete_message(smsg.chat.id, smsg.message_id)
            except:
                pass

            log.info(f"✓ {uid} {platform} best {took:.1f}s")

        except Exception as e:
            log.error(f"cb_best_quality error: {e}")
            try:
                bot.edit_message_text(Messages.error(str(e)[:100]), smsg.chat.id, smsg.message_id)
            except:
                pass

    threading.Thread(target=run, daemon=True).start()

# ── callbacks عامة ────────────────────────────────────────────

@bot.callback_query_handler(func=lambda c: True)
def cb_general(c: CallbackQuery):
    d = c.data

    if d == "stats":
        bot.answer_callback_query(c.id)
        cmd_stats(c.message)

    elif d == "check_sub":
        if check_sub(c.from_user.id):
            bot.answer_callback_query(c.id, "✓ تم التحقق، شكراً!", show_alert=True)
            try:
                bot.delete_message(c.message.chat.id, c.message.message_id)
            except:
                pass
        else:
            bot.answer_callback_query(c.id, "لم تشترك بعد", show_alert=True)

    elif d == "vip":
        bot.answer_callback_query(c.id,
            f"◈ Premium\n{VIP_DAILY} تحميل يومياً\nتواصل مع الإدارة للترقية",
            show_alert=True)

    elif d == "guide":
        bot.answer_callback_query(c.id,
            "أرسل رابط الفيديو من أي منصة مباشرة\nهيوصلك أوتوماتيك مع زر تحميل الصوت تحته",
            show_alert=True)

    elif d == "open_admin" and c.from_user.id in ADMIN_IDS:
        bot.answer_callback_query(c.id)
        _send_admin_panel(c.message.chat.id)

    elif d == "adm_upgrade" and c.from_user.id in ADMIN_IDS:
        bot.answer_callback_query(c.id)
        msg = bot.send_message(c.message.chat.id, "ابعت آيدي العميل أو يوزره (مثال: 123456789 أو @username):")
        bot.register_next_step_handler(msg, _admin_upgrade_receive)

    elif d == "adm_broadcast" and c.from_user.id in ADMIN_IDS:
        bot.answer_callback_query(c.id)
        msg = bot.send_message(c.message.chat.id, "ابعت نص رسالة البث اللي عايز ترسلها لكل المستخدمين:")
        bot.register_next_step_handler(msg, _admin_broadcast_receive)

    elif d == "adm_invite" and c.from_user.id in ADMIN_IDS:
        bot.answer_callback_query(c.id)
        if BOT_USERNAME:
            link = f"https://t.me/{BOT_USERNAME}?start=vip"
            bot.send_message(c.message.chat.id,
                             f"<b>رابط ترقية تلقائي</b>\n{UI.DIV_THIN}\n\n"
                             f"أي عميل يفتح البوت من الرابط ده هيتترقى Premium فوراً "
                             f"({VIP_DAILY} تحميل يومياً):\n\n<code>{link}</code>\n\n"
                             f"<i>سيبه بينك وبين العميل بس — أي حد يفتحه هيترقى تلقائي</i>")
        else:
            bot.send_message(c.message.chat.id, f"{UI.ERROR}  تعذّر تجهيز الرابط، جرب تاني بعد شوية")

    elif d == "adm_update" and c.from_user.id in ADMIN_IDS:
        bot.answer_callback_query(c.id, "🔄 جاري تحديث المكاتب...")
        chat = c.message.chat.id
        def _run_update():
            res = _update_libraries()
            changed = {p: v for p, v in res.items() if v[0] != v[1]}
            lines = "\n".join(f"• {p}: {o} → {n}" for p, (o, n) in res.items())
            if changed:
                bot.send_message(chat, f"✅ تم التحديث\n{UI.DIV_THIN}\n{lines}\n\n🔁 البوت هيعيد تشغيل نفسه دلوقتي")
                time.sleep(3)
                _restart_process()
            else:
                bot.send_message(chat, f"✅ كل المكاتب على آخر نسخة\n{UI.DIV_THIN}\n{lines}")
        threading.Thread(target=_run_update, daemon=True).start()

    elif d == "adm_cache" and c.from_user.id in ADMIN_IDS:
        with db() as conn:
            n = conn.execute("SELECT COUNT(*) FROM cache").fetchone()[0]
            conn.execute("DELETE FROM cache")
        bot.answer_callback_query(c.id, f"✓ تم حذف {n} رابط من الكاش", show_alert=True)

    elif d == "adm_users" and c.from_user.id in ADMIN_IDS:
        ex = _excluded_ids()
        with db() as conn:
            rows = conn.execute(f"""SELECT full_name, username, downloads, joined_at
                                    FROM users WHERE user_id NOT IN ({ex})
                                    ORDER BY joined_at DESC LIMIT 30""").fetchall()
            total = conn.execute(f"SELECT COUNT(*) FROM users WHERE user_id NOT IN ({ex})").fetchone()[0]
        lines = []
        for i, u in enumerate(rows, 1):
            name   = _html.escape(u["full_name"] or "بدون اسم")
            handle = _ltr(f"@{u['username']}") if u["username"] else "بدون يوزر"
            joined = _ltr((u["joined_at"] or "")[:10])
            lines.append(f"{i}. <b>{name}</b>  {handle}\n     {u['downloads']} تحميل  ·  {joined}")
        body = "\n\n".join(lines) or "لا يوجد عملاء بعد"
        bot.send_message(c.message.chat.id,
                         f"👥 <b>العملاء</b>  ·  الإجمالي {total}\n{UI.DIV_THIN}\n\n{body}")
        bot.answer_callback_query(c.id)
    elif d == "adm_links" and c.from_user.id in ADMIN_IDS:
        with db() as conn:
            rows = conn.execute("""SELECT d.user_id, u.username, u.full_name, d.platform, d.url, d.created_at
                                   FROM downloads d LEFT JOIN users u ON u.user_id = d.user_id
                                   ORDER BY d.created_at DESC LIMIT 15""").fetchall()
        blocks = []
        for r in rows:
            who   = _ltr(f"@{r['username']}") if r["username"] else _html.escape(r["full_name"] or str(r["user_id"]))
            when  = _ltr((r["created_at"] or "")[:16])
            icon  = UI.PLATFORM.get(r["platform"], "▪")
            url   = r["url"] or ""
            short = _html.escape(url[:60] + ("…" if len(url) > 60 else ""))
            blocks.append(f"{icon} {who}  ·  {when}\n{_ltr(short)}")
        text = "\n\n".join(blocks) or "لا يوجد تحميلات بعد"
        bot.send_message(c.message.chat.id, f"🧾 <b>آخر التحميلات</b>\n{UI.DIV_THIN}\n\n{text}")
        bot.answer_callback_query(c.id)
    elif d == "adm_report" and c.from_user.id in ADMIN_IDS:
        with db() as conn:
            week = conn.execute("""SELECT date(created_at) as d, COUNT(*) as n
                                   FROM downloads WHERE created_at >= date('now','-7 days')
                                   GROUP BY d ORDER BY d""").fetchall()
        lines = "\n".join(f"  {r['d']}   {r['n']:,}" for r in week) or "  لا يوجد بيانات"
        bot.send_message(c.message.chat.id,
                         f"<b>تقرير آخر 7 أيام</b>\n{UI.DIV_THIN}\n\n{lines}")
        bot.answer_callback_query(c.id)

# ══════════════════════════════════════════════════════════════
#  🚀  التشغيل
# ══════════════════════════════════════════════════════════════
def auto_cleanup():
    while True:
        try:
            now = time.time()
            for f in os.listdir(DL_DIR):
                fp = os.path.join(DL_DIR, f)
                if os.path.isfile(fp) and now - os.path.getmtime(fp) > 1800:
                    os.remove(fp)
        except:
            pass
        time.sleep(1800)

NETWORK_ERRORS = (
    "Connection aborted", "ConnectionError", "Network is unreachable",
    "Failed to establish", "Remote end closed", "Software caused connection abort",
    "ConnectionResetError", "BrokenPipeError", "103", "104", "110", "timed out",
    "NewConnectionError", "ProtocolError", "TimeoutError", "The write operation timed out"
)

def wait_for_internet():
    attempt = 0
    while True:
        try:
            requests.get("https://api.telegram.org", timeout=8)
            if attempt > 0:
                log.info("✅ عاد الإنترنت — استئناف البوت")
            return
        except Exception:
            attempt += 1
            wait = min(10 * attempt, 120)
            log.warning(f"📡 لا يوجد اتصال (محاولة {attempt}) — انتظار {wait}s...")
            time.sleep(wait)

# ── تحديث المكاتب من جوه البوت ──────────────────────────────────
UPDATE_PKGS = ["yt-dlp", "pyTelegramBotAPI", "requests", "imageio-ffmpeg", "curl_cffi"]

def _pkg_version(name: str) -> str:
    try:
        from importlib.metadata import version
        return version(name)
    except Exception:
        return "?"

def _pip_install_upgrade(timeout: int = 300) -> bool:
    for extra in (["--user"], []):
        cmd = ([sys.executable, "-m", "pip", "install", "--upgrade"] + extra +
               ["--quiet", "--disable-pip-version-check"] + UPDATE_PKGS)
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
            if r.returncode == 0:
                return True
            log.warning(f"pip upgrade ({'user' if extra else 'system'}) فشل: {(r.stderr or '')[-200:]}")
        except Exception as e:
            log.warning(f"pip upgrade exception: {str(e)[:150]}")
    return False

def _update_libraries() -> Dict[str, Tuple[str, str]]:
    before = {p: _pkg_version(p) for p in UPDATE_PKGS}
    _pip_install_upgrade()
    return {p: (before[p], _pkg_version(p)) for p in UPDATE_PKGS}

def _restart_process():
    log.info("🔁 إعادة تشغيل البوت لتحميل المكاتب الجديدة...")
    os.environ["GHOST_SELF_UPDATED"] = "1"
    os.execv(sys.executable, [sys.executable] + sys.argv)

def _auto_update_loop():
    """كل 24 ساعة يشيك على التحديثات، ولو فيه تحديث يبلّغ الأدمن ويعيد التشغيل."""
    while True:
        time.sleep(24 * 3600)
        try:
            res = _update_libraries()
            changed = {p: v for p, v in res.items() if v[0] != v[1]}
            if changed:
                txt = ("🔄 تم تحديث المكاتب تلقائياً:\n"
                       + "\n".join(f"• {p}: {o} → {n}" for p, (o, n) in changed.items())
                       + "\n\nالبوت هيعيد تشغيل نفسه بعد دقيقة")
                for a in ADMIN_IDS:
                    try:
                        bot.send_message(a, txt)
                    except Exception:
                        pass
                time.sleep(60)
                _restart_process()
        except Exception as e:
            log.warning(f"التحديث التلقائي فشل: {str(e)[:150]}")

def _probe_button_style():
    """يتأكد وقت التشغيل إن مكتبة تيليجرام بتبعت حقل اللون فعلاً.
    لو لأ، الألوان بتتطفي بهدوء والأزرار بتفضل شغالة عادي."""
    global STYLE_SUPPORTED
    try:
        test = InlineKeyboardMarkup()
        test.add(StyledButton("t", callback_data="probe"))
        STYLE_SUPPORTED = '"style"' in test.to_json()
    except Exception as e:
        STYLE_SUPPORTED = False
        log.warning(f"ألوان الأزرار مش متاحة في المكتبة الحالية: {str(e)[:120]}")
    log.info(f"🎨 ألوان الأزرار: {'مفعّلة' if STYLE_SUPPORTED else 'معطّلة'}")

# ── التطبيق المصغّر: الواجهة بره (GitHub Pages) والتحميل هنا ───────
@bot.message_handler(commands=["app"])
@guard
def cmd_app(m: Message):
    if not MINI_APP_URL:
        bot.reply_to(m, Messages.error("التطبيق لسه مش متظبط — حط رابط الواجهة في MINI_APP_URL"))
        return
    kb = ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add(KeyboardButton("🎬 افتح التطبيق", web_app=WebAppInfo(url=MINI_APP_URL)))
    bot.send_message(m.chat.id, "اضغط الزرار، الصق الرابط، واختار فيديو أو صوت.", reply_markup=kb)

@bot.message_handler(content_types=["web_app_data"])
@guard
def handle_web_app(m: Message):
    uid = m.from_user.id
    try:
        data = json.loads(m.web_app_data.data)
    except Exception:
        bot.reply_to(m, Messages.error("بيانات التطبيق مش صحيحة"))
        return
    url      = (data.get("url") or "").strip()
    mode     = data.get("mode", "video")
    platform = detect(url)
    if platform == "unknown":
        bot.reply_to(m, Messages.error("المنصة دي مش مدعومة"))
        return
    ok, used, limit = can_download(uid)
    if not ok:
        u = get_user(uid) or {}
        bot.reply_to(m, Messages.limit_reached(used, limit, bool(u.get("is_vip"))))
        return
    if is_spam(uid):
        bot.reply_to(m, f"⏳  انتظر {SPAM_SEC} ثوانٍ بين كل طلب")
        return
    if mode == "audio":
        _send_audio_direct(m, uid, url, platform)
    else:
        start_download(m, uid, url, platform, save_link(url, platform))

def _send_audio_direct(m: Message, uid: int, url: str, platform: str):
    smsg = bot.reply_to(m, Messages.downloading(platform, "audio"))
    def run():
        t0 = time.time()
        try:
            res  = _ytdlp_download(url, platform, "audio", audio_only=True)
            took = time.time() - t0
            if not res.get("success"):
                bot.edit_message_text(Messages.error(res.get("message", "تعذّر تجهيز الصوت")),
                                      smsg.chat.id, smsg.message_id)
                return
            with open(res["file"], "rb") as f:
                bot.send_audio(m.chat.id, f, caption=Messages.audio_caption(platform),
                               title=res.get("title", ""))
            log_download(uid, platform, url, res.get("title", ""), res.get("size_mb", 0), "audio", took)
            try:
                os.remove(res["file"])
            except Exception:
                pass
            try:
                bot.delete_message(smsg.chat.id, smsg.message_id)
            except Exception:
                pass
        except Exception as e:
            log.error(f"web_app audio error: {e}")
            try:
                bot.edit_message_text(Messages.error(str(e)[:100]), smsg.chat.id, smsg.message_id)
            except Exception:
                pass
    threading.Thread(target=run, daemon=True).start()

def main():
    global BOT_USERNAME, BOT_ID
    _write_cookie_file("instagram", INSTAGRAM_COOKIES)
    _write_cookie_file("youtube", YOUTUBE_COOKIES)
    _write_cookie_file("tiktok", TIKTOK_COOKIES)
    _probe_button_style()
    try:
        _me = bot.get_me()
        BOT_ID = _me.id
        BOT_USERNAME = _me.username or ""
    except Exception as e:
        log.warning(f"تعذر جلب يوزر البوت تلقائياً: {e}")
        BOT_USERNAME = ""

    print(f"\n{'━'*52}")
    print(f"  👻  GHOST DOWNLOADER  ·  Premium Edition (Hardened)")
    print(f"{'━'*52}")
    print(f"  🤖 يوزر البوت   @{BOT_USERNAME or '—'}")
    print(f"  🚀 تحميل تلقائي فوري + زر فصل صوت محلي (ffmpeg) + كوكيز اختياري")
    print(f"  منصات    TikTok · Instagram · YouTube · Twitter · Facebook")
    print(f"           Vimeo · Dailymotion · Reddit · Twitch · SoundCloud")
    print(f"  حد مجاني  {FREE_DAILY}/يوم    │    Premium  {VIP_DAILY}/يوم")
    print(f"  قناة       {CHANNEL_USERNAME or 'معطلة'}")
    print(f"  المطور     {DEV_NAME}  ·  {DEV_USERNAME}")
    print(f"  مهلة التحميل  {YTDL_TIMEOUT} ثانية")
    print(f"  كوكيز      ضع ملفات في مجلد '{COOKIES_DIR}/' باسم المنصة (مثل instagram.txt)")
    print(f"{'━'*52}\n")

    threading.Thread(target=auto_cleanup, daemon=True).start()
    threading.Thread(target=_auto_update_loop, daemon=True).start()
    log.info(f"👻 GHOST is live [build {BUILD_VERSION}] — 10 Platforms via yt-dlp (timeout: {YTDL_TIMEOUT}s)")

    delay = 3

    while True:
        try:
            log.info("🔌 جاري الاتصال بـ Telegram...")
            bot.infinity_polling(
                timeout=60,
                long_polling_timeout=30,
                skip_pending=True,
                allowed_updates=["message", "callback_query"],
                restart_on_change=False,
            )
            delay = 3

        except KeyboardInterrupt:
            log.info("🛑 تم إيقاف البوت يدوياً")
            break

        except Exception as e:
            err = str(e)
            is_net = any(x in err for x in NETWORK_ERRORS)

            if is_net:
                log.warning(f"🌐 مشكلة اتصال — انتظار {delay}s ثم إعادة المحاولة")
                time.sleep(delay)
                delay = min(delay * 2, 60)
                wait_for_internet()
                delay = 3
            else:
                log.error(f"❌ خطأ: {err[:150]}")
                time.sleep(delay)
                delay = min(delay * 2, 60)

if __name__ == "__main__":
    main()

