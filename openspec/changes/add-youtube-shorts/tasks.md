# Tasks

## 1. Verify YouTube extraction

- [x] 1.1 Check the pinned yt-dlp against an owner-authorized public Short from the local Compose image. Record whether anonymous metadata and a compatible video format are available and which runtime components the pinned release requires.
- [x] 1.2 If the check identifies missing runtime components, pin those dependencies in the build, document the matching local prerequisites, and repeat the anonymous image smoke test.

## 2. Implement the on-demand command

- [x] 2.1 Write failing tests for canonical Shorts URLs, query removal, and rejection of unsupported hosts and paths. Add the parser and verify that invalid input never reaches the extractor.
- [x] 2.2 Write offline tests for metadata rejection, download time and size limits, and partial file cleanup. Add the bounded yt-dlp adapter and verify that all those tests pass without contacting YouTube.
- [x] 2.3 Add `/yt get` with tests for acknowledgement, posting with a source link, upload fallback, and ephemeral failures. Document the supported URL and an example invocation in the README.

## 3. Verify the complete flow

- [x] 3.1 Run `python -m pytest -q tests` and verify the new command registers in a rebuilt Compose image alongside the existing groups.
- [ ] 3.2 With owner approval for live Discord testing, invoke the command with an authorized public Short in a test channel or thread. Confirm the attachment and source link, the reply for an unsupported URL, and cleanup after the request.
