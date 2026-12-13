# Design

## Context

`bot.py` discovers cogs at startup. The `/x get` cog shows how commands validate a link, defer a slow interaction, and report extraction errors. `src/discord_post.py` already sends one video with its source and applies the configured compression and upload cap. The current image installs ffmpeg and the pinned yt-dlp package.

## Goals / Non-Goals

**Goals**

- Reuse Discord video delivery and keep extraction errors independent of the existing platform cogs.
- Bound download work and clean up per-request files on success, fallback, failure, or cancellation.

**Non-Goals**

- YouTube account setup, credentials, background subscription storage, and new database tables are outside this design.

## Decisions

1. Put `/yt get` in a dedicated cog and put URL validation and extraction in a YouTube adapter. Reconstruct the canonical URL from the parsed video ID and an exact YouTube host allowlist. A separate adapter keeps the TikTok extractor's photo logic and platform-specific credentials out of the YouTube path.
2. Probe one video with yt-dlp and reject unavailable, restricted, live, or upcoming content before downloading media. Start with one compatible video format and reuse `download_timeout` and `max_download_mb`. Run extraction outside the Discord event loop with a deadline that stops the extractor and its children. Cancelling only the awaiting coroutine would leave work running, so completion and timeout tests must cover worker exit and cleanup. Use a unique temporary directory under `DATA_PATH/downloads` and enforce the size cap on actual bytes, even if metadata omits the file size.
3. Pass the downloaded file and canonical URL to `send_video` for compression, posting, and link fallback. Use a short ephemeral response for validation or retrieval failures, following the existing slash-command conventions. Log a concise failure category locally.
4. Package a dedicated yt-dlp environment for Shorts. The existing yt-dlp 2026.10.26 and EJS 0.8.0 failed to extract a compatible format from the current player. The pinned Shorts environment uses yt-dlp 2026.12.06, EJS 0.9.0, and Deno 2.9.8. Anonymous extraction returned a public, completed Short with a progressive MP4. TikTok continues using the existing yt-dlp pin. The runtime uses locally installed packages for extraction. [yt-dlp release](https://github.com/yt-dlp/yt-dlp/releases/tag/2026.12.06) · [EJS setup guide](https://github.com/yt-dlp/yt-dlp/wiki/ejs)

## Risks / Trade-offs

- YouTube may change format availability or reject requests from the host. Verify one owner-authorized public Short from the built image before calling the feature ready. Return a clear error when anonymous extraction is unavailable.
- A single compatible format may offer less resolution than separate audio and video streams. The first release prioritizes an attachment that plays in Discord and can be downloaded within the existing transfer limits.

## Migration Plan

Deploy through the existing Compose build. The bot discovers the new cog at startup and registers it in the existing slash-command sync. The data directory requires no migration. Rollback uses the previous image and its command sync.
