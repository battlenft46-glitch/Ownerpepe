import asyncio
import logging
import sqlite3
import random
import time
import re
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from collections import defaultdict

from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command, CommandStart, CommandObject
from aiogram.filters import BaseFilter
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.exceptions import TelegramBadRequest

# ========== КОНФИГУРАЦИЯ ==========
BOT_TOKEN = "8395660188:AAHnNqRAyYm8fQ0xvocyY86byxdpPIxbBU0"
OWNER_ID = 942564033  # ID владельца бота

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Инициализация бота
bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)
dp = Dispatcher()

# База данных
DB_NAME = "chat_stats_final.db"

# ========== КОНСТАНТЫ ==========

# Система рангов (0-4)
RANKS = {
    0: {"name": "👤 Участник", "emoji": "👤", "color": "#808080"},
    1: {"name": "🛡️ Модератор", "emoji": "🛡️", "color": "#4CAF50"},
    2: {"name": "⚡ Старший модератор", "emoji": "⚡", "color": "#2196F3"},
    3: {"name": "👑 Администратор", "emoji": "👑", "color": "#FF9800"},
    4: {"name": "🔥 Владелец", "emoji": "🔥", "color": "#F44336"}
}

# Допустимые команды для каждого ранга
RANK_PERMISSIONS = {
    0: [],  # Участник - нет прав
    1: ["warn", "mute", "unwarn", "unmute"],  # Модератор
    2: ["warn", "mute", "unwarn", "unmute", "kick"],  # Старший модератор
    3: ["warn", "mute", "unwarn", "unmute", "kick", "ban", "unban"],  # Администратор
    4: ["warn", "mute", "unwarn", "unmute", "kick", "ban", "unban", "setrank"]  # Владелец
}

# Длительности наказаний
MUTE_DURATIONS = {
    "1m": 60,           # 1 минута
    "10m": 600,         # 10 минут
    "1h": 3600,         # 1 час
    "1d": 86400,        # 1 день
    "1w": 604800,       # 1 неделя
    "1мин": 60,
    "10мин": 600,
    "1ч": 3600,
    "1д": 86400,
    "1н": 604800,
}

MAX_WARNS = 3

# ========== RP-КОМАНДЫ ==========

RP_ACTIONS = {
    "обнять": {
        "verbs": ["обнял(а)", "прижал(а) к груди", "затискал(а)", "задушил(а) в объятиях"],
        "emojis": ["🤗", "🫂", "💕", "❤️", "🥰"],
        "messages": [
            "{user1} обнял(а) {user2}! Так тепло! {emoji}",
            "{user1} крепко обнял(а) {user2}! {emoji}",
            "{user1} нежно обнял(а) {user2}! {emoji}",
            "{user1} затискал(а) {user2} в объятиях! {emoji}",
            "{user1} и {user2} обнимаются! {emoji}"
        ]
    },
    "убить": {
        "verbs": ["убил(а)", "прикончил(а)", "ликвидировал(а)", "отправил(а) на тот свет"],
        "emojis": ["🔪", "💀", "☠️", "⚰️", "🩸"],
        "messages": [
            "{user1} жестоко убил(а) {user2}! {emoji}",
            "{user1} прикончил(а) {user2}! RIP {emoji}",
            "{user1} отправил(а) {user2} на тот свет! {emoji}",
            "{user1} ликвидировал(а) {user2}! {emoji}",
            "Покойся с миром, {user2}! {user1} убил(а) тебя! {emoji}"
        ]
    },
    "поцеловать": {
        "verbs": ["поцеловал(а)", "чмокнул(а)", "расцеловал(а)", "засыпал(а) поцелуями"],
        "emojis": ["💋", "😘", "🥰", "❤️", "💏"],
        "messages": [
            "{user1} нежно поцеловал(а) {user2}! {emoji}",
            "{user1} страстно поцеловал(а) {user2}! {emoji}",
            "{user1} чмокнул(а) {user2} в щёчку! {emoji}",
            "{user1} и {user2} целуются! {emoji}",
            "💖 Поцелуй между {user1} и {user2}! {emoji}"
        ]
    },
    "сжечь": {
        "verbs": ["сжёг(сожгла)", "поджёг(подожгла)", "предал(а) огню", "испепелил(а)"],
        "emojis": ["🔥", "🌋", "😡", "💥", "🧨"],
        "messages": [
            "{user1} сжёг(сожгла) {user2} дотла! {emoji}",
            "{user1} поджёг(подожгла) {user2}! Горит! {emoji}",
            "Огонь! {user1} испепелил(а) {user2}! {emoji}",
            "{user1} предал(а) {user2} огню! {emoji}",
            "Пламя поглотило {user2} благодаря {user1}! {emoji}"
        ]
    },
    "расстрелять": {
        "verbs": ["расстрелял(а)", "застрелил(а)", "отстрелял(а)", "изрешетил(а) пулями"],
        "emojis": ["🔫", "💥", "🎯", "📯", "💣"],
        "messages": [
            "{user1} расстрелял(а) {user2}! {emoji}",
            "{user1} застрелил(а) {user2}! {emoji}",
            "Ба-бах! {user1} подстрелил(а) {user2}! {emoji}",
            "{user1} изрешетил(а) {user2} пулями! {emoji}",
            "Стрельба! {user1} попал(а) в {user2}! {emoji}"
        ]
    },
    "пожать_руку": {
        "verbs": ["пожал(а) руку", "поздоровался(ась) за руку", "рукопожал(а)", "дружески похлопал(а) по плечу"],
        "emojis": ["🤝", "🙌", "👋", "🫱", "🫲"],
        "messages": [
            "{user1} пожал(а) руку {user2}! {emoji}",
            "{user1} и {user2} обменялись рукопожатием! {emoji}",
            "Деловое рукопожатие между {user1} и {user2}! {emoji}",
            "{user1} крепко пожал(а) руку {user2}! {emoji}",
            "🤝 Дружеское рукопожатие! {user1} и {user2} {emoji}"
        ]
    },
    "кастрировать": {
        "verbs": ["кастрировал(а)", "лишил(а) мужского достоинства", "оскопил(а)", "провел(а) операцию"],
        "emojis": ["✂️", "⚠️", "🚫", "🔞", "😱"],
        "messages": [
            "Ой! {user1} кастрировал(а) {user2}! {emoji}",
            "{user1} лишил(а) {user2} мужского достоинства! {emoji}",
            "Жестоко! {user1} оскопил(а) {user2}! {emoji}",
            "Больно смотреть! {user1} провел(а) операцию над {user2}! {emoji}",
            "⚠️ Медицинское вмешательство! {user1} и {user2} {emoji}"
        ]
    },
    "уволить": {
        "verbs": ["уволил(а)", "выгнал(а) с работы", "расторг(ла) контракт", "освободил(а) от должности"],
        "emojis": ["💼", "📄", "🚪", "👔", "📉"],
        "messages": [
            "{user1} уволил(а) {user2}! {emoji}",
            "{user1} выгнал(а) {user2} с работы! {emoji}",
            "Карьера окончена! {user1} уволил(а) {user2}! {emoji}",
            "{user1} расторг(ла) контракт с {user2}! {emoji}",
            "👋 {user2} получил(а) расчёт от {user1}! {emoji}"
        ]
    }
}

# Алиасы для RP-команд (для работы без слеша)
RP_ALIASES = {
    "обнять": ["обнять", "обнимашки", "обними", "hug", "обняться"],
    "убить": ["убить", "убийство", "kill", "мочить", "прикончить"],
    "поцеловать": ["поцеловать", "поцелуй", "чмок", "kiss", "целовать"],
    "сжечь": ["сжечь", "поджечь", "burn", "огонь", "пламя"],
    "расстрелять": ["расстрелять", "застрелить", "shoot", "стрелять", "выстрелить"],
    "пожать_руку": ["пожать", "рукопожатие", "handshake", "поздороваться", "пожми"],
    "кастрировать": ["кастрировать", "кастрация", "castrate", "оскопить", "✂️"],
    "уволить": ["уволить", "увольнение", "fire", "выгнать", "расчёт"]
}

# Команды модерации и другие команды на русском и без слеша
ALL_COMMANDS = {
    # Модерация
    "варн": "warn",
    "пред": "warn",
    "предупреждение": "warn",
    "warn": "warn",
    
    "снятьварн": "unwarn",
    "разварн": "unwarn",
    "убратьварн": "unwarn",
    "снятьпред": "unwarn",
    "unwarn": "unwarn",
    
    "мут": "mute",
    "замутить": "mute",
    "заткнуть": "mute",
    "mute": "mute",
    
    "снятьмут": "unmute",
    "размут": "unmute",
    "размутить": "unmute",
    "разговорить": "unmute",
    "unmute": "unmute",
    
    "кик": "kick",
    "выгнать": "kick",
    "выкинуть": "kick",
    "kick": "kick",
    
    "бан": "ban",
    "забанить": "ban",
    "заблокировать": "ban",
    "ban": "ban",
    
    "разбан": "unban",
    "разбанить": "unban",
    "снятьбан": "unban",
    "unban": "unban",
    
    "варны": "warns",
    "предупреждения": "warns",
    "warns": "warns",
    
    "ранг": "setrank",
    "установитьранг": "setrank",
    "setrank": "setrank",
    
    # Статистика
    "статистика": "stats",
    "стата": "stats",
    "stats": "stats",
    
    "топ": "top",
    "лидеры": "top",
    "top": "top",
    
    "инфо": "myinfo",
    "мойинфо": "myinfo",
    "myinfo": "myinfo",
    
    "рпстат": "rpstats",
    "рпстатистика": "rpstats",
    "rpstats": "rpstats",
    
    "айди": "id",
    "ид": "id",
    "id": "id",
    
    "обновитьадминов": "update_admins",
    "update_admins": "update_admins",
    
    "обновитьранг": "update_rank",
    "update_rank": "update_rank",
    
    "помощь": "help",
    "команды": "help",
    "help": "help",
    
    "старт": "start",
    "начать": "start",
    "start": "start"
}

# ========== БАЗА ДАННЫХ ==========

def init_db():
    """Инициализация базы данных"""
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        # Таблица пользователей
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER,
            chat_id INTEGER,
            username TEXT,
            first_name TEXT,
            last_name TEXT,
            messages_count INTEGER DEFAULT 0,
            warns_count INTEGER DEFAULT 0,
            rank INTEGER DEFAULT 0,
            is_banned INTEGER DEFAULT 0,
            muted_until INTEGER DEFAULT 0,
            last_active TIMESTAMP,
            joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (user_id, chat_id)
        )
        ''')
        
        # Таблица чатов
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS chats (
            chat_id INTEGER PRIMARY KEY,
            title TEXT,
            type TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        # Таблица сообщений
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER,
            user_id INTEGER,
            message_type TEXT DEFAULT 'text',
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        # Таблица наказаний
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS punishments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER,
            user_id INTEGER,
            punisher_id INTEGER,
            punishment_type TEXT,
            reason TEXT,
            duration INTEGER,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_active INTEGER DEFAULT 1
        )
        ''')
        
        # Таблица RP-статистики
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS rp_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER,
            from_user_id INTEGER,
            to_user_id INTEGER,
            action_type TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        # Создаем индексы для быстрого поиска
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_messages_chat_user ON messages(chat_id, user_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_messages_timestamp ON messages(timestamp)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_users_chat ON users(chat_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_punishments_chat ON punishments(chat_id)')
        
        conn.commit()
        conn.close()
        logger.info(f"✅ База данных '{DB_NAME}' инициализирована")
    except Exception as e:
        logger.error(f"❌ Ошибка инициализации БД: {e}")

def save_message(chat_id: int, user_id: int, username: str = None, first_name: str = None, last_name: str = None):
    """Сохранение сообщения в БД"""
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        # Сохраняем сообщение
        cursor.execute('''
        INSERT INTO messages (chat_id, user_id, message_type, timestamp)
        VALUES (?, ?, 'text', CURRENT_TIMESTAMP)
        ''', (chat_id, user_id))
        
        # Проверяем, есть ли пользователь в базе
        cursor.execute('''
        SELECT 1 FROM users WHERE chat_id = ? AND user_id = ?
        ''', (chat_id, user_id))
        
        exists = cursor.fetchone()
        
        if not exists:
            # Если пользователя нет, создаем его с messages_count = 1
            cursor.execute('''
            INSERT INTO users (user_id, chat_id, username, first_name, last_name, messages_count, joined_at)
            VALUES (?, ?, ?, ?, ?, 1, CURRENT_TIMESTAMP)
            ''', (user_id, chat_id, username, first_name, last_name))
        else:
            # Если пользователь уже есть, увеличиваем счетчик сообщений
            cursor.execute('''
            UPDATE users 
            SET messages_count = messages_count + 1,
                last_active = CURRENT_TIMESTAMP,
                username = COALESCE(?, username),
                first_name = COALESCE(?, first_name),
                last_name = COALESCE(?, last_name)
            WHERE user_id = ? AND chat_id = ?
            ''', (username, first_name, last_name, user_id, chat_id))
        
        conn.commit()
        conn.close()
        logger.debug(f"Сообщение сохранено: chat_id={chat_id}, user_id={user_id}")
    except Exception as e:
        logger.error(f"Ошибка сохранения сообщения: {e}")

def save_rp_action(chat_id: int, from_user_id: int, to_user_id: int, action_type: str):
    """Сохранение RP-действия"""
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        cursor.execute('''
        INSERT INTO rp_stats (chat_id, from_user_id, to_user_id, action_type)
        VALUES (?, ?, ?, ?)
        ''', (chat_id, from_user_id, to_user_id, action_type))
        
        conn.commit()
        conn.close()
        logger.debug(f"RP действие сохранено: {action_type} от {from_user_id} к {to_user_id}")
    except Exception as e:
        logger.error(f"Ошибка сохранения RP действия: {e}")

def get_rp_stats(chat_id: int, user_id: int = None):
    """Получение RP-статистики"""
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        if user_id:
            # Статистика конкретного пользователя
            cursor.execute('''
            SELECT action_type, COUNT(*) as count
            FROM rp_stats 
            WHERE chat_id = ? AND from_user_id = ?
            GROUP BY action_type
            ORDER BY count DESC
            ''', (chat_id, user_id))
            
            stats = cursor.fetchall()
            total = sum(count for _, count in stats) if stats else 0
            
            return {
                'stats': stats,
                'total': total
            }
        else:
            # Общая статистика чата
            cursor.execute('''
            SELECT from_user_id, COUNT(*) as total_actions
            FROM rp_stats 
            WHERE chat_id = ?
            GROUP BY from_user_id
            ORDER BY total_actions DESC
            LIMIT 10
            ''', (chat_id,))
            
            top_users = cursor.fetchall()
            
            cursor.execute('''
            SELECT action_type, COUNT(*) as total
            FROM rp_stats 
            WHERE chat_id = ?
            GROUP BY action_type
            ORDER BY total DESC
            LIMIT 5
            ''', (chat_id,))
            
            top_actions = cursor.fetchall()
            
            return {
                'top_users': top_users,
                'top_actions': top_actions
            }
    except Exception as e:
        logger.error(f"Ошибка получения RP статистики: {e}")
        return {'top_users': [], 'top_actions': []}
    finally:
        conn.close()

def save_chat(chat_id: int, title: str, chat_type: str):
    """Сохранение информации о чате"""
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        cursor.execute('''
        INSERT OR REPLACE INTO chats (chat_id, title, type)
        VALUES (?, ?, ?)
        ''', (chat_id, title, chat_type))
        
        conn.commit()
        conn.close()
        logger.debug(f"Чат сохранен: {chat_id} - {title}")
    except Exception as e:
        logger.error(f"Ошибка сохранения чата: {e}")

async def get_user_rank(chat_id: int, user_id: int) -> int:
    """Получение ранга пользователя"""
    try:
        # Владелец бота всегда имеет ранг 4
        if user_id == OWNER_ID:
            set_user_rank(chat_id, user_id, 4)
            return 4
        
        # Проверяем в базе данных
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT rank FROM users WHERE chat_id = ? AND user_id = ?
        ''', (chat_id, user_id))
        
        result = cursor.fetchone()
        conn.close()
        
        # Если пользователь есть в базе и его ранг установлен
        if result and result[0] is not None:
            rank = result[0]
            if rank == 4:  # Если уже владелец в базе
                return 4
        
        # Проверяем права в Telegram
        try:
            member = await bot.get_chat_member(chat_id, user_id)
            
            if member.status == "creator":
                set_user_rank(chat_id, user_id, 4)
                return 4
            elif member.status == "administrator":
                if member.can_restrict_members and member.can_promote_members:
                    set_user_rank(chat_id, user_id, 3)
                    return 3
                elif member.can_restrict_members:
                    set_user_rank(chat_id, user_id, 2)
                    return 2
                else:
                    set_user_rank(chat_id, user_id, 1)
                    return 1
        except Exception as e:
            logger.error(f"Ошибка при проверке прав пользователя {user_id}: {e}")
            # Если не удалось проверить права, используем значение из базы или 0
            if result and result[0] is not None:
                return result[0]
            set_user_rank(chat_id, user_id, 0)
            return 0
        
        # Если пользователь не создатель и не администратор
        set_user_rank(chat_id, user_id, 0)
        return 0
    except Exception as e:
        logger.error(f"Ошибка получения ранга пользователя {user_id}: {e}")
        return 0

def set_user_rank(chat_id: int, user_id: int, rank: int):
    """Установка ранга пользователя в БД"""
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        # Проверяем, существует ли пользователь
        cursor.execute('''
        SELECT 1 FROM users WHERE chat_id = ? AND user_id = ?
        ''', (chat_id, user_id))
        
        exists = cursor.fetchone()
        
        if not exists:
            # Если пользователя нет, создаем его
            cursor.execute('''
            INSERT INTO users (user_id, chat_id, rank, joined_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            ''', (user_id, chat_id, rank))
        else:
            # Если пользователь существует, обновляем его ранг
            cursor.execute('''
            UPDATE users SET rank = ? WHERE chat_id = ? AND user_id = ?
            ''', (rank, chat_id, user_id))
        
        conn.commit()
        conn.close()
        logger.debug(f"Ранг установлен: user_id={user_id}, rank={rank}")
    except Exception as e:
        logger.error(f"Ошибка установки ранга: {e}")

async def update_admin_ranks(chat_id: int):
    """Обновление рангов всех администраторов в чате"""
    try:
        # Получаем список администраторов чата
        admins = await bot.get_chat_administrators(chat_id)
        
        for admin in admins:
            user = admin.user
            rank = 0
            
            if admin.status == "creator":
                rank = 4
            elif admin.status == "administrator":
                if admin.can_restrict_members and admin.can_promote_members:
                    rank = 3
                elif admin.can_restrict_members:
                    rank = 2
                else:
                    rank = 1
            
            # Устанавливаем ранг в БД
            set_user_rank(chat_id, user.id, rank)
        
        logger.info(f"Ранги администраторов в чате {chat_id} обновлены")
    except Exception as e:
        logger.error(f"Ошибка обновления рангов администраторов: {e}")

async def update_user_rank(chat_id: int, user_id: int):
    """Принудительное обновление ранга пользователя"""
    try:
        member = await bot.get_chat_member(chat_id, user_id)
        
        if member.status == "creator":
            set_user_rank(chat_id, user_id, 4)
            return 4
        elif member.status == "administrator":
            if member.can_restrict_members and member.can_promote_members:
                set_user_rank(chat_id, user_id, 3)
                return 3
            elif member.can_restrict_members:
                set_user_rank(chat_id, user_id, 2)
                return 2
            else:
                set_user_rank(chat_id, user_id, 1)
                return 1
        else:
            set_user_rank(chat_id, user_id, 0)
            return 0
    except Exception as e:
        logger.error(f"Ошибка обновления ранга пользователя: {e}")
        return None

def get_user_info(chat_id: int, user_id: int) -> Dict:
    """Получение информации о пользователе"""
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT 
            username, first_name, last_name,
            messages_count, warns_count, rank,
            is_banned, muted_until, last_active, joined_at
        FROM users 
        WHERE chat_id = ? AND user_id = ?
        ''', (chat_id, user_id))
        
        user = cursor.fetchone()
        conn.close()
        
        if not user:
            return {}
        
        username, first_name, last_name, messages, warns, rank, is_banned, muted_until, last_active, joined_at = user
        
        # Формируем отображаемое имя
        display_name = ""
        if username and username != "None" and username != "null":
            display_name = f"@{username}"
        elif first_name or last_name:
            display_name = f"{first_name or ''} {last_name or ''}".strip()
        else:
            display_name = f"ID: {user_id}"
        
        return {
            'display_name': display_name,
            'username': username,
            'full_name': f"{first_name or ''} {last_name or ''}".strip(),
            'messages': messages or 0,
            'warns': warns or 0,
            'rank': rank or 0,
            'is_banned': bool(is_banned),
            'muted_until': muted_until or 0,
            'last_active': last_active,
            'joined_at': joined_at
        }
    except Exception as e:
        logger.error(f"Ошибка получения информации о пользователе: {e}")
        return {}

def add_punishment(chat_id: int, user_id: int, punisher_id: int, 
                   punishment_type: str, reason: str = "", duration: int = 0):
    """Добавление наказания в БД"""
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        cursor.execute('''
        INSERT INTO punishments (chat_id, user_id, punisher_id, punishment_type, reason, duration)
        VALUES (?, ?, ?, ?, ?, ?)
        ''', (chat_id, user_id, punisher_id, punishment_type, reason, duration))
        
        # Обновляем счетчик предупреждений
        if punishment_type == "warn":
            cursor.execute('''
            UPDATE users 
            SET warns_count = COALESCE(warns_count, 0) + 1
            WHERE chat_id = ? AND user_id = ?
            ''', (chat_id, user_id))
        elif punishment_type == "unwarn":
            cursor.execute('''
            UPDATE users 
            SET warns_count = CASE WHEN COALESCE(warns_count, 0) > 0 THEN COALESCE(warns_count, 0) - 1 ELSE 0 END
            WHERE chat_id = ? AND user_id = ?
            ''', (chat_id, user_id))
        elif punishment_type == "mute":
            muted_until = int(time.time()) + duration if duration > 0 else 0
            cursor.execute('''
            UPDATE users 
            SET muted_until = ?
            WHERE chat_id = ? AND user_id = ?
            ''', (muted_until, chat_id, user_id))
        elif punishment_type == "unmute":
            cursor.execute('''
            UPDATE users 
            SET muted_until = 0
            WHERE chat_id = ? AND user_id = ?
            ''', (chat_id, user_id))
        
        conn.commit()
        conn.close()
        logger.debug(f"Наказание добавлено: {punishment_type} для user_id={user_id}")
    except Exception as e:
        logger.error(f"Ошибка добавления наказания: {e}")

def get_user_warns(chat_id: int, user_id: int) -> int:
    """Получение количества предупреждений пользователя"""
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT warns_count FROM users WHERE chat_id = ? AND user_id = ?
        ''', (chat_id, user_id))
        
        result = cursor.fetchone()
        conn.close()
        
        return result[0] if result else 0
    except Exception as e:
        logger.error(f"Ошибка получения предупреждений: {e}")
        return 0

def get_top_users(chat_id: int, limit: int = 10, period: str = "all") -> List[Dict]:
    """Получение топа пользователей за определенный период"""
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        # Определяем условие времени в зависимости от периода
        time_condition = ""
        if period == "day":
            time_condition = " AND DATE(m.timestamp) = DATE('now')"
        elif period == "week":
            time_condition = " AND m.timestamp >= datetime('now', '-7 days')"
        elif period == "month":
            time_condition = " AND m.timestamp >= datetime('now', '-30 days')"
        
        # Исправленный запрос для подсчета сообщений за период
        query = f'''
        SELECT 
            u.user_id,
            u.username,
            u.first_name,
            u.last_name,
            COALESCE(m.message_count, 0) as messages,
            COALESCE(u.rank, 0) as rank,
            COALESCE(u.warns_count, 0) as warns
        FROM users u
        LEFT JOIN (
            SELECT 
                user_id,
                COUNT(*) as message_count
            FROM messages 
            WHERE chat_id = ? {time_condition}
            GROUP BY user_id
        ) m ON u.user_id = m.user_id
        WHERE u.chat_id = ?
        ORDER BY COALESCE(m.message_count, 0) DESC, u.messages_count DESC
        LIMIT ?
        '''
        
        cursor.execute(query, (chat_id, chat_id, limit))
        users = cursor.fetchall()
        conn.close()
        
        result = []
        for user in users:
            user_id, username, first_name, last_name, messages, rank, warns = user
            
            # Формируем отображаемое имя
            display_name = ""
            if username and username != "None" and username != "null":
                display_name = f"@{username}"
            elif first_name or last_name:
                display_name = f"{first_name or ''} {last_name or ''}".strip()
            else:
                display_name = f"ID: {user_id}"
            
            result.append({
                'user_id': user_id,
                'display_name': display_name,
                'messages': messages or 0,
                'rank': rank or 0,
                'warns': warns or 0
            })
        
        return result
    except Exception as e:
        logger.error(f"Ошибка получения топа пользователей: {e}")
        return []

def get_chat_stats(chat_id: int, period: str = "all") -> Dict:
    """Получение статистики чата за определенный период"""
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        # Определяем условие времени в зависимости от периода
        time_condition = ""
        if period == "day":
            time_condition = "WHERE DATE(timestamp) = DATE('now')"
        elif period == "week":
            time_condition = "WHERE timestamp >= datetime('now', '-7 days')"
        elif period == "month":
            time_condition = "WHERE timestamp >= datetime('now', '-30 days')"
        
        # Общая статистика сообщений
        messages_query = f"SELECT COUNT(*) as total_messages FROM messages WHERE chat_id = ?"
        if time_condition:
            messages_query = f"SELECT COUNT(*) as total_messages FROM messages WHERE chat_id = ? AND {time_condition.replace('WHERE', '')}"
        
        cursor.execute(messages_query, (chat_id,))
        result = cursor.fetchone()
        total_messages = result[0] if result else 0
        
        # Уникальные пользователи за период
        users_query = f"SELECT COUNT(DISTINCT user_id) as total_users FROM messages WHERE chat_id = ?"
        if time_condition:
            users_query = f"SELECT COUNT(DISTINCT user_id) as total_users FROM messages WHERE chat_id = ? AND {time_condition.replace('WHERE', '')}"
        
        cursor.execute(users_query, (chat_id,))
        result = cursor.fetchone()
        total_users = result[0] if result else 0
        
        # Всего зарегистрированных пользователей
        cursor.execute("SELECT COUNT(*) FROM users WHERE chat_id = ?", (chat_id,))
        result = cursor.fetchone()
        registered_users = result[0] if result else 0
        
        # Статистика наказаний
        punishment_query = "SELECT COUNT(*) FROM punishments WHERE chat_id = ?"
        if time_condition:
            punishment_query = f"SELECT COUNT(*) FROM punishments WHERE chat_id = ? AND {time_condition.replace('WHERE', '')}"
        
        cursor.execute(punishment_query, (chat_id,))
        result = cursor.fetchone()
        total_punishments = result[0] if result else 0
        
        # RP статистика
        rp_query = "SELECT COUNT(*) FROM rp_stats WHERE chat_id = ?"
        if time_condition:
            rp_query = f"SELECT COUNT(*) FROM rp_stats WHERE chat_id = ? AND {time_condition.replace('WHERE', '')}"
        
        cursor.execute(rp_query, (chat_id,))
        result = cursor.fetchone()
        total_rp_actions = result[0] if result else 0
        
        conn.close()
        
        return {
            'total_messages': total_messages,
            'total_users': total_users,
            'registered_users': registered_users,
            'total_punishments': total_punishments,
            'total_rp_actions': total_rp_actions,
            'period': period
        }
    except Exception as e:
        logger.error(f"Ошибка получения статистики чата: {e}")
        return {
            'total_messages': 0,
            'total_users': 0,
            'registered_users': 0,
            'total_punishments': 0,
            'total_rp_actions': 0,
            'period': period
        }

# ========== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ==========

def format_duration(seconds: int) -> str:
    """Форматирование длительности"""
    if seconds == 0:
        return "навсегда"
    
    intervals = [
        ('неделя', 604800),
        ('день', 86400),
        ('час', 3600),
        ('минута', 60),
        ('секунда', 1)
    ]
    
    result = []
    for name, count in intervals:
        value = seconds // count
        if value:
            seconds -= value * count
            if value == 1:
                name = name.rstrip('а') if name.endswith('а') else name.rstrip('ы')
            elif value in [2, 3, 4]:
                if name == 'день':
                    name = 'дня'
                elif name == 'час':
                    name = 'часа'
                elif name == 'минута':
                    name = 'минуты'
                elif name == 'секунда':
                    name = 'секунды'
            result.append(f"{value} {name}")
    
    return ", ".join(result[:2])

async def check_permission(chat_id: int, user_id: int, command: str) -> bool:
    """Проверка разрешения на выполнение команды"""
    try:
        user_rank = await get_user_rank(chat_id, user_id)
        allowed_commands = RANK_PERMISSIONS.get(user_rank, [])
        has_permission = command in allowed_commands
        logger.debug(f"Проверка разрешения: user_id={user_id}, rank={user_rank}, command={command}, разрешено={has_permission}")
        return has_permission
    except Exception as e:
        logger.error(f"Ошибка проверки разрешений: {e}")
        return False

async def resolve_user_identifier(chat_id: int, identifier: str) -> Optional[int]:
    """Разрешение идентификатора пользователя (username, ID, упоминание)"""
    if not identifier:
        return None
    
    # Если это ID
    if identifier.isdigit():
        return int(identifier)
    
    # Если это username (с @ или без)
    identifier = identifier.lstrip('@')
    
    try:
        # Для начала проверяем в базе данных
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        # Ищем по username
        cursor.execute('''
        SELECT user_id FROM users 
        WHERE chat_id = ? AND (username = ? OR username LIKE ?)
        LIMIT 1
        ''', (chat_id, identifier, f"%{identifier}%"))
        
        result = cursor.fetchone()
        conn.close()
        
        if result:
            return result[0]
        
        # Если не нашли в базе, пытаемся получить через API (только если это упоминание)
        if identifier.startswith('id') or identifier.replace('id', '').isdigit():
            user_id = identifier.replace('id', '').strip()
            if user_id.isdigit():
                return int(user_id)
        
    except Exception as e:
        logger.error(f"Ошибка разрешения пользователя {identifier}: {e}")
    
    return None

def get_rp_action_message(action_key: str, user1_name: str, user2_name: str) -> str:
    """Генерация случайного сообщения для RP-действия"""
    if action_key not in RP_ACTIONS:
        return f"{user1_name} что-то сделал(а) с {user2_name}"
    
    action_data = RP_ACTIONS[action_key]
    message_template = random.choice(action_data['messages'])
    emoji = random.choice(action_data['emojis'])
    
    return message_template.format(
        user1=user1_name,
        user2=user2_name,
        emoji=emoji
    )

async def get_user_display_name(chat_id: int, user_id: int) -> str:
    """Получение отображаемого имени пользователя"""
    try:
        # Пытаемся получить информацию о пользователе через API
        chat_member = await bot.get_chat_member(chat_id, user_id)
        user = chat_member.user
        
        if user.username:
            return f"@{user.username}"
        elif user.first_name or user.last_name:
            name = f"{user.first_name or ''} {user.last_name or ''}".strip()
            return f'{name}'
        else:
            return f"ID: {user_id}"
    except Exception as e:
        logger.error(f"Ошибка получения имени пользователя {user_id}: {e}")
        # Пробуем получить из базы
        user_info = get_user_info(chat_id, user_id)
        if user_info and user_info.get('display_name'):
            return user_info['display_name']
        return f"ID: {user_id}"

def add_user_to_db(chat_id: int, user_id: int, username: str = None, first_name: str = None, last_name: str = None):
    """Добавляет пользователя в базу, если его нет"""
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        # Проверяем, существует ли пользователь
        cursor.execute('''
        SELECT 1 FROM users WHERE chat_id = ? AND user_id = ?
        ''', (chat_id, user_id))
        
        exists = cursor.fetchone()
        
        if not exists:
            # Если пользователя нет, создаем его
            cursor.execute('''
            INSERT INTO users (user_id, chat_id, username, first_name, last_name, joined_at)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ''', (user_id, chat_id, username, first_name, last_name))
            logger.debug(f"Пользователь добавлен в БД: user_id={user_id}")
        
        conn.commit()
        conn.close()
    except Exception as e:
        logger.error(f"Ошибка добавления пользователя в БД: {e}")

# ========== КАСТОМНЫЙ ФИЛЬТР ДЛЯ КОМАНД БЕЗ СЛЕША ==========

class TextCommandFilter(BaseFilter):
    """Фильтр для команд без слеша"""
    def __init__(self):
        pass
    
    async def __call__(self, message: Message) -> bool:
        if not message.text:
            return False
        
        text = message.text.strip()
        
        # Убираем возможное упоминание бота в начале
        if text.startswith('@'):
            parts = text.split(maxsplit=1)
            if len(parts) > 1:
                text = parts[1]
        
        # Разделяем команду и аргументы
        parts = text.split(maxsplit=1)
        command = parts[0].lower()  # Приводим к нижнему регистру
        
        # Проверяем, является ли это командой
        if command in ALL_COMMANDS:
            return True
        
        # Проверяем, является ли это RP-командой
        for action_key, aliases in RP_ALIASES.items():
            if command in aliases:
                return True
        
        return False

# ========== ОБРАБОТЧИК КОМАНД БЕЗ СЛЕША ==========

@dp.message(TextCommandFilter())
async def handle_command_without_slash(message: Message):
    """Обработка команд без слеша"""
    try:
        chat_id = message.chat.id
        user_id = message.from_user.id
        
        text = message.text.strip()
        
        # Убираем возможное упоминание бота в начале
        if text.startswith('@'):
            parts = text.split(maxsplit=1)
            if len(parts) > 1:
                text = parts[1]
        
        # Разделяем команду и аргументы
        parts = text.split(maxsplit=1)
        command = parts[0].lower()
        args = parts[1] if len(parts) > 1 else ""
        
        # Проверяем, является ли это командой
        if command in ALL_COMMANDS:
            command_type = ALL_COMMANDS[command]
            
            # Обрабатываем команды статистики
            if command_type == "stats":
                await process_stats_command(chat_id, user_id, message, args)
            elif command_type == "top":
                await process_top_command(chat_id, user_id, message, args)
            elif command_type == "myinfo":
                await process_myinfo_command(chat_id, user_id, message, args)
            elif command_type == "rpstats":
                await process_rpstats_command(chat_id, user_id, message, args)
            elif command_type == "id":
                await process_id_command(chat_id, user_id, message, args)
            elif command_type == "update_admins":
                await process_update_admins_command(chat_id, user_id, message, args)
            elif command_type == "update_rank":
                await process_update_rank_command(chat_id, user_id, message, args)
            elif command_type == "help":
                await process_help_command(chat_id, user_id, message, args)
            elif command_type == "start":
                await process_start_command(chat_id, user_id, message, args)
            # Обрабатываем команды модерации
            elif command_type == "warn":
                await process_warn_command(chat_id, user_id, message, args)
            elif command_type == "unwarn":
                await process_unwarn_command(chat_id, user_id, message, args)
            elif command_type == "mute":
                await process_mute_command(chat_id, user_id, message, args)
            elif command_type == "unmute":
                await process_unmute_command(chat_id, user_id, message, args)
            elif command_type == "kick":
                await process_kick_command(chat_id, user_id, message, args)
            elif command_type == "ban":
                await process_ban_command(chat_id, user_id, message, args)
            elif command_type == "unban":
                await process_unban_command(chat_id, user_id, message, args)
            elif command_type == "warns":
                await process_warns_command(chat_id, user_id, message, args)
            elif command_type == "setrank":
                await process_setrank_command(chat_id, user_id, message, args)
        
        # Проверяем, является ли это RP-командой
        else:
            for action_key, aliases in RP_ALIASES.items():
                if command in aliases:
                    await handle_rp_command_without_slash(message, action_key, args)
                    break
    except Exception as e:
        logger.error(f"Ошибка обработки команды без слеша: {e}")

async def handle_rp_command_without_slash(message: Message, action_key: str, args: str = ""):
    """Обработка RP-команды без слеша"""
    try:
        chat_id = message.chat.id
        from_user_id = message.from_user.id
        
        # Получаем цель (target)
        target_id = None
        target_user = None
        
        # Проверяем reply сообщение
        if message.reply_to_message:
            target_user = message.reply_to_message.from_user
            target_id = target_user.id
        elif args:
            # Парсим аргументы
            target_id = await resolve_user_identifier(chat_id, args)
        
        # Если цель не найдена
        if not target_id:
            action_name = action_key.replace('_', ' ')
            await message.answer(f"ℹ️ <b>Использование:</b>\n<code>{action_name} [@юзер/id]</code>\nИли ответьте на сообщение пользователя")
            return
        
        # Нельзя взаимодействовать с самим собой
        if target_id == from_user_id:
            responses = [
                "🤨 Зачем ты это делаешь с самим собой?",
                "😶 Странное поведение...",
                "🤔 Сам с собой взаимодействуешь?",
                "🙄 Немного неловкая ситуация...",
                "😅 Может найдёшь кого-то другого?"
            ]
            await message.answer(random.choice(responses))
            return
        
        # Добавляем пользователя в базу (если его нет)
        add_user_to_db(
            chat_id, from_user_id,
            message.from_user.username,
            message.from_user.first_name,
            message.from_user.last_name
        )
        
        # Если цель из reply, добавляем и ее в базу
        if message.reply_to_message and target_user:
            add_user_to_db(
                chat_id, target_id,
                target_user.username,
                target_user.first_name,
                target_user.last_name
            )
        
        # Получаем отображаемые имена
        from_display = await get_user_display_name(chat_id, from_user_id)
        to_display = await get_user_display_name(chat_id, target_id)
        
        # Генерируем сообщение
        rp_message = get_rp_action_message(action_key, from_display, to_display)
        
        # Сохраняем действие в БД
        save_rp_action(chat_id, from_user_id, target_id, action_key)
        
        # Отправляем сообщение
        await message.answer(rp_message)
    except Exception as e:
        logger.error(f"Ошибка обработки RP команды: {e}")

# ========== ФУНКЦИИ ДЛЯ ОБРАБОТКИ КОМАНД СТАТИСТИКИ ==========

async def process_stats_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды статистика"""
    try:
        # Определяем период
        period = "all"
        if args:
            args_lower = args.lower()
            if "день" in args_lower or "сегодня" in args_lower:
                period = "day"
            elif "недел" in args_lower or "неделя" in args_lower:
                period = "week"
            elif "месяц" in args_lower:
                period = "month"
        
        # Получаем статистику
        stats = get_chat_stats(chat_id, period)
        
        # Определяем название периода
        period_names = {
            "all": "за всё время",
            "day": "за сегодня",
            "week": "за неделю",
            "month": "за месяц"
        }
        
        period_name = period_names.get(period, "за всё время")
        
        stats_text = f"""
📊 <b>Статистика чата {period_name}:</b>

<b>📈 Активность:</b>
📨 Сообщений: <code>{stats.get('total_messages', 0)}</code>
👥 Активных пользователей: <code>{stats.get('total_users', 0)}</code>
👤 Зарегистрированных: <code>{stats.get('registered_users', 0)}</code>

<b>⚖️ Модерация:</b>
⚖️ Всего наказаний: <code>{stats.get('total_punishments', 0)}</code>

<b>🎮 RP-активность:</b>
🎭 RP-действий: <code>{stats.get('total_rp_actions', 0)}</code>
"""
        
        # Добавляем кнопки для выбора периода
        keyboard = InlineKeyboardBuilder()
        if period != "day":
            keyboard.button(text="📅 За день", callback_data=f"stats_day:{chat_id}")
        if period != "week":
            keyboard.button(text="📅 За неделю", callback_data=f"stats_week:{chat_id}")
        if period != "month":
            keyboard.button(text="📅 За месяц", callback_data=f"stats_month:{chat_id}")
        if period != "all":
            keyboard.button(text="📊 За всё время", callback_data=f"stats_all:{chat_id}")
        
        keyboard.adjust(2)
        
        await message.answer(stats_text, reply_markup=keyboard.as_markup())
    except Exception as e:
        logger.error(f"Ошибка обработки команды статистика: {e}")
        await message.answer("❌ <b>Ошибка при получении статистики</b>")

async def process_top_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды топ"""
    try:
        # Определяем период
        period = "all"
        if args:
            args_lower = args.lower()
            if "день" in args_lower or "сегодня" in args_lower:
                period = "day"
            elif "недел" in args_lower or "неделя" in args_lower:
                period = "week"
            elif "месяц" in args_lower:
                period = "month"
        
        top_users = get_top_users(chat_id, limit=10, period=period)
        
        if not top_users:
            await message.answer("📭 <b>В чате пока нет статистики сообщений.</b>")
            return
        
        # Определяем название периода
        period_names = {
            "all": "за всё время",
            "day": "за сегодня",
            "week": "за неделю",
            "month": "за месяц"
        }
        
        period_name = period_names.get(period, "за всё время")
        
        text = f"🏆 <b>Топ активных пользователей {period_name}:</b>\n\n"
        
        for i, user in enumerate(top_users, 1):
            rank_emoji = RANKS.get(user['rank'], RANKS[0])["emoji"]
            text += f"{i}. {rank_emoji} {user['display_name']}\n"
            text += f"   📊 Сообщений: <b>{user['messages']}</b>\n"
            
            if user['warns'] > 0:
                text += f"   ⚠️ Варнов: <b>{user['warns']}</b>\n"
            
            text += "\n"
        
        # Добавляем кнопки для выбора периода
        keyboard = InlineKeyboardBuilder()
        if period != "day":
            keyboard.button(text="📅 За день", callback_data=f"top_day:{chat_id}")
        if period != "week":
            keyboard.button(text="📅 За неделю", callback_data=f"top_week:{chat_id}")
        if period != "month":
            keyboard.button(text="📅 За месяц", callback_data=f"top_month:{chat_id}")
        if period != "all":
            keyboard.button(text="📊 За всё время", callback_data=f"top_all:{chat_id}")
        
        keyboard.adjust(2)
        
        await message.answer(text, reply_markup=keyboard.as_markup())
    except Exception as e:
        logger.error(f"Ошибка обработки команды топ: {e}")
        await message.answer("❌ <b>Ошибка при получении топа пользователей</b>")

async def process_myinfo_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды инфо"""
    try:
        # Если есть аргументы или reply, показываем информацию о другом пользователе
        target_id = user_id
        
        if message.reply_to_message:
            target_user = message.reply_to_message.from_user
            target_id = target_user.id
        elif args:
            target_id = await resolve_user_identifier(chat_id, args)
            if not target_id:
                await message.answer("❌ <b>Не удалось распознать пользователя!</b>\nИспользуйте @username, ID или ответьте на сообщение")
                return
        
        # Получаем информацию о пользователе
        user_info = get_user_info(chat_id, target_id)
        
        if not user_info:
            # Если пользователя нет в базе, создаем запись
            try:
                # Пытаемся получить информацию из Telegram
                member = await bot.get_chat_member(chat_id, target_id)
                user = member.user
                
                # Создаем запись в базе
                add_user_to_db(
                    chat_id, target_id,
                    user.username,
                    user.first_name,
                    user.last_name
                )
                
                # Получаем обновленную информацию
                user_info = get_user_info(chat_id, target_id)
            except:
                # Если не удалось получить из Telegram, создаем базовую запись
                add_user_to_db(chat_id, target_id)
                user_info = get_user_info(chat_id, target_id)
        
        # Получаем ранг пользователя
        user_rank = await get_user_rank(chat_id, target_id)
        rank_data = RANKS.get(user_rank, RANKS[0])
        rank_name = rank_data["name"]
        
        # Форматируем даты
        joined_at = user_info.get('joined_at', 'Неизвестно')
        if joined_at and joined_at != 'Неизвестно':
            if isinstance(joined_at, str):
                try:
                    # Пытаемся преобразовать строку в читаемый формат
                    joined_date = joined_at.split()[0].replace('-', '.')
                except:
                    joined_date = "Неизвестно"
            else:
                joined_date = joined_at.strftime('%d.%m.%Y')
        else:
            joined_date = "Неизвестно"
        
        info_text = f"""
👤 <b>Информация о пользователе:</b>

<b>📝 Имя:</b> {user_info.get('display_name', f'ID: {target_id}')}
<b>🎖️ Ранг:</b> {rank_name}

<b>📊 Активность:</b>
📨 Сообщений: <code>{user_info.get('messages', 0)}</code>
⚠️ Предупреждений: <code>{user_info.get('warns', 0)}/{MAX_WARNS}</code>
📅 В чате с: <code>{joined_date}</code>
"""
        
        # Добавляем информацию о статусе
        if user_info.get('is_banned'):
            info_text += "\n🚫 <b>Заблокирован в этом чате</b>"
        elif user_info.get('muted_until', 0) > time.time():
            mute_until = datetime.fromtimestamp(user_info['muted_until']).strftime('%d.%m.%Y %H:%M')
            info_text += f"\n🔇 <b>Замучен до:</b> <code>{mute_until}</code>"
        
        await message.answer(info_text)
    except Exception as e:
        logger.error(f"Ошибка обработки команды инфо: {e}")
        await message.answer("❌ <b>Ошибка при получении информации о пользователе</b>")

async def process_rpstats_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды рпстат"""
    try:
        # Проверяем, запрашивается ли статистика конкретного пользователя
        target_id = None
        if message.reply_to_message:
            target_user = message.reply_to_message.from_user
            target_id = target_user.id
        elif args:
            target_id = await resolve_user_identifier(chat_id, args)
        
        if target_id:
            # Статистика конкретного пользователя
            user_info = get_user_info(chat_id, target_id)
            if not user_info:
                await message.answer("❌ <b>Пользователь не найден в базе данных.</b>")
                return
            
            rp_stats = get_rp_stats(chat_id, target_id)
            
            if not rp_stats['stats']:
                await message.answer(f"📭 <b>У пользователя {user_info['display_name']} нет RP-статистики.</b>")
                return
            
            text = f"🎮 <b>RP-статистика пользователя {user_info['display_name']}:</b>\n\n"
            text += f"📊 Всего действий: <b>{rp_stats['total']}</b>\n\n"
            
            for action_type, count in rp_stats['stats'][:10]:
                action_name = action_type.replace('_', ' ')
                text += f"• <b>{action_name}</b>: <code>{count}</code> раз\n"
        
        else:
            # Общая статистика чата
            rp_stats = get_rp_stats(chat_id)
            
            if not rp_stats['top_users']:
                await message.answer("📭 <b>В чате еще не было RP-взаимодействий.</b>")
                return
            
            text = "🎮 <b>Общая RP-статистика чата:</b>\n\n"
            
            text += "<b>🏆 Топ пользователей:</b>\n"
            for i, (user_id, total_actions) in enumerate(rp_stats['top_users'][:10], 1):
                user_info = get_user_info(chat_id, user_id)
                display_name = user_info['display_name'] if user_info else f"ID: {user_id}"
                text += f"{i}. {display_name} - <b>{total_actions}</b> действий\n"
            
            text += "\n<b>🔥 Самые популярные действия:</b>\n"
            for i, (action_type, count) in enumerate(rp_stats['top_actions'][:5], 1):
                action_name = action_type.replace('_', ' ')
                text += f"{i}. <b>{action_name}</b> - <code>{count}</code> раз\n"
        
        await message.answer(text)
    except Exception as e:
        logger.error(f"Ошибка обработки команды рпстат: {e}")
        await message.answer("❌ <b>Ошибка при получении RP статистики</b>")

async def process_id_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды айди"""
    try:
        # Если есть аргументы или reply, показываем ID другого пользователя
        target_user = message.from_user
        
        if message.reply_to_message:
            target_user = message.reply_to_message.from_user
        elif args:
            target_id = await resolve_user_identifier(chat_id, args)
            if target_id:
                try:
                    member = await bot.get_chat_member(chat_id, target_id)
                    target_user = member.user
                except:
                    await message.answer(f"🆔 <b>ID пользователя:</b> <code>{target_id}</code>")
                    return
        
        text = f"""
👤 <b>Информация о пользователе:</b>

<b>🆔 ID:</b> <code>{target_user.id}</code>
<b>📝 Имя:</b> <code>{target_user.first_name or ''} {target_user.last_name or ''}</code>
<b>🔗 Username:</b> <code>@{target_user.username}</code> (если есть)
<b>💬 Chat ID:</b> <code>{chat_id}</code>
"""
        
        await message.answer(text)
    except Exception as e:
        logger.error(f"Ошибка обработки команды айди: {e}")
        await message.answer("❌ <b>Ошибка при получении ID</b>")

async def process_update_admins_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды обновитьадминов"""
    try:
        # Проверяем разрешения
        user_rank = await get_user_rank(chat_id, user_id)
        if user_rank < 3:
            await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
            return
        
        await update_admin_ranks(chat_id)
        await message.answer("✅ <b>Ранги администраторов обновлены!</b>")
    except Exception as e:
        logger.error(f"Ошибка обработки команды обновитьадминов: {e}")
        await message.answer("❌ <b>Ошибка при обновлении администраторов</b>")

async def process_update_rank_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды обновитьранг"""
    try:
        # Проверяем разрешения
        user_rank = await get_user_rank(chat_id, user_id)
        if user_rank < 3:
            await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
            return
        
        if not args:
            await message.answer("ℹ️ <b>Использование:</b>\n<code>обновитьранг [@юзер/id]</code>")
            return
        
        target_id = await resolve_user_identifier(chat_id, args)
        if not target_id:
            await message.answer("❌ <b>Не удалось распознать пользователя!</b>\nИспользуйте @username или ID")
            return
        
        # Обновляем ранг
        new_rank = await update_user_rank(chat_id, target_id)
        
        if new_rank is None:
            await message.answer("❌ <b>Не удалось обновить ранг пользователя</b>")
            return
        
        target_display = await get_user_display_name(chat_id, target_id)
        rank_name = RANKS.get(new_rank, RANKS[0])["name"]
        
        await message.answer(f"✅ <b>Ранг пользователя {target_display} обновлен на {rank_name}</b>")
    except Exception as e:
        logger.error(f"Ошибка обработки команды обновитьранг: {e}")
        await message.answer("❌ <b>Ошибка при обновлении ранга</b>")

async def process_help_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды помощь"""
    try:
        user_rank = await get_user_rank(chat_id, user_id)
        
        help_text = "📚 <b>Доступные команды:</b>\n\n"
        
        # Общие команды для всех
        help_text += "<b>👤 Для всех:</b>\n"
        help_text += "• <code>старт</code> - Начать работу с ботом\n"
        help_text += "• <code>помощь</code> - Показать это сообщение\n"
        help_text += "• <code>топ</code> - Топ активных пользователей\n"
        help_text += "• <code>статистика</code> - Статистика чата\n"
        help_text += "• <code>инфо</code> - Ваша статистика\n"
        help_text += "• <code>рпстат</code> - RP-статистика\n"
        help_text += "• <code>айди</code> - Узнать свой ID\n\n"
        
        # RP-команды
        help_text += "<b>🎮 RP-команды (можно писать без /):</b>\n"
        rp_commands_list = list(RP_ACTIONS.keys())[:5]
        for cmd in rp_commands_list:
            action_name = cmd.replace('_', ' ')
            help_text += f"• <code>{action_name} [@юзер]</code> - {RP_ACTIONS[cmd]['messages'][0].split('!')[0]}\n"
        help_text += "• ... и другие (всего 8 действий)\n\n"
        
        # Команды модерации (только для тех, у кого есть права)
        if user_rank > 0:
            help_text += "<b>⚙️ Команды модерации (можно писать без /):</b>\n"
            
            if user_rank >= 1:
                help_text += "• <code>варн [@юзер] [причина]</code> - Выдать предупреждение\n"
                help_text += "• <code>мут [@юзер] [время]</code> - Замутить\n"
                help_text += "• <code>снятьварн [@юзер]</code> - Снять предупреждение\n"
                help_text += "• <code>снятьмут [@юзер]</code> - Снять мут\n"
            
            if user_rank >= 2:
                help_text += "• <code>кик [@юзер] [причина]</code> - Кикнуть\n"
            
            if user_rank >= 3:
                help_text += "• <code>бан [@юзер] [причина]</code> - Забанить\n"
                help_text += "• <code>разбан [@юзер]</code> - Разбанить\n"
                help_text += "• <code>обновитьадминов</code> - Обновить ранги админов\n"
                help_text += "• <code>обновитьранг [@юзер]</code> - Обновить ранг\n"
            
            if user_rank >= 4:
                help_text += "• <code>ранг [@юзер] [0-4]</code> - Установить ранг\n"
        
        help_text += "\n<i>💡 Все команды можно использовать, отвечая на сообщение пользователя!</i>"
        
        await message.answer(help_text)
    except Exception as e:
        logger.error(f"Ошибка обработки команды помощь: {e}")
        await message.answer("❌ <b>Ошибка при отображении справки</b>")

async def process_start_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды старт"""
    try:
        welcome_text = """
🤖 <b>Что этот еблан делает на калькуляторе? Он что, Энштейн?</b>
"""
        
        await message.answer(welcome_text)
    except Exception as e:
        logger.error(f"Ошибка обработки команды старт: {e}")
        await message.answer("❌ <b>Ошибка при старте бота</b>")

# ========== ФУНКЦИИ ДЛЯ ОБРАБОТКИ КОМАНД МОДЕРАЦИИ ==========

async def process_warn_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды варн"""
    try:
        # Проверяем разрешения
        if not await check_permission(chat_id, user_id, "warn"):
            await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
            return
        
        # Проверяем reply сообщение
        if message.reply_to_message:
            target_user = message.reply_to_message.from_user
            target_id = target_user.id
            reason = args or "Без причины"
        elif args:
            # Парсим аргументы
            parts = args.split(maxsplit=1)
            target_identifier = parts[0]
            reason = parts[1] if len(parts) > 1 else "Без причины"
            
            target_id = await resolve_user_identifier(chat_id, target_identifier)
            
            if not target_id:
                await message.answer("❌ <b>Не удалось распознать пользователя!</b>\nИспользуйте @username, ID или ответьте на сообщение")
                return
        else:
            await message.answer("ℹ️ <b>Использование:</b>\n<code>варн [@юзер/id] [причина]</code>\nИли ответьте на сообщение пользователя")
            return
        
        # Проверяем, можем ли мы наказать этого пользователя
        target_rank = await get_user_rank(chat_id, target_id)
        user_rank = await get_user_rank(chat_id, user_id)
        
        if target_rank >= user_rank:
            await message.answer("❌ <b>Вы не можете наказать пользователя с равным или высшим рангом!</b>")
            return
        
        # Получаем информацию о пользователях
        user_display = await get_user_display_name(chat_id, user_id)
        target_display = await get_user_display_name(chat_id, target_id)
        
        # Выдаем предупреждение
        add_punishment(chat_id, target_id, user_id, "warn", reason)
        
        # Получаем новое количество предупреждений
        warns_count = get_user_warns(chat_id, target_id)
        
        warn_text = ""
        if warns_count >= MAX_WARNS:
            try:
                await bot.ban_chat_member(chat_id=chat_id, user_id=target_id)
                add_punishment(chat_id, target_id, user_id, "ban", f"Автоматический бан за {MAX_WARNS} предупреждений")
                warn_text = f"⚠️ <b>Пользователь получил {warns_count}/{MAX_WARNS} предупреждений и был забанен!</b>"
            except Exception as e:
                warn_text = f"⚠️ <b>Пользователь получил {warns_count}/{MAX_WARNS} предупреждений!</b>\nНе удалось автоматически забанить. Забаньте вручную."
        else:
            warn_text = f"⚠️ <b>Пользователь получил предупреждение!</b>\nОсталось предупреждений до бана: <code>{MAX_WARNS - warns_count}</code>"
        
        warn_message = f"""
{warn_text}

<b>👤 Наказан:</b> {target_display}
<b>👮 Кто наказал:</b> {user_display}
<b>📝 Причина:</b> <i>{reason}</i>
<b>⚠️ Всего предупреждений:</b> <code>{warns_count}/{MAX_WARNS}</code>
"""
        
        await message.answer(warn_message)
    except Exception as e:
        logger.error(f"Ошибка обработки команды варн: {e}")
        await message.answer("❌ <b>Ошибка при выдаче предупреждения</b>")

# Остальные функции модерации остаются аналогичными, но с обработкой ошибок
# Для краткости я покажу только функцию warn, остальные будут похожи

async def process_unwarn_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды снятьварн"""
    try:
        if not await check_permission(chat_id, user_id, "unwarn"):
            await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
            return
        
        if message.reply_to_message:
            target_user = message.reply_to_message.from_user
            target_id = target_user.id
        elif args:
            target_id = await resolve_user_identifier(chat_id, args)
            if not target_id:
                await message.answer("❌ <b>Не удалось распознать пользователя!</b>")
                return
        else:
            await message.answer("ℹ️ <b>Использование:</b>\n<code>снятьварн [@юзер/id]</code>")
            return
        
        target_rank = await get_user_rank(chat_id, target_id)
        user_rank = await get_user_rank(chat_id, user_id)
        
        if target_rank >= user_rank:
            await message.answer("❌ <b>Вы не можете снять предупреждение у пользователя с равным или высшим рангом!</b>")
            return
        
        user_display = await get_user_display_name(chat_id, user_id)
        target_display = await get_user_display_name(chat_id, target_id)
        
        warns_before = get_user_warns(chat_id, target_id)
        
        if warns_before <= 0:
            await message.answer(f"ℹ️ <b>У пользователя {target_display} нет предупреждений</b>")
            return
        
        add_punishment(chat_id, target_id, user_id, "unwarn", "Снятие предупреждения")
        warns_after = get_user_warns(chat_id, target_id)
        
        unwarn_message = f"""
✅ <b>Предупреждение снято!</b>

<b>👤 С пользователя:</b> {target_display}
<b>👮 Кто снял:</b> {user_display}
<b>⚠️ Было/стало:</b> <code>{warns_before} → {warns_after}</code> предупреждений
<b>📊 Осталось до бана:</b> <code>{MAX_WARNS - warns_after}</code>
"""
        
        await message.answer(unwarn_message)
    except Exception as e:
        logger.error(f"Ошибка обработки команды снятьварн: {e}")
        await message.answer("❌ <b>Ошибка при снятии предупреждения</b>")

async def process_mute_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды мут"""
    try:
        if not await check_permission(chat_id, user_id, "mute"):
            await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
            return
        
        if message.reply_to_message:
            target_user = message.reply_to_message.from_user
            target_id = target_user.id
            mute_args = args or "1h"
        elif args:
            parts = args.split(maxsplit=1)
            target_identifier = parts[0]
            mute_args = parts[1] if len(parts) > 1 else "1h"
            
            target_id = await resolve_user_identifier(chat_id, target_identifier)
            
            if not target_id:
                await message.answer("❌ <b>Не удалось распознать пользователя!</b>")
                return
        else:
            await message.answer("ℹ️ <b>Использование:</b>\n<code>мут [@юзер/id] [время] [причина]</code>")
            return
        
        # Парсим время мута
        parts = mute_args.split(maxsplit=1) if mute_args else ["1h"]
        duration_str = parts[0].lower()
        reason = parts[1] if len(parts) > 1 else "Без причины"
        
        duration = MUTE_DURATIONS.get(duration_str, 3600)
        
        target_rank = await get_user_rank(chat_id, target_id)
        user_rank = await get_user_rank(chat_id, user_id)
        
        if target_rank >= user_rank:
            await message.answer("❌ <b>Вы не можете наказать пользователя с равным или высшим рангом!</b>")
            return
        
        user_display = await get_user_display_name(chat_id, user_id)
        target_display = await get_user_display_name(chat_id, target_id)
        
        try:
            until_date = int(time.time()) + duration
            await bot.restrict_chat_member(
                chat_id=chat_id,
                user_id=target_id,
                permissions=types.ChatPermissions(
                    can_send_messages=False,
                    can_send_media_messages=False,
                    can_send_polls=False,
                    can_send_other_messages=False,
                    can_add_web_page_previews=False,
                    can_change_info=False,
                    can_invite_users=False,
                    can_pin_messages=False
                ),
                until_date=until_date
            )
            
            add_punishment(chat_id, target_id, user_id, "mute", reason, duration)
            
            mute_message = f"""
🔇 <b>Пользователь получил мут!</b>

<b>👤 Наказан:</b> {target_display}
<b>👮 Кто наказал:</b> {user_display}
<b>⏰ Длительность:</b> <code>{format_duration(duration)}</code>
<b>📝 Причина:</b> <i>{reason}</i>
<b>📅 До:</b> <code>{datetime.fromtimestamp(until_date).strftime('%d.%m.%Y %H:%M')}</code>
"""
            
            await message.answer(mute_message)
        except Exception as e:
            await message.answer(f"❌ <b>Ошибка:</b> Не удалось замутить пользователя.")
    except Exception as e:
        logger.error(f"Ошибка обработки команды мут: {e}")
        await message.answer("❌ <b>Ошибка при выдаче мута</b>")

async def process_unmute_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды снятьмут"""
    try:
        if not await check_permission(chat_id, user_id, "unmute"):
            await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
            return
        
        if message.reply_to_message:
            target_user = message.reply_to_message.from_user
            target_id = target_user.id
        elif args:
            target_id = await resolve_user_identifier(chat_id, args)
            if not target_id:
                await message.answer("❌ <b>Не удалось распознать пользователя!</b>")
                return
        else:
            await message.answer("ℹ️ <b>Использование:</b>\n<code>снятьмут [@юзер/id]</code>")
            return
        
        target_display = await get_user_display_name(chat_id, target_id)
        
        try:
            await bot.restrict_chat_member(
                chat_id=chat_id,
                user_id=target_id,
                permissions=types.ChatPermissions(
                    can_send_messages=True,
                    can_send_media_messages=True,
                    can_send_polls=True,
                    can_send_other_messages=True,
                    can_add_web_page_previews=True,
                    can_change_info=False,
                    can_invite_users=False,
                    can_pin_messages=False
                )
            )
            
            add_punishment(chat_id, target_id, user_id, "unmute", "Снятие мута")
            
            await message.answer(f"🔊 <b>Мут снят с пользователя {target_display}</b>")
        except Exception as e:
            await message.answer(f"❌ <b>Ошибка:</b> Не удалось снять мут.")
    except Exception as e:
        logger.error(f"Ошибка обработки команды снятьмут: {e}")
        await message.answer("❌ <b>Ошибка при снятии мута</b>")

async def process_kick_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды кик"""
    try:
        if not await check_permission(chat_id, user_id, "kick"):
            await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
            return
        
        if message.reply_to_message:
            target_user = message.reply_to_message.from_user
            target_id = target_user.id
            reason = args or "Без причины"
        elif args:
            parts = args.split(maxsplit=1)
            target_identifier = parts[0]
            reason = parts[1] if len(parts) > 1 else "Без причины"
            
            target_id = await resolve_user_identifier(chat_id, target_identifier)
            
            if not target_id:
                await message.answer("❌ <b>Не удалось распознать пользователя!</b>")
                return
        else:
            await message.answer("ℹ️ <b>Использование:</b>\n<code>кик [@юзер/id] [причина]</code>")
            return
        
        target_rank = await get_user_rank(chat_id, target_id)
        user_rank = await get_user_rank(chat_id, user_id)
        
        if target_rank >= user_rank:
            await message.answer("❌ <b>Вы не можете кикнуть пользователя с равным или высшим рангом!</b>")
            return
        
        user_display = await get_user_display_name(chat_id, user_id)
        target_display = await get_user_display_name(chat_id, target_id)
        
        try:
            await bot.ban_chat_member(chat_id=chat_id, user_id=target_id, until_date=int(time.time()) + 60)
            await bot.unban_chat_member(chat_id=chat_id, user_id=target_id)
            
            kick_message = f"""
👢 <b>Пользователь кикнут!</b>

<b>👤 Наказан:</b> {target_display}
<b>👮 Кто наказал:</b> {user_display}
<b>📝 Причина:</b> <i>{reason}</i>
"""
            
            await message.answer(kick_message)
        except Exception as e:
            await message.answer(f"❌ <b>Ошибка:</b> Не удалось кикнуть пользователя.")
    except Exception as e:
        logger.error(f"Ошибка обработки команды кик: {e}")
        await message.answer("❌ <b>Ошибка при кике пользователя</b>")

async def process_ban_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды бан"""
    try:
        if not await check_permission(chat_id, user_id, "ban"):
            await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
            return
        
        if message.reply_to_message:
            target_user = message.reply_to_message.from_user
            target_id = target_user.id
            reason = args or "Без причины"
        elif args:
            parts = args.split(maxsplit=1)
            target_identifier = parts[0]
            reason = parts[1] if len(parts) > 1 else "Без причины"
            
            target_id = await resolve_user_identifier(chat_id, target_identifier)
            
            if not target_id:
                await message.answer("❌ <b>Не удалось распознать пользователя!</b>")
                return
        else:
            await message.answer("ℹ️ <b>Использование:</b>\n<code>бан [@юзер/id] [причина]</code>")
            return
        
        target_rank = await get_user_rank(chat_id, target_id)
        user_rank = await get_user_rank(chat_id, user_id)
        
        if target_rank >= user_rank:
            await message.answer("❌ <b>Вы не можете забанить пользователя с равным или высшим рангом!</b>")
            return
        
        user_display = await get_user_display_name(chat_id, user_id)
        target_display = await get_user_display_name(chat_id, target_id)
        
        try:
            await bot.ban_chat_member(chat_id=chat_id, user_id=target_id)
            
            ban_message = f"""
🚫 <b>Пользователь забанен!</b>

<b>👤 Наказан:</b> {target_display}
<b>👮 Кто наказал:</b> {user_display}
<b>📝 Причина:</b> <i>{reason}</i>
"""
            
            await message.answer(ban_message)
        except Exception as e:
            await message.answer(f"❌ <b>Ошибка:</b> Не удалось забанить пользователя.")
    except Exception as e:
        logger.error(f"Ошибка обработки команды бан: {e}")
        await message.answer("❌ <b>Ошибка при бане пользователя</b>")

async def process_unban_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды разбан"""
    try:
        if not await check_permission(chat_id, user_id, "unban"):
            await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
            return
        
        if not args:
            await message.answer("ℹ️ <b>Использование:</b>\n<code>разбан [@юзер/id]</code>")
            return
        
        target_id = await resolve_user_identifier(chat_id, args)
        
        if not target_id:
            await message.answer("❌ <b>Не удалось распознать пользователя!</b>")
            return
        
        target_display = await get_user_display_name(chat_id, target_id)
        
        try:
            await bot.unban_chat_member(chat_id=chat_id, user_id=target_id, only_if_banned=True)
            
            await message.answer(f"✅ <b>Пользователь {target_display} разбанен!</b>")
        except Exception as e:
            await message.answer(f"❌ <b>Ошибка:</b> Не удалось разбанить пользователя.")
    except Exception as e:
        logger.error(f"Ошибка обработки команды разбан: {e}")
        await message.answer("❌ <b>Ошибка при разбане пользователя</b>")

async def process_warns_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды варны"""
    try:
        if not await check_permission(chat_id, user_id, "warn"):
            await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
            return
        
        if message.reply_to_message:
            target_user = message.reply_to_message.from_user
            target_id = target_user.id
        elif args:
            target_id = await resolve_user_identifier(chat_id, args)
            
            if not target_id:
                await message.answer("❌ <b>Не удалось распознать пользователя!</b>")
                return
        else:
            await message.answer("ℹ️ <b>Использование:</b>\n<code>варны [@юзер/id]</code>")
            return
        
        target_display = await get_user_display_name(chat_id, target_id)
        warns_count = get_user_warns(chat_id, target_id)
        
        warns_message = f"""
⚠️ <b>Предупреждения пользователя {target_display}</b>

<b>📊 Количество варнов:</b> <code>{warns_count}/{MAX_WARNS}</code>
<b>📈 До бана осталось:</b> <code>{MAX_WARNS - warns_count}</code> предупреждений
"""
        
        if warns_count == 0:
            warns_message += "\n✅ У пользователя нет предупреждений!"
        elif warns_count >= MAX_WARNS:
            warns_message += f"\n🚫 Пользователь должен быть забанен! ({warns_count}/{MAX_WARNS})"
        
        await message.answer(warns_message)
    except Exception as e:
        logger.error(f"Ошибка обработки команды варны: {e}")
        await message.answer("❌ <b>Ошибка при получении предупреждений</b>")

async def process_setrank_command(chat_id: int, user_id: int, message: Message, args: str):
    """Обработка команды ранг"""
    try:
        if not await check_permission(chat_id, user_id, "setrank"):
            await message.answer("❌ <b>У вас недостаточно прав для этой команды!</b>")
            return
        
        if not args:
            await message.answer("ℹ️ <b>Использование:</b>\n<code>ранг [@юзер/id] [0-4]</code>\n\n0 - Участник\n1 - Модератор\n2 - Старший модератор\n3 - Администратор\n4 - Владелец")
            return
        
        parts = args.split()
        if len(parts) < 2:
            await message.answer("❌ <b>Недостаточно аргументов!</b>\nИспользуйте: <code>ранг [@юзер/id] [ранг]</code>")
            return
        
        target_identifier = parts[0]
        target_id = await resolve_user_identifier(chat_id, target_identifier)
        
        if not target_id:
            await message.answer("❌ <b>Не удалось распознать пользователя!</b>")
            return
        
        try:
            new_rank = int(parts[1])
            if new_rank < 0 or new_rank > 4:
                raise ValueError
        except ValueError:
            await message.answer("❌ <b>Неверный ранг!</b>\nДоступные ранги: 0-4")
            return
        
        user_rank = await get_user_rank(chat_id, user_id)
        
        if user_rank < 4 and new_rank >= user_rank:
            await message.answer("❌ <b>Вы не можете установить ранг, равный или выше вашего!</b>")
            return
        
        set_user_rank(chat_id, target_id, new_rank)
        
        target_display = await get_user_display_name(chat_id, target_id)
        rank_name = RANKS.get(new_rank, RANKS[0])["name"]
        
        await message.answer(f"✅ <b>Ранг пользователя {target_display} установлен на {rank_name}</b>")
    except Exception as e:
        logger.error(f"Ошибка обработки команды ранг: {e}")
        await message.answer("❌ <b>Ошибка при установке ранга</b>")

# ========== ОБРАБОТЧИКИ КОМАНД СО СЛЕШЕМ ==========

@dp.message(CommandStart())
async def cmd_start(message: Message):
    await process_start_command(message.chat.id, message.from_user.id, message, "")

@dp.message(Command("help"))
async def cmd_help(message: Message):
    await process_help_command(message.chat.id, message.from_user.id, message, "")

@dp.message(Command("stats"))
async def cmd_stats(message: Message):
    await process_stats_command(message.chat.id, message.from_user.id, message, "")

@dp.message(Command("top"))
async def cmd_top(message: Message):
    await process_top_command(message.chat.id, message.from_user.id, message, "")

@dp.message(Command("myinfo"))
async def cmd_myinfo(message: Message):
    await process_myinfo_command(message.chat.id, message.from_user.id, message, "")

@dp.message(Command("rpstats"))
async def cmd_rpstats(message: Message, command: CommandObject):
    args = command.args if command else ""
    await process_rpstats_command(message.chat.id, message.from_user.id, message, args)

@dp.message(Command("id"))
async def cmd_id(message: Message):
    await process_id_command(message.chat.id, message.from_user.id, message, "")

@dp.message(Command("update_admins"))
async def cmd_update_admins(message: Message):
    await process_update_admins_command(message.chat.id, message.from_user.id, message, "")

@dp.message(Command("update_rank"))
async def cmd_update_rank(message: Message, command: CommandObject):
    args = command.args if command else ""
    await process_update_rank_command(message.chat.id, message.from_user.id, message, args)

# RP команды со слешем
@dp.message(Command("обнять"))
async def cmd_hug(message: Message, command: CommandObject):
    args = command.args if command else ""
    await handle_rp_command_without_slash(message, "обнять", args)

@dp.message(Command("убить"))
async def cmd_kill(message: Message, command: CommandObject):
    args = command.args if command else ""
    await handle_rp_command_without_slash(message, "убить", args)

@dp.message(Command("поцеловать"))
async def cmd_kiss(message: Message, command: CommandObject):
    args = command.args if command else ""
    await handle_rp_command_without_slash(message, "поцеловать", args)

@dp.message(Command("сжечь"))
async def cmd_burn(message: Message, command: CommandObject):
    args = command.args if command else ""
    await handle_rp_command_without_slash(message, "сжечь", args)

@dp.message(Command("расстрелять"))
async def cmd_shoot(message: Message, command: CommandObject):
    args = command.args if command else ""
    await handle_rp_command_without_slash(message, "расстрелять", args)

@dp.message(Command("пожать_руку"))
async def cmd_handshake(message: Message, command: CommandObject):
    args = command.args if command else ""
    await handle_rp_command_without_slash(message, "пожать_руку", args)

@dp.message(Command("кастрировать"))
async def cmd_castrate(message: Message, command: CommandObject):
    args = command.args if command else ""
    await handle_rp_command_without_slash(message, "кастрировать", args)

@dp.message(Command("уволить"))
async def cmd_fire(message: Message, command: CommandObject):
    args = command.args if command else ""
    await handle_rp_command_without_slash(message, "уволить", args)

# Команды модерации со слешем
@dp.message(Command("warn"))
async def cmd_warn_slash(message: Message, command: CommandObject):
    args = command.args if command else ""
    await process_warn_command(message.chat.id, message.from_user.id, message, args)

@dp.message(Command("unwarn"))
async def cmd_unwarn_slash(message: Message, command: CommandObject):
    args = command.args if command else ""
    await process_unwarn_command(message.chat.id, message.from_user.id, message, args)

@dp.message(Command("mute"))
async def cmd_mute_slash(message: Message, command: CommandObject):
    args = command.args if command else ""
    await process_mute_command(message.chat.id, message.from_user.id, message, args)

@dp.message(Command("unmute"))
async def cmd_unmute_slash(message: Message, command: CommandObject):
    args = command.args if command else ""
    await process_unmute_command(message.chat.id, message.from_user.id, message, args)

@dp.message(Command("kick"))
async def cmd_kick_slash(message: Message, command: CommandObject):
    args = command.args if command else ""
    await process_kick_command(message.chat.id, message.from_user.id, message, args)

@dp.message(Command("ban"))
async def cmd_ban_slash(message: Message, command: CommandObject):
    args = command.args if command else ""
    await process_ban_command(message.chat.id, message.from_user.id, message, args)

@dp.message(Command("unban"))
async def cmd_unban_slash(message: Message, command: CommandObject):
    args = command.args if command else ""
    await process_unban_command(message.chat.id, message.from_user.id, message, args)

@dp.message(Command("warns"))
async def cmd_warns_slash(message: Message, command: CommandObject):
    args = command.args if command else ""
    await process_warns_command(message.chat.id, message.from_user.id, message, args)

@dp.message(Command("setrank"))
async def cmd_setrank_slash(message: Message, command: CommandObject):
    args = command.args if command else ""
    await process_setrank_command(message.chat.id, message.from_user.id, message, args)

# ========== ОБРАБОТЧИК КОЛБЭКОВ ==========

@dp.callback_query()
async def handle_callback_query(callback_query: CallbackQuery):
    """Обработка callback запросов"""
    try:
        data = callback_query.data
        chat_id = callback_query.message.chat.id
        user_id = callback_query.from_user.id
        
        # Разбираем callback data
        if data.startswith("stats_"):
            parts = data.split(":")
            if len(parts) == 2:
                period = parts[0].replace("stats_", "")
                target_chat_id = int(parts[1])
                
                if target_chat_id == chat_id:
                    stats = get_chat_stats(chat_id, period)
                    
                    period_names = {
                        "all": "за всё время",
                        "day": "за сегодня",
                        "week": "за неделю",
                        "month": "за месяц"
                    }
                    
                    period_name = period_names.get(period, "за всё время")
                    
                    stats_text = f"""
📊 <b>Статистика чата {period_name}:</b>

<b>📈 Активность:</b>
📨 Сообщений: <code>{stats.get('total_messages', 0)}</code>
👥 Активных пользователей: <code>{stats.get('total_users', 0)}</code>
👤 Зарегистрированных: <code>{stats.get('registered_users', 0)}</code>

<b>⚖️ Модерация:</b>
⚖️ Всего наказаний: <code>{stats.get('total_punishments', 0)}</code>

<b>🎮 RP-активность:</b>
🎭 RP-действий: <code>{stats.get('total_rp_actions', 0)}</code>
"""
                    
                    keyboard = InlineKeyboardBuilder()
                    if period != "day":
                        keyboard.button(text="📅 За день", callback_data=f"stats_day:{chat_id}")
                    if period != "week":
                        keyboard.button(text="📅 За неделю", callback_data=f"stats_week:{chat_id}")
                    if period != "month":
                        keyboard.button(text="📅 За месяц", callback_data=f"stats_month:{chat_id}")
                    if period != "all":
                        keyboard.button(text="📊 За всё время", callback_data=f"stats_all:{chat_id}")
                    
                    keyboard.adjust(2)
                    
                    await callback_query.message.edit_text(
                        stats_text, 
                        reply_markup=keyboard.as_markup()
                    )
                    await callback_query.answer(f"Статистика {period_name}")
        
        elif data.startswith("top_"):
            parts = data.split(":")
            if len(parts) == 2:
                period = parts[0].replace("top_", "")
                target_chat_id = int(parts[1])
                
                if target_chat_id == chat_id:
                    top_users = get_top_users(chat_id, limit=10, period=period)
                    
                    if not top_users:
                        await callback_query.answer("Нет данных за этот период")
                        return
                    
                    period_names = {
                        "all": "за всё время",
                        "day": "за сегодня",
                        "week": "за неделю",
                        "month": "за месяц"
                    }
                    
                    period_name = period_names.get(period, "за всё время")
                    
                    text = f"🏆 <b>Топ активных пользователей {period_name}:</b>\n\n"
                    
                    for i, user in enumerate(top_users, 1):
                        rank_emoji = RANKS.get(user['rank'], RANKS[0])["emoji"]
                        text += f"{i}. {rank_emoji} {user['display_name']}\n"
                        text += f"   📊 Сообщений: <b>{user['messages']}</b>\n"
                        
                        if user['warns'] > 0:
                            text += f"   ⚠️ Варнов: <b>{user['warns']}</b>\n"
                        
                        text += "\n"
                    
                    keyboard = InlineKeyboardBuilder()
                    if period != "day":
                        keyboard.button(text="📅 За день", callback_data=f"top_day:{chat_id}")
                    if period != "week":
                        keyboard.button(text="📅 За неделю", callback_data=f"top_week:{chat_id}")
                    if period != "month":
                        keyboard.button(text="📅 За месяц", callback_data=f"top_month:{chat_id}")
                    if period != "all":
                        keyboard.button(text="📊 За всё время", callback_data=f"top_all:{chat_id}")
                    
                    keyboard.adjust(2)
                    
                    await callback_query.message.edit_text(
                        text, 
                        reply_markup=keyboard.as_markup()
                    )
                    await callback_query.answer(f"Топ {period_name}")
    except Exception as e:
        logger.error(f"Ошибка обработки callback: {e}")
        await callback_query.answer("Ошибка при обновлении")

# ========== ОБРАБОТЧИК ВСЕХ СООБЩЕНИЙ ==========

@dp.message()
async def collect_message_stats(message: Message):
    """Сбор статистики всех сообщений"""
    try:
        chat_id = message.chat.id
        user_id = message.from_user.id
        
        # Сохраняем информацию о чате
        save_chat(chat_id, message.chat.title, message.chat.type)
        
        # Сохраняем сообщение в статистику
        save_message(
            chat_id=chat_id,
            user_id=user_id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
            last_name=message.from_user.last_name
        )
        
        # Проверяем, не замучен ли пользователь
        user_info = get_user_info(chat_id, user_id)
        if user_info and user_info.get('muted_until', 0) > time.time():
            try:
                await message.delete()
                mute_until = datetime.fromtimestamp(user_info['muted_until']).strftime('%d.%m.%Y %H:%M')
                warning = await message.answer(f"🔇 <b>Вы замучены до {mute_until}!</b>")
                await asyncio.sleep(5)
                await warning.delete()
            except:
                pass
    except Exception as e:
        logger.error(f"Ошибка сбора статистики сообщения: {e}")

# ========== ОСНОВНАЯ ФУНКЦИЯ ==========

async def main():
    """Основная функция запуска бота"""
    # Инициализируем базу данных
    init_db()
    
    print("🤖 Бот запускается...")
    print(f"🔗 База данных: {DB_NAME}")
    print(f"👑 Владелец бота: {OWNER_ID}")
    print("=" * 40)
    print("📊 Основные функции:")
    print("• Статистика чата (статистика)")
    print("• Топ пользователей (топ)")
    print("• Информация о пользователях (инфо)")
    print("• RP-команды (обнять, убить и т.д.)")
    print("• Модерация (варн, мут, бан и т.д.)")
    print("=" * 40)
    print("🚀 Бот готов к работе!")
    
    # Запускаем бота
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())