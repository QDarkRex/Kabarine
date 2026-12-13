# YouTube Shorts Download

## Purpose

Allow Discord users to request one publicly available YouTube Short and share it in the channel or thread where they invoked the command.

## ADDED Requirements

### Requirement: Accept a single YouTube Shorts URL

The bot SHALL provide `/yt get` in Discord servers. It SHALL accept a single HTTPS YouTube URL in the `/shorts/<video-id>` form and validate the host and path before requesting any metadata.

#### Scenario: Shorts share link with tracking parameters

- **WHEN** a member runs `/yt get` with a valid `www.youtube.com/shorts/<video-id>` URL carrying share parameters
- **THEN** the bot resolves only that video ID, discards the query and fragment, and acknowledges the command while it fetches the Short

#### Scenario: Unsupported link

- **WHEN** a member submits a malformed URL, a non-YouTube host, a regular watch URL, a playlist, a channel, or a live URL
- **THEN** the bot explains which link form it accepts and makes no request to the submitted URL

### Requirement: Share one public Short within the upload cap

The bot SHALL fetch media only for a completed, public Short available without credentials. It SHALL post at most one video attachment with its source link, applying the existing upload limit and compression settings.

#### Scenario: The Short fits the cap

- **WHEN** the requested Short is available and the resulting video fits the configured cap
- **THEN** the bot sends one attachment and the canonical Shorts link to the invoking channel or thread

#### Scenario: The video cannot be attached

- **WHEN** a downloaded Short cannot fit the cap after any configured compression, or Discord rejects the attachment
- **THEN** the bot sends the canonical Shorts link in place of the video attachment

### Requirement: Bound unsuccessful downloads

The bot SHALL enforce a finite retrieval deadline and file-size limit and remove temporary files when the command finishes. If a Short is unavailable, restricted, still live, or exceeds a retrieval limit, it SHALL give the requester a short explanation without exposing extractor output.

#### Scenario: Metadata identifies unavailable or restricted content

- **WHEN** a canonical Shorts URL resolves to private, unavailable, age-restricted, live, or upcoming content
- **THEN** the bot ends the request with an explanation before downloading media

#### Scenario: Retrieval reaches a limit

- **WHEN** retrieval exceeds the deadline or the maximum download size
- **THEN** the bot aborts retrieval, removes partial files, and tells the requester that the download hit a limit
