from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

import discord

from config import settings
from state import State

log = logging.getLogger("logger-bot.digest")


def _utcnow_aware() -> datetime:
    return datetime.now(timezone.utc)


def _iso_to_relative(iso: str | None) -> str:
    if not iso:
        return "—"
    try:
        dt = datetime.fromisoformat(iso).replace(tzinfo=timezone.utc)
        return f"<t:{int(dt.timestamp())}:R>"
    except ValueError:
        return iso


def build_digest(state: State) -> list[discord.Embed]:
    return [
        _summary_embed(state),
        _scrapers_embed(state),
        _api_embed(state),
        _etl_dwh_embed(state),
    ]


def _summary_embed(state: State) -> discord.Embed:
    today = datetime.now(settings.timezone).strftime("%Y-%m-%d")
    e = discord.Embed(
        title=f"📊 Daily digest — {today}",
        description="Samenvatting van laatste 24u",
        color=0x3498DB,
        timestamp=_utcnow_aware(),
    )
    e.set_footer(text="DEPI logger · auto-digest")
    return e


def _scrapers_embed(state: State) -> discord.Embed:
    e = discord.Embed(title="🕷️ Scrapers", color=0x2ECC71)
    rows = []
    for name in ("bluebike", "meteo", "nmbs", "co2"):
        st = state.scraper(name)
        t = st["today"]
        runs, ok, fail, warn = t["runs"], t["successes"], t["fails"], t["warnings"]
        rows_total = t["rows_total"]
        last = _iso_to_relative(st.get("last_run_at"))
        ratio = f"{ok}/{runs}" if runs else "0/0"
        rows.append(
            f"**{name}** — runs `{runs}` · ok `{ratio}` · fout `{fail}` · "
            f"waarsch `{warn}` · rijen `{rows_total}` · laatste {last}"
        )
    e.description = "\n".join(rows) or "_geen data_"
    return e


def _api_embed(state: State) -> discord.Embed:
    a = state.api()
    t = a["today"]
    e = discord.Embed(title="🌐 API", color=0x3498DB)
    total = t["requests"]
    e.add_field(
        name="Volume",
        value=(
            f"`{total}` requests\n"
            f"`{t['5xx']}` 5xx · `{t['4xx']}` 4xx "
            f"(401:`{t['401']}` · 409:`{t['409']}`)"
        ),
        inline=False,
    )
    by_route = sorted(t["by_route"].items(), key=lambda kv: -kv[1]["count"])[:5]
    if by_route:
        lines = []
        for route, br in by_route:
            avg = br["sum_ms"] / max(br["count"], 1)
            lines.append(
                f"`{route}` — n=`{br['count']}` avg=`{avg:.0f}ms` "
                f"max=`{br['max_ms']:.0f}ms` 5xx=`{br['errors']}`"
            )
        e.add_field(name="Top routes", value="\n".join(lines), inline=False)
    if t["slow_top"]:
        slow = "\n".join(
            f"`{s['route']}` — {s['ms']:.0f}ms ({s['status']})"
            for s in t["slow_top"][:5]
        )
        e.add_field(name="Trage requests", value=slow, inline=False)
    boots = a.get("boots", [])
    if boots:
        e.add_field(
            name="Restarts vandaag",
            value=f"{len(boots)} nieuwe access-log(s)",
            inline=False,
        )
    if not total and not boots:
        e.description = "_geen API-activiteit_"
    return e


def _etl_dwh_embed(state: State) -> discord.Embed:
    et = state.etl()["today"]
    bk = state.backup()["today"]
    ds = state.get("dwh_stats", {})
    e = discord.Embed(title="🗄️ ETL · DWH · Backup", color=0xF39C12)
    e.add_field(
        name="Refreshes",
        value=f"`{et['refreshes']}` runs · ok `{et['successes']}` · fail `{et['fails']}`",
        inline=False,
    )
    if bk["count"]:
        mb = bk["last_size_bytes"] / (1024 * 1024)
        e.add_field(
            name="Backup",
            value=f"`{bk['count']}` nieuwe bestanden, laatste {mb:.1f} MB",
            inline=False,
        )
    first = ds.get("today_first_seen", {})
    last = ds.get("today_last_seen", {})
    if first and last:
        diffs = []
        for k in sorted(set(first) | set(last)):
            f = first.get(k, 0)
            l = last.get(k, 0)
            d = l - f
            if d != 0:
                diffs.append(f"`{k}` {f}→{l} ({'+' if d > 0 else ''}{d})")
        if diffs:
            e.add_field(name="Rij-deltas", value="\n".join(diffs[:15]), inline=False)
    return e


class DigestScheduler:
    def __init__(self, client: discord.Client, state: State):
        self.client = client
        self.state = state

    async def run(self) -> None:
        await self.client.wait_until_ready()
        while not self.client.is_closed():
            now = datetime.now(settings.timezone)
            target = now.replace(
                hour=settings.digest_hour,
                minute=settings.digest_minute,
                second=0,
                microsecond=0,
            )
            if target <= now:
                target += timedelta(days=1)
            sleep_s = (target - now).total_seconds()
            log.info("digest scheduled in %.0fs (at %s)", sleep_s, target.isoformat())
            try:
                await asyncio.sleep(sleep_s)
            except asyncio.CancelledError:
                return
            try:
                await self.send_digest_now(reason="scheduled")
            except Exception:
                log.exception("digest send failed")

    async def send_digest_now(self, reason: str = "manual") -> None:
        chan = self.client.get_channel(settings.alert_channel_id)
        if chan is None:
            try:
                chan = await self.client.fetch_channel(settings.alert_channel_id)
            except Exception:
                log.warning("digest: channel unreachable")
                return
        embeds = build_digest(self.state)
        await chan.send(content=f"_(digest: {reason})_", embeds=embeds)
        self.state.set(
            "last_digest_date",
            datetime.now(settings.timezone).date().isoformat(),
        )
        ds = self.state.get("dwh_stats", {})
        if ds.get("today_last_seen"):
            ds["yesterday"] = ds["today_last_seen"]
            ds["today_first_seen"] = {}
            ds["today_last_seen"] = {}
            self.state.set("dwh_stats", ds)
        self.state.save()
