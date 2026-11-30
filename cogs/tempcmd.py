"""TEMPORARY: $tempcmd - lists every temporary command (and whether it is ON in this server).

A command is "temporary" when it is created with  extras={"temporary": True}  - new temporary commands show up here
by themselves. When you no longer need one: delete its cog file and its name in main.py (EXTENSIONS).
"""
import discord
from discord.ext import commands

from core.config import BRAND, PREFIX
from core.icons import I


class TempCmd(commands.Cog):
    """Temporary: list of temporary commands."""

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

    @commands.command(name="tempcmd", extras={"temporary": True})
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def tempcmd(self, ctx: commands.Context):
        """$tempcmd - TEMPORARY: show all temporary commands."""
        from cogs.meta import describe
        cmds = sorted((c for c in self.bot.walk_commands() if c.extras.get("temporary")), key=lambda c: c.name)
        lines = [f"`{PREFIX}{c.name}` — {describe(c) or (c.help or '').split(chr(10))[0]}{self.status(c, ctx.guild.id)}"
                 for c in cmds]
        e = discord.Embed(title=f"{I.s('tools')} Temporary commands", color=BRAND,
                          description="\n".join(lines) or "*none*")
        e.set_footer(text="ON/OFF = the state in this server")
        await ctx.reply(embed=e, mention_author=False)


async def setup(bot):
    await bot.add_cog(TempCmd(bot))
