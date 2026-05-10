from __future__ import annotations

import asyncio
import logging

import discord
from discord import app_commands

from alerts import AlertDispatcher
from config import settings
from controls import ControlPanelView, register_slash_commands
from digest import DigestScheduler
from state import State
from watchers import (
    ApiHealthPoller,
    ApiLogWatcher,
    BackupWatcher,
    EtlWatcher,
    ScraperWatcher,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("logger-bot")


class LoggerBot(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)
        self.state = State(settings.state_file)
        self.alerts = AlertDispatcher(self, self.state)
        self.scrapers = ScraperWatcher(self.state, self.alerts)
        self.api_logs = ApiLogWatcher(self.state, self.alerts)
        self.etl = EtlWatcher(self.state, self.alerts)
        self.api_health = ApiHealthPoller(self.state, self.alerts)
        self.backups = BackupWatcher(self.state, self.alerts)
        self.digest = DigestScheduler(self, self.state)
        self._tasks: list[asyncio.Task] = []

    async def setup_hook(self) -> None:
        self.add_view(ControlPanelView(self))
        register_slash_commands(self.tree, self)
        if settings.guild_id:
            guild = discord.Object(id=settings.guild_id)
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
            log.info("slash commands synced to guild %s", settings.guild_id)
        else:
            await self.tree.sync()
            log.info("slash commands synced globally (may take up to 1h)")
        self._tasks.append(asyncio.create_task(self._watch_loop(), name="watcher"))
        self._tasks.append(asyncio.create_task(self.digest.run(), name="digest"))

    async def _watch_loop(self) -> None:
        await self.wait_until_ready()
        while not self.is_closed():
            try:
                await self.scrapers.tick()
                await self.api_logs.tick()
                await self.etl.tick()
                await self.api_health.tick()
                await self.backups.tick()
                self.state.save()
            except Exception:
                log.exception("watcher tick failed")
            try:
                await asyncio.sleep(settings.tick_seconds)
            except asyncio.CancelledError:
                return

    async def on_ready(self) -> None:
        log.info("logged in as %s (id=%s)", self.user, self.user.id)
        await self.alerts.ensure_channel()
        await self._ensure_control_panel()

    async def _ensure_control_panel(self) -> None:
        chan = self.get_channel(settings.control_channel_id)
        if chan is None:
            try:
                chan = await self.fetch_channel(settings.control_channel_id)
            except Exception:
                log.warning(
                    "control channel %s unreachable", settings.control_channel_id
                )
                return
        view = ControlPanelView(self)
        embed = view.build_embed()
        existing = self.state.get("control_panel_msg_id")
        if existing:
            try:
                msg = await chan.fetch_message(existing)
                await msg.edit(embed=embed, view=view)
                log.info("refreshed control panel %s", existing)
                return
            except discord.NotFound:
                pass
        msg = await chan.send(embed=embed, view=view)
        try:
            await msg.pin(reason="DEPI logger control panel")
        except (discord.Forbidden, discord.HTTPException):
            log.info("could not pin control panel")
        self.state.set("control_panel_msg_id", msg.id)
        self.state.save()


def main() -> None:
    LoggerBot().run(settings.discord_token)


if __name__ == "__main__":
    main()
