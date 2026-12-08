"""Gives the bot a stylised display name (font + effect + colors) in every server.

Runs once after the bot is ready, in the background, so it never slows startup.
Uses an UNDOCUMENTED Discord endpoint - it may stop working if Discord changes it.
"""
import asyncio
import logging

from discord.http import Route

log = logging.getLogger("kon")

FONT_ID = 6
EFFECT_ID = 8

# Colors matched to the Kon logo (yellow face, orange body, pink ears, brown mane)
COLORS = [0xFEC850, 0xDB7524, 0xD55762, 0x943C23, 0xF6C166]

DELAY = 1.0  # seconds between servers, to stay under rate limits


def _color_options():
    """How many colors effect 8 takes isn't documented, so try 5, then 4, 3, 2."""
    seen = []
    for n in (5, 4, 3, 2):
        c = COLORS[:n]
        if c and c not in seen:
            seen.append(c)
    return seen


async def _patch(bot, guild_id, colors):
    body = {
        "display_name_font_id": FONT_ID,
        "display_name_effect_id": EFFECT_ID,
        "display_name_colors": colors,
    }
    await bot.http.request(
        Route("PATCH", "/guilds/{guild_id}/members/@me", guild_id=guild_id), json=body
    )


async def apply_name_style(bot):
    options = _color_options()
    working = None          # color list Discord accepted (found on the first success)
    ok = 0
    failed = 0
    last_error = None

    for guild in list(bot.guilds):
        candidates = [working] if working else options
        done = False
        for colors in candidates:
            try:
                await _patch(bot, guild.id, colors)
                working = colors
                done = True
                break
            except asyncio.CancelledError:
                raise
            except Exception as e:
                last_error = e
        if done:
            ok += 1
        else:
            failed += 1
        await asyncio.sleep(DELAY)

    log.info("Stylised in %d server%s", ok, "" if ok == 1 else "s")
    if failed:
        log.warning("Name style failed in %d server%s (last error: %r)",
                    failed, "" if failed == 1 else "s", last_error)
