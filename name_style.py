"""Gives the bot a stylised display name (font + effect + colors) in every server.

Runs once after the bot is ready, in the background, so it never slows startup.
Uses an UNDOCUMENTED Discord endpoint - it may stop working if Discord changes it.
"""
import asyncio
import logging

from discord.http import Route

log = logging.getLogger("kon")

FONT_ID = 6
EFFECT_ID = 4

# 2 colors from the Kon logo (yellow face -> orange body)
COLORS = [0xFEC850, 0xDB7524]

DELAY = 1.0  # seconds between servers, to stay under rate limits


async def apply_name_style(bot):
    body = {
        "display_name_font_id": FONT_ID,
        "display_name_effect_id": EFFECT_ID,
        "display_name_colors": COLORS,
    }
    ok = 0
    failed = 0
    last_error = None

    for guild in list(bot.guilds):
        try:
            await bot.http.request(
                Route("PATCH", "/guilds/{guild_id}/members/@me", guild_id=guild.id),
                json=body,
            )
            ok += 1
        except asyncio.CancelledError:
            raise
        except Exception as e:
            failed += 1
            last_error = e
        await asyncio.sleep(DELAY)

    log.info("Stylised in %d server%s", ok, "" if ok == 1 else "s")
    if failed:
        log.warning("Name style failed in %d server%s (last error: %r)",
                    failed, "" if failed == 1 else "s", last_error)
