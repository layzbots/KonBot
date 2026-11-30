"""TEMPORARY: auto-delete the counting spam of the Dark SW counting bot (CatFisher).

Starts OFF. After `$startsoul`, Kon deletes the counting messages (a message that is only a number: 394, 395 ...)
of the bot SOUL_BOT_ID in that server, silently - no reply, no log in the channel, deleted the moment they appear.
Every other message of that bot (and of everyone else) is never touched.

    $startsoul  -> turn the auto-delete ON (a new round starts at 0). Never errors, even if it is already on.
    $stopsoul   -> turn it OFF and tell how many counting messages were deleted (this round + total)

Needs Manage Messages for Kon. Counters are saved per server (part of the backup).
"""
import logging
import re

import discord
from discord.ext import commands

from core.icons import ok

log = logging.getLogger("kon.soulguard")

SOUL_BOT_ID = 1559128600387522611      # the counting bot (CatFisher · Dark SW)
COUNTING = re.compile(r"^\s*\d{1,12}\s*$")   # "618"  - only a number = a counting message


class SoulGuard(commands.Cog):
    """Temporary: auto-delete the counting bot's numbers."""

    def __init__(self, bot):
        self.bot = bot
        self._warned: set = set()

    # ---------- storage ----------
    def state(self, gid: int) -> dict:
        root = self.bot.store.data.setdefault("soulguard", {})
        st = root.get(str(gid))
        if not isinstance(st, dict):                 # first time -> fresh, auto-delete OFF until $startsoul
            st = root[str(gid)] = {"paused": True, "round": 0, "total": 0}
        return st

    # ---------- the silent deleter ----------
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.id != SOUL_BOT_ID or message.guild is None:
            return
        if not COUNTING.match(message.content or ""):    # only counting numbers - other messages stay
            return
        st = self.state(message.guild.id)
        if st["paused"]:
            return
        try:
            await message.delete()
        except discord.NotFound:
            return                                       # already gone
        except discord.Forbidden:
            if message.guild.id not in self._warned:     # console only, once - never in the channel
                self._warned.add(message.guild.id)
                log.warning("soulguard: missing Manage Messages in %s (#%s)", message.guild.id, message.channel)
            return
        except discord.HTTPException:
            return
        st["round"] += 1
        st["total"] += 1
        if st["round"] % 25 == 0:
            self.bot.store.save_soon()

    # ---------- commands ----------
    @commands.command(name="stopsoul", extras={"temporary": True})
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def stopsoul(self, ctx: commands.Context):
        """$stopsoul - TEMPORARY: turn the counting auto-delete off and show how many messages were deleted."""
        st = self.state(ctx.guild.id)
        was_paused = st["paused"]
        st["paused"] = True
        self.bot.store.save_soon()
        text = (f"Soul auto-delete **OFF**. Deleted **{st['round']}** counting message(s) this round "
                f"(**{st['total']}** in total).\n`{ctx.prefix}startsoul` turns the auto-delete on again.")
        if was_paused:
            text = (f"Auto-delete is already off. Last round deleted **{st['round']}** counting message(s) "
                    f"(**{st['total']}** in total).")
        if not ctx.guild.me.guild_permissions.manage_messages:
            text += "\n⚠️ I don't have **Manage Messages** - without it I can't delete anything."
        await ctx.reply(ok(text), mention_author=False)

    @commands.command(name="startsoul", extras={"temporary": True})
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def startsoul(self, ctx: commands.Context):
        """$startsoul - TEMPORARY: turn the counting auto-delete on (new round from 0)."""
        st = self.state(ctx.guild.id)
        was_on = not st["paused"]
        st["paused"] = False
        if not was_on:
            st["round"] = 0                              # a new round only starts when it was off
        self.bot.store.save_soon()
        await ctx.reply(ok("Soul auto-delete is **ON** - the counting messages of <@%d> are deleted silently." % SOUL_BOT_ID
                           + ("" if not was_on else " (it was already on)")), mention_author=False)


async def setup(bot):
    await bot.add_cog(SoulGuard(bot))
