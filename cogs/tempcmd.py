"""TEMPORARY: $tempcmd - BOT OWNER ONLY (hidden from everybody else). Lists every temporary command (and whether it is ON
in this server) and has a "Remove section" button.

A command is "temporary" when it is created with  extras={"temporary": True}  - new temporary commands show up here
by themselves.

"Remove section" (after a confirm) removes the whole $tempcmd section for good: $tempcmd itself and every temporary command
(e.g. $startsoul / $stopsoul, $lazytop / $lazydie). Their cogs are unloaded right away and the names are written to
data/tempcmd.json, which main.py reads on start-up so they never load again. NOT touched: $tag / /tag (cogs/tags.py) and
the data those commands saved. To bring the section back: delete data/tempcmd.json and restart.
"""
import json
import logging

import discord
from discord.ext import commands

from core import checks
from core.config import BRAND, DATA_DIR, PREFIX
from core.icons import I, err, ok
from core.ui import OwnedView

log = logging.getLogger("kon.tempcmd")
REMOVED_FILE = DATA_DIR / "tempcmd.json"


class TempCmd(commands.Cog):
    """Temporary: list of temporary commands (bot owner only)."""

    def __init__(self, bot):
        self.bot = bot

    def status(self, cmd: commands.Command, gid: int) -> str:
        sg, lz = self.bot.get_cog("SoulGuard"), self.bot.get_cog("LazyTop")
        if cmd.name in ("startsoul", "stopsoul") and sg:
            on = not sg.state(gid)["paused"]
            return f" — **{'ON' if on else 'OFF'}**"
        if cmd.name in ("lazytop", "lazydie") and lz:
            return f" — **{'ON' if lz.enabled(gid) else 'OFF'}** · {len(lz.rules(gid))} rule(s)"
        return ""

    def temp_commands(self) -> list:
        return sorted((c for c in self.bot.walk_commands() if c.extras.get("temporary")), key=lambda c: c.name)

    def embed(self, gid: int) -> discord.Embed:
        from cogs.meta import describe
        lines = [f"`{PREFIX}{c.name}` — {describe(c) or (c.help or '').split(chr(10))[0]}{self.status(c, gid)}"
                 for c in self.temp_commands()]
        e = discord.Embed(title=f"{I.s('tools')} Temporary commands", color=BRAND, description="\n".join(lines) or "*none*")
        e.set_footer(text="ON/OFF = the state in this server")
        return e

    @commands.command(name="tempcmd", extras={"temporary": True})
    @commands.guild_only()
    @checks.true_owner_only()
    async def tempcmd(self, ctx: commands.Context):
        """$tempcmd - TEMPORARY (bot owner only): show all temporary commands, or remove the section."""
        view = SectionView(self, ctx)
        view.message = await ctx.reply(embed=self.embed(ctx.guild.id), view=view, mention_author=False)

    def extensions(self) -> list:
        """Extension names of every cog that has a temporary command, plus this one."""
        exts = {"cogs.tempcmd"}
        for c in self.temp_commands():
            if c.cog is not None:
                exts.add(type(c.cog).__module__)
        return sorted(exts)

    async def remove_section(self):
        """Write the names down (main.py skips them from now on), then unload them. $tag stays."""
        exts = self.extensions()
        with open(REMOVED_FILE, "w", encoding="utf-8") as f:
            json.dump({"removed": True, "extensions": exts}, f, indent=2)
        for ext in exts:
            if ext == "cogs.tempcmd":
                continue
            try:
                await self.bot.unload_extension(ext)
            except Exception as e:
                log.warning("could not unload %s: %r (it is gone after the next restart)", ext, e)
        try:
            await self.bot.unload_extension("cogs.tempcmd")
        except Exception as e:
            log.warning("could not unload cogs.tempcmd: %r", e)


class SectionView(OwnedView):
    def __init__(self, cog: TempCmd, ctx: commands.Context):
        super().__init__(ctx.author.id, timeout=300)
        self.cog, self.gid = cog, ctx.guild.id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if not await super().interaction_check(interaction):
            return False
        if not await self.cog.bot.is_true_owner(interaction.user):
            await interaction.response.send_message(err("Only the bot owner can do this."), ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Remove section", style=discord.ButtonStyle.danger)
    async def remove_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        names = ", ".join(f"`{PREFIX}{c.name}`" for c in self.cog.temp_commands())
        e = discord.Embed(title=f"{I.s('warning')} Remove the $tempcmd section?", color=0xED4245, description=(
            f"This **permanently** removes `{PREFIX}tempcmd` and all its commands: {names or '*none*'}.\n"
            f"`{PREFIX}tag` / `/tag` and your saved tags are **not** touched. It can't be undone from Discord."))
        await interaction.response.edit_message(embed=e, view=ConfirmRemoveView(self))


class ConfirmRemoveView(OwnedView):
    def __init__(self, section: SectionView):
        super().__init__(section.invoker_id, timeout=120)
        self.section = section
        self.message = section.message

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if not await super().interaction_check(interaction):
            return False
        return await self.section.cog.bot.is_true_owner(interaction.user)

    @discord.ui.button(label="Yes, remove it forever", style=discord.ButtonStyle.danger)
    async def yes(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.stop()
        names = ", ".join(f"`{PREFIX}{c.name}`" for c in self.section.cog.temp_commands())
        await interaction.response.edit_message(embed=discord.Embed(color=BRAND, description=ok(
            f"`{PREFIX}tempcmd` section removed: {names}. `{PREFIX}tag` is untouched.")), view=None)
        await self.section.cog.remove_section()

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
    async def no(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.stop()
        await interaction.response.edit_message(embed=self.section.cog.embed(self.section.gid), view=self.section)


async def setup(bot):
    await bot.add_cog(TempCmd(bot))
