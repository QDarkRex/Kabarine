"""The `/yt get` command for one publicly available YouTube Short."""
import os
import shutil

import discord
from discord import app_commands
from discord.ext import commands

from src import youtube
from src.discord_post import send_video
from src.log import get_logger

log = get_logger(__name__)


class YouTube(commands.Cog):
    yt = app_commands.Group(name="yt", description="Download a YouTube Short", guild_only=True)

    def __init__(self, bot):
        self.bot = bot

    def _workdir(self):
        return os.path.join(os.getenv("DATA_PATH", "./data"), "downloads")

    @yt.command(name="get", description="Download one public YouTube Short")
    @app_commands.describe(url="A https://www.youtube.com/shorts/<video-id> link")
    async def get(self, interaction: discord.Interaction, url: str):
        try:
            canonical = youtube.canonical_url(url)
        except youtube.InvalidShortURL:
            await interaction.response.send_message(
                "I can only download one `https://www.youtube.com/shorts/<video-id>` link.",
                ephemeral=True)
            return

        await interaction.response.defer(thinking=True, ephemeral=True)
        result = None
        try:
            cfg = self.bot.cfg
            result = await youtube.download(
                canonical, self._workdir(), float(cfg.get("download_timeout", 180)),
                int(cfg.get("max_download_mb", 300)))
            await send_video(interaction.channel, result["path"], "", canonical, cfg)
            try:
                await interaction.delete_original_response()
            except discord.HTTPException:
                pass
        except (youtube.DownloadTimedOut, youtube.DownloadLimitExceeded):
            await interaction.followup.send(
                "❌ The Short download reached its time or size limit.", ephemeral=True)
        except Exception as e:
            log.warning("/yt get failed for %s (%s)", canonical.rsplit("/", 1)[-1],
                        type(e).__name__)
            await interaction.followup.send(
                "❌ Couldn't download that Short. It may be unavailable, restricted, or not a finished public Short.",
                ephemeral=True)
        finally:
            if result:
                shutil.rmtree(result["dir"], ignore_errors=True)


async def setup(bot):
    await bot.add_cog(YouTube(bot))
