"""$specialrole - people who HOLD a special role can edit that role's colour (hex) and icon (emoji / png / jpg / gif).

    $specialrole config                      -> (admins) pick which roles are "special" (Add Roles / Remove Roles)
    $specialrole @role #ff66aa 🔥            -> colour + unicode emoji icon
    $specialrole @role #ff66aa <:name:123>   -> colour + custom emoji (animated ones too) as icon
    $specialrole @role ff66aa + attach a png / jpg / gif   (or reply to a message that has one, or paste an image link)
    $specialrole @role none                  -> remove the icon
    $specialrole #ff66aa 🔥                  -> (no role typed) works when you hold exactly ONE special role

Only members who have the role can edit it, and only roles added in `$specialrole config` can be edited.
Role icons need Server Boost Level 2 (Discord rule) - the colour always works.
"""
import asyncio
import io
import logging
import re
from typing import Optional

import aiohttp
import discord
from discord.ext import commands

from core.config import BRAND, PREFIX
from core.errors import VCError
from core.icons import I, err, ok
from core.ui import OwnedView
from cogs.rolecmds import find_role

log = logging.getLogger("kon.specialrole")

KEY = "specialroles"
MAX_ROLES = 25
HEX_RE = re.compile(r"^(?:#|0x)?([0-9a-fA-F]{6})$|^#([0-9a-fA-F]{3})$")
URL_RE = re.compile(r"^https?://\S+$", re.I)
IMG_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp")
CLEAR_WORDS = {"none", "remove", "clear", "noicon", "removeicon"}
ICON_MAX_BYTES = 256 * 1024          # Discord limit for a role icon
DOWNLOAD_MAX = 8 * 1024 * 1024


def parse_hex(text: str) -> Optional[int]:
    m = HEX_RE.match(text.strip())
    if not m:
        return None
    h = m.group(1) or "".join(c * 2 for c in m.group(2))
    return int(h, 16)


def shrink_icon(raw: bytes) -> bytes:
    """Any image / GIF (first frame) -> a PNG under 256 KB (role icons are static)."""
    from PIL import Image
    im = Image.open(io.BytesIO(raw))
    im.seek(0)
    im = im.convert("RGBA")
    side = 256
    while True:
        copy = im.copy()
        copy.thumbnail((side, side))
        buf = io.BytesIO()
        copy.save(buf, format="PNG", optimize=True)
        if buf.tell() <= ICON_MAX_BYTES or side <= 32:
            return buf.getvalue()
        side //= 2


class SpecialRoleConfig(OwnedView):
    """$specialrole config - which roles are special."""

    def __init__(self, cog: "SpecialRole", invoker: discord.Member):
        super().__init__(invoker.id, timeout=600)
        self.cog, self.guild = cog, invoker.guild
        self.render()

    def embed(self) -> discord.Embed:
        ids = self.cog.role_ids(self.guild.id)
        roles = "\n".join(f"<@&{r}>" for r in ids) or "*none yet*"
        return discord.Embed(title=f"{I.s('crown')} Special roles", color=BRAND, description=(
            "Members who **have** one of these roles can change **that role's** colour and icon:\n"
            f"`{PREFIX}specialrole @role #hex 🔥` (emoji, or attach a png / jpg / gif)\n\n"
            f"{roles}\n\n-# Role icons need Server Boost Level 2 · my role must be above these roles"))

    def render(self):
        self.clear_items()

        def btn(label, emoji, cb, style=discord.ButtonStyle.secondary):
            b = discord.ui.Button(label=label, emoji=I.e(emoji), style=style)
            b.callback = cb
            self.add_item(b)
        btn("Add Roles", "plus", self.add_roles, discord.ButtonStyle.primary)
        btn("Remove Roles", "minus", self.remove_roles)
        btn("Close", "cross", self.close)

    async def refresh(self):
        if self.message:
            self.render()
            try:
                await self.message.edit(embed=self.embed(), view=self)
            except discord.HTTPException:
                pass

    async def add_roles(self, interaction: discord.Interaction):
        view = discord.ui.View(timeout=120)
        sel = discord.ui.RoleSelect(placeholder="Pick roles...", min_values=1, max_values=10)

        async def picked(i: discord.Interaction):
            ids = self.cog.role_ids(self.guild.id)
            added = [r for r in sel.values if not r.is_default() and not r.managed and r.id not in ids]
            if len(ids) + len(added) > MAX_ROLES:
                return await i.response.edit_message(content=err(f"Max {MAX_ROLES} special roles."), view=None)
            self.cog.save_role_ids(self.guild.id, ids + [r.id for r in added])
            await i.response.edit_message(content=ok(f"Added {len(added)} role(s).") if added else err("Nothing new (bot / @everyone roles can't be added)."), view=None)
            await self.refresh()
        sel.callback = picked
        view.add_item(sel)
        await interaction.response.send_message("Which roles should be special?", view=view, ephemeral=True)

    async def remove_roles(self, interaction: discord.Interaction):
        ids = self.cog.role_ids(self.guild.id)
        opts = []
        for rid in ids[:25]:
            r = self.guild.get_role(rid)
            opts.append(discord.SelectOption(label=(f"@{r.name}" if r else f"deleted role {rid}")[:100], value=str(rid)))
        if not opts:
            return await interaction.response.send_message(err("No roles added yet."), ephemeral=True)
        view = discord.ui.View(timeout=120)
        sel = discord.ui.Select(placeholder="Pick roles to remove...", options=opts, min_values=1, max_values=len(opts))

        async def picked(i: discord.Interaction):
            gone = {int(v) for v in sel.values}
            self.cog.save_role_ids(self.guild.id, [r for r in self.cog.role_ids(self.guild.id) if r not in gone])
            await i.response.edit_message(content=ok("Removed."), view=None)
            await self.refresh()
        sel.callback = picked
        view.add_item(sel)
        await interaction.response.send_message("Which roles should stop being special?", view=view, ephemeral=True)

    async def close(self, interaction: discord.Interaction):
        self.stop()
        await interaction.response.edit_message(view=None)


class SpecialRole(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # ---------- storage ----------
    def role_ids(self, gid: int) -> list:
        return [int(r) for r in self.bot.db.get_settings(gid, KEY).get("roles", [])]

    def save_role_ids(self, gid: int, ids: list):
        self.bot.db.set_settings(gid, KEY, {"roles": [int(i) for i in dict.fromkeys(ids)]})

    # ---------- helpers ----------
    @staticmethod
    async def _download(url: str) -> bytes:
        try:
            timeout = aiohttp.ClientTimeout(total=20)
            async with aiohttp.ClientSession(timeout=timeout) as s:
                async with s.get(url) as r:
                    if r.status != 200:
                        raise VCError("I couldn't download that image.")
                    raw = await r.content.read(DOWNLOAD_MAX + 1)
        except (aiohttp.ClientError, asyncio.TimeoutError):
            raise VCError("I couldn't download that image.")
        if len(raw) > DOWNLOAD_MAX:
            raise VCError("That image is too big (max 8 MB).")
        return raw

    async def _replied_attachment(self, ctx: commands.Context) -> Optional[discord.Attachment]:
        ref = ctx.message.reference
        if ref is None or ref.message_id is None:
            return None
        msg = ref.resolved if isinstance(ref.resolved, discord.Message) else None
        if msg is None:
            try:
                msg = await ctx.channel.fetch_message(ref.message_id)
            except discord.HTTPException:
                return None
        return next((a for a in msg.attachments if a.filename.lower().endswith(IMG_EXT)), None)

    def _pick_role(self, ctx: commands.Context, tokens: list, special: list):
        """-> (role, remaining tokens). Longest name first, so roles with spaces work too."""
        for n in range(len(tokens), 0, -1):
            role = find_role(ctx.guild, " ".join(tokens[:n]))
            if role is not None:
                return role, tokens[n:]
        mine = [r for r in ctx.author.roles if r.id in special]
        if len(mine) == 1:
            return mine[0], tokens
        return None, tokens

    # ---------- $specialrole ----------
    @commands.group(name="specialrole", aliases=["srole", "myrole"], invoke_without_command=True)
    @commands.guild_only()
    async def specialrole(self, ctx: commands.Context, *, args: str = ""):
        """$specialrole @role #hex 🔥 - change the colour / icon of a special role you have."""
        special = self.role_ids(ctx.guild.id)
        usage = (f"`{PREFIX}specialrole @role #ff66aa 🔥` · emoji, or attach / reply to a png, jpg or gif\n"
                 f"`{PREFIX}specialrole @role none` removes the icon")
        mine = [r for r in ctx.author.roles if r.id in special]
        tokens = args.split()
        if not tokens:
            if not special:
                raise VCError("No special roles are set up yet. An admin can use "
                              f"`{PREFIX}specialrole config`.")
            text = " ".join(r.mention for r in mine) if mine else "*you don't have any special role*"
            return await ctx.reply(embed=discord.Embed(title=f"{I.s('crown')} Your special roles", color=BRAND,
                                                      description=f"{text}\n\n{usage}"),
                                   mention_author=False, allowed_mentions=discord.AllowedMentions.none())
        role, rest = self._pick_role(ctx, tokens, special)
        if role is None:
            raise VCError(f"I couldn't find that role. {usage}")
        if role.id not in special:
            raise VCError(f"{role.mention} isn't a special role.")
        if role not in ctx.author.roles:
            raise VCError(f"You can only edit a special role that **you have** ({role.mention}).")
        if role.managed or role.is_default() or role >= ctx.guild.me.top_role:
            raise VCError(f"I can't edit {role.mention} - my role must be **above** it.")

        colour, icon_text, clear, url = None, None, False, None
        for t in rest:
            if (c := parse_hex(t)) is not None and colour is None:
                colour = c
            elif t.lower() in CLEAR_WORDS:
                clear = True
            elif URL_RE.match(t):
                url = t
            elif icon_text is None:
                icon_text = t
        att = next((a for a in ctx.message.attachments if a.filename.lower().endswith(IMG_EXT)), None) \
            or await self._replied_attachment(ctx)
        if colour is None and not clear and not icon_text and not url and att is None:
            raise VCError(f"Tell me what to change. {usage}")

        wants_icon = bool(clear or icon_text or url or att)
        notes, kwargs = [], {}
        if colour is not None:
            kwargs["colour"] = discord.Colour(colour)
        async with ctx.typing():
            if wants_icon:
                if "ROLE_ICONS" not in ctx.guild.features:
                    notes.append(f"{I.s('warning')} Role icons need **Server Boost Level 2** - only the colour was changed.")
                elif clear:
                    kwargs["display_icon"] = None
                else:
                    kwargs["display_icon"] = await self._icon_value(icon_text, url, att)
            if not kwargs:
                raise VCError(notes[0] if notes else "Nothing to change.")
            try:
                await role.edit(reason=f"$specialrole by {ctx.author}", **kwargs)
            except discord.Forbidden:
                raise VCError(f"I can't edit {role.mention} - my role must be **above** it and I need **Manage Roles**.")
            except discord.HTTPException as e:
                raise VCError(f"Discord said no: {e.text or e.status}")
        done = []
        if colour is not None:
            done.append(f"colour `#{colour:06x}`")
        if "display_icon" in kwargs:
            done.append("icon removed" if clear else "icon")
        await ctx.reply(ok(f"Updated {role.mention}: " + ", ".join(done) + ".") + ("\n" + "\n".join(notes) if notes else ""),
                        mention_author=False, allowed_mentions=discord.AllowedMentions.none())

    async def _icon_value(self, icon_text: Optional[str], url: Optional[str], att: Optional[discord.Attachment]):
        """-> str (unicode emoji) or bytes (image) for role.edit(display_icon=...)."""
        raw = None
        if att is not None:
            if att.size > DOWNLOAD_MAX:
                raise VCError("That image is too big (max 8 MB).")
            raw = await att.read()
        elif url:
            raw = await self._download(url)
        elif icon_text:
            pe = discord.PartialEmoji.from_str(icon_text)
            if pe.id:                                              # custom (maybe animated) emoji -> its picture
                raw = await self._download(f"https://cdn.discordapp.com/emojis/{pe.id}.{'gif' if pe.animated else 'png'}?size=128")
            elif any(ord(ch) > 127 for ch in icon_text) and len(icon_text) <= 16:
                return icon_text                                   # unicode emoji
            else:
                raise VCError("That isn't an emoji. Use a normal emoji, a custom one, or attach an image.")
        try:
            return await asyncio.to_thread(shrink_icon, raw)
        except Exception:
            log.warning("icon conversion failed", exc_info=True)
            raise VCError("I couldn't read that image. Use a png, jpg or gif.")

    @specialrole.command(name="config")
    @commands.has_permissions(manage_guild=True)
    @commands.guild_only()
    async def specialrole_config(self, ctx: commands.Context):
        """Choose which roles are special (their holders can edit the role's hex + icon)."""
        view = SpecialRoleConfig(self, ctx.author)
        view.message = await ctx.reply(embed=view.embed(), view=view, mention_author=False,
                                       allowed_mentions=discord.AllowedMentions.none())


async def setup(bot):
    await bot.add_cog(SpecialRole(bot))
