import os
try:
    from dotenv import load_dotenv; load_dotenv()
except ImportError:
    pass
"""Marvel Uzbek - 3 ta Telegram botni bitta jarayonda ishlatish (aiogram 3)."""
import asyncio, json, logging, os
from urllib.parse import quote_plus

from aiohttp import web
from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramForbiddenError, TelegramBadRequest
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (BufferedInputFile, CallbackQuery, KeyboardButton, Message,
                           ReplyKeyboardMarkup, InlineKeyboardButton, InlineKeyboardMarkup)
from aiogram.utils.keyboard import InlineKeyboardBuilder

logging.basicConfig(level=logging.INFO)

TOKENS = [t.strip() for t in os.getenv("BOT_TOKENS", "").split(",") if t.strip()]
ADMIN_ID = int(os.getenv("ADMIN_ID", "5966473156"))
CHANNEL = os.getenv("CHANNEL", "avengers_doomsday_uzbek")
YT_URL = os.getenv("YT_URL", "https://www.youtube.com/@marveluzbek")
CHECK_SUB = os.getenv("CHECK_SUB", "1") == "1"
DATA_FILE = os.getenv("DATA_FILE", "data.json")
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
SEARCH_SUFFIX = {"uz": "o'zbek tilida", "ru": "смотреть онлайн на русском", "en": "watch online"}

T = {
    "uz": dict(sub="Botdan foydalanish uchun kanallarga obuna bo'ling 👇", tg="📢 Telegram kanal",
               yt="▶️ YouTube kanal", chk="✅ Tekshirish", nosub="❌ Hali Telegram kanalga obuna bo'lmagansiz",
               menu="Asosiy menyu 👇", films_btn="🎬 Doomsdaydan oldin ko'rish kerak filmlar",
               films="Avengers: Doomsday'dan oldin ko'rish kerak bo'lgan filmlar 👇", watch="▶️ Ko'rish"),
    "ru": dict(sub="Подпишитесь на каналы, чтобы пользоваться ботом 👇", tg="📢 Telegram канал",
               yt="▶️ YouTube канал", chk="✅ Проверить", nosub="❌ Вы ещё не подписались на Telegram канал",
               menu="Главное меню 👇", films_btn="🎬 Фильмы для просмотра перед Doomsday",
               films="Фильмы, которые нужно посмотреть перед Avengers: Doomsday 👇", watch="▶️ Смотреть"),
    "en": dict(sub="Subscribe to the channels to use the bot 👇", tg="📢 Telegram channel",
               yt="▶️ YouTube channel", chk="✅ Check", nosub="❌ You haven't subscribed to the Telegram channel yet",
               menu="Main menu 👇", films_btn="🎬 Must-watch films before Doomsday",
               films="Films to watch before Avengers: Doomsday 👇", watch="▶️ Watch"),
}

# ---------------- ma'lumotlar ----------------
def load():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, encoding="utf-8") as f:
            return json.load(f)
    films = [{"id": i + 1, "title": t, "links": {}} for i, t in enumerate(DEFAULT_FILMS)]
    return {"users": {}, "sections": [], "films": films, "next_film": len(films) + 1}

def save():
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, DATA_FILE)

data = load()

def get_lang(bot_id, uid):
    return data["users"].get(str(bot_id), {}).get(str(uid))

def film_link(film, lang):
    return film["links"].get(lang) or "https://www.google.com/search?q=" + quote_plus(f"{film['title']} {SEARCH_SUFFIX[lang]}")

# ---------------- klaviaturalar ----------------
def lang_kb():
    b = InlineKeyboardBuilder()
    b.button(text="🇺🇿 O'zbekcha", callback_data="lang:uz")
    b.button(text="🇷🇺 Русский", callback_data="lang:ru")
    b.button(text="🇬🇧 English", callback_data="lang:en")
    b.adjust(3)
    return b.as_markup()

def sub_kb(lang):
    t = T[lang]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t["tg"], url=f"https://t.me/{CHANNEL}")],
        [InlineKeyboardButton(text=t["yt"], url=YT_URL)],
        [InlineKeyboardButton(text=t["chk"], callback_data="chk")],
    ])

def menu_kb(lang):
    rows = [[KeyboardButton(text=T[lang]["films_btn"])]]
    titles = [s["title"] for s in data["sections"]]
    for i in range(0, len(titles), 2):
        rows.append([KeyboardButton(text=x) for x in titles[i:i + 2]])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)

def admin_kb():
    b = InlineKeyboardBuilder()
    for text, cb in [("➕ Bo'lim qo'shish", "adm:addsec"), ("🗑 Bo'lim o'chirish", "adm:delsec"),
                     ("🎬 Film qo'shish", "adm:addfilm"), ("🗑 Film o'chirish", "adm:delfilm"),
                     ("🔗 Film linkini o'zgartirish", "adm:link"), ("📢 Post yuborish", "adm:bc"),
                     ("📊 Statistika", "adm:stat")]:
        b.button(text=text, callback_data=cb)
    b.adjust(2)
    return b.as_markup()

async def is_sub(bot: Bot, uid: int) -> bool:
    if not CHECK_SUB or uid == ADMIN_ID:
        return True
    try:
        m = await bot.get_chat_member(f"@{CHANNEL}", uid)
        return m.status not in ("left", "kicked")
    except Exception as e:  # bot kanalda admin emas bo'lsa ham o'tkazib yuboramiz
        logging.warning("obuna tekshirib bo'lmadi: %s", e)
        return True

class S(StatesGroup):
    sec_title = State(); sec_text = State(); film_name = State(); link_url = State(); bc = State()

router = Router()

# ---------------- foydalanuvchi qismi ----------------
@router.message(CommandStart())
async def start(m: Message, state: FSMContext):
    await state.clear()
    await m.answer("🌐 Tilni tanlang / Выберите язык / Choose language:", reply_markup=lang_kb())

@router.callback_query(F.data.startswith("lang:"))
async def pick_lang(c: CallbackQuery, bot: Bot):
    lang = c.data.split(":")[1]
    data["users"].setdefault(str(bot.id), {})[str(c.from_user.id)] = lang
    save()
    await c.message.edit_text(T[lang]["sub"], reply_markup=sub_kb(lang))
    await c.answer()

@router.callback_query(F.data == "chk")
async def check(c: CallbackQuery, bot: Bot):
    lang = get_lang(bot.id, c.from_user.id) or "uz"
    if not await is_sub(bot, c.from_user.id):
        return await c.answer(T[lang]["nosub"], show_alert=True)
    await c.message.delete()
    await bot.send_message(c.from_user.id, T[lang]["menu"], reply_markup=menu_kb(lang))
    await c.answer()

@router.callback_query(F.data.startswith("film:"))
async def film_cb(c: CallbackQuery, bot: Bot):
    lang = get_lang(bot.id, c.from_user.id) or "uz"
    film = next((f for f in data["films"] if f["id"] == int(c.data.split(":")[1])), None)
    if not film:
        return await c.answer("Topilmadi", show_alert=True)
    link = film_link(film, lang)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=T[lang]["watch"], url=link)]])
    await c.message.answer(f"🎬 <b>{film['title']}</b>\n\n{link}", reply_markup=kb)
    await c.answer()

# ---------------- admin ----------------
@router.message(Command("admin"), F.from_user.id == ADMIN_ID)
async def admin(m: Message, state: FSMContext):
    await state.clear()
    await m.answer("🛠 Admin panel", reply_markup=admin_kb())

@router.message(Command("cancel"), F.from_user.id == ADMIN_ID)
async def cancel(m: Message, state: FSMContext):
    await state.clear()
    await m.answer("Bekor qilindi. /admin")

def pick_kb(items, prefix):
    b = InlineKeyboardBuilder()
    for key, text in items:
        b.button(text=text[:60], callback_data=f"{prefix}:{key}")
    b.adjust(1)
    return b.as_markup()

@router.callback_query(F.data.startswith("adm:"), F.from_user.id == ADMIN_ID)
async def adm_cb(c: CallbackQuery, state: FSMContext):
    act = c.data.split(":")[1]
    if act == "addsec":
        await state.set_state(S.sec_title)
        await c.message.answer("Yangi bo'lim (tugma) nomini yuboring:")
    elif act == "delsec":
        if not data["sections"]:
            await c.message.answer("Bo'limlar yo'q.")
        else:
            await c.message.answer("Qaysi bo'limni o'chiramiz?",
                                   reply_markup=pick_kb([(i, s["title"]) for i, s in enumerate(data["sections"])], "ds"))
    elif act == "addfilm":
        await state.set_state(S.film_name)
        await c.message.answer("Film nomini yuboring:")
    elif act == "delfilm":
        await c.message.answer("Qaysi filmni o'chiramiz?",
                               reply_markup=pick_kb([(f["id"], f["title"]) for f in data["films"]], "df"))
    elif act == "link":
        await c.message.answer("Qaysi film linki?",
                               reply_markup=pick_kb([(f["id"], f["title"]) for f in data["films"]], "lk"))
    elif act == "bc":
        b = InlineKeyboardBuilder()
        for i, bt in enumerate(BOTS):
            b.button(text=f"Bot {i + 1}", callback_data=f"bc:{i}")
        b.button(text="🚀 Hammasi (3 bot)", callback_data="bc:all")
        b.adjust(3, 1)
        await c.message.answer("Post qaysi botga yuborilsin?", reply_markup=b.as_markup())
    elif act == "stat":
        lines = []
        for i, bt in enumerate(BOTS):
            u = data["users"].get(str(bt.id), {})
            lines.append(f"Bot {i + 1}: {len(u)} (uz {list(u.values()).count('uz')}, "
                         f"ru {list(u.values()).count('ru')}, en {list(u.values()).count('en')})")
        await c.message.answer("📊 Foydalanuvchilar:\n" + "\n".join(lines))
    await c.answer()

@router.callback_query(F.data.startswith("ds:"), F.from_user.id == ADMIN_ID)
async def del_sec(c: CallbackQuery):
    i = int(c.data.split(":")[1])
    if i < len(data["sections"]):
        s = data["sections"].pop(i); save()
        await c.message.edit_text(f"🗑 O'chirildi: {s['title']}")
    await c.answer()

@router.callback_query(F.data.startswith("df:"), F.from_user.id == ADMIN_ID)
async def del_film(c: CallbackQuery):
    fid = int(c.data.split(":")[1])
    data["films"] = [f for f in data["films"] if f["id"] != fid]; save()
    await c.message.edit_text("🗑 Film o'chirildi")
    await c.answer()

@router.callback_query(F.data.startswith("lk:"), F.from_user.id == ADMIN_ID)
async def link_pick(c: CallbackQuery):
    fid = c.data.split(":")[1]
    b = InlineKeyboardBuilder()
    for l in ("uz", "ru", "en"):
        b.button(text=l.upper(), callback_data=f"ll:{fid}:{l}")
    await c.message.edit_text("Qaysi til uchun?", reply_markup=b.as_markup())
    await c.answer()

@router.callback_query(F.data.startswith("ll:"), F.from_user.id == ADMIN_ID)
async def link_lang(c: CallbackQuery, state: FSMContext):
    _, fid, lang = c.data.split(":")
    await state.set_state(S.link_url)
    await state.update_data(fid=int(fid), lang=lang)
    await c.message.edit_text("Yangi linkni yuboring (standart qidiruv linkiga qaytarish uchun: -)")
    await c.answer()

@router.message(S.link_url, F.from_user.id == ADMIN_ID, F.text)
async def link_set(m: Message, state: FSMContext):
    st = await state.get_data()
    film = next((f for f in data["films"] if f["id"] == st["fid"]), None)
    if film:
        if m.text.strip() == "-":
            film["links"].pop(st["lang"], None)
        else:
            film["links"][st["lang"]] = m.text.strip()
        save()
    await state.clear()
    await m.answer("✅ Saqlandi. /admin")

@router.message(S.film_name, F.from_user.id == ADMIN_ID, F.text)
async def film_add(m: Message, state: FSMContext):
    data["films"].append({"id": data["next_film"], "title": m.text.strip(), "links": {}})
    data["next_film"] += 1; save()
    await state.clear()
    await m.answer("✅ Film qo'shildi. Linkini '🔗 Film linkini o'zgartirish' orqali kiriting. /admin")

@router.message(S.sec_title, F.from_user.id == ADMIN_ID, F.text)
async def sec_title(m: Message, state: FSMContext):
    await state.update_data(title=m.text.strip())
    await state.set_state(S.sec_text)
    await m.answer("Endi shu bo'lim ichidagi matnni yuboring (HTML teglar mumkin):")

@router.message(S.sec_text, F.from_user.id == ADMIN_ID, F.text)
async def sec_text(m: Message, state: FSMContext):
    st = await state.get_data()
    data["sections"].append({"title": st["title"], "text": m.html_text}); save()
    await state.clear()
    await m.answer("✅ Bo'lim qo'shildi. Foydalanuvchilar /start bosganda yangi tugmani ko'radi. /admin")

# ---------------- ommaviy post ----------------
@router.callback_query(F.data.startswith("bc:"), F.from_user.id == ADMIN_ID)
async def bc_target(c: CallbackQuery, state: FSMContext):
    await state.set_state(S.bc)
    await state.update_data(target=c.data.split(":")[1])
    await c.message.edit_text("Yuboriladigan postni jo'nating (matn, rasm, video, fayl yoki GIF). Bekor qilish: /cancel")
    await c.answer()

MEDIA = {"photo": ("send_photo", "photo"), "video": ("send_video", "video"),
         "document": ("send_document", "document"), "animation": ("send_animation", "animation")}

@router.message(S.bc, F.from_user.id == ADMIN_ID)
async def bc_send(m: Message, state: FSMContext, bot: Bot):
    st = await state.get_data(); await state.clear()
    targets = BOTS if st["target"] == "all" else [BOTS[int(st["target"])]]
    kind = blob = fname = None
    if m.photo: kind, fid, fname = "photo", m.photo[-1].file_id, "p.jpg"
    elif m.video: kind, fid, fname = "video", m.video.file_id, m.video.file_name or "v.mp4"
    elif m.animation: kind, fid, fname = "animation", m.animation.file_id, "a.mp4"
    elif m.document: kind, fid, fname = "document", m.document.file_id, m.document.file_name or "file"
    elif not m.text:
        return await m.answer("Bu turdagi xabar qo'llab-quvvatlanmaydi.")
    if kind:
        try:
            blob = (await bot.download(fid)).read()
        except Exception as e:
            return await m.answer(f"Faylni yuklab bo'lmadi (limit 20MB): {e}")
    text = m.html_text
    await m.answer("⏳ Yuborilmoqda...")
    ok = fail = 0
    for b in targets:
        users = data["users"].get(str(b.id), {})
        for uid in list(users):
            try:
                if kind:
                    meth, arg = MEDIA[kind]
                    await getattr(b, meth)(int(uid), **{arg: BufferedInputFile(blob, fname)},
                                           caption=text, parse_mode="HTML")
                else:
                    await b.send_message(int(uid), text, parse_mode="HTML")
                ok += 1
            except TelegramForbiddenError:
                users.pop(uid, None); fail += 1
            except (TelegramBadRequest, Exception):
                fail += 1
            await asyncio.sleep(0.05)
    save()
    await m.answer(f"✅ Yuborildi: {ok}\n❌ Xato/blok: {fail}")

# ---------------- reply tugmalar (oxirida) ----------------
@router.message(StateFilter(None), F.text)
async def on_text(m: Message, bot: Bot):
    lang = get_lang(bot.id, m.from_user.id)
    if not lang:
        return await m.answer("🌐 Tilni tanlang / Выберите язык / Choose language:", reply_markup=lang_kb())
    if not await is_sub(bot, m.from_user.id):
        return await m.answer(T[lang]["sub"], reply_markup=sub_kb(lang))
    if m.text == T[lang]["films_btn"]:
        b = InlineKeyboardBuilder()
        for f in data["films"]:
            b.button(text=f["title"], callback_data=f"film:{f['id']}")
        b.adjust(1)
        return await m.answer(T[lang]["films"], reply_markup=b.as_markup())
    for s in data["sections"]:
        if s["title"] == m.text:
            return await m.answer(s["text"])

# ---------------- ishga tushirish ----------------
async def health_server():
    port = int(os.getenv("PORT", "0"))
    if not port:
        return
    app = web.Application()
    app.router.add_get("/", lambda r: web.Response(text="ok"))
    runner = web.AppRunner(app); await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", port).start()

async def main():
    if not TOKENS:
        raise SystemExit("BOT_TOKENS bo'sh. .env faylga tokenlarni vergul bilan yozing.")
    BOTS.extend(Bot(t, default=DefaultBotProperties(parse_mode=ParseMode.HTML)) for t in TOKENS)
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)
    await health_server()
    for b in BOTS:
        await b.delete_webhook(drop_pending_updates=False)
    await dp.start_polling(*BOTS)

if __name__ == "__main__":
    asyncio.run(main())
