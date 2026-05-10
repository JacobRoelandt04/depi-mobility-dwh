from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

import aiohttp
import discord
from discord import app_commands

from config import settings

log = logging.getLogger("logger-bot.controls")


def _utcnow_aware() -> datetime:
    return datetime.now(timezone.utc)


def _embed(title: str, color: int = 0x3498DB) -> discord.Embed:
    return discord.Embed(title=title, color=color, timestamp=_utcnow_aware())


def _iso_to_relative(iso: str | None) -> str:
    """Convert naive UTC ISO string to Discord relative timestamp `<t:N:R>`."""
    if not iso:
        return "—"
    try:
        dt = datetime.fromisoformat(iso).replace(tzinfo=timezone.utc)
        return f"<t:{int(dt.timestamp())}:R>"
    except ValueError:
        return iso


async def _api_get(path: str) -> tuple[int, str]:
    url = f"{settings.api_base_url}{path}"
    try:
        async with aiohttp.ClientSession() as sess:
            async with sess.get(
                url, timeout=aiohttp.ClientTimeout(total=10)
            ) as r:
                return r.status, await r.text()
    except Exception as exc:
        return 0, f"unreachable: {exc}"


async def _api_post(path: str, headers: dict | None = None) -> tuple[int, str]:
    url = f"{settings.api_base_url}{path}"
    try:
        async with aiohttp.ClientSession() as sess:
            async with sess.post(
                url,
                headers=headers or {},
                timeout=aiohttp.ClientTimeout(total=600),
            ) as r:
                return r.status, await r.text()
    except Exception as exc:
        return 0, f"unreachable: {exc}"


# ---------- Action handlers (shared) ----------

async def action_force_digest(interaction: discord.Interaction) -> None:
    await interaction.response.defer(ephemeral=True, thinking=True)
    await interaction.client.digest.send_digest_now(reason="manual")
    await interaction.followup.send("Digest verstuurd.", ephemeral=True)


async def action_api_stats(interaction: discord.Interaction) -> None:
    await interaction.response.defer(thinking=True)
    status, body = await _api_get("/metrics")
    if status != 200:
        await interaction.followup.send(
            f"`/metrics` faalde ({status}):\n```\n{body[:1500]}\n```"
        )
        return
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        await interaction.followup.send(f"```\n{body[:1500]}\n```")
        return
    e = _embed("📈 API metrics (live)")
    e.add_field(
        name="Uptime",
        value=f"{data.get('uptime_seconds', 0):.0f}s",
        inline=True,
    )
    e.add_field(
        name="Operations",
        value=str(data.get("operation_count", 0)),
        inline=True,
    )
    ops = data.get("operations", [])[:8]
    if ops:
        lines = [
            f"`{o['operation']}` n=`{o['count']}` avg=`{o['avg_ms']}ms` "
            f"max=`{o['max_ms']}ms` err=`{o['errors']}`"
            for o in ops
        ]
        e.add_field(name="Top ops", value="\n".join(lines), inline=False)
    await interaction.followup.send(embed=e)


async def action_dwh_stats(interaction: discord.Interaction) -> None:
    await interaction.response.defer(thinking=True)
    status, body = await _api_get("/dwh/stats")
    if status != 200:
        await interaction.followup.send(
            f"`/dwh/stats` faalde ({status}):\n```\n{body[:1500]}\n```"
        )
        return
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        await interaction.followup.send(f"```\n{body[:1500]}\n```")
        return

    rows = data.get("tables", []) if isinstance(data, dict) else []
    dims = sorted(
        (r for r in rows if r.get("table_name", "").startswith("Dim")),
        key=lambda r: r["table_name"],
    )
    facts = sorted(
        (r for r in rows if r.get("table_name", "").startswith("Fact")),
        key=lambda r: r["table_name"],
    )
    other = sorted(
        (r for r in rows if not r.get("table_name", "").startswith(("Dim", "Fact"))),
        key=lambda r: r["table_name"],
    )

    def _fmt(items: list[dict]) -> str:
        if not items:
            return "_(geen)_"
        max_name = max(len(r["table_name"]) for r in items)
        lines = [
            f"`{r['table_name']:<{max_name}}` `{r['row_count']:>10,}`"
            for r in items
        ]
        return "\n".join(lines)

    total_rows = sum(r.get("row_count", 0) for r in rows)
    e = _embed(
        f"🗄️ DWH stats — {len(rows)} tabellen · {total_rows:,} rijen",
        color=0xF39C12,
    )
    e.add_field(name=f"Dim ({len(dims)})", value=_fmt(dims), inline=False)
    e.add_field(name=f"Fact ({len(facts)})", value=_fmt(facts), inline=False)
    if other:
        e.add_field(name=f"Overig ({len(other)})", value=_fmt(other), inline=False)
    await interaction.followup.send(embed=e)


async def action_recent_errors(interaction: discord.Interaction) -> None:
    await interaction.response.defer(thinking=True)
    err_files = sorted(
        settings.api_log_dir.glob("error_*.log"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not err_files:
        await interaction.followup.send("Geen error logs gevonden.")
        return
    latest = err_files[0]
    text = latest.read_text(errors="replace")
    tail = "\n".join(text.splitlines()[-30:]) or "_(leeg)_"
    e = _embed(f"❌ Recente errors — {latest.name}", color=0xE74C3C)
    e.description = f"```\n{tail[-3500:]}\n```"
    await interaction.followup.send(embed=e)


async def action_health_check(interaction: discord.Interaction) -> None:
    await interaction.response.defer(thinking=True)
    status, body = await _api_get("/health")
    color = 0x2ECC71 if status == 200 else 0xE74C3C
    e = _embed(f"❤️ Health check — {status}", color=color)
    e.description = f"```\n{body[:1500]}\n```"
    await interaction.followup.send(embed=e)


async def action_test_alert(interaction: discord.Interaction) -> None:
    await interaction.response.defer(thinking=True, ephemeral=True)
    await interaction.client.alerts.test_ping()
    await interaction.followup.send("Test alert gepost.", ephemeral=True)


async def action_scraper_status(interaction: discord.Interaction) -> None:
    await interaction.response.defer(thinking=True)
    state = interaction.client.state
    e = _embed("🕷️ Scraper status", color=0x2ECC71)
    for name in ("bluebike", "meteo", "nmbs", "co2"):
        st = state.scraper(name)
        t = st["today"]
        e.add_field(
            name=f"`{name}`",
            value=(
                f"vandaag: `{t['successes']}/{t['runs']}` ok · fail `{t['fails']}`\n"
                f"laatste run {_iso_to_relative(st.get('last_run_at'))}\n"
                f"opeenvolgende fails `{st['consecutive_fails']}`"
            ),
            inline=False,
        )
    await interaction.followup.send(embed=e)


async def action_force_refresh(interaction: discord.Interaction) -> None:
    await interaction.response.defer(thinking=True)
    if not settings.api_key:
        await interaction.followup.send(
            "Geen `API_KEY` geconfigureerd in env.", ephemeral=True
        )
        return
    status, body = await _api_post(
        "/dwh/refresh", headers={"X-API-Key": settings.api_key}
    )
    color = 0x2ECC71 if status == 200 else 0xE74C3C
    e = _embed(f"🛠️ Force refresh — {status}", color=color)
    e.description = f"```\n{body[:1500]}\n```"
    await interaction.followup.send(embed=e)


# ---------- Persistent button view ----------

class ControlPanelView(discord.ui.View):
    def __init__(self, client: discord.Client | None = None):
        super().__init__(timeout=None)
        self.client = client

    def build_embed(self) -> discord.Embed:
        e = discord.Embed(
            title="🎛️ DEPI Logger Control Panel",
            description=(
                "Knoppen voor manuele triggers (handig voor demo).\n\n"
                "**Force Digest** — post de daily summary nu.\n"
                "**API Stats** — live `/metrics` snapshot.\n"
                "**DWH Stats** — `/dwh/stats` row counts.\n"
                "**Recent Errors** — tail van laatste error log.\n"
                "**Health** — ping `/health`.\n"
                "**Scrapers** — vandaag status per scraper.\n"
                "**Test Alert** — verzend test bericht.\n"
                "**Force Refresh** — trigger DWH ETL via API."
            ),
            color=0x9B59B6,
            timestamp=_utcnow_aware(),
        )
        e.set_footer(text="DEPI logger · persistent panel")
        return e

    @discord.ui.button(
        label="Force Digest", style=discord.ButtonStyle.primary,
        custom_id="cp:force_digest", emoji="📊", row=0,
    )
    async def b_digest(self, i: discord.Interaction, _b: discord.ui.Button):
        await action_force_digest(i)

    @discord.ui.button(
        label="API Stats", style=discord.ButtonStyle.secondary,
        custom_id="cp:api_stats", emoji="📈", row=0,
    )
    async def b_api(self, i: discord.Interaction, _b: discord.ui.Button):
        await action_api_stats(i)

    @discord.ui.button(
        label="DWH Stats", style=discord.ButtonStyle.secondary,
        custom_id="cp:dwh_stats", emoji="🗄️", row=0,
    )
    async def b_dwh(self, i: discord.Interaction, _b: discord.ui.Button):
        await action_dwh_stats(i)

    @discord.ui.button(
        label="Recent Errors", style=discord.ButtonStyle.danger,
        custom_id="cp:errors", emoji="❌", row=0,
    )
    async def b_err(self, i: discord.Interaction, _b: discord.ui.Button):
        await action_recent_errors(i)

    @discord.ui.button(
        label="Health", style=discord.ButtonStyle.secondary,
        custom_id="cp:health", emoji="❤️", row=1,
    )
    async def b_health(self, i: discord.Interaction, _b: discord.ui.Button):
        await action_health_check(i)

    @discord.ui.button(
        label="Scrapers", style=discord.ButtonStyle.secondary,
        custom_id="cp:scrapers", emoji="🕷️", row=1,
    )
    async def b_scr(self, i: discord.Interaction, _b: discord.ui.Button):
        await action_scraper_status(i)

    @discord.ui.button(
        label="Test Alert", style=discord.ButtonStyle.success,
        custom_id="cp:test", emoji="🧪", row=1,
    )
    async def b_test(self, i: discord.Interaction, _b: discord.ui.Button):
        await action_test_alert(i)

    @discord.ui.button(
        label="Force Refresh", style=discord.ButtonStyle.danger,
        custom_id="cp:refresh", emoji="🛠️", row=1,
    )
    async def b_refresh(self, i: discord.Interaction, _b: discord.ui.Button):
        await action_force_refresh(i)


# ---------- Slash commands ----------

def register_slash_commands(
    tree: app_commands.CommandTree, client: discord.Client
) -> None:
    @tree.command(name="digest", description="Post daily digest now")
    async def c_digest(interaction: discord.Interaction):
        await action_force_digest(interaction)

    @tree.command(name="apistats", description="Live API /metrics snapshot")
    async def c_api(interaction: discord.Interaction):
        await action_api_stats(interaction)

    @tree.command(name="dwhstats", description="Show DWH /dwh/stats row counts")
    async def c_dwh(interaction: discord.Interaction):
        await action_dwh_stats(interaction)

    @tree.command(name="recenterrors", description="Tail recent API error log")
    async def c_err(interaction: discord.Interaction):
        await action_recent_errors(interaction)

    @tree.command(name="healthcheck", description="Ping API /health")
    async def c_health(interaction: discord.Interaction):
        await action_health_check(interaction)

    @tree.command(name="testalert", description="Post a test alert in the channel")
    async def c_test(interaction: discord.Interaction):
        await action_test_alert(interaction)

    @tree.command(name="scraperstatus", description="Today's scraper status")
    async def c_scr(interaction: discord.Interaction):
        await action_scraper_status(interaction)

    @tree.command(
        name="forcerefresh",
        description="Trigger DWH refresh via API (uses API_KEY)",
    )
    async def c_refresh(interaction: discord.Interaction):
        await action_force_refresh(interaction)
