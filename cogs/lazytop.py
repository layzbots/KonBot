"""TEMPORARY: $lazytop / $lazydie - rewrite the text of webhook messages (you choose which text becomes which text).

    $lazytop                    -> turn ON in this server (and show the rules)
    $lazydie                    -> turn OFF
    $lazytop add <from> | <to>  -> add a rule, e.g.  $lazytop add kool anshu | noob anshu   (you can add many)
    $lazytop list               -> show the rules
    $lazytop remove <number or from-text>
    $lazytop clear              -> delete every rule

When ON: a WEBHOOK message that contains a rule's <from> text (any webhook - for example the Dark SW bot's webhook) is
copied, the webhook message is deleted, and Kon posts the same message again through its own webhook (same name + avatar)
with <from> replaced by <to>:

    Dark SW webhook:  Hi main kool anshu
    Kon (same look):  Hi main noob anshu

Matching ignores upper/lower case and keeps the style (Kool Anshu -> Noob Anshu). All rules are applied in ONE pass, so a
rule's result is never changed again by another rule. New servers start with one rule: kool anshu | noob anshu.
Normal members' messages and webhook messages without any rule text are never touched.
Kon needs Manage Webhooks + Manage Messages in the channel (voice-channel chats, threads and forums work too).
"""
import asyncio
import io
import logging
import re
from typing import Optional

import aiohttp
import discord
from discord.ext import commands
from discord.http import Route

from core.config import BRAND
from core.icons import err, ok

log = logging.getLogger("kon.lazytop")

WEBHOOK_NAME = "Kon Lazy"
MAX_FILES, MAX_FILE_BYTES = 5, 8 * 1024 * 1024
MAX_RULES, MAX_FROM, MAX_TO = 25, 100, 300
DEFAULT_RULES = [["kool anshu", "noob anshu"]]
SEPARATORS = ("|", "=>", "->", ">")


def _case(src: str, word: str) -> str:
    """Give `word` the capitalisation style of `src` (kool -> noob, Kool -> Noob, KOOL -> NOOB, Kool Anshu -> Noob Anshu)."""
    letters = [c for c in src if c.isalpha()]
    if len(letters) > 1 and src.isupper():
        return word.upper()
    if src.istitle():
        return word.title()
    if src[:1].isupper():
        return word[:1].upper() + word[1:]
    return word


def build_regex(rules: list):
    """One regex for all rules (longest first) -> (compiled, [to texts]). None when there are no rules."""
    order = sorted(range(len(rules)), key=lambda i: -len(rules[i][0]))
    parts = []
    for i in order:
        pat = r"\s+".join(re.escape(w) for w in rules[i][0].split())
        parts.append(f"(?P<r{i}>(?<!\\w){pat}(?!\\w))")
    if not parts:
        return None
    return re.compile("|".join(parts), re.IGNORECASE)


def convert(text: str, rx, rules: list) -> str:
    if rx is None or not text:
        return text or ""

    def sub(m: re.Match) -> str:
        i = int(m.lastgroup[1:])
        return _case(m.group(0), rules[i][1])
    return rx.sub(sub, text)[:2000]


class LazyTop(commands.Cog):
    """Temporary: change the text of webhook messages."""

    def __init__(self, bot):
        self.bot = bot
        self._hooks: dict[int, discord.Webhook] = {}     # base channel id -> Kon's webhook there
        self._own: set = set(bot.store.data.get("lazytop_hooks", []))   # ids of Kon's own webhooks (never touched)
        self._locks: dict[int, asyncio.Lock] = {}
        self._warned: set = set()
        self._rx: dict = {}                              # guild id -> (rules snapshot, compiled regex)
        self.session: Optional[aiohttp.ClientSession] = None

    async def cog_load(self):
        self.session = aiohttp.ClientSession()

    async def cog_unload(self):
        if self.session:
            await self.session.close()

    # ---------- storage ----------
    def enabled(self, gid: int) -> bool:
        return bool(self.bot.store.data.get("lazytop", {}).get(str(gid)))

    def _set(self, gid: int, on: bool):
        self.bot.store.data.setdefault("lazytop", {})[str(gid)] = on
        self.bot.store.save_soon()

    def rules(self, gid: int) -> list:
        """The saved rules of this server ([from, to] pairs). Never saved yet -> the default rule."""
        saved = self.bot.store.data.get("lazytop_rules", {}).get(str(gid))
        return [list(r) for r in (DEFAULT_RULES if saved is None else saved)]

    def _save_rules(self, gid: int, rules: list):
        self.bot.store.data.setdefault("lazytop_rules", {})[str(gid)] = rules
        self.bot.store.save_soon()

    def _compiled(self, gid: int):
        rules = self.rules(gid)
        snap = tuple(map(tuple, rules))
        hit = self._rx.get(gid)
        if hit and hit[0] == snap:
            return hit[1], rules
        rx = build_regex(rules)
        self._rx[gid] = (snap, rx)
        return rx, rules

    # ---------- Kon's own webhook (one per channel, reused) ----------
    async def _hook(self, base, fresh: bool = False) -> discord.Webhook:
        """Kon's webhook of this channel. Works for text, voice (the chat inside a voice channel), stage, forum and
        announcement channels: it talks to the API directly instead of relying on a channel-type specific method."""
        lock = self._locks.setdefault(base.id, asyncio.Lock())
        async with lock:
            if not fresh and base.id in self._hooks:
                return self._hooks[base.id]
            route = Route("GET", "/channels/{channel_id}/webhooks", channel_id=base.id)
            found = None
            for d in await self.bot.http.request(route):
                if (d.get("user") or {}).get("id") == str(self.bot.user.id) and d.get("name") == WEBHOOK_NAME and d.get("token"):
                    found = d
                    break
            if found is None:
                route = Route("POST", "/channels/{channel_id}/webhooks", channel_id=base.id)
                found = await self.bot.http.request(route, json={"name": WEBHOOK_NAME}, reason="$lazytop")
            wid = int(found["id"])
            if wid not in self._own:                         # remembered (also after a restart) so Kon never swaps its own posts
                self._own.add(wid)
                self.bot.store.data["lazytop_hooks"] = sorted(self._own)
                self.bot.store.save_soon()
            hook = discord.Webhook.partial(wid, found["token"], session=self.session)
            self._hooks[base.id] = hook
            return hook

    async def _copy_files(self, message: discord.Message) -> list:
        files = []
        for a in message.attachments[:MAX_FILES]:
            if a.size > MAX_FILE_BYTES:
                continue
            try:
                files.append(discord.File(io.BytesIO(await a.read()), filename=a.filename, spoiler=a.is_spoiler(),
                                          description=a.description))
            except discord.HTTPException:
                pass
        return files

    # ---------- the swap ----------
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.webhook_id is None or message.guild is None or not message.content:
            return
        if message.webhook_id in self._own:                  # never touch Kon's own posts
            return
        if not self.enabled(message.guild.id):
            return
        rx, rules = self._compiled(message.guild.id)
        if rx is None or not rx.search(message.content):
            return
        ch = message.channel
        base = ch.parent if isinstance(ch, discord.Thread) else ch      # voice / stage / text / forum all work
        if base is None or not hasattr(base, "permissions_for"):
            return
        perms = base.permissions_for(message.guild.me)
        if not (perms.manage_webhooks and perms.manage_messages):
            if message.guild.id not in self._warned:        # console only, once - never in the channel
                self._warned.add(message.guild.id)
                log.warning("lazytop: need Manage Webhooks + Manage Messages in %s (#%s)", message.guild.id, ch)
            return

        text = convert(message.content, rx, rules)
        if text == message.content:
            return
        name = (message.author.display_name or "Lazy")[:80]
        for bad in ("clyde", "discord"):                                   # words Discord refuses in webhook names
            name = re.sub(bad, "·", name, flags=re.IGNORECASE)
        avatar = message.author.display_avatar.url
        embeds = [e for e in message.embeds if e.type == "rich"][:10]
        try:                                                # hook first: never delete a message we can't repost
            hook = await self._hook(base)
        except Exception as e:
            log.warning("lazytop: can't get/create the webhook in %s: %r", ch, e)
            return
        files = await self._copy_files(message) if message.attachments else []
        kwargs = dict(content=text or None, username=name or "Lazy", avatar_url=avatar, embeds=embeds, files=files,
                      allowed_mentions=discord.AllowedMentions.none())
        if isinstance(ch, discord.Thread):
            kwargs["thread"] = ch
        # delete the original and post the new one at the same moment (fast + silent)
        results = await asyncio.gather(message.delete(), hook.send(**kwargs), return_exceptions=True)
        for r in results:
            if isinstance(r, discord.NotFound) and r is results[1]:      # webhook deleted -> make a new one, retry once
                self._hooks.pop(base.id, None)
                try:
                    for f in files:
                        f.reset()
                    await (await self._hook(base, fresh=True)).send(**kwargs)
                except Exception as e:
                    log.warning("lazytop: could not repost in %s: %r", ch, e)
            elif isinstance(r, Exception) and not isinstance(r, discord.NotFound):
                log.warning("lazytop: %r in %s", r, ch)

    # ---------- commands ----------
    def _embed(self, gid: int) -> discord.Embed:
        rules = self.rules(gid)
        lines = [f"**{i}.** `{a.replace('`', chr(39))}` → `{b.replace('`', chr(39))}`" for i, (a, b) in enumerate(rules, 1)]
        e = discord.Embed(title="Lazy top rules", color=BRAND, description="\n".join(lines) or "*no rules yet*")
        e.set_footer(text=f"{'ON' if self.enabled(gid) else 'OFF'} · {len(rules)}/{MAX_RULES} rules · "
                          f"$lazytop add <from> | <to> · $lazytop remove <number>")
        return e

    @commands.group(name="lazytop", invoke_without_command=True, extras={"temporary": True})
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def lazytop(self, ctx: commands.Context):
        """$lazytop - TEMPORARY: turn ON the webhook text swap and show the rules."""
        was = self.enabled(ctx.guild.id)
        self._set(ctx.guild.id, True)
        text = "Lazy top is **ON**." + (" (it was already on)" if was else "")
        p = ctx.channel.permissions_for(ctx.guild.me)
        if not (p.manage_webhooks and p.manage_messages):
            text += "\n⚠️ I need **Manage Webhooks** and **Manage Messages** here, otherwise I can't swap anything."
        await ctx.reply(ok(text), embed=self._embed(ctx.guild.id), mention_author=False)

    @lazytop.command(name="add")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def lazytop_add(self, ctx: commands.Context, *, rule: str):
        """$lazytop add <from> | <to> - webhook text <from> becomes <to>."""
        for sep in SEPARATORS:
            if sep in rule:
                src, _, dst = rule.partition(sep)
                break
        else:
            return await ctx.reply(err(f"Write it like `{ctx.prefix}lazytop add kool anshu | noob anshu`."), mention_author=False)
        src, dst = " ".join(src.split()), dst.strip()
        if not src or not dst:
            return await ctx.reply(err("Both sides need some text: `<from> | <to>`."), mention_author=False)
        if len(src) > MAX_FROM or len(dst) > MAX_TO:
            return await ctx.reply(err(f"Too long (from: max {MAX_FROM}, to: max {MAX_TO} characters)."), mention_author=False)
        if build_regex([[src, dst]]).search(dst):
            return await ctx.reply(err("The new text can't contain the old text (it would swap forever)."), mention_author=False)
        rules = self.rules(ctx.guild.id)
        if any(r[0].lower() == src.lower() for r in rules):
            return await ctx.reply(err(f"There is already a rule for `{src}`. Remove it first: `{ctx.prefix}lazytop remove {src}`."),
                                   mention_author=False)
        if len(rules) >= MAX_RULES:
            return await ctx.reply(err(f"Max {MAX_RULES} rules."), mention_author=False)
        rules.append([src, dst])
        self._save_rules(ctx.guild.id, rules)
        await ctx.reply(ok(f"Added: `{src}` → `{dst}`" + ("" if self.enabled(ctx.guild.id) else f"\n(Lazy top is OFF - `{ctx.prefix}lazytop` turns it on.)")),
                        embed=self._embed(ctx.guild.id), mention_author=False)

    @lazytop.command(name="remove", aliases=["delete", "del"])
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def lazytop_remove(self, ctx: commands.Context, *, which: str):
        """$lazytop remove <number or from-text> - delete one rule."""
        rules = self.rules(ctx.guild.id)
        which = " ".join(which.split())
        idx = None
        if which.isdigit() and 1 <= int(which) <= len(rules):
            idx = int(which) - 1
        else:
            idx = next((i for i, r in enumerate(rules) if r[0].lower() == which.lower()), None)
        if idx is None:
            return await ctx.reply(err("No such rule. See `%slazytop list`." % ctx.prefix), mention_author=False)
        gone = rules.pop(idx)
        self._save_rules(ctx.guild.id, rules)
        await ctx.reply(ok(f"Removed: `{gone[0]}` → `{gone[1]}`"), embed=self._embed(ctx.guild.id), mention_author=False)

    @lazytop.command(name="list", aliases=["rules"])
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def lazytop_list(self, ctx: commands.Context):
        """$lazytop list - show the rules."""
        await ctx.reply(embed=self._embed(ctx.guild.id), mention_author=False)

    @lazytop.command(name="clear")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def lazytop_clear(self, ctx: commands.Context):
        """$lazytop clear - delete every rule."""
        self._save_rules(ctx.guild.id, [])
        await ctx.reply(ok("All rules removed. Add one with `%slazytop add <from> | <to>`." % ctx.prefix), mention_author=False)

    @commands.command(name="lazydie", extras={"temporary": True})
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def lazydie(self, ctx: commands.Context):
        """$lazydie - TEMPORARY: turn OFF."""
        if not self.enabled(ctx.guild.id):
            return await ctx.reply(ok("Lazy top is already **OFF**."), mention_author=False)
        self._set(ctx.guild.id, False)
        await ctx.reply(ok("Lazy top is **OFF**."), mention_author=False)


async def setup(bot):
    await bot.add_cog(LazyTop(bot))
