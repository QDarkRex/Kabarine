# Proposal

## Why

People can repost individual TikTok, Instagram, and X posts through Kabarine. A Discord command for YouTube Shorts would give them the same way to share a Short they are authorized to repost.

## What Changes

- Add `/yt get url:<short-url>` to fetch one publicly available, completed Short and post it to the Discord channel or thread that requested it.
- Apply Kabarine's upload cap and link fallback to Shorts. Give a concise reply when the link cannot be used or the download fails.
- Start with an explicit command for YouTube `/shorts/<video-id>` URLs. Automatic paste handling and channel subscriptions are outside the proposed first release.

## Capabilities

### New Capabilities

- `youtube-shorts-download` — on-demand Discord delivery of a single public YouTube Short.

### Modified Capabilities

## Impact

The change would add a Discord cog and a YouTube-specific yt-dlp adapter. It would reuse video upload and compression from `src/discord_post.py`, add offline tests in `tests/`, and document the command in the README. Any image dependency for YouTube extraction depends on a compatibility check with the pinned yt-dlp release.
