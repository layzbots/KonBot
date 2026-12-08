"""$tempcmd - BOT OWNER ONLY (hidden from everybody else). Small owner menu for the tags + the "Remove section" button.

"Remove section" (after a confirm) removes ONLY the `$tempcmd` section (this menu) for good: it writes data/tempcmd.json
{"removed": true}, so this cog never loads again. The tags are NOT touched: `$tag`, `/tag`, every saved tag and the
backup of them keep working (they live in cogs/tags.py).
"""
import json
import logging

import discord
from discord.ext import commands

from cogs.tags import TAGS_FILE
from core import checks
from core.config import BLURPLE, BRAND, DATA_DIR, PREFIX
from core.icons import I, err, ok
from core.ui import OwnedView

log = logging.getLogger("kon.tempcmd")
REMOVED_FILE = DATA_DIR / "tempcmd.json"


def section_removed() -> bool:
    try:
        with open(REMOVED_FILE, "r", encoding="utf-8") as f:
            return bool(json.load(f).get("removed"))
    except (OSError, ValueError, AttributeError):
        return False


def mark_removed():
    with open(REMOVED_FILE, "w", encoding="utf-8") as f:
        json.dump({"removed": True}, f)


class TempCmd(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="tempcmd", aliases=["tempcmds"])
    @checks.true_owner_only()
    async def tempcmd(self, ctx: commands.Context):
        """$tempcmd - owner menu (tags overview) with the button that removes this section."""
        view = SectionView(self, ctx)
        view.message = await ctx.reply(embed=view.embed(), view=view, mention_author=False)

    def overview(self) -> list:
        tags = self.bot.get_cog("Tags")
        return tags.overview() if tags else []

    async def remove_section(self):
        """Remove only the $tempcmd section: remember it (never loads again) and unload this cog. Tags stay."""
        mark_removed()
        await self.bot.remove_cog("TempCmd")          # prefix-only command, so no slash sync is needed


class SectionView(OwnedView):
    def __init__(self, cog: TempCmd, ctx: commands.Context):
        super().__init__(ctx.author.id, timeout=300)
        self.cog = cog

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if not await super().interaction_check(interaction):
            return False
        if not await self.cog.bot.is_true_owner(interaction.user):
            await interaction.response.send_message(err("Only the bot owner can do this."), ephemeral=True)
            return False
        return True

    def embed(self) -> discord.Embed:
        rows = self.cog.overview()
        total = sum(n for _, n in rows)
        lines = []
        for gid, n in rows[:10]:
            g = self.cog.bot.get_guild(gid)
            lines.append(f"{I.s('folder')} **{g.name if g else gid}** — `{n}` tag{'s' if n != 1 else ''}")
        body = "\n".join(lines) if lines else "*No tags anywhere yet.*"
        e = discord.Embed(title=f"{I.s('tools')} Temp commands", color=BLURPLE, description=(
            f"**Tags** (not affected by the button below)\n"
            f"`{PREFIX}tag <id>` · `/tag show` — everyone\n"
            f"`{PREFIX}tag create|edit|delete <id>` · `/tag create` — server Administrators + owners\n\n{body}"))
        e.set_footer(text=f"{total} tag{'s' if total != 1 else ''} in {len(rows)} server{'s' if len(rows) != 1 else ''}")
        return e

    @discord.ui.button(label="Remove section", emoji=None, style=discord.ButtonStyle.danger)
    async def remove_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        e = discord.Embed(title=f"{I.s('warning')} Remove the $tempcmd section?", color=0xED4245, description=(
            f"This **permanently** removes `{PREFIX}tempcmd` (this menu) from the bot.\n"
            f"Your tags are **not** touched: `{PREFIX}tag`, `/tag` and every saved tag keep working. It can't be undone."))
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
        await interaction.response.edit_message(embed=discord.Embed(color=BRAND, description=ok(
            f"`{PREFIX}tempcmd` section removed. `{PREFIX}tag` and `/tag` and all tags are untouched.")), view=None)
        await self.section.cog.remove_section()

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
    async def no(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.stop()
        await interaction.response.edit_message(embed=self.section.embed(), view=self.section)


async def setup(bot):
    if section_removed():                              # removed for good: never load again
        return
    await bot.add_cog(TempCmd(bot))
