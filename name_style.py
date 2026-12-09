"""Gives the bot a stylised display name (font + effect + colors) in every server.

Runs once after the bot is ready, in the background, so it never slows startup.
Uses an UNDOCUMENTED Discord endpoint - it may stop working if Discord changes it.
"""
import asyncio
import json
import logging
from pathlib import Path

from discord.http import Route

log = logging.getLogger("kon")

FONT_ID = 6
EFFECT_ID = 4
# 2 colors from the Kon logo (yellow face -> orange body)
COLORS = [0xFEC850, 0xDB7524]
DELAY = 1.0  # seconds between servers, to stay under rate limits
CONFIG_FILE = Path(__file__).resolve().parent / "data" / "name_style.json"


def load_style_config():
    """Load persisted styling, keeping the original defaults when no config exists."""
    global FONT_ID, EFFECT_ID, COLORS
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        font_id = int(data.get("font_id", FONT_ID))
        effect_id = int(data.get("effect_id", EFFECT_ID))
        raw_colors = data.get("colors", COLORS)
        colors = [
            int(value.lstrip("#"), 16) if isinstance(value, str) else int(value)
            for value in raw_colors
        ]
        if font_id < 0 or effect_id < 0:
            raise ValueError("font/effect IDs must be non-negative")
        if not 1 <= len(colors) <= 2 or any(c < 0 or c > 0xFFFFFF for c in colors):
            raise ValueError("one or two valid 6-digit HEX colors are required")
        FONT_ID, EFFECT_ID, COLORS = font_id, effect_id, colors
    except FileNotFoundError:
        pass
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        log.warning("Invalid name style config; using current defaults: %s", exc)
    return {"font_id": FONT_ID, "effect_id": EFFECT_ID, "colors": list(COLORS)}


def save_style_config(font_id, effect_id, colors):
    """Persist style settings and update the in-memory configuration."""
    global FONT_ID, EFFECT_ID, COLORS
    font_id, effect_id = int(font_id), int(effect_id)
    colors = [int(c) for c in colors]
    if font_id < 0 or effect_id < 0:
        raise ValueError("font/effect IDs must be non-negative")
    if not 1 <= len(colors) <= 2 or any(c < 0 or c > 0xFFFFFF for c in colors):
        raise ValueError("one or two valid 6-digit HEX colors are required")
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp_file = CONFIG_FILE.with_suffix(".tmp")
    temp_file.write_text(json.dumps({
        "font_id": font_id,
        "effect_id": effect_id,
        "colors": [f"#{c:06X}" for c in colors],
    }, indent=2), encoding="utf-8")
    temp_file.replace(CONFIG_FILE)
    FONT_ID, EFFECT_ID, COLORS = font_id, effect_id, colors
    return {"font_id": FONT_ID, "effect_id": EFFECT_ID, "colors": list(COLORS)}


async def apply_name_style(bot):
    style = load_style_config()
    body = {
        "display_name_font_id": style["font_id"],
        "display_name_effect_id": style["effect_id"],
        "display_name_colors": style["colors"],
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
