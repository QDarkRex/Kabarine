"""On-demand: auto-download any TikTok link pasted in a channel the bot can see."""
import os

import discord
from discord.ext import commands

from src import tiktok
from src.discord_post import handle_url
from src.discord_utils import suppress_link_embeds
from src.log import get_logger

log = get_logger(__name__)


def failure_text(error):
    """One-line reply for a pasted TikTok link that couldn't be downloaded."""
    if "comfortable for some audiences" in str(error) or "Log in for access" in str(error):
        return ("Sorry — TikTok only shows this post to logged-in users (age-restricted), "
                "so the bot can't download it.")
    return "Sorry — I couldn't download that TikTok link. It may be private or deleted; try again later."


async def _say_failed(message, error):
    try:
        await message.reply(failure_text(error), mention_author=False)
    except discord.HTTPException:
        pass


class OnDemand(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def _workdir(self):
        return os.path.join(os.getenv("DATA_PATH", "./data"), "downloads")

    @commands.Cog.listener()
    async def on_message(self, message):
        if message.author.bot or not message.guild:
            return
        if not self.bot.cfg.get("auto_detect_links", True):
            return
        # Live rooms / profile links are skipped: a live never ends, so downloading
        # one would peg the bot on "typing..." forever and fill the disk.
        links = [u for u in tiktok.find_links(message.content)
                 if tiktok.is_downloadable_url(u)]
        if not links:
            return
        for url in links[:3]:  # cap per message
            try:
                async with message.channel.typing():
                    await handle_url(message.channel, url, self.bot.cfg, self.bot.paste_cookies,
                                     self._workdir(), self.bot.proxy)
            except tiktok.LiveContentError as e:
                log.info("skipped %s (%s)", url, e)
            except Exception as e:
                log.exception("auto-download failed for %s", url)
                await _say_failed(message, e)
        # Strip Discord's redundant link-preview embed now that we've reposted it.
        await suppress_link_embeds(message, self.bot.cfg)


async def setup(bot):
    await bot.add_cog(OnDemand(bot))
