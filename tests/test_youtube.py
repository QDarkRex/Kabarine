import asyncio
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import youtube  # noqa: E402


@pytest.mark.parametrize("url", [
    "https://www.youtube.com/shorts/abcdefghijk?si=share#frag",
    "https://youtube.com/shorts/abcdefghijk?list=PL123&si=share#frag",
    "https://youtube.com/shorts/abcdefghijk",
    "https://m.youtube.com/shorts/abcdefghijk",
])
def test_short_url_is_canonicalized(url):
    assert youtube.canonical_url(url) == "https://www.youtube.com/shorts/abcdefghijk"


@pytest.mark.parametrize("url", [
    "http://youtube.com/shorts/abcdefghijk",
    "https://youtube.com.evil.test/shorts/abcdefghijk",
    "https://youtu.be/abcdefghijk",
    "https://youtube.com/watch?v=abcdefghijk",
    "https://youtube.com/shorts/abc",
    "https://youtube.com/shorts/abcdefghijk/extra",

])
def test_unsupported_url_is_rejected_before_extractor(url, monkeypatch, tmp_path):
    monkeypatch.setattr(youtube, "_metadata", lambda *a, **k: pytest.fail("extractor called"))
    with pytest.raises(youtube.InvalidShortURL):
        asyncio.run(youtube.download(url, tmp_path))
    assert not list(tmp_path.iterdir())


def test_format_selection_requires_one_progressive_mp4():
    info = {"id": "abcdefghijk", "formats": [
        {"format_id": "dash", "ext": "mp4", "vcodec": "avc1", "acodec": "none",
         "url": "https://rr.googlevideo.com/video"},
        {"format_id": "progressive", "ext": "mp4", "vcodec": "avc1", "acodec": "mp4a",
         "url": "https://rr.googlevideo.com/video"},
        {"format_id": "av1", "ext": "mp4", "vcodec": "av01", "acodec": "mp4a.40.2",
         "url": "https://rr.googlevideo.com/av1"},
    ]}
    assert youtube._progressive_format(info)["format_id"] == "progressive"


@pytest.mark.parametrize("overrides", [
    {"is_live": True},
    {"live_status": "is_upcoming"},
    {"live_status": "post_live"},
    {"age_limit": 18},
    {"availability": "unlisted"},
    {"availability": None},
    {"availability": "private"},
    {"availability": "needs_auth"},
    {"id": "other123456"},
])
def test_metadata_unavailable_before_media(overrides, monkeypatch, tmp_path):
    info = {
        "id": "abcdefghijk",
        "availability": "public",
        "live_status": "not_live",
        "formats": [
            {"ext": "mp4", "vcodec": "avc1", "acodec": "mp4a",
             "url": "https://rr.googlevideo.com/video"},
        ],
        **overrides,
    }

    async def metadata(url):
        return info

    monkeypatch.setattr(youtube, "_metadata", metadata)
    monkeypatch.setattr(youtube, "_fetch_to_file", lambda *a, **k: pytest.fail("media requested"))
    with pytest.raises(youtube.ShortUnavailable):
        asyncio.run(youtube.download("https://www.youtube.com/shorts/abcdefghijk", str(tmp_path), 2, 1))
    assert list(tmp_path.iterdir()) == []


class _FakeContent:
    def __init__(self, chunks): self.chunks = chunks
    async def iter_chunked(self, n):
        for chunk in self.chunks:
            yield chunk


class _FakeResponse:
    status = 200
    headers = {}  # omit Content-Length: cap must count streamed bytes
    def __init__(self, chunks): self.content = _FakeContent(chunks)
    async def __aenter__(self): return self
    async def __aexit__(self, *a): return False


class _FakeSession:
    def __init__(self, chunks): self.chunks = chunks
    async def __aenter__(self): return self
    async def __aexit__(self, *a): return False
    def get(self, *a, **k): return _FakeResponse(self.chunks)


def test_actual_streamed_size_cap_without_content_length_cleans_partial(monkeypatch, tmp_path):
    info = {"id": "abcdefghijk", "availability": "public", "formats": [{"format_id": "p", "ext": "mp4",
        "vcodec": "avc1", "acodec": "mp4a", "url": "https://r.googlevideo.com/v"}]}
    async def metadata(*a, **k): return info
    monkeypatch.setattr(youtube, "_metadata", metadata)
    monkeypatch.setattr(youtube.aiohttp, "ClientSession", lambda **k: _FakeSession([b"a" * 700000, b"b" * 700000]))
    with pytest.raises(youtube.DownloadLimitExceeded):
        asyncio.run(youtube.download("https://www.youtube.com/shorts/abcdefghijk", str(tmp_path), 3, 1))
    assert list(tmp_path.iterdir()) == []


def test_metadata_deadline_kills_child_process(monkeypatch, tmp_path):
    # The adapter must enforce its own subprocess deadline, not merely abandon an awaiter.
    class Proc:
        returncode = None
        pid = 987654
        async def communicate(self): await asyncio.sleep(5)
        def kill(self): self.returncode = -9
        async def wait(self): self.returncode = -9
    proc = Proc()
    async def create(*a, **k): return proc
    monkeypatch.setattr(youtube.asyncio, "create_subprocess_exec", create)
    with pytest.raises(youtube.DownloadTimedOut):
        asyncio.run(youtube.download("https://www.youtube.com/shorts/abcdefghijk",
                                     str(tmp_path), timeout=0.01, max_download_mb=1))
    assert proc.returncode is not None
    assert list(tmp_path.iterdir()) == []



def test_extractor_uses_dedicated_python_when_configured(monkeypatch):
    class Proc:
        returncode = 0
        pid = 123
        async def communicate(self): return b"{}", b""
    proc = Proc(); args_seen = []
    async def create(*args, **kwargs): args_seen.extend(args); return proc
    monkeypatch.setenv("KABARINE_YOUTUBE_PYTHON", "/opt/kabarine-youtube/bin/python")
    monkeypatch.setattr(youtube.asyncio, "create_subprocess_exec", create)
    asyncio.run(youtube._metadata("https://www.youtube.com/shorts/abcdefghijk"))
    assert args_seen[0] == "/opt/kabarine-youtube/bin/python"
    assert "--ignore-config" in args_seen and "--no-cookies" in args_seen
    assert "--no-cache-dir" in args_seen
    assert "--no-playlist" in args_seen and "--proxy" in args_seen
    assert args_seen[-1] == "https://www.youtube.com/shorts/abcdefghijk"


def test_cancellation_during_metadata_removes_request_directory(monkeypatch, tmp_path):
    async def metadata(*a, **k): await asyncio.sleep(10)
    monkeypatch.setattr(youtube, "_metadata", metadata)
    async def run():
        task = asyncio.create_task(youtube.download(
            "https://www.youtube.com/shorts/abcdefghijk", str(tmp_path), 20, 1))
        await asyncio.sleep(0)
        task.cancel()
        with pytest.raises(asyncio.CancelledError): await task
    asyncio.run(run())
    assert list(tmp_path.iterdir()) == []


def test_age_limit_none_is_treated_as_unrestricted_when_public(monkeypatch, tmp_path):
    info = {"id": "abcdefghijk", "availability": "public", "age_limit": None,
            "formats": [{"format_id": "p", "ext": "mp4", "vcodec": "avc1", "acodec": "mp4a",
                         "protocol": "https", "url": "https://r.googlevideo.com/v"}]}
    async def metadata(*a, **k): return info
    async def fetch(*a, **k):
        with open(a[1], "wb") as f: f.write(b"x")
    monkeypatch.setattr(youtube, "_metadata", metadata)
    monkeypatch.setattr(youtube, "_fetch_to_file", fetch)
    result = asyncio.run(youtube.download("https://youtube.com/shorts/abcdefghijk", str(tmp_path), 1, 1))
    assert os.path.exists(result["path"])
    import shutil
    shutil.rmtree(result["dir"])


def test_windows_taskkill_failure_falls_back_to_killing_parent(monkeypatch):
    class Parent:
        pid = 123
        returncode = None
        killed = False
        def kill(self): self.killed = True
        async def wait(self): self.returncode = -9
    class FailedTaskkill:
        returncode = 1
        async def wait(self): return 1
    parent = Parent()
    async def create(*a, **k): return FailedTaskkill()
    monkeypatch.setattr(youtube.os, "name", "nt")
    monkeypatch.setattr(youtube.asyncio, "create_subprocess_exec", create)
    asyncio.run(youtube._stop_process(parent))
    assert parent.killed and parent.returncode is not None


def test_stop_process_kills_a_real_local_child():
    async def run():
        child = await asyncio.create_subprocess_exec(
            sys.executable, "-c", "import time; time.sleep(30)",
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
            start_new_session=(os.name != "nt"))
        await youtube._stop_process(child)
        assert child.returncode is not None
    asyncio.run(run())
