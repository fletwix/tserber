import logging
import sys
import os
import asyncio
import uuid
import random
import string
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import delete

# Add backend to path to import models and database
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend')))

from database import get_db, AsyncSessionLocal
import models
from config import BOT_TOKEN

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

import socket
import socket
from aiogram.client.session.aiohttp import AiohttpSession
from aiohttp import TCPConnector, ThreadedResolver

class IPv4Session(AiohttpSession):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._connector_init["family"] = socket.AF_INET
        self._connector_init["resolver"] = ThreadedResolver()

# Initialize Bot and Dispatcher
dp = Dispatcher()


# --- Keyboards ---
def get_main_keyboard():
    kb = [
        [KeyboardButton(text="Создать группу"), KeyboardButton(text="Моя группа")],
        [KeyboardButton(text="Удалить пользователя")]
    ]
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)

# --- Helpers ---
def generate_invite_code():
    """Generates a random 8-character invite code"""
    chars = string.ascii_uppercase + string.digits
    return ''.join(random.choice(chars) for _ in range(8))

async def get_session() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        yield session

# --- Handlers ---

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    await message.answer(
        "Привет! Я бот для управления организацией в Цербер.\n"
        "Вы можете создать группу и подключить пользователей расширения.",
        reply_markup=get_main_keyboard()
    )

@dp.message(F.text == "Создать группу")
async def create_group(message: types.Message):
    telegram_id = message.from_user.id
    
    async with AsyncSessionLocal() as session:
        # Check if already has group
        result = await session.execute(select(models.Organization).where(models.Organization.owner_telegram_id == telegram_id))
        existing_org = result.scalars().first()
        
        if existing_org:
            await message.answer(
                f"У вас уже есть группа: <b>{existing_org.name}</b>\n"
                f"Код приглашения: <code>{existing_org.invite_code}</code>",
                parse_mode="HTML"
            )
            return

        # Create new group
        invite_code = generate_invite_code()
        # Ensure unique (simplified for demo)
        
        new_org = models.Organization(
            owner_telegram_id=telegram_id,
            invite_code=invite_code,
            name=f"Org_{invite_code}" # Default name
        )
        session.add(new_org)
        await session.commit()
        
        await message.answer(
            f"Группа <b>{new_org.name}</b> создана!\n"
            f"Ваша уникальная ссылка/код: <code>{invite_code}</code>\n"
            f"Передайте этот код пользователям расширения.",
            parse_mode="HTML"
        )

@dp.message(F.text == "Моя группа")
async def my_group_stats(message: types.Message):
    telegram_id = message.from_user.id
    
    async with AsyncSessionLocal() as session:
        # Find Org
        result = await session.execute(select(models.Organization).where(models.Organization.owner_telegram_id == telegram_id))
        org = result.scalars().first()
        
        if not org:
            await message.answer("У вас пока нет созданной группы. Нажмите 'Создать группу'.")
            return

        # Get Users
        users_result = await session.execute(select(models.OrganizationUser).where(models.OrganizationUser.org_id == org.id))
        users = users_result.scalars().all()
        
        await message.answer(
            f"📊 <b>Статистика группы: {org.name}</b>\n"
            f"Код приглашения: <code>{org.invite_code}</code>\n"
            f"Всего пользователей: {len(users)}\n",
            parse_mode="HTML"
        )

@dp.message(F.text == "Удалить пользователя")
async def delete_user_menu(message: types.Message):
    telegram_id = message.from_user.id
    
    async with AsyncSessionLocal() as session:
        org = (await session.execute(select(models.Organization).where(models.Organization.owner_telegram_id == telegram_id))).scalars().first()
        if not org:
            await message.answer("Сначала создайте группу.")
            return
            
        users = (await session.execute(select(models.OrganizationUser).where(models.OrganizationUser.org_id == org.id))).scalars().all()
       
        if not users:
            await message.answer("В вашей группе пока нет пользователей.")
            return
            
        # Create inline keyboard with users
        kb = InlineKeyboardMarkup(inline_keyboard=[])
        for user in users:
            # Show shortened ID
            short_id = user.extension_id[:8]
            kb.inline_keyboard.append([
                InlineKeyboardButton(text=f"User {short_id}", callback_data=f"del_{user.extension_id}")
            ])
            
        await message.answer("Выберите пользователя для удаления:", reply_markup=kb)

@dp.callback_query(F.data.startswith("del_"))
async def process_delete_callback(callback: types.CallbackQuery):
    extension_id = callback.data.split("del_")[1]
    telegram_id = callback.from_user.id
    
    async with AsyncSessionLocal() as session:
        org = (await session.execute(select(models.Organization).where(models.Organization.owner_telegram_id == telegram_id))).scalars().first()
        if org:
             # Verify user belongs to this org
            user_to_del = (await session.execute(select(models.OrganizationUser).where(
                (models.OrganizationUser.extension_id == extension_id) & 
                (models.OrganizationUser.org_id == org.id)
            ))).scalars().first()
            
            if user_to_del:
                await session.delete(user_to_del)
                await session.commit()
                await callback.message.edit_text(f"Пользователь {extension_id[:8]}... был удален.")
            else:
                await callback.answer("Пользователь не найден или уже удален")
        else:
            await callback.answer("Ошибка доступа")
    
    await callback.answer()

# --- Run ---
async def main():
    try:
        ip = socket.gethostbyname("api.telegram.org")
        print(f"DEBUG: api.telegram.org resolved to {ip}")
    except Exception as e:
        print(f"DEBUG: Failed to resolve api.telegram.org synchronously: {e}")

    # Initialize Bot with custom session to force IPv4
    session = IPv4Session()
    bot = Bot(token=BOT_TOKEN, session=session)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
