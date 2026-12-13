"""Solvane Client bot. Windows: run_bot.bat"""
import asyncio
import json
import logging
import os
import secrets
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.types import (CallbackQuery, InlineKeyboardButton as Btn,
                           InlineKeyboardMarkup, InputMediaPhoto, Message)

# на FadeHost сохраняется только папка /data
DB = (Path("/data/data.json") if os.name != "nt" and Path("/data").is_dir()
      else Path(__file__).with_name("data.json"))
data = {"token": None, "admin": 0, "banner": None, "file": None, "downloads": 0}
if DB.exists():
    data.update(json.loads(DB.read_text(encoding="utf-8-sig")))

dp = Dispatcher()
CODE = secrets.token_hex(4)  # одноразовый код админа


CHANNEL = "@solvane_client"


async def subscribed(bot: Bot, user_id: int) -> bool:
    if user_id == data["admin"]:
        return True
    try:
        m = await bot.get_chat_member(CHANNEL, user_id)
    except TelegramAPIError as e:
        print(f"Проверка подписки не работает (бот админ канала?): {e}")
        return False
    if m.status == "restricted":
        return m.is_member
    return m.status in ("creator", "administrator", "member")


def sub_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [Btn(text="✈️ Подписаться", url="https://t.me/solvane_client", style="primary")],
        [Btn(text="✅ Я подписался", callback_data="check", style="success")],
    ])


SUB_TEXT = "🔒 Чтобы скачать клиент, подпишись на наш Telegram-канал."


def save():
    DB.write_text(json.dumps(data), encoding="utf-8")


TEXTS = {
    "home": "💀 <b>SOLVANE CLIENT</b>\n\nКлиент для Minecraft <b>1.20.4</b> (Fabric).\nЖми кнопку ниже 👇",
    "how": "📖 <b>Как установить</b>\n\n1. Скачай файл\n2. Распакуй и запусти\n3. Выбери папку и объём RAM\n4. Нажми «Играть»",
}


def menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [Btn(text="⬇️ Скачать клиент", callback_data="download", style="primary")],
        [Btn(text="📖 Как установить", callback_data="how")],
        [Btn(text="✈️ Telegram", url="https://t.me/solvane_client"),
         Btn(text="🎵 TikTok", url="https://www.tiktok.com/@solvaneclient")],
    ])


def back():
    return InlineKeyboardMarkup(inline_keyboard=[
        [Btn(text="⬇️ Скачать", callback_data="download", style="success")],
        [Btn(text="◀️ Назад", callback_data="home")],
    ])


@dp.message(CommandStart())
async def start(m: Message):
    if not await subscribed(m.bot, m.from_user.id):
        await m.answer(SUB_TEXT, reply_markup=sub_kb())
        return
    await show_home(m)


@dp.callback_query(F.data == "check")
async def check(c: CallbackQuery):
    if not await subscribed(c.bot, c.from_user.id):
        await c.answer("Ты ещё не подписался 🙃", show_alert=True)
        return
    await c.answer("Спасибо!")
    await show_home(c.message)


async def show_home(m: Message):
    if data["banner"]:
        await m.answer_photo(data["banner"], caption=TEXTS["home"],
                             reply_markup=menu(), parse_mode="HTML")
    else:
        await m.answer(TEXTS["home"], reply_markup=menu(), parse_mode="HTML")


@dp.callback_query(F.data.in_({"home", "how"}))
async def page(c: CallbackQuery):
    if not await subscribed(c.bot, c.from_user.id):
        await c.answer("Сначала подпишись на канал", show_alert=True)
        await c.message.answer(SUB_TEXT, reply_markup=sub_kb())
        return
    text = TEXTS[c.data]
    kb = menu() if c.data == "home" else back()
    try:
        if c.message.photo:
            media = InputMediaPhoto(media=c.message.photo[-1].file_id,
                                    caption=text, parse_mode="HTML")
            await c.message.edit_media(media, reply_markup=kb)
        else:
            await c.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    except TelegramBadRequest:
        pass
    await c.answer()


@dp.callback_query(F.data == "download")
async def download(c: CallbackQuery):
    if not await subscribed(c.bot, c.from_user.id):
        await c.answer("Сначала подпишись на канал", show_alert=True)
        await c.message.answer(SUB_TEXT, reply_markup=sub_kb())
        return
    if not data["file"]:
        await c.answer("Файл ещё не загружен, загляни позже", show_alert=True)
        return
    await c.answer("Отправляю…")
    await c.message.answer_document(
        data["file"], caption="✅ <b>Solvane Client</b>\nПриятной игры!",
        parse_mode="HTML")
    data["downloads"] += 1
    save()


@dp.message(F.text == CODE)
async def claim(m: Message):
    if not data["admin"]:
        data["admin"] = m.from_user.id
        save()
        await m.answer("👑 Ты админ. Пришли баннер (фото) и клиент (файл).")


@dp.message(Command("stats"), F.from_user.id.func(lambda i: i == data["admin"]))
async def stats(m: Message):
    await m.answer(f"Скачиваний: {data['downloads']}")


@dp.message(F.photo, F.from_user.id.func(lambda i: i == data["admin"]))
async def set_banner(m: Message):
    data["banner"] = m.photo[-1].file_id
    save()
    await m.answer("🖼 Баннер сохранён")


@dp.message(F.document, F.from_user.id.func(lambda i: i == data["admin"]))
async def set_file(m: Message):
    data["file"] = m.document.file_id
    save()
    await m.answer(f"📦 Файл сохранён: {m.document.file_name}")


async def main():
    data["token"] = os.getenv("TELEGRAM_BOT_TOKEN") or data["token"]
    if not data["token"]:
        data["token"] = input("Токен от @BotFather: ").strip()
    bot = Bot(data["token"])
    await bot.get_me()  # проверка токена
    save()
    if not data["admin"]:
        print(f"Отправь боту этот код, чтобы стать админом: {CODE}", flush=True)
    print(f"Запущен бот @{(await bot.get_me()).username}", flush=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
