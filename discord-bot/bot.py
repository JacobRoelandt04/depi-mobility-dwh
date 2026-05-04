import asyncio
import logging
import os
import re
from pathlib import Path

import discord
from dotenv import load_dotenv

load_dotenv()

try:
    TOKEN = os.environ["DISCORD_TOKEN"]
    CHANNEL_ID = int(os.environ["CHANNEL_ID"])
except KeyError as e:
    raise SystemExit(f"Missing env var {e}. Set it in .env.")

DATA_DIR = Path(os.environ.get("DATA_DIR", Path(__file__).parent / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
STATUS_MSG_FILE = DATA_DIR / "status_message_id.txt"
SEPARATOR_FILE = DATA_DIR / "separator_message_id.txt"

DONE_EMOJI = "✅"
SEPARATOR_LINE = re.compile(r"^=+$")
DEBOUNCE_SECONDS = 2.0
STATUS_HEADER = "# 📋 TODO Status"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("todobot")

intents = discord.Intents.default()
intents.message_content = True
intents.reactions = True
client = discord.Client(intents=intents)

_pending: asyncio.Task | None = None


PEOPLE = {
    "\U0001F1EF": "Jacob",   # 🇯
    "2\uFE0F\u20E3": "lid2",    # 2
    "1\uFE0F\u20E3": "lid1",  # 1
}
EMOJI_BY_NAME = {name: emoji for emoji, name in PEOPLE.items()}


def is_separator(content: str) -> bool:
    lines = [l.strip() for l in content.splitlines() if l.strip()]
    return bool(lines) and all(SEPARATOR_LINE.match(l) for l in lines)


async def find_separator(channel: discord.TextChannel) -> discord.Message | None:
    if SEPARATOR_FILE.exists():
        try:
            sep_id = int(SEPARATOR_FILE.read_text().strip())
            return await channel.fetch_message(sep_id)
        except (ValueError, discord.NotFound):
            SEPARATOR_FILE.unlink(missing_ok=True)
    async for msg in channel.history(limit=None, oldest_first=True):
        if is_separator(msg.content):
            SEPARATOR_FILE.write_text(str(msg.id))
            log.info("found separator message %s", msg.id)
            return msg
    return None


async def collect_categories(channel: discord.TextChannel, separator: discord.Message):
    cur_cat: str | None = None
    cur_sub: str | None = None
    cats: dict[str, dict[str, list[dict]]] = {}

    async for msg in channel.history(limit=None, after=separator, oldest_first=True):
        if msg.author.id == client.user.id:
            continue
        text = msg.content.strip()
        if not text:
            continue

        if text.startswith("### "):
            if cur_cat is None:
                continue
            cur_sub = text[4:].strip()
            cats.setdefault(cur_cat, {}).setdefault(cur_sub, [])
        elif text.startswith("## "):
            cur_cat = text[3:].strip()
            cur_sub = None
            cats.setdefault(cur_cat, {})
        elif text.startswith("- ") and cur_cat is not None:
            assignees: set[str] = set()
            done = False
            for r in msg.reactions:
                e = str(r.emoji)
                if e == DONE_EMOJI:
                    done = True
                elif e in PEOPLE:
                    assignees.add(PEOPLE[e])
            sub_key = cur_sub or ""
            cats.setdefault(cur_cat, {}).setdefault(sub_key, []).append(
                {"assignees": assignees, "done": done}
            )
    return cats


def format_status(cats: dict[str, dict[str, list[dict]]]) -> str:
    if not cats:
        return f"{STATUS_HEADER}\n\n_no tasks parsed (separator missing?)_"

    out = [STATUS_HEADER, ""]
    g_a = g_d = g_n = 0
    person_stats = {name: {"assigned": 0, "done": 0} for name in PEOPLE.values()}

    for cat, subs in cats.items():
        c_a = sum(1 for tasks in subs.values() for t in tasks if t["assignees"])
        c_d = sum(1 for tasks in subs.values() for t in tasks if t["done"])
        c_n = sum(len(tasks) for tasks in subs.values())
        c_r = c_n - c_d
        out.append(f"**{cat}** — assigned **{c_a}** · done **{c_d}** · remaining **{c_r}** (of {c_n})")
        for sub, tasks in subs.items():
            if not tasks:
                continue
            n = len(tasks)
            a = sum(1 for t in tasks if t["assignees"])
            d = sum(1 for t in tasks if t["done"])
            r = n - d
            label = sub or "_(uncategorized)_"
            out.append(f"> *{label}* — {a}a · {d}d · {r}r (of {n})")
            for t in tasks:
                for name in t["assignees"]:
                    person_stats[name]["assigned"] += 1
                    if t["done"]:
                        person_stats[name]["done"] += 1
        out.append("")
        g_a += c_a
        g_d += c_d
        g_n += c_n

    g_r = g_n - g_d
    out.append(f"**Totals** — assigned **{g_a}** · done **{g_d}** · remaining **{g_r}** (of {g_n})")
    out.append("")
    out.append("**Per person**")
    for name in PEOPLE.values():
        s = person_stats[name]
        rem = s["assigned"] - s["done"]
        out.append(f"> {EMOJI_BY_NAME[name]} **{name}** — {s['assigned']} assigned ({s['done']} done · {rem} remaining)")
    out.append("")
    out.append(f"-# Updated <t:{int(discord.utils.utcnow().timestamp())}:R>")
    return "\n".join(out)


async def get_or_create_status_message(channel: discord.TextChannel, body: str) -> discord.Message:
    if STATUS_MSG_FILE.exists():
        try:
            mid = int(STATUS_MSG_FILE.read_text().strip())
            return await channel.fetch_message(mid)
        except (ValueError, discord.NotFound):
            STATUS_MSG_FILE.unlink(missing_ok=True)

    async for m in channel.history(limit=200):
        if m.author.id == client.user.id and m.content.startswith(STATUS_HEADER):
            STATUS_MSG_FILE.write_text(str(m.id))
            log.info("recovered status message %s", m.id)
            return m

    new = await channel.send(body)
    STATUS_MSG_FILE.write_text(str(new.id))
    log.info("created status message %s", new.id)
    return new


async def update_status() -> None:
    channel = client.get_channel(CHANNEL_ID)
    if channel is None:
        log.warning("channel %s not in cache", CHANNEL_ID)
        return

    sep = await find_separator(channel)
    if sep is None:
        log.warning("separator message not found in channel")
        return

    cats = await collect_categories(channel, sep)
    body = format_status(cats)

    msg = await get_or_create_status_message(channel, body)
    if msg.content != body:
        await msg.edit(content=body)
        log.info("status updated")


def schedule_update() -> None:
    global _pending
    if _pending and not _pending.done():
        _pending.cancel()

    async def runner():
        try:
            await asyncio.sleep(DEBOUNCE_SECONDS)
            await update_status()
        except asyncio.CancelledError:
            pass
        except Exception:
            log.exception("update failed")

    _pending = asyncio.create_task(runner())


@client.event
async def on_ready():
    log.info("logged in as %s (id=%s)", client.user, client.user.id)
    log.info("connected to %d guild(s):", len(client.guilds))
    for g in client.guilds:
        log.info("  guild %s (id=%s) — %d channels visible", g.name, g.id, len(g.channels))
        for c in g.channels:
            log.info("    channel %s (id=%s, type=%s)", c.name, c.id, c.type)
    await update_status()


@client.event
async def on_message(msg: discord.Message):
    if msg.channel.id != CHANNEL_ID or msg.author.id == client.user.id:
        return
    schedule_update()


@client.event
async def on_message_edit(before, after):
    if after.channel.id != CHANNEL_ID or after.author.id == client.user.id:
        return
    schedule_update()


@client.event
async def on_message_delete(msg):
    if msg.channel.id != CHANNEL_ID:
        return
    if STATUS_MSG_FILE.exists() and str(msg.id) == STATUS_MSG_FILE.read_text().strip():
        STATUS_MSG_FILE.unlink(missing_ok=True)
        log.info("status message was deleted, will recreate")
    schedule_update()


@client.event
async def on_raw_reaction_add(payload: discord.RawReactionActionEvent):
    if payload.channel_id != CHANNEL_ID or payload.user_id == client.user.id:
        return
    schedule_update()


@client.event
async def on_raw_reaction_remove(payload: discord.RawReactionActionEvent):
    if payload.channel_id != CHANNEL_ID:
        return
    schedule_update()


client.run(TOKEN)
