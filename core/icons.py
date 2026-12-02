"""Kon icons = custom emojis that live in YOUR servers (Lazy, LastRokuhira Personal, Lastrokuhira's).

Nothing is uploaded or read from disk any more: every icon is just a name -> emoji ID below.  The bot must be in the
server that owns the emoji (it is).  If an emoji can't be reached (deleted / bot not in that server) the unicode
stand-in from FALLBACK / EXTRA is used instead, so a button or select can never fail with "Invalid emoji".

To change an icon: edit its ID in ICON_IDS (or add a name).  Use `$ei` to see the IDs.
Set the env var SERVER_EMOJIS=0 to switch off the USE_SERVER swaps (the plain ICON_IDS come back everywhere).
"""
import logging
import os
import re

import discord

log = logging.getLogger("kon.icons")

FALLBACK = {
    "lock": "🔒", "unlock": "🔓", "hide": "🙈", "show": "👁️", "logout": "🚪", "ban": "🚫",
    "user_add": "➕", "users": "👥", "signal": "📶", "edit": "✏️", "volume": "🔊", "crown": "👑",
    "check": "✅", "cross": "❌", "hourglass": "⏳", "clock": "⏱️", "info": "ℹ️", "mute": "🔇",
    "swap": "🔁", "left": "◀️", "right": "▶️", "speaker": "🔊", "settings": "⚙️",
    "warning": "⚠️", "tools": "🛠️", "bolt": "⚡", "refresh": "🔄", "shield_check": "🛡️",
    "user_minus": "➖", "leaf": "🍃", "member": "👤", "headset": "🎧", "help": "❓",
    "check_outline": "✅", "cross_filled": "❌", "home": "🏠", "menu": "📋", "sparkles": "✨",
    "stopwatch": "⏱️", "plus": "➕", "minus": "➖", "trophy": "🏆", "coins": "🪙", "wallet": "💰", "gift_box": "📦",
    "heart": "💛", "message": "💬", "mic": "🎙️",
    "play": "▶️", "terminal": "💻", "star_fill": "⭐", "gift": "🎁", "link": "🔗",
    "image": "🖼️", "palette": "🎨", "upload": "📤", "tag": "🏷️", "diamond": "💠",     # self-role editor
    "heart_broken": "🖤", "skull": "💀", "stop": "🛑", "repeat": "🔁",
    "fire": "🔥", "gamepad": "🎮", "target": "🎯", "folder": "📁", "user_star": "🌟", "grid": "🔲",   # aura / games / info
    "rock": "🪨", "paper": "📄", "scissors": "✂️", "tap": "👆", "team_red": "🔴", "team_blue": "🔵",     # Handfight / TimeTap
    "light_red": "🔴", "light_green": "🟢", "shield_star": "🛡️", "swap_small": "⚔️", "thumbs_up": "👍",
    "ticket": "🎫", "user_plus_arrow": "🙋", "messages": "📜", "mail": "📥",     # tickets (claim / logs / opened log)
    "bell_ring": "🔔",                                                          # AFK mentions
    "prev": "◀️", "next": "▶️", "rewind": "⏪", "fast_forward": "⏩",             # page buttons ($links)
}

EXTRA = {                        # emojis that only exist in the servers: unicode stand-in when they can't be used
    "ghost": "\U0001F47B", "exclaim": "\u2757", "gem": "\U0001F48E", "hearts": "\U0001F49E", "infinity": "\u267E\ufe0f",
    "moon": "\U0001F319", "music": "\U0001F3B5", "plane": "\u2708\ufe0f", "stars": "\u2728", "sun": "\u2600\ufe0f",
    "wavy_line_2": "\u3030\ufe0f", "wavy_line_sample": "\u3030\ufe0f", "setting": "\u2699\ufe0f",
}

# ---------------------------------------------------------------------------------------------------------------
# THE ICON SET  (name in the server -> emoji id; all animated). 
# ---------------------------------------------------------------------------------------------------------------
ICON_IDS = {
    # Lazy
    "ban": 1576382519006470344, "bell_ring": 1576382521904464084, "bolt": 1576382524895273124,
    "check": 1576382528078610454, "check_outline": 1576382531505233956, "clock": 1576382535565574154,
    "coins": 1576382538555982025, "cross": 1576382542662205470, "cross_filled": 1576382545786962120,
    "crown": 1576382548773314720, "diamond": 1576382552506106038, "edit": 1576382555761016994,
    "fast_forward": 1576382558789439492, "fire": 1576382561892958380, "folder": 1576382564946415768,
    "gamepad": 1576382568574619728, "gift": 1576382571757965403, "gift_box": 1576382574757023804,
    "grid": 1576382578032779444, "headset": 1576382580981366989, "heart": 1576382587079889039,
    "heart_broken": 1576382590238204107, "help": 1576382593375535104, "hide": 1576382597267722270,
    "home": 1576382600165990481, "hourglass": 1576382605253808239, "image": 1576382608118386711,
    "leaf": 1576382611574497460,
    # LastRokuhira Personal
    "info": 1576383675203846225, "left": 1576383678349578270, "light_green": 1576383681713537125,
    "light_red": 1576383684926509367, "link": 1576383687933558784, "lock": 1576383690810986536,
    "logout": 1576383693788938442, "mail": 1576383697769336944, "member": 1576383701451935805,
    "menu": 1576383704702517389, "message": 1576383707689001061, "messages": 1576383711039987732,
    "mic": 1576383716312219648, "minus": 1576383722536837322, "mute": 1576383725434839110,
    "next": 1576383728995803178, "palette": 1576383732129210630, "paper": 1576383735056826570,
    "play": 1576383750189748297, "plus": 1576383753389867048, "prev": 1576383756237803572,
    "refresh": 1576383759656288286, "repeat": 1576383762688639059, "rewind": 1576383768481239093,
    "right": 1576383771677167777, "rock": 1576383774571368630, "scissors": 1576383777842790522,
    "settings": 1576383781286453388, "shield_check": 1576383784377385000, "shield_star": 1576383787359797382,
    "show": 1576383790379434014, "signal": 1576383794955419769, "skull": 1576383797942034512,
    "sparkles": 1576383800982642869, "speaker": 1576383803889418250, "star_fill": 1576383807005794484,
    "stop": 1576383810067763212, "stopwatch": 1576383813091594481, "swap": 1576383816245846158,
    "swap_small": 1576383821580992653, "tag": 1576383824441512116, "tap": 1576383827285119016,
    "target": 1576383830091239554, "team_blue": 1576383833698209902, "terminal": 1576383840497442867,
    "thumbs_up": 1576383843424800789, "ticket": 1576383848025948244, "tools": 1576383851188584479,
    "trophy": 1576383854460018838,
    # Lastrokuhira's
    "team_red": 1576384513280573621, "unlock": 1576384516619116856, "upload": 1576384520020558024,
    "user_add": 1576384523510350105, "user_minus": 1576384526945362121, "user_plus_arrow": 1576384668020772965,
    "user_star": 1576384529826840700, "users": 1576384534541242480, "volume": 1576384538278502430,
    "wallet": 1576384541168373921, "warning": 1576384544364306432,
}

# emojis that have no Kon-icon twin (and the older Lazy emojis that USE_SERVER swaps in below)
SERVER = {
    "check": 1576358884635840623, "cross": 1576358904236089445, "crown": 1576358893406126103,
    "exclaim": 1576352669012987985, "gem": 1576352666106200095, "ghost": 1576352662956548196,
    "gift": 1576359306956243149, "hearts": 1576352656295854264, "infinity": 1576352653074628758,
    "info": 1576358887446028479, "messages": 1576358897264885823, "moon": 1576352650096672808,
    "music": 1576351488849092801, "plane": 1576351485317480650, "refresh": 1576358907343806626,
    "setting": 1576358890550075452, "stars": 1576352647198412850, "sun": 1576351479273488556,
    "volume": 1576358880546652170,
    "left": 1576367238812794951, "right": 1576367369167839382, "wavy_line_2": 1576367241837019356,
    "wavy_line_sample": 1576384546960576685,
}

SERVER_ON = os.getenv("SERVER_EMOJIS", "1") != "0"

USE_SERVER = {                   # Kon icon name -> server emoji that replaces it everywhere
    "check": "check", "check_outline": "check",
    "cross": "cross", "cross_filled": "cross",
    "crown": "crown",
    "warning": "exclaim",
    "diamond": "gem",
    "hide": "ghost",
    "gift": "gift",
    "heart": "hearts",
    "info": "info",
    "messages": "messages",
    "refresh": "refresh",
    "settings": "setting",
    "sparkles": "stars",
    "volume": "volume", "speaker": "volume",
    "upload": "plane",           # "Post panel" / "Send panel" buttons
    "left": "left", "prev": "left", "right": "right", "next": "right",     # Previous / Next buttons everywhere
    "mic": "music",              # VC progress / voice
    "repeat": "infinity",        # "Play Again"
    "bell_ring": "messages",     # AFK mentions
}


def emoji_id(name: str):
    """Emoji id behind an icon name (None = no custom emoji for it)."""
    if SERVER_ON:
        key = USE_SERVER.get(name)
        if key in SERVER:
            return SERVER[key]
    return ICON_IDS.get(name) or SERVER.get(name)


class Icons:
    def __init__(self):
        self.bot = None
        self._warned: set = set()
        self.refreshed = False
        names = set(ICON_IDS) | set(SERVER) | set(FALLBACK) | set(EXTRA)
        self.map: dict[str, discord.PartialEmoji] = {          # icon name -> emoji (used by $ae-style lookups / $ei)
            n: discord.PartialEmoji(name=n, id=emoji_id(n), animated=True) for n in sorted(names) if emoji_id(n)}

    async def load(self, bot: discord.Client):
        self.bot = bot
        log.info("icons ready: %d custom emojis from the servers (nothing to upload)", len(self.map))

    def _usable(self, name: str):
        """Custom emoji for this icon, or None when it can't be used right now (then the unicode stand-in shows)."""
        eid = emoji_id(name)
        if eid is None:
            return None
        bot = self.bot
        if bot is not None and bot.is_ready() and bot.emojis:
            em = bot.get_emoji(eid)
            if em is None or not getattr(em, "available", True):
                if eid not in self._warned:
                    self._warned.add(eid)
                    log.warning("icon %r (emoji %s) is not reachable - using the unicode stand-in", name, eid)
                return None
            return em                                     # real object: right name + right animated flag
        return discord.PartialEmoji(name=name, id=eid, animated=True)

    def s(self, name: str) -> str:
        """icon as text (for embeds / messages)"""
        em = self._usable(name)
        return str(em) if em is not None else FALLBACK.get(name) or EXTRA.get(name, "\u25AB\ufe0f")

    _CUSTOM = re.compile(r"<(a?):([A-Za-z0-9_~]{2,32}):(\d{15,25})>")
    _LEGACY = re.compile(r"^kon_(.+?)_[0-9a-f]{6}$")

    def heal(self, text):
        """Fix saved text (ticket welcome, panel...) that holds custom emojis the bot can't use any more.

        Old configs keep strings like <:kon_headset_1cf1da:1573...> of emojis that were deleted / re-uploaded, so Discord
        shows the bare text ':kon_headset_1cf1da:'.  Every custom emoji in `text` that the bot can't reach is swapped for the
        matching Kon icon (legacy name kon_<icon>_<hash>) or its unicode stand-in; emojis that work stay untouched."""
        if not text or "<" not in text:
            return text
        bot = self.bot

        def swap(m):
            animated, name, eid = m.group(1), m.group(2), int(m.group(3))
            if bot is not None and bot.is_ready() and bot.emojis:
                em = bot.get_emoji(eid)
                if em is not None and getattr(em, "available", True):
                    return m.group(0)                                   # reachable -> keep it
            else:
                return m.group(0)                                       # can't tell yet -> leave as it is
            lg = self._LEGACY.match(name)
            key = lg.group(1) if lg else name
            if key in FALLBACK or key in EXTRA or key in ICON_IDS or key in SERVER:
                return self.s(key)
            return ""                                                   # unknown dead emoji: show nothing, not ':name:'
        return self._CUSTOM.sub(swap, text)

    def e(self, name: str):
        """icon for buttons / selects"""
        em = self._usable(name)
        return em if em is not None else FALLBACK.get(name) or EXTRA.get(name)


I = Icons()


def ok(text: str) -> str:
    return f"{I.s('check')} {text}"


def err(text: str) -> str:
    return f"{I.s('cross')} {text}"
