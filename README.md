# 📮 Kabarine

[![tests](https://github.com/QDarkRex/Kabarine/actions/workflows/tests.yml/badge.svg)](https://github.com/QDarkRex/Kabarine/actions/workflows/tests.yml)

> *Kabar* is Indonesian for "news", and Erine is the author's oshi (favourite idol). So: the
> bot that brings you news from the accounts you care about, named after the one account the
> author cares about most.

**A self-hosted Discord bot that delivers TikTok, Instagram and X posts to your server —
including TikTok & Instagram stories.** It watches accounts you choose and reposts their new
videos, photos and stories into a channel (pinging a role if you like), and turns any pasted
link into the actual media, at native resolution, without watermarks. It also handles public YouTube Shorts
through /yt get.

> ⚠️ **Vibe-coded, proudly and a little nervously.** Almost every line here was written by an
> AI while a human described what they wanted in Indonesian, usually around 2 AM, then
> pressed Enter with great confidence. It has been running 24/7 on a real server for months,
> it has a test suite, and the tests pass, which surprised everyone involved. Still: read the
> code before you trust it with your server. Pull requests from people who actually know what
> they're doing are very welcome.

## What it does

| | On demand | Auto-forward new content |
| --- | --- | --- |
| **TikTok** | `/tt get <url>` or just paste a link. Videos, photo/slideshow posts | `/tt add` → new **videos** and/or **stories**, each labelled "🎬 TikTok Post" / "📖 TikTok Story" |
| **Instagram** | `/ig get <url>` or paste. Posts, reels, carousels (photos *and* videos), story & highlight links | `/ig add` → new **posts** and/or **stories** (needs a burner login) |
| **X / Twitter** | `/x get <url>` or paste. Original-size photos, best-quality video | — (try [Tweetcord](https://github.com/Yuuzi261/Tweetcord) for that) |
| **YouTube Shorts** | `/yt get <url>` for one public Short | — |

Also:

- **Pings** — every subscription can ping a role, a person or `@everyone`, and can post into
  a thread.
- **Upload-cap aware** — videos over your server's limit are ffmpeg-compressed to fit; if that
  still fails, the link is posted instead. Nothing is dropped silently.
- **Tells you when it breaks** — DMs you when a poller stalls, when most accounts become
  unreadable (usually an extractor that needs updating, and the message says which), when
  forwards keep failing, or when nothing has been posted for a day. A separate
  [watchdog](watchdog/) tells you if the bot itself dies.
- **Polite by design** — accounts are polled on a paced schedule with jitter and adaptive
  backoff. Instagram is polled slowly on purpose, and can be spread across several burner
  logins, each with its own proxy.
- **Hardened container** — non-root, RAM/CPU/PID caps, timeouts on every download, and
  live-stream/profile links are refused instead of downloaded forever.

## Quick start

You need Docker Engine with the Compose plugin and a Discord application you can manage.

1. In the [Discord Developer Portal](https://discord.com/developers/applications), choose
   **New Application**, open **Bot**, then **Reset Token** and copy the new token. Keep it
   private. Under **Privileged Gateway Intents**, enable **Message Content Intent**; the
   bot uses this to notice pasted links. Save changes.
2. In the application's **Installation** page, enable **Guild Install** and select
   `bot` and `applications.commands` under **Default Install Settings**. Grant **View
   Channels**, **Send Messages**, **Attach Files**, and **Embed Links**. Add **Send
   Messages in Threads** if you plan to post into threads, and **Manage Messages** only if
   you want link-preview embeds suppressed. Use the **Discord Provided Link** to add the
   app to your server. See Discord's
   [Getting Started guide](https://docs.discord.com/developers/quick-start/getting-started).
3. Clone the repo and create the private environment file:

```bash
git clone https://github.com/QDarkRex/Kabarine.git kabarine
cd kabarine
cp .env.example .env
mkdir -p data
```

Set `BOT_TOKEN` in `.env`. For Instagram, export Netscape-format cookies from a throwaway
account to a file such as `data/ig_cookies.txt`, then set
`IG_COOKIES=/bot/data/ig_cookies.txt` in `.env`. TikTok works without cookies for public
accounts. If you use TikTok cookies, store the file in `data/` and set
`TIKTOK_COOKIES=/bot/data/tiktok_cookies.txt` in `.env`. Keep cookie contents in the local
files and out of Git.

For the first install, the default Compose file builds from source and mounts the example
`configs.yml` and persistent `data/` directory:

```bash
docker compose up -d --build
docker compose logs -f      # wait for "is online" and "synced 4 slash command(s)"
```

On startup the bot sends a running notice to the configured health alert channel, or DMs
the Discord application owner by default. Slash commands usually appear after the initial
Discord sync. Available commands:

- `/tt add`, `/tt remove`, `/tt list`, `/tt get`
- `/ig add`, `/ig remove`, `/ig list`, `/ig get`
- `/x get`

For example:

```
/tt add username:khaby.lame type:both tag:@TikTok
/ig get url:https://www.instagram.com/p/...
/x get url:https://x.com/.../status/...
/yt get url:https://www.youtube.com/shorts/<video-id>
```

`/tt add` and `/ig add` accept account handles, channel, content type, and an optional
role/person tag. The `get` commands take a post URL. Paste detection can also download
supported links when enabled in `configs.yml`.

`/tt add` also accepts a link to one of the account's videos, which is more reliable than the
bare username.

## Configuration

**`configs.yml`** holds the settings. It's mounted into the container, so changing it only
needs `docker compose restart`. Anything you leave out uses the default in
[`src/config.py`](src/config.py). The ones you're most likely to touch:

| Setting | Default | What it does |
| --- | --- | --- |
| `max_upload_mb` | `10` | Your server's upload cap: 10 (no boost), 50 (Level 2), 100 (Level 3) |
| `auto_detect_links` / `x_auto_detect_links` | `true` | Download links people paste in chat |
| `sweep_target_seconds` | `150` | How often each TikTok account is checked for new videos |
| `tiktok_story_sweep_seconds` | `600` | How often stories are checked (they last 24 h anyway) |
| `ig_monitoring_enabled` | `true` | `false` = Instagram downloads only, no auto-forwarding |
| `tiktok_native` | `true` | Native resolution even when it's H.265 (may not preview inline everywhere) |
| `alert_language` | `en` | Wording of the health DMs: `en` or `id` |
| `health_alert_channel_id` | — | Post health alerts in a channel instead of DMing the bot's owner |

**`.env`** holds secrets and logins. See [`.env.example`](.env.example).

- `BOT_TOKEN` is required.
- `IG_COOKIES` is needed for Instagram. Instagram shows almost nothing to logged-out
  visitors, so export a `cookies.txt` from a **throwaway** account. Several files can be
  comma-separated to spread the load, and `IG_PROXIES` pairs one proxy with each.
- `TIKTOK_COOKIES` and `TIKTOK_PROXY` are optional. TikTok works anonymously.

The checked-in `configs.yml` is a public example. Keep your customized copy local and out
of Git; Compose mounts it into the container, so these settings do not require an image
rebuild. `data/` contains the SQLite database, temporary downloads, and any cookie files;
it is bind-mounted and persists across container recreation.

### Optional: run a published GHCR image

The source-built Compose setup above works before an image is published. After the owner
approves and manually runs the **publish image** workflow in GitHub Actions, GHCR will
contain `ghcr.io/qdarkrex/kabarine:latest` and a commit-SHA tag. Package visibility may
initially be private. If pulling requires authentication, sign in with
`docker login ghcr.io` using an account with read access to the package.

To use it, change the `tiktokbot` service in `compose.yml` from `build: .` to
`image: ghcr.io/qdarkrex/kabarine:latest`, preserving the existing env file, data and
`configs.yml` mounts. Then start with `docker compose up -d`. The explicit config mount is
needed because the image intentionally contains no local config or secret files.

Deploying to a server, updating and moving hosts: [docs/deploy.md](docs/deploy.md). Asking a
friend to host it: [docs/hosting-on-a-friends-server.md](docs/hosting-on-a-friends-server.md).

## Good to know

- **Troubleshooting:** check `docker compose logs --tail=200 tiktokbot` first. A missing
  token means `.env` was not filled or Compose was started from the wrong directory. If
  slash commands are absent, confirm the app was installed in the intended server with
  both `bot` and `applications.commands`. Check for `synced 4 slash command(s)` in the logs
  and give Discord a moment to refresh. For an Instagram login-wall error, check that
  `IG_COOKIES` points to a file under the mounted `data/` directory and that the cookies
  are still valid. After changing `.env`, use `docker compose up -d`; after changing only
  `configs.yml`, use `docker compose restart`.

- **Sites change, extractors catch up.** yt-dlp and gallery-dl are pinned to versions that
  were verified working. When TikTok or Instagram changes something, the bot DMs you and
  names the newer versions. Bump them in `requirements.txt` and run
  `docker compose up -d --build`.
- **Instagram is the fragile one.** It flags automated access quickly, especially from
  datacenter IPs. Use a burner account, keep polling slow, and add a residential proxy if you
  watch many accounts.
- **H.265 / VP9.** Native-quality TikTok and Instagram video is often in these codecs, and some
  Discord clients show it as a download instead of playing it inline. Set `tiktok_native: false`
  if that bothers you.
- **Respect creators.** Only archive what you're allowed to, and don't use this to repost
  other people's work as your own.

## Development

The Docker image includes Deno and a dedicated yt-dlp environment for Shorts. To run
`/yt get` outside Docker, install Deno on your PATH and create a second Python environment
with `python -m venv .venv/youtube`. In that environment, install
`requirements-youtube.txt` with pip and set `KABARINE_YOUTUBE_PYTHON` to the full path of its
Python executable (`bin/python` on Linux or macOS, `Scripts/python.exe` on Windows).
[Deno setup](https://github.com/yt-dlp/yt-dlp/wiki/ejs)


```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt pytest     # bin/ instead of Scripts/ on Linux/macOS
.venv/Scripts/python -m pytest -q tests
```

The tests use a fake Discord, a temporary SQLite database and canned extractor output, so
they need no network or token. [AGENTS.md](AGENTS.md) explains the architecture and the hard
lessons behind it (why live links are refused, why Instagram's pinned posts broke forwarding,
how TikTok stories are found at all). It's written for humans and AI agents alike, because
both of them work on this code.

## Credits: who we borrowed from

Kabarine isn't a GitHub fork of anything. It was written from scratch, but it stands on a
lot of other people's work:

- **[yt-dlp](https://github.com/yt-dlp/yt-dlp)** downloads YouTube Shorts, TikTok videos and photo posts and
  reads account listings.
- **[gallery-dl](https://github.com/mikf/gallery-dl)** handles Instagram posts and stories, and
  the TikTok story listing.
- **[discord.py](https://github.com/Rapptz/discord.py)** connects to Discord.
- **[FxTwitter](https://github.com/FixTweet/FxTwitter)** has a public API that makes X
  downloads possible without logging in.
- **[tikwm](https://www.tikwm.com/)** is the fallback for TikTok photo posts.
- **InstaFix-style mirrors** (`kkinstagram`, `ddinstagram`, `vxinstagram`) are a last-resort,
  cookie-free fallback for public Instagram posts.
- **[Tweetcord](https://github.com/Yuuzi261/Tweetcord) by Yuuzi261.** Our private fork of it
  forwards X posts on the same server. The health-alert design was born there after a
  nine-day silent outage, and was then ported here.

## License

[MIT](LICENSE). The bundled tools keep their own licenses: yt-dlp is Unlicense, gallery-dl is
GPL-2.0, discord.py is MIT.
