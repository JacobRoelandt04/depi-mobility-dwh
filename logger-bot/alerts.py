from __future__ import annotations

import logging
from datetime import datetime, timezone

import discord

from config import settings
from state import State

log = logging.getLogger("logger-bot.alerts")


def _utcnow_aware() -> datetime:
    return datetime.now(timezone.utc)


class AlertDispatcher:
    """Sends immediate alerts, deduped by key + window."""

    def __init__(self, client: discord.Client, state: State):
        self.client = client
        self.state = state
        self._channel: discord.abc.Messageable | None = None

    async def ensure_channel(self) -> discord.abc.Messageable | None:
        if self._channel is None:
            chan = self.client.get_channel(settings.alert_channel_id)
            if chan is None:
                try:
                    chan = await self.client.fetch_channel(settings.alert_channel_id)
                except Exception:
                    log.warning("alert channel %s unreachable", settings.alert_channel_id)
                    return None
            self._channel = chan
        return self._channel

    async def _send(
        self, key: str, embed: discord.Embed, *, allow_dup: bool = False
    ) -> None:
        window = settings.dedup_window_minutes * 60
        if not allow_dup and not self.state.should_alert(key, window):
            return
        chan = await self.ensure_channel()
        if not chan:
            return
        try:
            await chan.send(embed=embed)
            self.state.mark_alerted(key)
        except discord.HTTPException:
            log.exception("send alert failed")

    @staticmethod
    def _embed(title: str, desc: str, color: int) -> discord.Embed:
        e = discord.Embed(
            title=title, description=desc, color=color, timestamp=_utcnow_aware()
        )
        e.set_footer(text="DEPI logger")
        return e

    # Scrapers
    async def scraper_failing(self, name: str, fails: int, msg: str, file: str) -> None:
        emb = self._embed(
            f"⚠️ Scraper `{name}` faalt herhaaldelijk",
            f"**{fails}** opeenvolgende mislukte runs.\n"
            f"Laatste log: `{file}`\n```\n{msg or 'geen detail'}\n```",
            color=0xE67E22,
        )
        await self._send(f"scraper_fail:{name}", emb)

    async def scraper_silent(
        self, name: str, last_dt: datetime, age_s: float
    ) -> None:
        emb = self._embed(
            f"📡 Scraper `{name}` zwijgt",
            f"Geen nieuwe run sinds <t:{int(last_dt.timestamp())}:R> "
            f"(≈ {int(age_s/60)} min geleden).",
            color=0xF1C40F,
        )
        await self._send(f"scraper_silent:{name}", emb)

    # API
    async def api_5xx_surge(self, count: int) -> None:
        emb = self._embed(
            "🔥 API 5xx-spike",
            f"{count} 5xx responses in laatste poll-cyclus.",
            color=0xE74C3C,
        )
        await self._send("api_5xx_surge", emb)

    async def api_slow(self, route: str, ms: float) -> None:
        emb = self._embed(
            "🐌 Trage API call",
            f"`{route}` duurde **{ms:.0f}ms** "
            f"(drempel {settings.api_slow_ms:.0f}ms).",
            color=0x95A5A6,
        )
        await self._send(f"api_slow:{route}", emb)

    async def api_error(self, line: str) -> None:
        emb = self._embed(
            "❌ API error log",
            f"```\n{line}\n```",
            color=0xE74C3C,
        )
        await self._send(f"api_err:{abs(hash(line)) % 10**8}", emb)

    async def api_unreachable(self, why: str) -> None:
        emb = self._embed(
            "🚨 API onbereikbaar",
            f"`/health` faalt: `{why}`",
            color=0xC0392B,
        )
        await self._send("api_unreachable", emb)

    async def api_unhealthy(self, status: int) -> None:
        emb = self._embed(
            "⚠️ API health niet 200",
            f"`/health` returnde {status}.",
            color=0xE67E22,
        )
        await self._send("api_unhealthy", emb)

    async def api_restarted(self, latest_file: str) -> None:
        emb = self._embed(
            "🔄 API container restart",
            f"Nieuwe access-log gedetecteerd: `{latest_file}`",
            color=0x3498DB,
        )
        await self._send(f"api_restart:{latest_file}", emb)

    async def refresh_conflict(self) -> None:
        emb = self._embed(
            "🚧 DWH refresh conflict (409)",
            "Tweede refresh-aanvraag botste op de bestaande lock.",
            color=0xF1C40F,
        )
        await self._send("refresh_409", emb)

    # ETL
    async def refresh_started(self, log_file: str) -> None:
        emb = self._embed(
            "🛠️ DWH refresh gestart",
            f"Log: `{log_file}`",
            color=0x3498DB,
        )
        await self._send(f"refresh_start:{log_file}", emb, allow_dup=True)

    async def refresh_succeeded(self, log_file: str) -> None:
        emb = self._embed(
            "✅ DWH refresh klaar",
            f"Log: `{log_file}` — geen fouten gedetecteerd.",
            color=0x2ECC71,
        )
        await self._send(f"refresh_ok:{log_file}", emb, allow_dup=True)

    async def refresh_failed(self, log_file: str) -> None:
        emb = self._embed(
            "🔥 DWH refresh GEFAALD",
            f"Log: `{log_file}` — controleer log voor traceback.",
            color=0xE74C3C,
        )
        await self._send(f"refresh_fail:{log_file}", emb, allow_dup=True)

    async def refresh_lock_stuck(self, age_s: int) -> None:
        emb = self._embed(
            "⏳ DWH refresh lock blijft hangen",
            f"Lock-bestand bestaat al **{age_s//60} min**. "
            "Refresh mogelijk vastgelopen.",
            color=0xE67E22,
        )
        await self._send("lock_stuck", emb)

    # Backup
    async def backup_completed(self, name: str, size: int) -> None:
        mb = size / (1024 * 1024)
        emb = self._embed(
            "💾 DWH backup gemaakt",
            f"`{name}` — {mb:.1f} MB",
            color=0x1ABC9C,
        )
        await self._send(f"backup:{name}", emb, allow_dup=True)

    # Manual / test
    async def test_ping(self) -> None:
        emb = self._embed(
            "🧪 Test alert",
            "Manueel getriggerd vanuit Control Panel — kanaal werkt.",
            color=0x9B59B6,
        )
        await self._send(f"test_ping:{_utcnow_aware().timestamp()}", emb, allow_dup=True)
