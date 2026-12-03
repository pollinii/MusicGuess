import os, re
from datetime import datetime, timezone
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery, FSInputFile
from aiogram.utils.keyboard import InlineKeyboardBuilder
from .config import BOT_TOKEN, ADMIN_IDS
from .db import init_db, touch_user, get_random_track, record, get_stats, get_top, add_track, count_tracks
from .catalog import import_itunes_tracks
from .audio import clip_file

dp = Dispatcher()
games = {}
SECONDS = [1, 3, 6, 10, 15]
SCORES = [1000, 800, 600, 400, 200]

def keyboard(stage):
    b = InlineKeyboardBuilder()
    b.button(text="🔁 Ещё раз", callback_data="again")
    if stage < 4: b.button(text="⏭ Следующий фрагмент", callback_data="next")
    b.button(text="🏳 Сдаться", callback_data="answer")
    b.adjust(1)
    return b.as_markup()

async def play_stage(bot, chat_id, uid):
    game = games.get(uid)
    if not game: return
    track, stage = game["track"], game["stage"]
    try:
        if track["preview_url"]:
            path = await clip_file(track["preview_url"], SECONDS[stage])
            await bot.send_audio(chat_id, FSInputFile(path), title=f"Фрагмент {SECONDS[stage]} сек.")
        elif track["file_id"]:
            await bot.send_audio(chat_id, track["file_id"])
        await bot.send_message(chat_id,
            f"🎧 Фрагмент {SECONDS[stage]} сек. — напиши название песни или исполнителя.",
            reply_markup=keyboard(stage))
    except Exception as exc:
        print("Audio error:", repr(exc))
        await bot.send_message(chat_id, "Не удалось подготовить фрагмент. Попробуй /play позже.")

async def new_game(message, daily=False):
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d") if daily else None
    track = await get_random_track(day)
    if not track:
        await message.answer("🎶 Загружаю музыкальный каталог автоматически. Это может занять несколько секунд…")
        try:
            added = await import_itunes_tracks()
            track = await get_random_track(day)
            print(f"Automatic music catalogue: {added} new tracks")
        except Exception as exc:
            print("Catalogue error:", repr(exc))
        if not track:
            await message.answer("Сейчас не удалось получить доступные превью. Попробуй ещё раз немного позже.")
            return
    games[message.from_user.id] = {"track": track, "stage": 0}
    await message.answer("🎵 **MusicGuess** — угадай песню по фрагменту!", parse_mode="Markdown")
    await play_stage(message.bot, message.chat.id, message.from_user.id)

@dp.message(CommandStart())
async def start(m: Message):
    await touch_user(m.from_user)
    await m.answer(
        f"Привет, {m.from_user.first_name}! 🎵\nДобро пожаловать в MusicGuess!\n\n"
        "/play — играть\n/daily — песня дня\n/top — рейтинг\n/stats — статистика\n/help — правила")

@dp.message(Command("help"))
async def help_cmd(m: Message):
    await m.answer("Слушай короткий фрагмент и напиши название песни или исполнителя. "
                   "Кнопка «Следующий фрагмент» открывает более длинную подсказку. "
                   "За ранний ответ начисляется больше очков. Используй /play для новой игры.")

@dp.message(Command("play"))
async def play(m: Message):
    await touch_user(m.from_user)
    await new_game(m)

@dp.message(Command("daily"))
async def daily(m: Message):
    await touch_user(m.from_user)
    await new_game(m, True)

@dp.callback_query(F.data == "again")
async def again(c: CallbackQuery):
    await c.answer()
    await play_stage(c.bot, c.message.chat.id, c.from_user.id)

@dp.callback_query(F.data == "next")
async def next_clip(c: CallbackQuery):
    await c.answer()
    g = games.get(c.from_user.id)
    if g and g["stage"] < 4:
        g["stage"] += 1
        await play_stage(c.bot, c.message.chat.id, c.from_user.id)

@dp.callback_query(F.data == "answer")
async def give_up(c: CallbackQuery):
    await c.answer()
    g = games.pop(c.from_user.id, None)
    if g:
        t = g["track"]
        await record(c.from_user.id, 0, False)
        await c.message.answer(f"Правильный ответ: {t['title']} — {t['artist']}")

@dp.message(Command("top"))
async def top(m: Message):
    rows = await get_top()
    if not rows: return await m.answer("Рейтинг пока пуст. Начни игру: /play")
    await m.answer("🏆 ТОП ИГРОКОВ\n" + "\n".join(f"{i}. {r['name']} — {r['points']} очк." for i,r in enumerate(rows,1)))

@dp.message(Command("stats"))
async def stats(m: Message):
    await touch_user(m.from_user)
    s = await get_stats(m.from_user.id)
    acc = round(100*s["correct"]/s["played"]) if s["played"] else 0
    await m.answer(f"📊 Твоя статистика\nИгр: {s['played']}\nУгадано: {s['correct']}\nТочность: {acc}%\nОчки: {s['points']}")

@dp.message(Command("addtrack"))
async def add_audio(m: Message):
    if m.from_user.id not in ADMIN_IDS:
        return await m.answer("Команда доступна только администратору.")
    if not m.audio: return await m.answer("Отправь аудио с подписью /addtrack Название — Исполнитель")
    caption = (m.caption or "").replace("/addtrack", "", 1).strip()
    parts = re.split(r"\s+[—-]\s+", caption, maxsplit=1)
    if len(parts) != 2: return await m.answer("Формат подписи: /addtrack Название — Исполнитель")
    await add_track(parts[0], parts[1], file_id=m.audio.file_id, source="admin")
    await m.answer("Трек добавлен в библиотеку 🎵")

@dp.message(F.text)
async def guess(m: Message):
    g = games.get(m.from_user.id)
    if not g: return
    t = g["track"]
    norm = lambda x: re.sub(r"[^a-zа-яё0-9]+", " ", x.casefold()).strip()
    guess_text = norm(m.text)
    title, artist = norm(t["title"]), norm(t["artist"])
    if guess_text and (guess_text in title or guess_text in artist or title in guess_text or artist in guess_text):
        points = SCORES[g["stage"]]
        games.pop(m.from_user.id, None)
        await record(m.from_user.id, points, True)
        await m.answer(f"🎉 Верно! {t['title']} — {t['artist']}\n+{points} очков. Новая игра: /play")
    else:
        await m.answer("Пока не угадано 🙃 Попробуй ещё раз или открой следующий фрагмент.")

async def main():
    if not BOT_TOKEN or "ВСТАВЬ" in BOT_TOKEN:
        raise SystemExit("Добавь BOT_TOKEN в файл .env")
    os.makedirs("data/clips", exist_ok=True)
    await init_db()
    # Populate the game library automatically on first launch; no manual uploads needed.
    try:
        existing = await count_tracks()
        if existing < 30:
            added = await import_itunes_tracks()
            print(f"Automatic catalogue import complete: {added} new tracks")
    except Exception as exc:
        # The bot still starts; it can retry when a player launches a game.
        print("Initial catalogue import failed:", repr(exc))
    bot = Bot(BOT_TOKEN)
    print("MusicGuess started")
    await dp.start_polling(bot)
