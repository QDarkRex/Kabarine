import asyncio
import os
import sys

import discord
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cogs.youtube import YouTube, setup  # noqa: E402
from src import youtube  # noqa: E402


class Response:
    def __init__(self): self.deferred = False; self.messages = []
    async def defer(self, **kwargs): self.deferred = True; self.defer_kwargs = kwargs
    async def send_message(self, content, **kwargs): self.messages.append((content, kwargs))


class Followup:
    def __init__(self): self.messages = []
    async def send(self, content, **kwargs): self.messages.append((content, kwargs))


class Channel:
    def __init__(self): self.sent = []
    async def send(self, **kwargs): self.sent.append(kwargs)


class Interaction:
    guild = object()
    def __init__(self):
        self.response = Response(); self.followup = Followup(); self.channel = Channel()
        self.deleted = False
    async def delete_original_response(self): self.deleted = True


def test_yt_get_posts_video_and_canonical_source(tmp_path, monkeypatch):
    info_dir = tmp_path / "request"; info_dir.mkdir()
    path = info_dir / "short.mp4"; path.write_bytes(b"video")
    async def download(*a, **k): return {
        "dir": str(info_dir), "path": str(path)}
    monkeypatch.setattr(youtube, "download", download)
    posted = []
    async def send_video(channel, file_path, content, source, cfg):
        posted.append((channel, file_path, content, source, cfg)); return True
    monkeypatch.setattr("cogs.youtube.send_video", send_video)
    interaction = Interaction(); cog = YouTube(type("Bot", (), {"cfg": {}})())
    asyncio.run(cog.get.callback(cog, interaction, "https://youtube.com/shorts/abcdefghijk?si=abc"))
    assert interaction.response.deferred
    assert interaction.response.defer_kwargs == {"thinking": True, "ephemeral": True}
    assert posted[0][2] == ""
    assert posted[0][0] is interaction.channel
    assert posted[0][3] == "https://www.youtube.com/shorts/abcdefghijk"
    assert interaction.deleted
    assert not info_dir.exists()


def test_yt_get_upload_fallback_is_left_in_channel(tmp_path, monkeypatch):
    info_dir = tmp_path / "request"; info_dir.mkdir()
    path = info_dir / "short.mp4"; path.write_bytes(b"video")
    async def download(*a, **k): return {
        "dir": str(info_dir), "path": str(path)}
    monkeypatch.setattr(youtube, "download", download)
    async def fallback(channel, file_path, content, source, cfg):
        await channel.send(content=source)
        return False
    monkeypatch.setattr("cogs.youtube.send_video", fallback)
    interaction = Interaction(); cog = YouTube(type("Bot", (), {"cfg": {}})())
    asyncio.run(cog.get.callback(cog, interaction, "https://youtube.com/shorts/abcdefghijk"))
    assert interaction.deleted
    assert not interaction.followup.messages
    assert interaction.channel.sent[0]["content"] == "https://www.youtube.com/shorts/abcdefghijk"
    assert not info_dir.exists()


def test_yt_get_failure_is_ephemeral_and_tempdir_removed(tmp_path, monkeypatch):
    info_dir = tmp_path / "request"; info_dir.mkdir()
    path = info_dir / "short.mp4"
    path.write_bytes(b"video")

    async def download(*args):
        return {"dir": str(info_dir), "path": str(path)}

    async def fail_upload(*args):
        raise RuntimeError("upload failed")

    monkeypatch.setattr(youtube, "download", download)
    monkeypatch.setattr("cogs.youtube.send_video", fail_upload)
    interaction = Interaction(); cog = YouTube(type("Bot", (), {"cfg": {}})())
    asyncio.run(cog.get.callback(cog, interaction, "https://youtube.com/shorts/abcdefghijk"))
    assert interaction.response.deferred
    assert interaction.response.defer_kwargs["ephemeral"] is True
    assert interaction.followup.messages[0][1]["ephemeral"] is True
    assert not info_dir.exists()


def test_yt_get_rejects_bad_link_before_acknowledgement():
    interaction = Interaction(); cog = YouTube(type("Bot", (), {"cfg": {}})())
    asyncio.run(cog.get.callback(cog, interaction, "https://youtube.com/watch?v=abcdefghijk"))
    assert not interaction.response.deferred
    assert interaction.response.messages[0][1]["ephemeral"] is True


def test_cog_setup_registers_server_group():
    class Bot:
        async def add_cog(self, cog): self.cog = cog
    bot = Bot()
    asyncio.run(setup(bot))
    command = bot.cog.yt.get_command("get")
    assert command is not None
    assert bot.cog.yt.guild_only is True
