"""
bot.py — Post Maker & Premium Emoji Publisher
Single-file, production-ready. Just set BOT_TOKEN and run.

Deploy:
    pip install aiogram aiosqlite python-dotenv
    BOT_TOKEN=xxx ADMIN_IDS=123456 python bot.py
"""

# ══════════════════════════════════════════════════════════════════════════════
#  IMPORTS
# ══════════════════════════════════════════════════════════════════════════════

import asyncio
import json
import logging
import os
import sys
from dataclasses import dataclass, field
from typing import Optional

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup, default_state
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    InputMediaVideo,
    KeyboardButton,
    Message,
    MessageEntity,
    ReplyKeyboardMarkup,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder

import aiosqlite
from dotenv import load_dotenv

load_dotenv()

# ══════════════════════════════════════════════════════════════════════════════
#  LOGGING
# ══════════════════════════════════════════════════════════════════════════════

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("bot.log", encoding="utf-8"),
    ],
)
logging.getLogger("aiosqlite").setLevel(logging.WARNING)
logging.getLogger("aiogram.event").setLevel(logging.WARNING)
logger = logging.getLogger("bot")

# ══════════════════════════════════════════════════════════════════════════════
#  CONFIG
# ══════════════════════════════════════════════════════════════════════════════

BOT_TOKEN: str = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")

ADMIN_IDS: list[int] = [
    int(x.strip())
    for x in os.getenv("ADMIN_IDS", "0").split(",")
    if x.strip().isdigit()
]

DATABASE_PATH:       str   = os.getenv("DATABASE_PATH", "bot.db")
ALBUM_COLLECT_TIMEOUT: float = 0.9
MAX_BROADCAST_CHUNK:   int   = 30

# ── Premium Custom Emoji Map ──────────────────────────────────────────────────
# Format:  "standard_emoji": "telegram_custom_emoji_id"
# Get real IDs: forward animated emoji to @RawDataBot → copy custom_emoji_id
# These are PLACEHOLDER IDs — replace with yours before deploying.

EMOJI_MAP: dict[str, str] = {
    # Faces
    "🙂":  "5406756500108501710",
    "😊":  "5368324170671202286",
    "😁":  "5440539497383087970",
    "😂":  "5411155782108763817",
    "🤣":  "5416887180292210236",
    "😍":  "5471982160993843189",
    "🥰":  "5471982160993843189",
    "😎":  "5436040291186999644",
    "🤩":  "5471982160993843189",
    "😏":  "5368324170671202286",
    "😢":  "5411155782108763817",
    "😭":  "5411155782108763817",
    "🥳":  "5440539497383087970",
    "🤔":  "5406756500108501710",
    "🤗":  "5406756500108501710",
    # Hearts
    "❤️":  "5436040291186999644",
    "🧡":  "5436040291186999644",
    "💛":  "5436040291186999644",
    "💚":  "5436040291186999644",
    "💙":  "5436040291186999644",
    "💜":  "5436040291186999644",
    "🖤":  "5436040291186999644",
    "🤍":  "5436040291186999644",
    "💕":  "5436040291186999644",
    "💞":  "5436040291186999644",
    "💖":  "5436040291186999644",
    "💘":  "5436040291186999644",
    "💝":  "5436040291186999644",
    # Fire & Energy
    "🔥":  "5422741976325725238",
    "⚡":  "5422741976325725238",
    "💥":  "5422741976325725238",
    "🚀":  "5422741976325725238",
    "⭐":  "5368324170671202286",
    "🌟":  "5409984423882927375",
    "✨":  "5409984423882927375",
    "💫":  "5409984423882927375",
    "🌈":  "5409984423882927375",
    # Celebration
    "🎉":  "5440539497383087970",
    "🎊":  "5440539497383087970",
    "🎁":  "5440539497383087970",
    "🎯":  "5440539497383087970",
    "🏆":  "5409984423882927375",
    "🥇":  "5409984423882927375",
    "💎":  "5409984423882927375",
    "💯":  "5440539497383087970",
    # Hands
    "👍":  "5406756500108501710",
    "👎":  "5406756500108501710",
    "👏":  "5406756500108501710",
    "🙌":  "5406756500108501710",
    "💪":  "5406756500108501710",
    "🤝":  "5406756500108501710",
    "👋":  "5406756500108501710",
    "🤞":  "5406756500108501710",
    # Symbols
    "✅":  "5368324170671202286",
    "❌":  "5411155782108763817",
    "⚠️":  "5422741976325725238",
    "🔔":  "5368324170671202286",
    "📢":  "5368324170671202286",
    "📌":  "5368324170671202286",
    "🔑":  "5409984423882927375",
    "💡":  "5409984423882927375",
    # Nature
    "🌹":  "5436040291186999644",
    "🌸":  "5436040291186999644",
    "🌼":  "5436040291186999644",
    "🍀":  "5436040291186999644",
}

# ══════════════════════════════════════════════════════════════════════════════
#  FSM STATES
# ══════════════════════════════════════════════════════════════════════════════

class PostStates(StatesGroup):
    waiting_for_content  = State()
    waiting_for_buttons  = State()
    editing_post_text    = State()
    editing_post_caption = State()
    editing_post_buttons = State()
    waiting_for_channel  = State()

class AdminStates(StatesGroup):
    waiting_for_broadcast      = State()
    waiting_for_delete_post_id = State()

# ══════════════════════════════════════════════════════════════════════════════
#  DATABASE MODELS
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class User:
    user_id:    int
    first_name: str
    username:   Optional[str] = None
    last_name:  Optional[str] = None
    is_admin:   bool          = False
    created_at: Optional[str] = None
    id:         Optional[int] = None

@dataclass
class MediaItem:
    post_id:          int
    file_id:          str
    file_type:        str
    file_unique_id:   Optional[str] = None
    caption:          Optional[str] = None
    caption_entities: Optional[str] = None
    media_group_id:   Optional[str] = None
    position:         int           = 0
    id:               Optional[int] = None

@dataclass
class Button:
    post_id:    int
    text:       str
    url:        str
    icon_emoji: Optional[str] = None
    row_number: int           = 0
    col_number: int           = 0
    id:         Optional[int] = None

@dataclass
class Post:
    user_id:          int
    content_type:     str
    title:            str            = "Untitled Post"
    text_content:     Optional[str]  = None
    text_entities:    Optional[str]  = None
    caption:          Optional[str]  = None
    caption_entities: Optional[str]  = None
    has_media:        bool           = False
    has_buttons:      bool           = False
    status:           str            = "draft"
    published_to:     Optional[str]  = None
    created_at:       Optional[str]  = None
    id:               Optional[int]  = None
    media:            list           = field(default_factory=list)
    buttons:          list           = field(default_factory=list)

# ══════════════════════════════════════════════════════════════════════════════
#  DATABASE
# ══════════════════════════════════════════════════════════════════════════════

class Database:
    def __init__(self, path: str = DATABASE_PATH):
        self.path = path

    async def connect(self) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute("PRAGMA journal_mode=WAL")
            await db.execute("PRAGMA foreign_keys=ON")
            await self._create_tables(db)
            await db.commit()
        logger.info("Database ready → %s", self.path)

    async def _create_tables(self, db: aiosqlite.Connection) -> None:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id    INTEGER UNIQUE NOT NULL,
                username   TEXT,
                first_name TEXT NOT NULL,
                last_name  TEXT,
                is_admin   INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )""")
        await db.execute("""
            CREATE TABLE IF NOT EXISTS posts (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id          INTEGER NOT NULL,
                title            TEXT    DEFAULT 'Untitled Post',
                content_type     TEXT    NOT NULL DEFAULT 'text',
                text_content     TEXT,
                text_entities    TEXT,
                caption          TEXT,
                caption_entities TEXT,
                has_media        INTEGER DEFAULT 0,
                has_buttons      INTEGER DEFAULT 0,
                status           TEXT    DEFAULT 'draft',
                published_to     TEXT,
                created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            )""")
        await db.execute("""
            CREATE TABLE IF NOT EXISTS media (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                post_id          INTEGER NOT NULL,
                file_id          TEXT NOT NULL,
                file_unique_id   TEXT,
                file_type        TEXT NOT NULL,
                caption          TEXT,
                caption_entities TEXT,
                media_group_id   TEXT,
                position         INTEGER DEFAULT 0,
                FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE
            )""")
        await db.execute("""
            CREATE TABLE IF NOT EXISTS buttons (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                post_id    INTEGER NOT NULL,
                text       TEXT NOT NULL,
                url        TEXT NOT NULL,
                icon_emoji TEXT,
                row_number INTEGER DEFAULT 0,
                col_number INTEGER DEFAULT 0,
                FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE
            )""")
        for stmt in [
            "CREATE INDEX IF NOT EXISTS idx_posts_user ON posts(user_id)",
            "CREATE INDEX IF NOT EXISTS idx_media_post ON media(post_id)",
            "CREATE INDEX IF NOT EXISTS idx_btns_post  ON buttons(post_id)",
        ]:
            await db.execute(stmt)

    # ── Users ────────────────────────────────────────────────────────────────

    async def upsert_user(self, user_id: int, first_name: str,
                          username: Optional[str] = None,
                          last_name: Optional[str] = None) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute("""
                INSERT INTO users (user_id, username, first_name, last_name)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    username   = excluded.username,
                    first_name = excluded.first_name,
                    last_name  = excluded.last_name,
                    updated_at = CURRENT_TIMESTAMP
            """, (user_id, username, first_name, last_name))
            await db.commit()

    async def get_user(self, user_id: int) -> Optional[User]:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT * FROM users WHERE user_id=?", (user_id,)) as c:
                row = await c.fetchone()
        if not row:
            return None
        return User(id=row["id"], user_id=row["user_id"], username=row["username"],
                    first_name=row["first_name"], last_name=row["last_name"],
                    is_admin=bool(row["is_admin"]), created_at=row["created_at"])

    async def get_all_users(self) -> list[User]:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT * FROM users ORDER BY created_at DESC") as c:
                rows = await c.fetchall()
        return [User(id=r["id"], user_id=r["user_id"], username=r["username"],
                     first_name=r["first_name"], last_name=r["last_name"],
                     is_admin=bool(r["is_admin"])) for r in rows]

    async def get_user_count(self) -> int:
        async with aiosqlite.connect(self.path) as db:
            async with db.execute("SELECT COUNT(*) FROM users") as c:
                row = await c.fetchone()
        return row[0] if row else 0

    # ── Posts ────────────────────────────────────────────────────────────────

    async def create_post(self, user_id: int, content_type: str,
                          title: str = "Untitled Post",
                          text_content: Optional[str] = None,
                          text_entities: Optional[str] = None,
                          caption: Optional[str] = None,
                          caption_entities: Optional[str] = None) -> int:
        has_media = 0 if content_type == "text" else 1
        async with aiosqlite.connect(self.path) as db:
            c = await db.execute("""
                INSERT INTO posts (user_id, title, content_type, text_content,
                    text_entities, caption, caption_entities, has_media)
                VALUES (?,?,?,?,?,?,?,?)
            """, (user_id, title, content_type, text_content,
                  text_entities, caption, caption_entities, has_media))
            await db.commit()
            return c.lastrowid

    async def get_post(self, post_id: int) -> Optional[Post]:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT * FROM posts WHERE id=?", (post_id,)) as c:
                row = await c.fetchone()
            if not row:
                return None
            post = Post(
                id=row["id"], user_id=row["user_id"], title=row["title"],
                content_type=row["content_type"], text_content=row["text_content"],
                text_entities=row["text_entities"], caption=row["caption"],
                caption_entities=row["caption_entities"],
                has_media=bool(row["has_media"]), has_buttons=bool(row["has_buttons"]),
                status=row["status"], published_to=row["published_to"],
                created_at=row["created_at"])
            async with db.execute(
                "SELECT * FROM media WHERE post_id=? ORDER BY position", (post_id,)
            ) as c:
                post.media = [
                    MediaItem(id=m["id"], post_id=m["post_id"], file_id=m["file_id"],
                              file_unique_id=m["file_unique_id"], file_type=m["file_type"],
                              caption=m["caption"], caption_entities=m["caption_entities"],
                              media_group_id=m["media_group_id"], position=m["position"])
                    for m in await c.fetchall()
                ]
            async with db.execute(
                "SELECT * FROM buttons WHERE post_id=? ORDER BY row_number,col_number", (post_id,)
            ) as c:
                post.buttons = [
                    Button(id=b["id"], post_id=b["post_id"], text=b["text"],
                           url=b["url"], icon_emoji=b["icon_emoji"],
                           row_number=b["row_number"], col_number=b["col_number"])
                    for b in await c.fetchall()
                ]
        return post

    async def get_user_posts(self, user_id: int) -> list[Post]:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM posts WHERE user_id=? ORDER BY created_at DESC", (user_id,)
            ) as c:
                rows = await c.fetchall()
        return [Post(id=r["id"], user_id=r["user_id"], title=r["title"],
                     content_type=r["content_type"], has_media=bool(r["has_media"]),
                     has_buttons=bool(r["has_buttons"]), status=r["status"],
                     created_at=r["created_at"]) for r in rows]

    async def update_post_text(self, post_id: int, text: str,
                               entities: Optional[str] = None) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "UPDATE posts SET text_content=?,text_entities=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (text, entities, post_id))
            await db.commit()

    async def update_post_caption(self, post_id: int, caption: str,
                                  entities: Optional[str] = None) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "UPDATE posts SET caption=?,caption_entities=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (caption, entities, post_id))
            await db.commit()

    async def update_buttons_flag(self, post_id: int, has: bool) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute("UPDATE posts SET has_buttons=? WHERE id=?", (1 if has else 0, post_id))
            await db.commit()

    async def mark_published(self, post_id: int, channel: str) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "UPDATE posts SET status='published',published_to=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (channel, post_id))
            await db.commit()

    async def delete_post(self, post_id: int) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute("DELETE FROM posts WHERE id=?", (post_id,))
            await db.commit()

    async def get_post_count(self) -> int:
        async with aiosqlite.connect(self.path) as db:
            async with db.execute("SELECT COUNT(*) FROM posts") as c:
                row = await c.fetchone()
        return row[0] if row else 0

    # ── Media & Buttons ──────────────────────────────────────────────────────

    async def add_media(self, post_id: int, file_id: str, file_type: str,
                        file_unique_id: Optional[str] = None,
                        caption: Optional[str] = None,
                        caption_entities: Optional[str] = None,
                        media_group_id: Optional[str] = None,
                        position: int = 0) -> int:
        async with aiosqlite.connect(self.path) as db:
            c = await db.execute("""
                INSERT INTO media (post_id,file_id,file_unique_id,file_type,
                    caption,caption_entities,media_group_id,position)
                VALUES (?,?,?,?,?,?,?,?)
            """, (post_id, file_id, file_unique_id, file_type,
                  caption, caption_entities, media_group_id, position))
            await db.commit()
            return c.lastrowid

    async def add_button(self, post_id: int, text: str, url: str,
                         icon_emoji: Optional[str] = None,
                         row_number: int = 0, col_number: int = 0) -> int:
        async with aiosqlite.connect(self.path) as db:
            c = await db.execute("""
                INSERT INTO buttons (post_id,text,url,icon_emoji,row_number,col_number)
                VALUES (?,?,?,?,?,?)
            """, (post_id, text, url, icon_emoji, row_number, col_number))
            await db.commit()
            return c.lastrowid

    async def delete_post_buttons(self, post_id: int) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute("DELETE FROM buttons WHERE post_id=?", (post_id,))
            await db.commit()


# Singleton
db = Database()

# ══════════════════════════════════════════════════════════════════════════════
#  EMOJI CONVERTER  (UTF-16 aware — Telegram counts code units, not chars)
# ══════════════════════════════════════════════════════════════════════════════

def _utf16_len(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2

def _utf16_offset(full: str, idx: int) -> int:
    return _utf16_len(full[:idx])

def convert_emojis(text: str,
                   existing: Optional[list] = None) -> tuple[str, list[MessageEntity]]:
    """
    Scan text for every emoji in EMOJI_MAP and build custom-emoji entities.
    Merges with existing entities (bold, italic, links…).
    Returns (unchanged_text, merged_entity_list).
    """
    if not text:
        return text, list(existing or [])

    new_ents: list[MessageEntity] = []

    for emoji_char, custom_id in EMOJI_MAP.items():
        start = 0
        while True:
            pos = text.find(emoji_char, start)
            if pos == -1:
                break
            offset = _utf16_offset(text, pos)
            length = _utf16_len(emoji_char)
            covered = any(
                hasattr(e, "offset") and hasattr(e, "length")
                and e.offset <= offset < (e.offset + e.length)
                for e in (existing or [])
            )
            if not covered:
                new_ents.append(MessageEntity(
                    type="custom_emoji",
                    offset=offset,
                    length=length,
                    custom_emoji_id=custom_id,
                ))
            start = pos + len(emoji_char)

    combined = list(existing or []) + new_ents
    combined.sort(key=lambda e: getattr(e, "offset", 0))

    # Remove overlaps (first-seen wins)
    merged: list[MessageEntity] = []
    for ent in combined:
        if not merged or getattr(ent, "offset", 0) >= getattr(merged[-1], "offset", 0) + getattr(merged[-1], "length", 0):
            merged.append(ent)

    return text, merged

# ══════════════════════════════════════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def serialise(entities: Optional[list]) -> Optional[str]:
    if not entities:
        return None
    try:
        return json.dumps([e.model_dump(exclude_none=True) for e in entities])
    except AttributeError:
        return json.dumps([{k: v for k, v in e.dict().items() if v is not None} for e in entities])

def deserialise(js: Optional[str]) -> Optional[list[MessageEntity]]:
    if not js:
        return None
    try:
        return [MessageEntity(**d) for d in json.loads(js)]
    except Exception as exc:
        logger.warning("deserialise failed: %s", exc)
        return None

def parse_buttons(raw: str) -> list[tuple[str, str]]:
    """Parse 'Label - https://url' lines into (label, url) pairs."""
    result = []
    for line in raw.strip().splitlines():
        line = line.strip()
        if " - " not in line:
            continue
        label, _, url = line.partition(" - ")
        url = url.strip()
        if label.strip() and (url.startswith("https://") or url.startswith("http://") or url.startswith("tg://")):
            result.append((label.strip(), url))
    return result

async def check_bot_admin(bot: Bot, raw: str) -> tuple[bool, str]:
    """Returns (True, normalised_channel_id) or (False, error_text)."""
    ch = raw.strip()
    if ch.startswith("https://t.me/"):
        ch = "@" + ch.split("t.me/")[-1].rstrip("/")
    elif ch.startswith("t.me/"):
        ch = "@" + ch.split("t.me/")[-1].rstrip("/")
    elif not ch.startswith("@") and not ch.lstrip("-").isdigit():
        ch = "@" + ch
    try:
        me     = await bot.get_me()
        member = await bot.get_chat_member(ch, me.id)
        if member.status not in ("administrator", "creator"):
            return False, (
                f"❌ Bot is <b>not an admin</b> in that channel.\n"
                f"Status: <code>{member.status}</code>\n\n"
                "Add the bot as admin with <b>Post Messages</b> permission."
            )
        if member.status == "administrator":
            if getattr(member, "can_post_messages", True) is False:
                return False, "❌ Bot is admin but lacks <b>Post Messages</b> permission."
        return True, ch
    except Exception as exc:
        msg = str(exc).lower()
        if "chat not found" in msg:
            return False, "❌ Channel not found. Check the username / link."
        if "bot was kicked" in msg:
            return False, "❌ Bot was kicked from that channel."
        return False, f"❌ Error: {exc}"

async def send_post(bot: Bot, chat_id: int | str, post: Post,
                    extra_markup: Optional[InlineKeyboardMarkup] = None) -> bool:
    """Deliver a saved post to any chat_id (user or channel)."""
    try:
        # Build inline keyboard
        keyboard = extra_markup
        if keyboard is None and post.buttons:
            keyboard = _build_post_keyboard(post.buttons)

        txt_ents = deserialise(post.text_entities)
        cap_ents = deserialise(post.caption_entities)
        ct = post.content_type

        if ct == "text":
            await bot.send_message(chat_id=chat_id,
                                   text=post.text_content or "​",
                                   entities=txt_ents or None,
                                   reply_markup=keyboard)

        elif ct == "photo" and post.media:
            await bot.send_photo(chat_id=chat_id, photo=post.media[0].file_id,
                                 caption=post.caption, caption_entities=cap_ents or None,
                                 reply_markup=keyboard)

        elif ct == "video" and post.media:
            await bot.send_video(chat_id=chat_id, video=post.media[0].file_id,
                                 caption=post.caption, caption_entities=cap_ents or None,
                                 reply_markup=keyboard)

        elif ct == "animation" and post.media:
            await bot.send_animation(chat_id=chat_id, animation=post.media[0].file_id,
                                     caption=post.caption, caption_entities=cap_ents or None,
                                     reply_markup=keyboard)

        elif ct == "document" and post.media:
            await bot.send_document(chat_id=chat_id, document=post.media[0].file_id,
                                    caption=post.caption, caption_entities=cap_ents or None,
                                    reply_markup=keyboard)

        elif ct == "media_group" and post.media:
            media_list = []
            for i, item in enumerate(post.media):
                cap   = post.caption if i == 0 else None
                c_ent = cap_ents     if i == 0 else None
                if item.file_type == "photo":
                    media_list.append(InputMediaPhoto(media=item.file_id,
                                                      caption=cap, caption_entities=c_ent))
                elif item.file_type == "video":
                    media_list.append(InputMediaVideo(media=item.file_id,
                                                      caption=cap, caption_entities=c_ent))
            if media_list:
                await bot.send_media_group(chat_id=chat_id, media=media_list)
            if keyboard:
                await bot.send_message(chat_id=chat_id, text="🔘 Actions", reply_markup=keyboard)
        else:
            return False

        return True
    except Exception as exc:
        logger.error("send_post failed (chat=%s post=%s): %s", chat_id, post.id, exc)
        return False

def fmt_post_list(posts: list) -> str:
    if not posts:
        return "📭 <i>No saved posts yet.</i>"
    icons = {"text":"📄","photo":"🖼","video":"🎬","animation":"🎭","document":"📎","media_group":"🗂"}
    lines = ["<b>📂 Your Saved Posts</b>\n"]
    for p in posts[:20]:
        s = "✅" if p.status == "published" else "📝"
        i = icons.get(p.content_type, "📄")
        d = (p.created_at or "")[:10]
        t = (p.title or "Untitled")[:28]
        lines.append(f"{s} {i} <code>#{p.id}</code>  <b>{t}</b>\n   <i>{d}</i>")
    if len(posts) > 20:
        lines.append(f"\n<i>… and {len(posts)-20} more</i>")
    return "\n".join(lines)

# ══════════════════════════════════════════════════════════════════════════════
#  KEYBOARDS
# ══════════════════════════════════════════════════════════════════════════════

def _build_post_keyboard(buttons: list[Button]) -> Optional[InlineKeyboardMarkup]:
    if not buttons:
        return None
    try:
        bld = InlineKeyboardBuilder()
        rows: dict[int, list[Button]] = {}
        for b in buttons:
            rows.setdefault(b.row_number, []).append(b)
        for rn in sorted(rows):
            cols = sorted(rows[rn], key=lambda b: b.col_number)
            bld.row(*[
                InlineKeyboardButton(
                    text=f"{b.icon_emoji} {b.text}".strip() if b.icon_emoji else b.text,
                    url=b.url
                ) for b in cols
            ])
        return bld.as_markup()
    except Exception as exc:
        logger.error("_build_post_keyboard: %s", exc)
        return None

def kb_main() -> ReplyKeyboardMarkup:
    bld = ReplyKeyboardBuilder()
    bld.row(KeyboardButton(text="📝 Make Post"),  KeyboardButton(text="📂 Saved Posts"))
    bld.row(KeyboardButton(text="⚙️ Settings"),   KeyboardButton(text="❓ Help"))
    return bld.as_markup(resize_keyboard=True, input_field_placeholder="Choose…")

def kb_cancel() -> ReplyKeyboardMarkup:
    bld = ReplyKeyboardBuilder()
    bld.add(KeyboardButton(text="❌ Cancel"))
    return bld.as_markup(resize_keyboard=True)

def kb_skip_cancel() -> ReplyKeyboardMarkup:
    bld = ReplyKeyboardBuilder()
    bld.row(KeyboardButton(text="⏭ Skip"), KeyboardButton(text="❌ Cancel"))
    return bld.as_markup(resize_keyboard=True)

def kb_after_content() -> InlineKeyboardMarkup:
    bld = InlineKeyboardBuilder()
    bld.row(InlineKeyboardButton(text="➕ Add Buttons", callback_data="add_buttons"),
            InlineKeyboardButton(text="⏭ No Buttons",  callback_data="no_buttons"))
    bld.row(InlineKeyboardButton(text="❌ Cancel",      callback_data="cancel_post"))
    return bld.as_markup()

def kb_post_actions(post_id: int) -> InlineKeyboardMarkup:
    bld = InlineKeyboardBuilder()
    bld.row(InlineKeyboardButton(text="👀 Preview", callback_data=f"preview_{post_id}"),
            InlineKeyboardButton(text="✏️ Edit",    callback_data=f"edit_{post_id}"))
    bld.row(InlineKeyboardButton(text="📤 Publish", callback_data=f"publish_{post_id}"),
            InlineKeyboardButton(text="🗑 Delete",  callback_data=f"delete_{post_id}"))
    bld.row(InlineKeyboardButton(text="🏠 Main Menu", callback_data="main_menu"))
    return bld.as_markup()

def kb_edit_menu(post_id: int, has_media: bool) -> InlineKeyboardMarkup:
    bld = InlineKeyboardBuilder()
    if has_media:
        bld.row(InlineKeyboardButton(text="✏️ Edit Caption",  callback_data=f"edit_caption_{post_id}"))
    else:
        bld.row(InlineKeyboardButton(text="✏️ Edit Text",     callback_data=f"edit_text_{post_id}"))
    bld.row(InlineKeyboardButton(text="🔘 Edit Buttons",      callback_data=f"edit_buttons_{post_id}"))
    bld.row(InlineKeyboardButton(text="🔙 Back",              callback_data=f"preview_{post_id}"))
    return bld.as_markup()

def kb_confirm_delete(post_id: int) -> InlineKeyboardMarkup:
    bld = InlineKeyboardBuilder()
    bld.row(InlineKeyboardButton(text="✅ Yes, Delete", callback_data=f"confirm_delete_{post_id}"),
            InlineKeyboardButton(text="❌ No, Keep",    callback_data=f"preview_{post_id}"))
    return bld.as_markup()

def kb_after_publish(post_id: int) -> InlineKeyboardMarkup:
    bld = InlineKeyboardBuilder()
    bld.row(InlineKeyboardButton(text="📤 Publish Again", callback_data=f"publish_{post_id}"),
            InlineKeyboardButton(text="🗑 Delete",        callback_data=f"delete_{post_id}"))
    bld.row(InlineKeyboardButton(text="🏠 Main Menu", callback_data="main_menu"))
    return bld.as_markup()

def kb_saved_posts(posts: list) -> InlineKeyboardMarkup:
    icons = {"text":"📄","photo":"🖼","video":"🎬","animation":"🎭","document":"📎","media_group":"🗂"}
    bld = InlineKeyboardBuilder()
    for p in posts[:15]:
        s = "✅" if p.status == "published" else "📝"
        i = icons.get(p.content_type, "📄")
        t = (p.title or "Untitled")[:22]
        bld.row(InlineKeyboardButton(text=f"{s} {i} #{p.id} — {t}",
                                     callback_data=f"view_post_{p.id}"))
    bld.row(InlineKeyboardButton(text="🏠 Main Menu", callback_data="main_menu"))
    return bld.as_markup()

# ══════════════════════════════════════════════════════════════════════════════
#  ALBUM BUFFER  (collects media-group messages before processing)
# ══════════════════════════════════════════════════════════════════════════════

_album_buf:   dict[str, list[Message]] = {}
_album_tasks: dict[str, asyncio.Task]  = {}

# ══════════════════════════════════════════════════════════════════════════════
#  ROUTERS
# ══════════════════════════════════════════════════════════════════════════════

router = Router()

# ─────────────────────────────────────────────────────────────────────────────
#  /start  +  main_menu callback
# ─────────────────────────────────────────────────────────────────────────────

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await db.upsert_user(message.from_user.id, message.from_user.first_name,
                         message.from_user.username, message.from_user.last_name)
    name = message.from_user.first_name or "there"
    await message.answer(
        f"👋 <b>Hey {name}!</b>\n\n"
        "I'm your <b>Post Maker &amp; Premium Emoji Publisher</b> 🚀\n\n"
        "• 📝 Rich posts with <b>Premium animated emojis</b>\n"
        "• 🖼 Photo · Video · GIF · Doc · Album\n"
        "• 🔘 Custom inline buttons\n"
        "• 📤 One-tap channel publishing\n\n"
        "<i>Pick an option below:</i>",
        reply_markup=kb_main(), parse_mode="HTML")

@router.callback_query(F.data == "main_menu")
async def cb_main_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.answer("🏠 <b>Main Menu</b>", reply_markup=kb_main(), parse_mode="HTML")
    await callback.answer()

# ─────────────────────────────────────────────────────────────────────────────
#  Help  &  Settings
# ─────────────────────────────────────────────────────────────────────────────

@router.message(F.text == "❓ Help")
async def help_handler(message: Message) -> None:
    await message.answer(
        "❓ <b>Help &amp; Guide</b>\n\n"
        "<b>📝 Creating a Post</b>\n"
        "1. Tap <b>📝 Make Post</b>\n"
        "2. Send content (text / photo / video / GIF / doc / album)\n"
        "3. Add inline buttons (optional)\n"
        "4. Preview → Publish to your channel\n\n"
        "<b>🔘 Button Format</b>\n"
        "<code>Label - https://url</code>  (one per line)\n\n"
        "<b>✨ Premium Emojis</b>\n"
        "Just type normal emojis — bot converts them automatically.\n\n"
        "<b>📤 Publishing</b>\n"
        "Bot must be <b>Admin</b> with <b>Post Messages</b> permission.\n"
        "Enter channel as <code>@username</code> or <code>https://t.me/username</code>",
        parse_mode="HTML", reply_markup=kb_main(), disable_web_page_preview=True)

@router.message(F.text == "⚙️ Settings")
async def settings_handler(message: Message) -> None:
    await message.answer(
        "⚙️ <b>Settings</b>\n\n"
        "Premium Emoji Conversion  ✅\nAuto-save Posts  ✅\nPreview Before Publish  ✅\n\n"
        "<i>More settings coming soon.</i>",
        parse_mode="HTML", reply_markup=kb_main())

# ─────────────────────────────────────────────────────────────────────────────
#  Universal cancel
# ─────────────────────────────────────────────────────────────────────────────

@router.message(~StateFilter(default_state), F.text.in_({"❌ Cancel", "/cancel"}))
async def universal_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("❌ <b>Cancelled.</b>", reply_markup=kb_main(), parse_mode="HTML")

# ─────────────────────────────────────────────────────────────────────────────
#  MAKE POST  →  Step 1: ask for content
# ─────────────────────────────────────────────────────────────────────────────

@router.message(F.text == "📝 Make Post")
async def start_post_creation(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(PostStates.waiting_for_content)
    await message.answer(
        "📝 <b>New Post</b>\n\n"
        "Send the content for your post:\n"
        "• Plain text\n"
        "• Photo / Video / GIF / Document\n"
        "• Photo or Video <b>album</b> (send multiple at once)\n\n"
        "<i>Emojis are auto-converted to Premium animated ones ✨</i>",
        reply_markup=kb_cancel(), parse_mode="HTML")

# ── Helper: after any content is saved ───────────────────────────────────────

async def _after_saved(msg_or_chat_id, state: FSMContext, post_id: int,
                       summary: str, bot: Optional[Bot] = None) -> None:
    await state.update_data(current_post_id=post_id)
    await state.set_state(PostStates.waiting_for_buttons)
    text = f"✅ {summary}\n\nAdd <b>inline buttons</b> to this post?"
    markup = kb_after_content()
    if isinstance(msg_or_chat_id, Message):
        await msg_or_chat_id.answer(text, reply_markup=markup, parse_mode="HTML")
    elif bot:
        await bot.send_message(msg_or_chat_id, text, reply_markup=markup, parse_mode="HTML")

# ─────────────────────────────────────────────────────────────────────────────
#  CONTENT HANDLERS  (Step 2)
# ─────────────────────────────────────────────────────────────────────────────

@router.message(PostStates.waiting_for_content, F.text, ~F.media_group_id)
async def on_text(message: Message, state: FSMContext) -> None:
    try:
        text, ents = convert_emojis(message.text, list(message.entities or []))
        pid = await db.create_post(message.from_user.id, "text",
                                   title=(text[:40]+"…") if len(text)>40 else text,
                                   text_content=text, text_entities=serialise(ents))
        await _after_saved(message, state, pid, "Text post saved!")
    except Exception as e:
        logger.error("on_text: %s", e)
        await message.answer("❌ Failed to save. Try again.")

@router.message(PostStates.waiting_for_content, F.photo, ~F.media_group_id)
async def on_photo(message: Message, state: FSMContext) -> None:
    try:
        photo = message.photo[-1]
        cap, cap_ents = convert_emojis(message.caption or "", list(message.caption_entities or []))
        pid = await db.create_post(message.from_user.id, "photo", title="Photo Post",
                                   caption=cap or None, caption_entities=serialise(cap_ents) if cap else None)
        await db.add_media(pid, photo.file_id, "photo", photo.file_unique_id)
        await _after_saved(message, state, pid, "Photo saved!")
    except Exception as e:
        logger.error("on_photo: %s", e)
        await message.answer("❌ Failed to save photo.")

@router.message(PostStates.waiting_for_content, F.video, ~F.media_group_id)
async def on_video(message: Message, state: FSMContext) -> None:
    try:
        video = message.video
        cap, cap_ents = convert_emojis(message.caption or "", list(message.caption_entities or []))
        pid = await db.create_post(message.from_user.id, "video", title="Video Post",
                                   caption=cap or None, caption_entities=serialise(cap_ents) if cap else None)
        await db.add_media(pid, video.file_id, "video", video.file_unique_id)
        await _after_saved(message, state, pid, "Video saved!")
    except Exception as e:
        logger.error("on_video: %s", e)
        await message.answer("❌ Failed to save video.")

@router.message(PostStates.waiting_for_content, F.animation, ~F.media_group_id)
async def on_animation(message: Message, state: FSMContext) -> None:
    try:
        anim = message.animation
        cap, cap_ents = convert_emojis(message.caption or "", list(message.caption_entities or []))
        pid = await db.create_post(message.from_user.id, "animation", title="GIF Post",
                                   caption=cap or None, caption_entities=serialise(cap_ents) if cap else None)
        await db.add_media(pid, anim.file_id, "animation", anim.file_unique_id)
        await _after_saved(message, state, pid, "GIF saved!")
    except Exception as e:
        logger.error("on_animation: %s", e)
        await message.answer("❌ Failed to save GIF.")

@router.message(PostStates.waiting_for_content, F.document, ~F.media_group_id)
async def on_document(message: Message, state: FSMContext) -> None:
    try:
        doc = message.document
        cap, cap_ents = convert_emojis(message.caption or "", list(message.caption_entities or []))
        pid = await db.create_post(message.from_user.id, "document",
                                   title=doc.file_name or "Document Post",
                                   caption=cap or None, caption_entities=serialise(cap_ents) if cap else None)
        await db.add_media(pid, doc.file_id, "document", doc.file_unique_id)
        await _after_saved(message, state, pid, "Document saved!")
    except Exception as e:
        logger.error("on_document: %s", e)
        await message.answer("❌ Failed to save document.")

# ── Album ─────────────────────────────────────────────────────────────────────

@router.message(PostStates.waiting_for_content, F.media_group_id)
async def on_album_part(message: Message, state: FSMContext, bot: Bot) -> None:
    gid = message.media_group_id
    _album_buf.setdefault(gid, []).append(message)
    if gid not in _album_tasks:
        _album_tasks[gid] = asyncio.create_task(
            _flush_album(gid, message.chat.id, state, bot)
        )

async def _flush_album(gid: str, chat_id: int, state: FSMContext, bot: Bot) -> None:
    await asyncio.sleep(ALBUM_COLLECT_TIMEOUT)
    messages = _album_buf.pop(gid, [])
    _album_tasks.pop(gid, None)
    if not messages:
        return
    messages.sort(key=lambda m: m.message_id)
    first = messages[0]
    try:
        cap, cap_ents_json = None, None
        for msg in messages:
            if msg.caption:
                c, ce = convert_emojis(msg.caption, list(msg.caption_entities or []))
                cap = c
                cap_ents_json = serialise(ce) if ce else None
                break
        pid = await db.create_post(first.from_user.id, "media_group",
                                   title=f"Album ({len(messages)} items)",
                                   caption=cap, caption_entities=cap_ents_json)
        for i, msg in enumerate(messages):
            if msg.photo:
                p = msg.photo[-1]
                await db.add_media(pid, p.file_id, "photo", p.file_unique_id,
                                   media_group_id=gid, position=i)
            elif msg.video:
                await db.add_media(pid, msg.video.file_id, "video",
                                   msg.video.file_unique_id, media_group_id=gid, position=i)
        await state.update_data(current_post_id=pid)
        await state.set_state(PostStates.waiting_for_buttons)
        await bot.send_message(chat_id,
                               f"✅ <b>Album saved!</b> ({len(messages)} items)\n\nAdd <b>inline buttons</b>?",
                               reply_markup=kb_after_content(), parse_mode="HTML")
    except Exception as e:
        logger.error("_flush_album: %s", e)
        await bot.send_message(chat_id, "❌ Failed to save album. Try again.", reply_markup=kb_main())

# ─────────────────────────────────────────────────────────────────────────────
#  BUTTONS  (Step 3)
# ─────────────────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "no_buttons")
async def cb_no_buttons(callback: CallbackQuery, state: FSMContext) -> None:
    data    = await state.get_data()
    post_id = data.get("current_post_id")
    if not post_id:
        await callback.answer("❌ Session expired.", show_alert=True)
        await state.clear(); return
    await state.clear()
    await callback.message.edit_text(
        f"✅ <b>Post #{post_id} ready!</b>\n\nWhat would you like to do?",
        reply_markup=kb_post_actions(post_id), parse_mode="HTML")
    await callback.answer()

@router.callback_query(F.data == "add_buttons")
async def cb_add_buttons(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(PostStates.waiting_for_buttons)
    await callback.message.edit_text(
        "🔘 <b>Add Inline Buttons</b>\n\n"
        "One button per line:\n"
        "<code>Label - https://url</code>\n\n"
        "Example:\n"
        "<code>🌐 Website  - https://example.com\n"
        "📢 Channel  - https://t.me/glitchydev</code>",
        parse_mode="HTML")
    await callback.message.answer(
        "📝 Send your buttons below, or tap ⏭ Skip:",
        reply_markup=kb_skip_cancel())
    await callback.answer()

@router.message(PostStates.waiting_for_buttons, F.text)
async def on_buttons_input(message: Message, state: FSMContext) -> None:
    if message.text.strip() in ("⏭ Skip", "⏭"):
        data = await state.get_data()
        pid  = data.get("current_post_id")
        await state.clear()
        await message.answer(f"✅ <b>Post #{pid} ready!</b>",
                             reply_markup=kb_post_actions(pid), parse_mode="HTML")
        return
    try:
        data = await state.get_data()
        pid  = data.get("current_post_id")
        if not pid:
            await state.clear()
            await message.answer("❌ Session expired.", reply_markup=kb_main()); return
        pairs = parse_buttons(message.text)
        if not pairs:
            await message.answer(
                "⚠️ No valid buttons found.\nFormat: <code>Label - https://url</code>\n\nTry again or ⏭ Skip.",
                parse_mode="HTML"); return
        for row, (lbl, url) in enumerate(pairs[:10]):
            await db.add_button(pid, lbl, url, row_number=row)
        await db.update_buttons_flag(pid, True)
        await state.clear()
        await message.answer(
            f"✅ <b>{len(pairs)} button(s) added to post #{pid}!</b>",
            reply_markup=kb_post_actions(pid), parse_mode="HTML")
    except Exception as e:
        logger.error("on_buttons_input: %s", e)
        await message.answer("❌ Failed to save buttons. Try again.")

@router.callback_query(F.data == "cancel_post")
async def cb_cancel_post(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("❌ Post creation cancelled.")
    await callback.message.answer("🏠 Back to main menu.", reply_markup=kb_main())
    await callback.answer()

# ─────────────────────────────────────────────────────────────────────────────
#  PREVIEW
# ─────────────────────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("preview_"))
async def cb_preview(callback: CallbackQuery, bot: Bot) -> None:
    try:
        pid  = int(callback.data.split("_", 1)[1])
        post = await db.get_post(pid)
        if not post or post.user_id != callback.from_user.id:
            await callback.answer("❌ Post not found.", show_alert=True); return
        await callback.answer("Loading…")
        await callback.message.answer("👀 <b>Preview</b> — how your post will look:", parse_mode="HTML")
        ok = await send_post(bot, callback.message.chat.id, post)
        if not ok:
            await callback.message.answer("❌ Could not render preview."); return
        await callback.message.answer(
            f"⬆️ <b>Post #{pid}</b> — choose an action:",
            reply_markup=kb_post_actions(pid), parse_mode="HTML")
    except Exception as e:
        logger.error("cb_preview: %s", e)
        await callback.answer("❌ Error", show_alert=True)

# ─────────────────────────────────────────────────────────────────────────────
#  SAVED POSTS
# ─────────────────────────────────────────────────────────────────────────────

@router.message(F.text == "📂 Saved Posts")
async def show_saved_posts(message: Message, state: FSMContext) -> None:
    await state.clear()
    posts = await db.get_user_posts(message.from_user.id)
    if not posts:
        await message.answer("📭 <b>No saved posts.</b>\n\nCreate one with 📝 Make Post!",
                             parse_mode="HTML", reply_markup=kb_main()); return
    await message.answer(fmt_post_list(posts), reply_markup=kb_saved_posts(posts), parse_mode="HTML")

@router.callback_query(F.data.startswith("view_post_"))
async def cb_view_post(callback: CallbackQuery, bot: Bot) -> None:
    try:
        pid  = int(callback.data.split("_", 2)[2])
        post = await db.get_post(pid)
        if not post or post.user_id != callback.from_user.id:
            await callback.answer("❌ Not found.", show_alert=True); return
        await callback.answer()
        await callback.message.answer("👀 <b>Saved Post Preview:</b>", parse_mode="HTML")
        await send_post(bot, callback.message.chat.id, post)
        await callback.message.answer(
            f"📝 <b>Post #{pid}</b> — actions:",
            reply_markup=kb_post_actions(pid), parse_mode="HTML")
    except Exception as e:
        logger.error("cb_view_post: %s", e)
        await callback.answer("❌ Error", show_alert=True)

# ─────────────────────────────────────────────────────────────────────────────
#  EDIT FLOW
# ─────────────────────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("edit_"))
async def cb_edit_router(callback: CallbackQuery, state: FSMContext) -> None:
    parts = callback.data.split("_")  # ["edit","<id>"] or ["edit","text","<id>"] etc.

    if len(parts) == 2:
        # Top-level edit menu
        pid  = int(parts[1])
        post = await db.get_post(pid)
        if not post or post.user_id != callback.from_user.id:
            await callback.answer("❌ Not found.", show_alert=True); return
        await callback.message.edit_text(
            f"✏️ <b>Edit Post #{pid}</b>\n\nWhat do you want to change?",
            reply_markup=kb_edit_menu(pid, post.has_media), parse_mode="HTML")
        await callback.answer(); return

    sub = parts[1]  # "text" | "caption" | "buttons"
    pid = int(parts[2])

    if sub == "text":
        await state.set_state(PostStates.editing_post_text)
        await state.update_data(editing_post_id=pid)
        await callback.message.answer("✏️ Send the <b>new text</b>:",
                                      parse_mode="HTML", reply_markup=kb_cancel())
    elif sub == "caption":
        await state.set_state(PostStates.editing_post_caption)
        await state.update_data(editing_post_id=pid)
        await callback.message.answer("✏️ Send the <b>new caption</b>:",
                                      parse_mode="HTML", reply_markup=kb_cancel())
    elif sub == "buttons":
        await state.set_state(PostStates.editing_post_buttons)
        await state.update_data(editing_post_id=pid)
        await callback.message.answer(
            "🔘 Send new button definitions (replaces all existing):\n"
            "<code>Label - https://url</code>\n\n"
            "Send <b>none</b> to remove all buttons.",
            parse_mode="HTML", reply_markup=kb_cancel())
    await callback.answer()

@router.message(PostStates.editing_post_text, F.text)
async def on_edit_text(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    pid  = data.get("editing_post_id")
    if not pid:
        await state.clear(); await message.answer("❌ Session expired.", reply_markup=kb_main()); return
    text, ents = convert_emojis(message.text, list(message.entities or []))
    await db.update_post_text(pid, text, serialise(ents))
    await state.clear()
    await message.answer(f"✅ <b>Text updated!</b>", reply_markup=kb_post_actions(pid), parse_mode="HTML")

@router.message(PostStates.editing_post_caption, F.text)
async def on_edit_caption(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    pid  = data.get("editing_post_id")
    if not pid:
        await state.clear(); await message.answer("❌ Session expired.", reply_markup=kb_main()); return
    cap, ents = convert_emojis(message.text, list(message.entities or []))
    await db.update_post_caption(pid, cap, serialise(ents))
    await state.clear()
    await message.answer(f"✅ <b>Caption updated!</b>", reply_markup=kb_post_actions(pid), parse_mode="HTML")

@router.message(PostStates.editing_post_buttons, F.text)
async def on_edit_buttons(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    pid  = data.get("editing_post_id")
    if not pid:
        await state.clear(); await message.answer("❌ Session expired.", reply_markup=kb_main()); return
    await db.delete_post_buttons(pid)
    pairs = parse_buttons(message.text)
    if pairs:
        for row, (lbl, url) in enumerate(pairs[:10]):
            await db.add_button(pid, lbl, url, row_number=row)
        await db.update_buttons_flag(pid, True)
        result = f"✅ <b>{len(pairs)} button(s) updated!</b>"
    else:
        await db.update_buttons_flag(pid, False)
        result = "✅ <b>All buttons removed.</b>"
    await state.clear()
    await message.answer(result, reply_markup=kb_post_actions(pid), parse_mode="HTML")

# ─────────────────────────────────────────────────────────────────────────────
#  DELETE
# ─────────────────────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("delete_"))
async def cb_delete(callback: CallbackQuery) -> None:
    pid  = int(callback.data.split("_", 1)[1])
    post = await db.get_post(pid)
    if not post or post.user_id != callback.from_user.id:
        await callback.answer("❌ Not found.", show_alert=True); return
    await callback.message.edit_text(
        f"🗑 <b>Delete Post #{pid}?</b>\n\nThis <b>cannot be undone</b>.",
        reply_markup=kb_confirm_delete(pid), parse_mode="HTML")
    await callback.answer()

@router.callback_query(F.data.startswith("confirm_delete_"))
async def cb_confirm_delete(callback: CallbackQuery, state: FSMContext) -> None:
    pid  = int(callback.data.split("_", 2)[2])
    post = await db.get_post(pid)
    if not post or post.user_id != callback.from_user.id:
        await callback.answer("❌ Not found.", show_alert=True); return
    await db.delete_post(pid)
    await state.clear()
    await callback.message.edit_text(f"🗑 <b>Post #{pid} deleted.</b>", parse_mode="HTML")
    await callback.message.answer("🏠 Back to main menu.", reply_markup=kb_main())
    await callback.answer("Deleted!")

# ─────────────────────────────────────────────────────────────────────────────
#  PUBLISH
# ─────────────────────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("publish_"))
async def cb_start_publish(callback: CallbackQuery, state: FSMContext) -> None:
    pid  = int(callback.data.split("_", 1)[1])
    post = await db.get_post(pid)
    if not post or post.user_id != callback.from_user.id:
        await callback.answer("❌ Not found.", show_alert=True); return
    await state.set_state(PostStates.waiting_for_channel)
    await state.update_data(publishing_post_id=pid)
    await callback.answer()
    await callback.message.answer(
        "📤 <b>Publish to Channel</b>\n\n"
        "Send the channel username or link:\n"
        "• <code>@mychannel</code>\n"
        "• <code>https://t.me/mychannel</code>\n\n"
        "⚠️ Bot must be <b>Admin</b> with <b>Post Messages</b> permission.",
        parse_mode="HTML", reply_markup=kb_cancel())

@router.message(PostStates.waiting_for_channel, F.text)
async def on_channel_input(message: Message, state: FSMContext, bot: Bot) -> None:
    if message.text.strip() in ("❌ Cancel", "/cancel"):
        return
    try:
        data = await state.get_data()
        pid  = data.get("publishing_post_id")
        if not pid:
            await state.clear(); await message.answer("❌ Session expired.", reply_markup=kb_main()); return
        wait = await message.answer("🔍 Checking permissions…")
        ok, result = await check_bot_admin(bot, message.text)
        if not ok:
            await wait.delete()
            await message.answer(result, parse_mode="HTML"); return
        channel = result
        post = await db.get_post(pid)
        if not post:
            await wait.delete(); await state.clear()
            await message.answer("❌ Post not found.", reply_markup=kb_main()); return
        await wait.edit_text("📤 Publishing…")
        success = await send_post(bot, channel, post)
        if success:
            await db.mark_published(pid, channel)
            await state.clear()
            await wait.delete()
            await message.answer(
                f"🎉 <b>Published!</b>\n\n"
                f"📣 Channel: <code>{channel}</code>\n"
                f"📝 Post ID: <code>#{pid}</code>",
                parse_mode="HTML", reply_markup=kb_after_publish(pid))
        else:
            await wait.delete()
            await message.answer("❌ <b>Failed to publish.</b> Check bot permissions and try again.",
                                 parse_mode="HTML")
    except Exception as e:
        logger.error("on_channel_input: %s", e)
        await state.clear()
        await message.answer("❌ Unexpected error. Please try again.", reply_markup=kb_main())

# ─────────────────────────────────────────────────────────────────────────────
#  ADMIN COMMANDS
# ─────────────────────────────────────────────────────────────────────────────

def _is_admin(uid: int) -> bool:
    return uid in ADMIN_IDS

@router.message(Command("stats"))
async def cmd_stats(message: Message) -> None:
    if not _is_admin(message.from_user.id):
        await message.answer("❌ Admins only."); return
    users = await db.get_user_count()
    posts = await db.get_post_count()
    await message.answer(
        f"📊 <b>Statistics</b>\n\n👥 Users: <b>{users}</b>\n📝 Posts: <b>{posts}</b>",
        parse_mode="HTML")

@router.message(Command("users"))
async def cmd_users(message: Message) -> None:
    if not _is_admin(message.from_user.id):
        await message.answer("❌ Admins only."); return
    users = await db.get_all_users()
    if not users:
        await message.answer("No users yet."); return
    lines = [f"👥 <b>Users ({len(users)})</b>\n"]
    for u in users[:50]:
        un = f"@{u.username}" if u.username else "—"
        lines.append(f"• <code>{u.user_id}</code>  {u.first_name}  {un}")
    if len(users) > 50:
        lines.append(f"<i>…{len(users)-50} more</i>")
    await message.answer("\n".join(lines), parse_mode="HTML")

@router.message(Command("broadcast"))
async def cmd_broadcast(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        await message.answer("❌ Admins only."); return
    await state.set_state(AdminStates.waiting_for_broadcast)
    await message.answer(
        "📢 <b>Broadcast</b>\n\nSend the message to deliver to all users.\nHTML formatting supported.",
        parse_mode="HTML", reply_markup=kb_cancel())

@router.message(AdminStates.waiting_for_broadcast)
async def on_broadcast(message: Message, state: FSMContext, bot: Bot) -> None:
    if message.text and message.text.strip() in ("❌ Cancel", "/cancel"):
        await state.clear(); await message.answer("❌ Cancelled.", reply_markup=kb_main()); return
    users = await db.get_all_users()
    prog  = await message.answer(f"📢 Broadcasting to {len(users)} users…")
    sent = failed = 0
    for i in range(0, len(users), MAX_BROADCAST_CHUNK):
        chunk = users[i:i+MAX_BROADCAST_CHUNK]
        results = await asyncio.gather(
            *[_bcast_one(bot, u.user_id, message) for u in chunk],
            return_exceptions=True
        )
        for r in results:
            if isinstance(r, Exception): failed += 1
            else: sent += 1
        await asyncio.sleep(0.5)
    await state.clear()
    await prog.edit_text(
        f"📢 <b>Done</b>\n✅ Sent: <b>{sent}</b>\n❌ Failed: <b>{failed}</b>",
        parse_mode="HTML")
    await message.answer("✅", reply_markup=kb_main())

async def _bcast_one(bot: Bot, uid: int, src: Message) -> None:
    if src.text:
        await bot.send_message(uid, src.text, parse_mode="HTML")
    elif src.photo:
        await bot.send_photo(uid, src.photo[-1].file_id, caption=src.caption, parse_mode="HTML")
    elif src.video:
        await bot.send_video(uid, src.video.file_id, caption=src.caption, parse_mode="HTML")
    elif src.document:
        await bot.send_document(uid, src.document.file_id, caption=src.caption, parse_mode="HTML")

@router.message(Command("deletepost"))
async def cmd_deletepost(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        await message.answer("❌ Admins only."); return
    parts = message.text.split()
    if len(parts) == 2 and parts[1].isdigit():
        await _admin_delete(message, int(parts[1])); return
    await state.set_state(AdminStates.waiting_for_delete_post_id)
    await message.answer("🗑 Enter Post ID to delete:", reply_markup=kb_cancel())

@router.message(AdminStates.waiting_for_delete_post_id, F.text)
async def on_delete_post_id(message: Message, state: FSMContext) -> None:
    if message.text.strip() in ("❌ Cancel", "/cancel"):
        await state.clear(); await message.answer("❌ Cancelled.", reply_markup=kb_main()); return
    if not message.text.strip().isdigit():
        await message.answer("❌ Enter a valid number."); return
    await state.clear()
    await _admin_delete(message, int(message.text.strip()))

async def _admin_delete(message: Message, pid: int) -> None:
    post = await db.get_post(pid)
    if not post:
        await message.answer(f"❌ Post #{pid} not found.", reply_markup=kb_main()); return
    await db.delete_post(pid)
    await message.answer(f"✅ Post #{pid} deleted.", reply_markup=kb_main())

# ══════════════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════════════

async def main() -> None:
    await db.connect()

    bot = Bot(token=BOT_TOKEN,
              default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp  = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)

    me = await bot.get_me()
    logger.info("▶  @%s  (id=%s)  started.", me.username, me.id)

    await bot.delete_webhook(drop_pending_updates=True)
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()
        logger.info("Bot stopped.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Stopped by user.")
