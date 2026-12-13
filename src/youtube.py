import asyncio
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from urllib.parse import urljoin, urlsplit

import aiohttp


class InvalidShortURL(ValueError):
    pass


class ShortUnavailable(RuntimeError):
    pass


class DownloadTimedOut(RuntimeError):
    pass


class DownloadLimitExceeded(RuntimeError):
    pass


_VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}\Z")
_YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com"}
_CDN_DOMAIN = "googlevideo.com"
_CHUNK_SIZE = 64 * 1024


def canonical_url(url):
    """Accept only one exact HTTPS YouTube Shorts URL and remove tracking data."""
    try:
        parsed = urlsplit((url or "").strip())
        if (parsed.scheme != "https" or parsed.hostname not in _YOUTUBE_HOSTS
                or parsed.username or parsed.password or parsed.port not in (None, 443)):
            raise InvalidShortURL
        parts = parsed.path.split("/")
        if len(parts) != 3 or parts[1] != "shorts" or not _VIDEO_ID.fullmatch(parts[2]):
            raise InvalidShortURL
        return f"https://www.youtube.com/shorts/{parts[2]}"
    except (TypeError, ValueError):
        raise InvalidShortURL("Use a single https://www.youtube.com/shorts/<video-id> link.") from None


def _progressive_format(info):
    formats = [f for f in info.get("formats", [])
               if (f.get("ext") == "mp4" and (f.get("vcodec") or "").startswith("avc")
                   and (f.get("acodec") or "").startswith("mp4a")
                   and f.get("protocol") in (None, "https")
                   and isinstance(f.get("url"), str) and _allowed_media_url(f["url"]))]
    if not formats:
        raise ShortUnavailable("no compatible progressive MP4")
    return max(formats, key=lambda f: (f.get("height") or 0, f.get("filesize") or 0,
                                       f.get("tbr") or 0))


def _allowed_media_url(url):
    try:
        parsed = urlsplit(url)
        host = (parsed.hostname or "").lower()
        return (parsed.scheme == "https" and not parsed.username and not parsed.password
                and (host == _CDN_DOMAIN or host.endswith("." + _CDN_DOMAIN)))
    except ValueError:
        return False


async def _stop_process(proc):
    if proc.returncode is not None:
        return
    if os.name == "nt":
        try:
            killer = await asyncio.create_subprocess_exec(
                "taskkill", "/PID", str(proc.pid), "/T", "/F",
                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
            await asyncio.wait_for(killer.wait(), timeout=5)
            if killer.returncode == 0:
                return
        except Exception:
            pass
        try:
            proc.kill()
        except ProcessLookupError:
            pass
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    try:
        await asyncio.wait_for(proc.wait(), timeout=5)
    except (asyncio.TimeoutError, ProcessLookupError):
        pass


async def _metadata(url):
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    extractor_python = os.getenv("KABARINE_YOUTUBE_PYTHON", sys.executable)
    proc = await asyncio.create_subprocess_exec(
        extractor_python, "-m", "yt_dlp", "--ignore-config", "--no-cache-dir",
        "--no-cookies", "--proxy", "", "--no-playlist", "--skip-download", "--dump-single-json",
        "--no-warnings", "--quiet", url,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        start_new_session=(os.name != "nt"), creationflags=flags)
    try:
        out, _ = await proc.communicate()
    except BaseException:
        await _stop_process(proc)
        raise
    if proc.returncode != 0:
        raise ShortUnavailable("metadata unavailable")
    try:
        return json.loads(out)
    except (ValueError, TypeError):
        raise ShortUnavailable("metadata unavailable") from None


async def _fetch_to_file(url, path, deadline, max_bytes):
    if not _allowed_media_url(url):
        raise ShortUnavailable("media URL is not an approved YouTube CDN URL")
    timeout = aiohttp.ClientTimeout(total=None, connect=15, sock_read=30)
    total = 0
    async with aiohttp.ClientSession(timeout=timeout, trust_env=False) as session:
        current = url
        for redirect in range(6):
            async with session.get(current, allow_redirects=False, headers={}) as response:
                if response.status in (301, 302, 303, 307, 308):
                    location = response.headers.get("Location")
                    if not location or redirect == 5:
                        raise ShortUnavailable("media redirect failed")
                    current = urljoin(current, location)
                    if not _allowed_media_url(current):
                        raise ShortUnavailable("media redirect left the YouTube CDN")
                    continue
                if response.status != 200:
                    raise ShortUnavailable("media request failed")
                with open(path, "wb") as output:
                    async for chunk in response.content.iter_chunked(_CHUNK_SIZE):
                        if time.monotonic() >= deadline:
                            raise DownloadTimedOut("download deadline exceeded")
                        total += len(chunk)
                        if total > max_bytes:
                            raise DownloadLimitExceeded("download size limit exceeded")
                        output.write(chunk)
                return
    raise ShortUnavailable("media request failed")


async def download(url, workdir, timeout=180, max_download_mb=300):
    canonical = canonical_url(url)
    os.makedirs(workdir, exist_ok=True)
    request_dir = tempfile.mkdtemp(prefix="youtube-", dir=workdir)
    deadline = time.monotonic() + float(timeout)
    try:
        try:
            async with asyncio.timeout(float(timeout)):
                info = await _metadata(canonical)
                if (str(info.get("id") or "") != canonical.rsplit("/", 1)[-1]
                        or info.get("availability") != "public"
                        or (info.get("age_limit") or 0) >= 18
                        or info.get("is_live")
                        or info.get("live_status") in ("is_live", "is_upcoming", "post_live")):
                    raise ShortUnavailable("Short is private, restricted, live, upcoming, or unavailable")
                media = _progressive_format(info)
                path = os.path.join(request_dir, "short.mp4")
                await _fetch_to_file(media["url"], path, deadline,
                                     int(max_download_mb * 1024 * 1024))
        except TimeoutError:
            raise DownloadTimedOut("download deadline exceeded") from None
        return {"dir": request_dir, "path": path}
    except BaseException:
        shutil.rmtree(request_dir, ignore_errors=True)
        raise
