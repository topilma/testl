"""Marvel Uzbek - 3 ta Telegram bot, bitta kod (aiogram 3). Premium versiya."""
import asyncio, json, logging, os, re
from html import escape
from urllib.parse import quote_plus

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from aiohttp import web
from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (BotCommand, BotCommandScopeChat, BufferedInputFile, CallbackQuery,
                           InlineKeyboardButton as IB, InlineKeyboardMarkup, KeyboardButton,
                           Message, ReplyKeyboardMarkup)
from aiogram.utils.keyboard import InlineKeyboardBuilder

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("bots")

TOKENS = [t.strip() for t in os.getenv("BOT_TOKENS", "").split(",") if t.strip()]
ADMIN_ID = int(os.getenv("ADMIN_ID", "5966473156"))
# Faqat shu bot ID'lari bilan ishga tushadi (boshqa odam o'z tokeni bilan ishlata olmaydi)
ALLOWED_BOT_IDS = {int(x) for x in os.getenv("ALLOWED_BOT_IDS", "9105852282,8887899450,9180234127").split(",")}
CHANNEL = os.getenv("CHANNEL", "avengers_doomsday_uzbek")
YT_URL = os.getenv("YT_URL", "https://www.youtube.com/@marveluzbek")
CHECK_SUB = os.getenv("CHECK_SUB", "1") == "1"
DATA_FILE = os.getenv("DATA_FILE", "data.json")
BIG = 20 * 1024 * 1024  # Bot API yuklab olish chegarasi
BOTS: list[Bot] = []

DEFAULT_FILMS = [
    "X-Men (2000) (Fox studiyasi filmi)", "X2: X-Men United (2003)",
    "Captain America: The First Avenger (2011)", "The Avengers (2012)",
    "Avengers: Infinity War (2018)", "Avengers: Endgame (2019)",
    "Loki (serial, 2021–2023)", "Shang-Chi and the Legend of the Ten Rings (2021)",
    "Spider-Man: No Way Home (2021)", "Doctor Strange in the Multiverse of Madness (2022)",
    "Black Panther: Wakanda Forever (2022)", "Deadpool & Wolverine (2024)",
    "Captain America: Brave New World (2025)", "Thunderbolts* (2025)",
    "The Fantastic Four: First Steps (2025)",
]
SEARCH = {"uz": "o'zbek tilida", "ru": "смотреть онлайн на русском", "en": "watch online"}
FLAG = {"uz": "🇺🇿", "ru": "🇷🇺", "en": "🇬🇧"}

T = {
    "uz": dict(
        welcome="🎬 <b>Xush kelibsiz, {name}!</b>\n\nAvengers: Doomsday olamiga sho'ng'ing — filmlar, treylerlar va yangiliklar shu yerda 👇",
        again="👋 Qaytganingiz bilan, <b>{name}</b>!",
        sub="🔐 <b>Deyarli tayyor!</b>\n\nBotdan foydalanish uchun kanallarimizga obuna bo'ling, so'ng <b>«Tekshirish»</b> tugmasini bosing 👇",
        tg="📢 Telegram kanal", yt="▶️ YouTube kanal", chk="✅ Tekshirish",
        nosub="❌ Hali Telegram kanalga obuna bo'lmagansiz", menu="🏠 <b>Bosh menyu</b>\nKerakli bo'limni tanlang 👇",
        films_btn="🎬 Doomsdaydan oldin ko'rish kerak", lang_btn="🌐 Til", back="⬅️ Orqaga", home="🏠 Bosh menyu",
        films="🎬 <b>Doomsdaydan oldin ko'rish kerak</b>\n\nFilmni tanlang — men uni sizga yuboraman 👇",
        pick="Bo'limni tanlang 👇", empty="📭 Bu bo'lim hozircha bo'sh.",
        soon="⏳ Bu film uchun aniq havola tez orada qo'shiladi.", search="🔎 Hozircha qidiruv natijasi:",
        watch="▶️ Ko'rish", link="🔗 Havola", na="⚠️ Fayl hozircha mavjud emas. Birozdan so'ng urinib ko'ring.",
        saved="✅ Til o'zgartirildi", ph="Bo'limni tanlang…"),
    "ru": dict(
        welcome="🎬 <b>Добро пожаловать, {name}!</b>\n\nПогрузитесь во вселенную Avengers: Doomsday — фильмы, трейлеры и новости здесь 👇",
        again="👋 С возвращением, <b>{name}</b>!",
        sub="🔐 <b>Почти готово!</b>\n\nПодпишитесь на наши каналы, затем нажмите <b>«Проверить»</b> 👇",
        tg="📢 Telegram канал", yt="▶️ YouTube канал", chk="✅ Проверить",
        nosub="❌ Вы ещё не подписались на Telegram канал", menu="🏠 <b>Главное меню</b>\nВыберите раздел 👇",
        films_btn="🎬 Что посмотреть перед Doomsday", lang_btn="🌐 Язык", back="⬅️ Назад", home="🏠 Главное меню",
        films="🎬 <b>Что посмотреть перед Doomsday</b>\n\nВыберите фильм — я отправлю его вам 👇",
        pick="Выберите раздел 👇", empty="📭 Этот раздел пока пуст.",
        soon="⏳ Точная ссылка на этот фильм скоро появится.", search="🔎 Пока результат поиска:",
        watch="▶️ Смотреть", link="🔗 Ссылка", na="⚠️ Файл пока недоступен. Попробуйте позже.",
        saved="✅ Язык изменён", ph="Выберите раздел…"),
    "en": dict(
        welcome="🎬 <b>Welcome, {name}!</b>\n\nDive into the world of Avengers: Doomsday — films, trailers and news are right here 👇",
        again="👋 Welcome back, <b>{name}</b>!",
        sub="🔐 <b>Almost there!</b>\n\nSubscribe to our channels, then tap <b>“Check”</b> 👇",
        tg="📢 Telegram channel", yt="▶️ YouTube channel", chk="✅ Check",
        nosub="❌ You haven't subscribed to the Telegram channel yet", menu="🏠 <b>Main menu</b>\nChoose a section 👇",
        films_btn="🎬 Must-watch before Doomsday", lang_btn="🌐 Language", back="⬅️ Back", home="🏠 Main menu",
        films="🎬 <b>Must-watch before Doomsday</b>\n\nPick a film — I'll send it to you 👇",
        pick="Choose a section 👇", empty="📭 This section is empty for now.",
        soon="⏳ The exact link for this film will be added soon.", search="🔎 For now, a search result:",
        watch="▶️ Watch", link="🔗 Link", na="⚠️ File is not available yet. Please try later.",
        saved="✅ Language changed", ph="Choose a section…"),
}
RESERVED = {T[l][k] for l in T for k in ("back", "home", "lang_btn", "films_btn")}

# ======================= ma'lumotlar =======================
def load():
    d = {}
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, encoding="utf-8") as f:
            d = json.load(f)
    d.setdefault("users", {}); d.setdefault("nodes", {}); d.setdefault("next_id", 1)
    d.setdefault("media", {}); d.setdefault("settings", {"protect": False})
    if "films" not in d:
        d["films"] = [{"id": i + 1, "title": t, "links": {}, "blocks": {}} for i, t in enumerate(DEFAULT_FILMS)]
        d["next_film"] = len(d["films"]) + 1
    for f in d["films"]:
        f.setdefault("links", {}); f.setdefault("blocks", {})
    for us in d["users"].values():
        for k, v in list(us.items()):
            if isinstance(v, str):
                us[k] = {"lang": v, "node": 0, "joined": True}
    for s in d.pop("sections", []):  # eski versiyadan o'tkazish
        nid = d["next_id"]; d["next_id"] += 1
        d["nodes"][str(nid)] = {"id": nid, "title": s["title"], "parent": 0,
                                "blocks": [{"kind": "text", "text": s["text"]}]}
    return d

def save():
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, DATA_FILE)

data = load()

def user(bot_id, uid):
    return data["users"].get(str(bot_id), {}).get(str(uid))

def set_user(bot_id, uid, **kw):
    rec = data["users"].setdefault(str(bot_id), {}).setdefault(str(uid), {})
    rec.update(kw); save()
    return rec

def children(pid):
    return sorted((n for n in data["nodes"].values() if n["parent"] == pid), key=lambda n: n["id"])

def descendants(nid):
    out = [nid]
    for c in children(nid):
        out += descendants(c["id"])
    return out

def node_path(nid):
    parts = []
    while nid:
        n = data["nodes"][str(nid)]; parts.append(n["title"]); nid = n["parent"]
    return " › ".join(reversed(parts)) or "Bosh menyu"

def film_by_id(fid):
    return next((f for f in data["films"] if f["id"] == fid), None)

# ======================= media =======================
ARG = {k: k for k in ("photo", "video", "document", "animation", "audio", "voice", "video_note")}
EXT = {"photo": "jpg", "video": "mp4", "animation": "mp4", "audio": "mp3", "voice": "ogg", "video_note": "mp4", "document": "bin"}

def extract(m: Message):
    text = m.html_text if (m.text or m.caption) else ""
    text = text or ""
    if m.photo: o, kind = m.photo[-1], "photo"
    elif m.video: o, kind = m.video, "video"
    elif m.animation: o, kind = m.animation, "animation"
    elif m.video_note: o, kind = m.video_note, "video_note"
    elif m.voice: o, kind = m.voice, "voice"
    elif m.audio: o, kind = m.audio, "audio"
    elif m.document: o, kind = m.document, "document"
    elif m.text: return dict(kind="text", text=text, fid=None, uq=None, size=0, fname=None)
    else: return None
    fname = getattr(o, "file_name", None) or f"file.{EXT[kind]}"
    return dict(kind=kind, text=text, fid=o.file_id, uq=o.file_unique_id, size=o.file_size or 0, fname=fname)

def register(bot_id, kind, fid, uq, size):
    r = data["media"].setdefault(uq, {"kind": kind, "size": size, "files": {}})
    r["files"][str(bot_id)] = fid

def file_for(bot_id, uq):
    return data["media"].get(uq, {}).get("files", {}).get(str(bot_id))

async def uname(b: Bot):
    return (await b.me()).username

async def propagate(src: Bot, ex):
    """Faylni qolgan botlarga ham biriktiradi. Katta fayllar uchun adminga ko'rsatma beradi."""
    notes = []
    for b in BOTS:
        if b.id == src.id or file_for(b.id, ex["uq"]):
            continue
        un = await uname(b)
        if ex["size"] > BIG:
            notes.append(f"⚠️ <b>@{un}</b>: fayl 20 MB dan katta. Xuddi shu faylni @{un} ga ham yuboring "
                         f"(forward qilsangiz bo'ldi) — men o'zim biriktiraman.")
            continue
        try:
            blob = (await src.download(ex["fid"])).read()
            sent = await getattr(b, "send_" + ex["kind"])(ADMIN_ID, **{ARG[ex["kind"]]: BufferedInputFile(blob, ex["fname"])})
            new = extract(sent)
            register(b.id, ex["kind"], new["fid"], ex["uq"], ex["size"])
            try: await b.delete_message(ADMIN_ID, sent.message_id)
            except Exception: pass
        except TelegramForbiddenError:
            notes.append(f"⚠️ <b>@{un}</b>: avval shu botga /start bosing, so'ng faylni qayta yuboring.")
        except Exception as e:
            notes.append(f"⚠️ <b>@{un}</b>: {escape(str(e))[:120]}")
    save()
    return notes

async def send_block(bot: Bot, chat_id, b, protect=False, lang="uz"):
    kind, text = b["kind"], (b.get("text") or "")
    if kind == "text":
        return await bot.send_message(chat_id, text or "…", protect_content=protect)
    fid = file_for(bot.id, b.get("uq"))
    if not fid:
        return await bot.send_message(chat_id, T[lang]["na"])
    kw = {ARG[kind]: fid, "protect_content": protect}
    if kind != "video_note":
        if len(text) <= 1000: kw["caption"] = text or None
    await getattr(bot, "send_" + kind)(chat_id, **kw)
    if kind != "video_note" and len(text) > 1000:
        await bot.send_message(chat_id, text, protect_content=protect)

# ======================= klaviaturalar =======================
def lang_kb():
    b = InlineKeyboardBuilder()
    b.button(text="🇺🇿 O'zbekcha", callback_data="lang:uz")
    b.button(text="🇷🇺 Русский", callback_data="lang:ru")
    b.button(text="🇬🇧 English", callback_data="lang:en")
    b.adjust(1)
    return b.as_markup()

def sub_kb(lang):
    t = T[lang]
    return InlineKeyboardMarkup(inline_keyboard=[
        [IB(text=t["tg"], url=f"https://t.me/{CHANNEL}")], [IB(text=t["yt"], url=YT_URL)],
        [IB(text=t["chk"], callback_data="chk")]])

def menu_kb(lang, nid):
    t = T[lang]; rows = []
    if nid == 0:
        rows.append([KeyboardButton(text=t["films_btn"])])
    kids = [n["title"] for n in children(nid)]
    for i in range(0, len(kids), 2):
        rows.append([KeyboardButton(text=x) for x in kids[i:i + 2]])
    rows.append([KeyboardButton(text=t["lang_btn"])] if nid == 0 else
                [KeyboardButton(text=t["back"]), KeyboardButton(text=t["home"])])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True, input_field_placeholder=t["ph"])

async def is_sub(bot: Bot, uid: int) -> bool:
    if not CHECK_SUB or uid == ADMIN_ID:
        return True
    try:
        m = await bot.get_chat_member(f"@{CHANNEL}", uid)
        return m.status not in ("left", "kicked")
    except Exception as e:
        log.warning("obuna tekshirib bo'lmadi (bot kanalda admin emasmi?): %s", e)
        return True

class S(StatesGroup):
    title = State(); rename = State(); collect = State(); bc = State(); film_name = State()

user_r = Router()
adm = Router()
adm.message.filter(F.from_user.id == ADMIN_ID)
adm.callback_query.filter(F.from_user.id == ADMIN_ID)

# ======================= FOYDALANUVCHI =======================
async def ask_lang(bot, chat):
    await bot.send_message(chat, "🌐 <b>Tilni tanlang</b>\nВыберите язык · Choose language", reply_markup=lang_kb())

async def open_node(bot: Bot, chat, lang, nid):
    set_user(bot.id, chat, node=nid)
    t = T[lang]; kb = menu_kb(lang, nid)
    if nid == 0:
        return await bot.send_message(chat, t["menu"], reply_markup=kb)
    n = data["nodes"][str(nid)]
    head = f"📂 <b>{escape(n['title'])}</b>"
    if children(nid): head += "\n" + t["pick"]
    elif not n["blocks"]: head += "\n" + t["empty"]
    await bot.send_message(chat, head, reply_markup=kb)
    prot = data["settings"]["protect"]
    for b in n["blocks"]:
        try:
            if b["kind"] in ("video", "animation", "video_note"):
                await bot.send_chat_action(chat, "upload_video")
            await send_block(bot, chat, b, prot, lang)
        except Exception as e:
            log.warning("blok yuborilmadi: %s", e)

@user_r.message(CommandStart())
async def start(m: Message, state: FSMContext, bot: Bot):
    await state.clear()
    rec = user(bot.id, m.from_user.id)
    if not rec or not rec.get("lang"):
        return await ask_lang(bot, m.chat.id)
    lang = rec["lang"]
    set_user(bot.id, m.from_user.id, name=m.from_user.first_name)
    if not await is_sub(bot, m.from_user.id):
        return await m.answer(T[lang]["sub"], reply_markup=sub_kb(lang))
    await m.answer(T[lang]["again"].format(name=escape(m.from_user.first_name or "")))
    await open_node(bot, m.chat.id, lang, 0)

@user_r.message(Command("lang"))
async def lang_cmd(m: Message, bot: Bot):
    await ask_lang(bot, m.chat.id)

@user_r.callback_query(F.data.startswith("lang:"))
async def pick_lang(c: CallbackQuery, bot: Bot):
    lang = c.data.split(":")[1]
    old = user(bot.id, c.from_user.id) or {}
    set_user(bot.id, c.from_user.id, lang=lang, name=c.from_user.first_name, node=0)
    await c.answer()
    if old.get("joined") and await is_sub(bot, c.from_user.id):
        try: await c.message.delete()
        except Exception: pass
        await bot.send_message(c.from_user.id, T[lang]["saved"])
        return await open_node(bot, c.from_user.id, lang, 0)
    await c.message.edit_text(T[lang]["sub"], reply_markup=sub_kb(lang))

@user_r.callback_query(F.data == "chk")
async def check(c: CallbackQuery, bot: Bot):
    rec = user(bot.id, c.from_user.id) or {}
    lang = rec.get("lang") or "uz"
    if not await is_sub(bot, c.from_user.id):
        return await c.answer(T[lang]["nosub"], show_alert=True)
    first = not rec.get("joined")
    set_user(bot.id, c.from_user.id, joined=True)
    await c.answer("✅")
    try: await c.message.delete()
    except Exception: pass
    name = escape(c.from_user.first_name or "")
    await bot.send_message(c.from_user.id, (T[lang]["welcome"] if first else T[lang]["again"]).format(name=name))
    await open_node(bot, c.from_user.id, lang, 0)

async def show_films(bot, chat, lang):
    b = InlineKeyboardBuilder()
    for f in data["films"]:
        b.button(text=f"🎞 {f['title']}", callback_data=f"film:{f['id']}")
    b.adjust(1)
    await bot.send_message(chat, T[lang]["films"], reply_markup=b.as_markup())

@user_r.callback_query(F.data.startswith("film:"))
async def film_cb(c: CallbackQuery, bot: Bot):
    rec = user(bot.id, c.from_user.id) or {}
    lang = rec.get("lang") or "uz"; t = T[lang]
    film = film_by_id(int(c.data.split(":")[1]))
    await c.answer()
    if not film:
        return
    chat = c.from_user.id
    links = film["links"].get(lang, []); blocks = film["blocks"].get(lang, [])
    head = f"🎬 <b>{escape(film['title'])}</b>"
    kb = None
    if links:
        rows = [[IB(text=f"{t['watch']}" if len(links) == 1 else f"{t['link']} {i + 1}", url=u)] for i, u in enumerate(links)]
        kb = InlineKeyboardMarkup(inline_keyboard=rows)
    elif not blocks:
        q = quote_plus(f"{film['title']} {SEARCH[lang]}")
        head += f"\n\n{t['soon']}\n{t['search']}"
        kb = InlineKeyboardMarkup(inline_keyboard=[[IB(text="🔎 Google", url="https://www.google.com/search?q=" + q)]])
    await bot.send_message(chat, head, reply_markup=kb)
    for b in blocks:
        try:
            if b["kind"] in ("video", "animation"):
                await bot.send_chat_action(chat, "upload_video")
            await send_block(bot, chat, b, data["settings"]["protect"], lang)
        except Exception as e:
            log.warning("film bloki yuborilmadi: %s", e)

@adm.message(StateFilter(None), ~F.text)
async def admin_media_attach(m: Message, bot: Bot):
    """Admin katta faylni boshqa botga ham yuborsa — avtomatik biriktiriladi."""
    ex = extract(m)
    if ex and ex["uq"] in data["media"] and not file_for(bot.id, ex["uq"]):
        register(bot.id, ex["kind"], ex["fid"], ex["uq"], ex["size"]); save()
        await m.answer(f"📎 ✅ Fayl <b>@{await uname(bot)}</b> ga biriktirildi.")

@user_r.message(StateFilter(None), F.text)
async def on_text(m: Message, bot: Bot):
    rec = user(bot.id, m.from_user.id)
    if not rec or not rec.get("lang"):
        return await ask_lang(bot, m.chat.id)
    lang = rec["lang"]; t = T[lang]
    if not await is_sub(bot, m.from_user.id):
        return await m.answer(t["sub"], reply_markup=sub_kb(lang))
    cur = rec.get("node", 0)
    if cur and str(cur) not in data["nodes"]:
        cur = 0
    txt = m.text
    if txt == t["home"]: return await open_node(bot, m.chat.id, lang, 0)
    if txt == t["back"] and cur: return await open_node(bot, m.chat.id, lang, data["nodes"][str(cur)]["parent"])
    if txt == t["lang_btn"]: return await ask_lang(bot, m.chat.id)
    if txt == t["films_btn"] and cur == 0: return await show_films(bot, m.chat.id, lang)
    for n in children(cur):
        if n["title"] == txt:
            return await open_node(bot, m.chat.id, lang, n["id"])

# ======================= ADMIN =======================
async def show(obj, text, kb=None):
    if isinstance(obj, CallbackQuery):
        try:
            await obj.message.edit_text(text, reply_markup=kb)
        except TelegramBadRequest as e:
            if "not modified" not in str(e):
                await obj.message.answer(text, reply_markup=kb)
    else:
        await obj.answer(text, reply_markup=kb)

def home_kb():
    b = InlineKeyboardBuilder()
    b.button(text="📂 Bo'limlar", callback_data="an:0")
    b.button(text="🎬 Filmlar", callback_data="fm:0")
    b.button(text="📢 Post yuborish", callback_data="adm:bc")
    b.button(text="📊 Statistika", callback_data="adm:stat")
    b.button(text="🔒 Himoya: YOQILGAN" if data["settings"]["protect"] else "🔓 Himoya: o'chiq", callback_data="adm:prot")
    b.adjust(2, 2, 1)
    return b.as_markup()

HOME_TXT = ("🛠 <b>Admin panel</b>\n\nBo'limlar daraxti, filmlar, ommaviy post va statistika shu yerda.\n"
            "<i>🔒 Himoya yoqilsa, foydalanuvchilar kontentni forward/saqlay olmaydi.</i>")

@adm.message(Command("admin"))
async def admin_cmd(m: Message, state: FSMContext):
    await state.clear()
    await m.answer(HOME_TXT, reply_markup=home_kb())

@adm.message(Command("cancel"))
async def cancel_cmd(m: Message, state: FSMContext):
    await state.clear()
    await m.answer("❎ Bekor qilindi.", reply_markup=home_kb())

@adm.callback_query(F.data.startswith("adm:"))
async def adm_cb(c: CallbackQuery, state: FSMContext):
    act = c.data.split(":")[1]
    await c.answer()
    if act == "home":
        await state.clear(); await show(c, HOME_TXT, home_kb())
    elif act == "prot":
        data["settings"]["protect"] = not data["settings"]["protect"]; save()
        await show(c, HOME_TXT, home_kb())
    elif act == "stat":
        lines = []
        for i, bt in enumerate(BOTS):
            u = data["users"].get(str(bt.id), {})
            ls = [v.get("lang") for v in u.values()]
            lines.append(f"🤖 <b>@{await uname(bt)}</b>: {len(u)}  (🇺🇿 {ls.count('uz')} · 🇷🇺 {ls.count('ru')} · 🇬🇧 {ls.count('en')})")
        kb = InlineKeyboardMarkup(inline_keyboard=[[IB(text="⬅️ Admin panel", callback_data="adm:home")]])
        await show(c, "📊 <b>Statistika</b>\n\n" + "\n".join(lines), kb)
    elif act == "bc":
        b = InlineKeyboardBuilder()
        for i, bt in enumerate(BOTS):
            b.button(text=f"🤖 Bot {i + 1}", callback_data=f"bc:{i}")
        b.button(text="🚀 Hammasiga", callback_data="bc:all")
        b.button(text="⬅️ Orqaga", callback_data="adm:home")
        b.adjust(3, 1, 1)
        await show(c, "📢 <b>Post qaysi botga yuborilsin?</b>", b.as_markup())

# ---- bo'limlar daraxti ----
def node_view(nid):
    if nid == 0:
        title, nb = "🏠 Bosh menyu", 0
    else:
        n = data["nodes"][str(nid)]; title, nb = "📂 " + node_path(nid), len(n["blocks"])
    kids = children(nid)
    text = (f"<b>{escape(title)}</b>\n\n📄 Kontent: <b>{nb}</b> ta xabar\n📁 Ichki bo'limlar: <b>{len(kids)}</b> ta\n\n"
            + ("Ochish uchun bo'limni bosing 👇" if kids else "Hali ichki bo'lim yo'q."))
    rows = []
    for i in range(0, len(kids), 2):
        rows.append([IB(text="📁 " + k["title"][:28], callback_data=f"an:{k['id']}") for k in kids[i:i + 2]])
    rows.append([IB(text="➕ Ichiga bo'lim qo'shish", callback_data=f"aa:{nid}")])
    if nid:
        rows.append([IB(text="📝 Kontent qo'shish", callback_data=f"ac:{nid}"),
                     IB(text="👁 Ko'rish", callback_data=f"ap:{nid}")])
        if nb: rows.append([IB(text="🧹 Kontentni tozalash", callback_data=f"ax:{nid}")])
        rows.append([IB(text="✏️ Nomi", callback_data=f"ar:{nid}"), IB(text="🗑 O'chirish", callback_data=f"ad:{nid}")])
        rows.append([IB(text="⬆️ Yuqoriga", callback_data=f"an:{data['nodes'][str(nid)]['parent']}")])
    else:
        rows.append([IB(text="⬅️ Admin panel", callback_data="adm:home")])
    return text, InlineKeyboardMarkup(inline_keyboard=rows)

@adm.callback_query(F.data.startswith("an:"))
async def an_cb(c: CallbackQuery, state: FSMContext):
    await state.clear(); await c.answer()
    nid = int(c.data.split(":")[1])
    if nid and str(nid) not in data["nodes"]: nid = 0
    await show(c, *node_view(nid))

@adm.callback_query(F.data.startswith("ap:"))
async def ap_cb(c: CallbackQuery, bot: Bot):
    await c.answer()
    n = data["nodes"].get(c.data.split(":")[1])
    if not n or not n["blocks"]:
        return await c.message.answer("📭 Kontent yo'q.")
    for b in n["blocks"]:
        try: await send_block(bot, ADMIN_ID, b)
        except Exception as e: await c.message.answer(f"⚠️ {escape(str(e))[:100]}")

@adm.callback_query(F.data.startswith("aa:"))
async def aa_cb(c: CallbackQuery, state: FSMContext):
    await c.answer()
    await state.set_state(S.title); await state.update_data(parent=int(c.data.split(":")[1]))
    await c.message.answer("✍️ Yangi bo'lim nomini yuboring (maks. 40 belgi).\nBekor qilish: /cancel")

@adm.message(S.title, F.text, lambda m: not m.text.startswith("/"))
async def title_msg(m: Message, state: FSMContext):
    st = await state.get_data(); pid = st["parent"]; title = m.text.strip()
    if len(title) > 40 or title in RESERVED or any(k["title"] == title for k in children(pid)):
        return await m.answer("⚠️ Nom juda uzun, band yoki zahiralangan. Boshqa nom yuboring:")
    nid = data["next_id"]; data["next_id"] += 1
    data["nodes"][str(nid)] = {"id": nid, "title": title, "parent": pid, "blocks": []}; save()
    await start_collect(m, state, {"t": "node", "id": nid},
                        f"✅ <b>{escape(title)}</b> yaratildi.\n\nEndi shu bo'lim ichiga kontent yuboring: matn, rasm, video (hatto 1 GB), "
                        f"fayl, audio, GIF — istalgan miqdorda, matn bilan birga ham bo'ladi.\nTugagach <b>«Tayyor»</b> ni bosing.")

def done_kb():
    return InlineKeyboardMarkup(inline_keyboard=[[IB(text="✅ Tayyor", callback_data="done")]])

async def start_collect(obj, state, tgt, prompt):
    await state.set_state(S.collect)
    msg = await (obj.message if isinstance(obj, CallbackQuery) else obj).answer(prompt, reply_markup=done_kb())
    await state.update_data(tgt=tgt, status=msg.message_id, count=0, base=prompt)

@adm.callback_query(F.data.startswith("ac:"))
async def ac_cb(c: CallbackQuery, state: FSMContext):
    await c.answer()
    nid = int(c.data.split(":")[1])
    await start_collect(c, state, {"t": "node", "id": nid},
                        f"📝 <b>{escape(node_path(nid))}</b> ga kontent yuboring (matn / rasm / video / fayl ...).\nTugagach «Tayyor».")

@adm.message(S.collect, lambda m: not (m.text or "").startswith("/"))
async def collect_msg(m: Message, state: FSMContext, bot: Bot):
    st = await state.get_data(); tgt = st["tgt"]
    ex = extract(m)
    if not ex:
        return await m.answer("⚠️ Bu turdagi xabar (stiker va h.k.) qo'llab-quvvatlanmaydi.")
    notes = []
    if ex["kind"] == "text" and tgt["t"] == "film" and re.fullmatch(r"https?://\S+", m.text.strip()):
        film = film_by_id(tgt["id"]); film["links"].setdefault(tgt["lang"], []).append(m.text.strip())
    else:
        block = {"kind": ex["kind"], "text": ex["text"]}
        if ex["kind"] != "text":
            register(bot.id, ex["kind"], ex["fid"], ex["uq"], ex["size"]); block["uq"] = ex["uq"]
            if len(BOTS) > 1 and ex["size"] <= BIG:
                await m.answer("⏳ Fayl boshqa botlarga biriktirilmoqda…")
            notes = await propagate(bot, ex)
        if tgt["t"] == "node":
            data["nodes"][str(tgt["id"])]["blocks"].append(block)
        else:
            film = film_by_id(tgt["id"]); film["blocks"].setdefault(tgt["lang"], []).append(block)
    save()
    cnt = st["count"] + 1; await state.update_data(count=cnt)
    try:
        await bot.edit_message_text(f"{st['base']}\n\n✅ <b>{cnt}</b> ta qo'shildi. Yana yuboring yoki «Tayyor» bosing.",
                                    chat_id=ADMIN_ID, message_id=st["status"], reply_markup=done_kb())
    except Exception:
        pass
    if notes:
        await m.answer("\n\n".join(notes))

@adm.callback_query(F.data == "done")
async def done_cb(c: CallbackQuery, state: FSMContext):
    st = await state.get_data(); await state.clear(); await c.answer("✅")
    tgt = st.get("tgt")
    if tgt and tgt["t"] == "film":
        return await show(c, *film_view(tgt["id"]))
    await show(c, *node_view(tgt["id"] if tgt else 0))

@adm.callback_query(F.data.startswith("ax:"))
async def ax_cb(c: CallbackQuery):
    nid = int(c.data.split(":")[1]); data["nodes"][str(nid)]["blocks"] = []; save()
    await c.answer("🧹 Tozalandi"); await show(c, *node_view(nid))

@adm.callback_query(F.data.startswith("ar:"))
async def ar_cb(c: CallbackQuery, state: FSMContext):
    await c.answer()
    await state.set_state(S.rename); await state.update_data(nid=int(c.data.split(":")[1]))
    await c.message.answer("✏️ Yangi nomni yuboring. Bekor qilish: /cancel")

@adm.message(S.rename, F.text, lambda m: not m.text.startswith("/"))
async def rename_msg(m: Message, state: FSMContext):
    nid = (await state.get_data())["nid"]; n = data["nodes"][str(nid)]; title = m.text.strip()
    if len(title) > 40 or title in RESERVED or any(k["title"] == title and k["id"] != nid for k in children(n["parent"])):
        return await m.answer("⚠️ Nom juda uzun, band yoki zahiralangan. Boshqa nom yuboring:")
    n["title"] = title; save(); await state.clear()
    await m.answer("✅ Nom o'zgartirildi", reply_markup=node_view(nid)[1])

@adm.callback_query(F.data.startswith("ad:"))
async def ad_cb(c: CallbackQuery):
    await c.answer()
    nid = int(c.data.split(":")[1]); k = len(descendants(nid)) - 1
    kb = InlineKeyboardMarkup(inline_keyboard=[[IB(text="🗑 Ha, o'chirish", callback_data=f"ad2:{nid}"),
                                                IB(text="❎ Yo'q", callback_data=f"an:{nid}")]])
    await show(c, f"⚠️ <b>{escape(node_path(nid))}</b> o'chiriladi" + (f" (ichidagi {k} ta bo'lim bilan birga)" if k else "") + ". Rozimisiz?", kb)

@adm.callback_query(F.data.startswith("ad2:"))
async def ad2_cb(c: CallbackQuery):
    nid = int(c.data.split(":")[1]); parent = data["nodes"][str(nid)]["parent"]
    for d in descendants(nid): data["nodes"].pop(str(d), None)
    save(); await c.answer("🗑 O'chirildi"); await show(c, *node_view(parent))

# ---- filmlar ----
def film_view(fid):
    f = film_by_id(fid)
    lines = [f"🎬 <b>{escape(f['title'])}</b>\n"]
    for l in ("uz", "ru", "en"):
        a, v = len(f["links"].get(l, [])), len(f["blocks"].get(l, []))
        lines.append(f"{FLAG[l]} {l.upper()}: " + (f"🔗 {a} · 🎞 {v}" if a or v else "⚠️ bo'sh (hozircha qidiruv linki chiqadi)"))
    rows = [[IB(text=f"{FLAG[l]} {l.upper()} kontent qo'shish", callback_data=f"fl:{fid}:{l}"),
             IB(text="🧹", callback_data=f"fc:{fid}:{l}")] for l in ("uz", "ru", "en")]
    rows.append([IB(text="🗑 Filmni o'chirish", callback_data=f"fdel:{fid}")])
    rows.append([IB(text="⬅️ Filmlar", callback_data="fm:0")])
    return "\n".join(lines), InlineKeyboardMarkup(inline_keyboard=rows)

def films_list_view():
    rows = []
    for f in data["films"]:
        ok = all(f["links"].get(l) or f["blocks"].get(l) for l in ("uz", "ru", "en"))
        rows.append([IB(text=("✅ " if ok else "⚠️ ") + f["title"][:50], callback_data=f"fm:{f['id']}")])
    rows.append([IB(text="➕ Film qo'shish", callback_data="fadd")])
    rows.append([IB(text="⬅️ Admin panel", callback_data="adm:home")])
    return ("🎬 <b>Filmlar</b>\n\n✅ — uchala tilda aniq havola/video bor\n"
            "⚠️ — kamida bitta tilda yo'q (qidiruv linki chiqadi)"), InlineKeyboardMarkup(inline_keyboard=rows)

@adm.callback_query(F.data.startswith("fm:"))
async def fm_cb(c: CallbackQuery, state: FSMContext):
    await state.clear(); await c.answer()
    fid = int(c.data.split(":")[1])
    if fid and film_by_id(fid):
        return await show(c, *film_view(fid))
    await show(c, *films_list_view())

@adm.callback_query(F.data == "fadd")
async def fadd_cb(c: CallbackQuery, state: FSMContext):
    await c.answer(); await state.set_state(S.film_name)
    await c.message.answer("🎬 Film nomini yuboring. Bekor qilish: /cancel")

@adm.message(S.film_name, F.text, lambda m: not m.text.startswith("/"))
async def film_name_msg(m: Message, state: FSMContext):
    fid = data["next_film"]; data["next_film"] += 1
    data["films"].append({"id": fid, "title": m.text.strip(), "links": {}, "blocks": {}}); save(); await state.clear()
    await m.answer("✅ Film qo'shildi", reply_markup=film_view(fid)[1])

@adm.callback_query(F.data.startswith("fl:"))
async def fl_cb(c: CallbackQuery, state: FSMContext):
    await c.answer(); _, fid, lang = c.data.split(":"); fid = int(fid)
    await start_collect(c, state, {"t": "film", "id": fid, "lang": lang},
                        f"🎬 <b>{escape(film_by_id(fid)['title'])}</b> · {FLAG[lang]} {lang.upper()}\n\n"
                        f"🔗 Havola yuboring (https://...) va/yoki 🎞 video/fayl yuboring (1 GB gacha). Bir nechtasi mumkin.\nTugagach «Tayyor».")

@adm.callback_query(F.data.startswith("fc:"))
async def fc_cb(c: CallbackQuery):
    _, fid, lang = c.data.split(":"); f = film_by_id(int(fid))
    f["links"].pop(lang, None); f["blocks"].pop(lang, None); save()
    await c.answer("🧹 Tozalandi"); await show(c, *film_view(int(fid)))

@adm.callback_query(F.data.startswith("fdel:"))
async def fdel_cb(c: CallbackQuery):
    fid = int(c.data.split(":")[1]); data["films"] = [f for f in data["films"] if f["id"] != fid]; save()
    await c.answer("🗑 O'chirildi")
    await show(c, *films_list_view())

# ---- ommaviy post ----
@adm.callback_query(F.data.startswith("bc:"))
async def bc_target(c: CallbackQuery, state: FSMContext):
    await c.answer(); await state.set_state(S.bc); await state.update_data(target=c.data.split(":")[1])
    await show(c, "📢 Postni yuboring (matn, rasm, video, fayl, GIF, audio…).\nBekor qilish: /cancel")

@adm.message(S.bc, lambda m: not (m.text or "").startswith("/"))
async def bc_send(m: Message, state: FSMContext, bot: Bot):
    st = await state.get_data(); await state.clear()
    ex = extract(m)
    if not ex:
        return await m.answer("⚠️ Bu turdagi xabar qo'llab-quvvatlanmaydi.")
    targets = BOTS if st["target"] == "all" else [BOTS[int(st["target"])]]
    block = {"kind": ex["kind"], "text": ex["text"], "uq": ex["uq"]}
    notes = []
    if ex["kind"] != "text":
        register(bot.id, ex["kind"], ex["fid"], ex["uq"], ex["size"])
        await m.answer("⏳ Fayl botlarga tayyorlanmoqda…")
        notes = await propagate(bot, ex)
    status = await m.answer("🚀 Yuborilmoqda…")
    ok = fail = 0; skipped = []
    for b in targets:
        if ex["kind"] != "text" and not file_for(b.id, ex["uq"]):
            skipped.append(f"@{await uname(b)}"); continue
        users = data["users"].get(str(b.id), {})
        for uid in list(users):
            try:
                await send_block(b, int(uid), block, False, users[uid].get("lang", "uz")); ok += 1
            except TelegramForbiddenError:
                users.pop(uid, None); fail += 1
            except Exception:
                fail += 1
            await asyncio.sleep(0.05)
    save()
    txt = f"✅ Yuborildi: <b>{ok}</b>\n❌ Xato/bloklagan: <b>{fail}</b>"
    if skipped: txt += "\n\n⏭ Fayli yo'q botlar (o'tkazib yuborildi): " + ", ".join(skipped)
    if notes: txt += "\n\n" + "\n".join(notes)
    await status.edit_text(txt, reply_markup=home_kb())

# ======================= ishga tushirish =======================
async def health_server():
    port = int(os.getenv("PORT", "0"))
    if not port:
        return
    app = web.Application(); app.router.add_get("/", lambda r: web.Response(text="ok"))
    runner = web.AppRunner(app); await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", port).start()

async def main():
    if not TOKENS:
        raise SystemExit("BOT_TOKENS bo'sh. .env faylga tokenlarni vergul bilan yozing.")
    for tk in TOKENS:
        BOTS.append(Bot(tk, default=DefaultBotProperties(parse_mode=ParseMode.HTML)))
    for b in BOTS:
        me = await b.me()
        if me.id not in ALLOWED_BOT_IDS:
            raise SystemExit(f"Litsenziya: @{me.username} ({me.id}) ruxsat etilgan botlar ro'yxatida yo'q.")
        await b.delete_webhook(drop_pending_updates=False)
        await b.set_my_commands([BotCommand(command="start", description="🚀 Boshlash"),
                                 BotCommand(command="lang", description="🌐 Til / Язык / Language")])
        try:
            await b.set_my_commands([BotCommand(command="start", description="🚀 Boshlash"),
                                     BotCommand(command="lang", description="🌐 Til / Язык / Language"),
                                     BotCommand(command="admin", description="🛠 Admin panel")],
                                    scope=BotCommandScopeChat(chat_id=ADMIN_ID))
        except Exception:
            pass
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(adm)
    dp.include_router(user_r)
    await health_server()
    log.info("Botlar ishga tushdi: %s", [f"@{(await b.me()).username}" for b in BOTS])
    await dp.start_polling(*BOTS)

if __name__ == "__main__":
    asyncio.run(main())
