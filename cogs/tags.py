"""Tags - saved message snippets (like the Tickets bot's /tag). Every server has its own tags.
(The bot owner's `$tempcmd` menu - overview + "Remove section" - is in cogs/tempcmd.py.)

$tag <id>              show a tag to everybody (members can use this)         slash: /tag show <id>
$tag create <id>       open the SETUP PANEL for a tag (new or existing)       slash: /tag create <id>
$tag edit <id>         same panel for an existing tag                          (also: $tag delete <id>, $tag list)
        -> create / edit / delete: bot owner, $konextra owner or server Administrator only

Tags live in data/tags.json  {"tags": {guild_id: {id: {"title","text","color","image","created"}}}}  - inside data/, so they are part of
every backup (kon_data.zip) and `$backupload` merges them back (cogs/backup.py -> merge_tags).
(The owner's `$tempcmd` "Remove section" button never touches tags: it only removes `$tempcmd` itself.)
"""
import json
import logging
import os
import re
import time
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands

from cogs.roletransfer import kon_admin
from core import checks
from core.config import BLURPLE, BRAND, DATA_DIR, PREFIX
from core.errors import VCError
from core.icons import I, err, ok
from core.ui import OwnedView

log = logging.getLogger("kon.tempcmd")

TAGS_FILE = DATA_DIR / "tags.json"
OLD_KEY = "tags"                                     # the first version kept tags in the database (settings key "tags")
MAX_TAGS = 100
RESERVED = {"create", "new", "add", "setup", "edit", "delete", "remove", "del", "list", "show"}
NO_PING = discord.AllowedMentions.none()


def load_tags() -> dict:
    try:
        with open(TAGS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            if not isinstance(data.get("tags"), dict):
                data["tags"] = {}
            return data
    except (OSError, ValueError):
        pass
    return {"tags": {}}


def save_tags(data: dict):
    tmp = TAGS_FILE.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, TAGS_FILE)


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9_-]+", "-", (text or "").lower()).strip("-")[:32]


def snippet_embed(t: dict, preview: bool = False) -> discord.Embed:
    desc = t.get("text") or (f"*Press **Message** to write the tag.*" if preview else None)
    e = discord.Embed(title=t.get("title") or None, description=desc, color=t.get("color", BRAND))
    if t.get("image"):
        e.set_image(url=t["image"])
    return e


def short(t: dict, n: int = 90) -> str:
    s = (t.get("title") or t.get("text") or "").replace("\n", " ").strip()
    return s if len(s) <= n else s[:n - 1] + "…"


async def can_manage(bot, member) -> bool:
    gid = member.guild.id if getattr(member, "guild", None) else None
    if await bot.is_owner_in(member, gid):
        return True
    return bool(getattr(getattr(member, "guild_permissions", None), "administrator", False))


class Tags(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.data = load_tags()
        self.migrate_from_db()

    def migrate_from_db(self):
        """Tags made with the first version (stored in kon.db) move into data/tags.json once."""
        try:
            rows = self.bot.db.conn.execute("SELECT guild_id, value FROM settings WHERE key=?", (OLD_KEY,)).fetchall()
        except Exception:
            return
        if not rows:
            return
        for gid, val in rows:
            try:
                items = json.loads(val).get("items", {})
            except ValueError:
                continue
            if items:
                self.data["tags"].setdefault(str(gid), {}).update({k: v for k, v in items.items() if k not in self.data["tags"].get(str(gid), {})})
        save_tags(self.data)
        with self.bot.db.conn:
            self.bot.db.conn.execute("DELETE FROM settings WHERE key=?", (OLD_KEY,))
        log.info("tags moved from the database to data/tags.json")

    # ---------- storage (per server) ----------
    def items(self, gid: int) -> dict:
        return self.data["tags"].setdefault(str(gid), {})

    def save_items(self, gid: int, items: dict):
        if items:
            self.data["tags"][str(gid)] = items
        else:
            self.data["tags"].pop(str(gid), None)
        save_tags(self.data)

    def overview(self) -> list:
        """[(guild_id, tag count)] for every server that has tags."""
        out = [(int(g), len(v)) for g, v in self.data["tags"].items() if isinstance(v, dict) and v and str(g).isdigit()]
        return sorted(out, key=lambda x: -x[1])

    # ---------- autocomplete ----------
    async def tag_autocomplete(self, interaction: discord.Interaction, current: str):
        if interaction.guild_id is None:
            return []
        cur = current.lower().strip()
        out = []
        for k, t in sorted(self.items(interaction.guild_id).items()):
            if cur in k or cur in (t.get("title") or "").lower():
                out.append(app_commands.Choice(name=f"{k} · {short(t, 60)}"[:100], value=k))
            if len(out) >= 25:
                break
        return out

    def lookup(self, ctx: commands.Context, raw: str) -> tuple:
        key = slug(raw)
        t = self.items(ctx.guild.id).get(key)
        return key, t

    # ---------- $tag <id> (everyone) ----------
    @commands.hybrid_group(name="tag", fallback="show", description="Show a saved tag")
    @app_commands.describe(id="Tag id")
    @app_commands.autocomplete(id=tag_autocomplete)
    @commands.guild_only()
    async def tag(self, ctx: commands.Context, id: Optional[str] = None):
        """$tag <id> - show a saved tag."""
        if not id:
            return await ctx.invoke(self.tag_list)
        key, t = self.lookup(ctx, id)
        if not t:
            raise VCError(f"There's no tag called `{key or id}` here. See `{PREFIX}tag list`.")
        await ctx.send(embed=snippet_embed(t))

    @tag.command(name="list", description="List the tags of this server")
    @commands.guild_only()
    async def tag_list(self, ctx: commands.Context):
        """$tag list - the tags of this server."""
        items = self.items(ctx.guild.id)
        if not items:
            hint = f" Create one with `{PREFIX}tag create <id>`." if await can_manage(self.bot, ctx.author) else ""
            return await ctx.send(f"{I.s('tag')} No tags in this server yet.{hint}")
        lines = [f"{I.s('tag')} `{k}`" + (f" — {short(t, 60)}" if short(t, 60) else "") for k, t in sorted(items.items())]
        e = discord.Embed(title=f"{I.s('tag')} Tags · {ctx.guild.name}", color=BLURPLE, description="\n".join(lines)[:4000])
        e.set_footer(text=f"{PREFIX}tag <id> to show one · {len(items)} tag{'s' if len(items) != 1 else ''}")
        await ctx.send(embed=e, allowed_mentions=NO_PING)

    # ---------- $tag create / edit / delete (owner / Administrator) ----------
    async def open_editor(self, ctx: commands.Context, raw: str, must_exist: bool):
        key = slug(raw)
        if not key:
            raise VCError("The id needs letters or numbers.")
        if key in RESERVED:
            raise VCError(f"`{key}` is a reserved word. Pick another id.")
        items = self.items(ctx.guild.id)
        exists = key in items
        if must_exist and not exists:
            raise VCError(f"There's no tag called `{key}`. Make it with `{PREFIX}tag create {key}`.")
        if not exists and len(items) >= MAX_TAGS:
            raise VCError(f"This server already has {MAX_TAGS} tags.")
        view = EditorView(self, ctx, key, dict(items.get(key, {})), exists)
        view.message = await ctx.send(content=view.header(), embed=view.preview(), view=view, allowed_mentions=NO_PING)

    @tag.command(name="create", aliases=["new", "add", "setup"], description="Open the setup panel for a tag")
    @app_commands.describe(id="Tag id (the word members type after /tag)")
    @app_commands.autocomplete(id=tag_autocomplete)
    @kon_admin()
    @commands.guild_only()
    async def tag_create(self, ctx: commands.Context, id: str):
        """$tag create <id> - open the setup panel (new or existing tag)."""
        await self.open_editor(ctx, id, False)

    @tag.command(name="edit", description="Edit an existing tag in the setup panel")
    @app_commands.describe(id="Tag id")
    @app_commands.autocomplete(id=tag_autocomplete)
    @kon_admin()
    @commands.guild_only()
    async def tag_edit(self, ctx: commands.Context, id: str):
        """$tag edit <id> - open the setup panel for an existing tag."""
        await self.open_editor(ctx, id, True)

    @tag.command(name="delete", aliases=["remove", "del"], description="Delete a tag")
    @app_commands.describe(id="Tag id")
    @app_commands.autocomplete(id=tag_autocomplete)
    @kon_admin()
    @commands.guild_only()
    async def tag_delete(self, ctx: commands.Context, id: str):
        """$tag delete <id> - delete a tag."""
        key = slug(id)
        items = self.items(ctx.guild.id)
        if key not in items:
            raise VCError(f"There's no tag called `{key or id}`.")
        del items[key]
        self.save_items(ctx.guild.id, items)
        await ctx.send(ok(f"Tag `{key}` deleted."))


# ====================================================================== setup panel
class ContentModal(discord.ui.Modal):
    def __init__(self, panel: "EditorView"):
        super().__init__(title="Tag message", timeout=600)
        self.panel = panel
        d = panel.draft
        self.title_in = discord.ui.TextInput(label="Title (optional)", required=False, max_length=256, default=d.get("title") or None)
        self.text_in = discord.ui.TextInput(label="Message", style=discord.TextStyle.paragraph, max_length=4000,
                                            default=d.get("text") or None)
        self.add_item(self.title_in)
        self.add_item(self.text_in)

    async def on_submit(self, interaction: discord.Interaction):
        d = self.panel.draft
        d["text"] = self.text_in.value.strip()
        if self.title_in.value.strip():
            d["title"] = self.title_in.value.strip()
        else:
            d.pop("title", None)
        await self.panel.refresh(interaction)


class StyleModal(discord.ui.Modal):
    def __init__(self, panel: "EditorView"):
        super().__init__(title="Tag style", timeout=600)
        self.panel = panel
        d = panel.draft
        self.color_in = discord.ui.TextInput(label="Color hex (optional, e.g. FFE000)", required=False, max_length=7,
                                             default=f"{d['color']:06X}" if "color" in d else None)
        self.image_in = discord.ui.TextInput(label="Image link (optional, https://...)", required=False, max_length=500,
                                             default=d.get("image") or None)
        self.add_item(self.color_in)
        self.add_item(self.image_in)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            c = self.color_in.value.strip().lstrip("#")
            color = None
            if c:
                try:
                    color = int(c, 16)
                except ValueError:
                    raise VCError("The color must be a hex code like `FFE000`.")
                if not 0 <= color <= 0xFFFFFF:
                    raise VCError("The color must be a hex code like `FFE000`.")
            img = self.image_in.value.strip()
            if img and not img.startswith(("http://", "https://")):
                raise VCError("The image link must start with `https://`.")
        except VCError as e:
            return await interaction.response.send_message(err(str(e)), ephemeral=True)
        d = self.panel.draft
        if color is None:
            d.pop("color", None)
        else:
            d["color"] = color
        if img:
            d["image"] = img
        else:
            d.pop("image", None)
        await self.panel.refresh(interaction)


class EditorView(OwnedView):
    """The setup panel: live preview + Message / Style / Save / Delete / Cancel."""

    def __init__(self, cog: Tags, ctx: commands.Context, key: str, draft: dict, exists: bool):
        super().__init__(ctx.author.id, timeout=900)
        self.cog, self.gid, self.key, self.draft, self.exists = cog, ctx.guild.id, key, draft, exists
        self.sync()

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if not await super().interaction_check(interaction):
            return False
        if not await can_manage(self.cog.bot, interaction.user):
            await interaction.response.send_message(err("You can't manage tags."), ephemeral=True)
            return False
        return True

    def header(self) -> str:
        return (f"{I.s('tag')} **Tag setup** · `{self.key}` {'(editing)' if self.exists else '(new)'}\n"
                f"-# Preview below · members use `{PREFIX}tag {self.key}` · press **Save** when it looks right")

    def preview(self) -> discord.Embed:
        return snippet_embed(self.draft, preview=True)

    def sync(self):
        self.save_btn.disabled = not self.draft.get("text")
        self.delete_btn.disabled = not self.exists

    async def refresh(self, interaction: discord.Interaction):
        self.sync()
        await interaction.response.edit_message(content=self.header(), embed=self.preview(), view=self)

    async def finish(self, interaction: discord.Interaction, text: str):
        self.stop()
        await interaction.response.edit_message(content=text, embed=None, view=None)

    @discord.ui.button(label="Message", emoji=None, style=discord.ButtonStyle.primary, row=0)
    async def message_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(ContentModal(self))

    @discord.ui.button(label="Style", style=discord.ButtonStyle.secondary, row=0)
    async def style_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(StyleModal(self))

    @discord.ui.button(label="Save", style=discord.ButtonStyle.success, row=1)
    async def save_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        items = self.cog.items(self.gid)
        if self.key not in items and len(items) >= MAX_TAGS:
            return await interaction.response.send_message(err(f"This server already has {MAX_TAGS} tags."), ephemeral=True)
        t = {k: v for k, v in self.draft.items() if k in ("title", "text", "color", "image")}
        t["created"] = items.get(self.key, {}).get("created", int(time.time()))
        items[self.key] = t
        self.cog.save_items(self.gid, items)
        await self.finish(interaction, ok(f"Tag `{self.key}` saved. Members show it with `{PREFIX}tag {self.key}` or `/tag show {self.key}`."))

    @discord.ui.button(label="Delete", style=discord.ButtonStyle.danger, row=1)
    async def delete_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        items = self.cog.items(self.gid)
        items.pop(self.key, None)
        self.cog.save_items(self.gid, items)
        await self.finish(interaction, ok(f"Tag `{self.key}` deleted."))

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary, row=1)
    async def cancel_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.finish(interaction, f"{I.s('cross')} Cancelled. Nothing was saved.")




async def setup(bot):
    await bot.add_cog(Tags(bot))
