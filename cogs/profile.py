"""Bot-owner tools for server-specific bot appearance and display-name styling.

Both commands carry a real owner check, so only the bot owner can run them AND $help hides them from everybody else."""
import base64
import re
from pathlib import Path

import aiohttp
import discord
from discord.http import Route
from discord.ext import commands

from core import checks
from core.config import OWNER_IDS
from core.errors import VCError
from name_style import apply_name_style, load_style_config, save_style_config


HEX_RE = re.compile(r"^#?([0-9a-fA-F]{6})$")


class ProfileTools(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def _is_bot_owner(self, ctx):
        return ctx.author.id in OWNER_IDS or await self.bot.is_owner(ctx.author)

    async def _require_owner(self, ctx):
        if not await self._is_bot_owner(ctx):
            raise VCError("Only the bot owner can use this command.")

    async def _image_bytes(self, ctx, url=""):
        if ctx.message.attachments:
            attachment = ctx.message.attachments[0]
            if attachment.content_type and not attachment.content_type.startswith("image/"):
                raise VCError("Please attach an image file.")
            return await attachment.read()
        if url:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as session:
                async with session.get(url) as response:
                    if response.status != 200:
                        raise VCError("Couldn't download that image.")
                    content_type = response.headers.get("Content-Type", "")
                    if not content_type.startswith("image/"):
                        raise VCError("The URL must point to an image.")
                    data = await response.read()
                    if len(data) > 10 * 1024 * 1024:
                        raise VCError("Image must be 10 MB or smaller.")
                    return data
        return None

    @commands.command(name="editbot")
    @commands.guild_only()
    @checks.true_owner_only()
    async def editbot(self, ctx, *, details: str = ""):
        """Change Kon's nickname and guild avatar in this server (bot owner only)."""
        if ctx.guild is None:
            raise VCError("Use this command inside the server you want to edit.")
        await self._require_owner(ctx)

        # Usage: $editbot New Name (attach image), or $editbot avatar <url>
        url_match = re.search(r"https?://\S+", details)
        image = await self._image_bytes(ctx, url_match.group(0) if url_match else "")
        name = re.sub(r"https?://\S+", "", details).strip()
        if name.lower() == "avatar":
            name = ""
        if not name and image is None:
            raise VCError("Use `$editbot <new server name>` with an optional attached image, or `$editbot avatar <image URL>`.")

        member = ctx.guild.me
        if member is None:
            raise VCError("I couldn't find my bot member in this server.")
        try:
            if name:
                await member.edit(nick=name[:32], reason=f"$editbot by bot owner {ctx.author.id}")
            if image is not None:
                # Discord's guild-member endpoint accepts a data URI for the per-server avatar.
                import mimetypes
                mime = "image/png"
                if ctx.message.attachments:
                    mime = ctx.message.attachments[0].content_type or mime
                elif url_match:
                    mime = "image/png"
                encoded = base64.b64encode(image).decode("ascii")
                await self.bot.http.request(
                    Route("PATCH", "/guilds/{guild_id}/members/@me", guild_id=ctx.guild.id),
                    json={"avatar": f"data:{mime};base64,{encoded}"},
                )
        except discord.Forbidden:
            raise VCError("I need permission to change my server nickname. The server avatar also requires Discord to allow guild-specific bot avatars.")
        except discord.HTTPException as exc:
            raise VCError(f"Discord couldn't update the bot appearance: {exc.text or 'request failed'}")
        await ctx.reply("Updated the bot's server-only appearance.", mention_author=False)

    @commands.command(name="editprofile")
    @checks.true_owner_only()
    async def editprofile(self, ctx, *, settings: str = ""):
        """Set display-name font/effect/hex colors, or refresh styling across servers."""
        await self._require_owner(ctx)
        parts = settings.split()
        if parts and parts[0].lower() == "refresh":
            await ctx.reply("Refreshing Kon's display-name style in all servers…", mention_author=False)
            await apply_name_style(self.bot)
            await ctx.send("Display-name style refresh completed.")
            return

        if len(parts) not in (3, 4):
            current = load_style_config()
            colors = " ".join(f"#{c:06X}" for c in current["colors"])
            raise VCError(
                "Use `$editprofile <font_id> <effect_id> <hex1> [hex2]` or `$editprofile refresh`.\n"
                f"Current: font `{current['font_id']}`, effect `{current['effect_id']}`, colors `{colors}`."
            )
        try:
            font_id, effect_id = int(parts[0]), int(parts[1])
        except ValueError:
            raise VCError("Font ID and effect ID must be numbers.")
        matches = [HEX_RE.fullmatch(x) for x in parts[2:]]
        if any(m is None for m in matches):
            raise VCError("Colors must be six-digit hex values, like `#FEC850`.")
        colors = [int(m.group(1), 16) for m in matches]
        if font_id < 0 or effect_id < 0:
            raise VCError("Font and effect IDs cannot be negative.")
        save_style_config(font_id, effect_id, colors)
        await ctx.reply(
            f"Saved style: font `{font_id}`, effect `{effect_id}`, colors "
            + " ".join(f"`#{c:06X}`" for c in colors)
            + ". Use `$editprofile refresh` to apply it across servers.",
            mention_author=False,
        )


async def setup(bot):
    await bot.add_cog(ProfileTools(bot))
