# Personal Telegram Desktop: local sender filter

Public build project for Windows x64. The repository contains a small patch, not a copy of all Telegram sources or any account data. GitHub Actions downloads official sources and dependencies onto a remote Windows machine.

## Current status

Patch prepared against official Telegram Desktop v7.4.7. Full Debug compilation and linking passed in run 46593797356. The personal Release compiled, linked and published successfully in run 46750269874 (build commit 817c35097041354c2776b947632a065f4b4474c7). Release compilation took 3h14m. The downloaded archive and executable SHA-256 checks passed, Windows x64 and version 7.4.7.0 were verified, and the packaged source patch matches this project. Interactive account/login and filtering validation are still pending.

## Use

Right-click a participant's message in a group and choose **Hide this person's messages in this group**. Old and new regular messages from this account are hidden locally. The group menu has **Restore hidden messages in this group**, which restores all participants hidden in that group. Rules are separate for each Telegram account and group, and persist in local app settings. Nothing is added to Telegram's block list.

The filter covers the main message list and topic/reply lists, excludes hidden messages from selection, suppresses their ordinary message notifications, and replaces preview content with "Hidden message". Existing notifications for the group are cleared when hiding a participant.

Limitations: unread counters retain Telegram's server counts; quoted text in other people's messages, reactions, global search rows, typing indicators and shared-media browsing are not fully filtered. This is a local display preference, not a privacy boundary. Group migration to a new group ID requires setting the rule again. The restore action restores all hidden senders in the group.

## First working build

1. Obtain your own `api_id` and `api_hash` at https://my.telegram.org/apps following https://core.telegram.org/api/obtaining_api_id. These are application credentials, not your Telegram login code. Do not paste them into issues, commits or chat.
2. In your own repository, open **Settings → Secrets and variables → Actions → New repository secret**. Add `TELEGRAM_API_ID` and `TELEGRAM_API_HASH`.
3. Open **Actions → Build personal Telegram for Windows → Run workflow**. Use `v7.4.7` for the initial validated base or `latest` for the newest stable upstream.
4. After a successful Release build, download the ZIP from this repository's **Releases** page. Extract to a separate folder and run `Start-LocalTelegram.cmd`. Sign into Telegram yourself. Keep the `profile` folder when replacing application files. Enable **full_debug** only when you also need the slow full Debug validation.

Without both API secrets, manual runs only compile Debug with Telegram's limited test credentials and do not publish a usable application. Commits do not automatically start another expensive Windows build.

## Updates and costs

Builds are manual only. The prepare job checks the selected stable upstream version and patch compatibility, and builds Windows only if that exact upstream version and patch combination has no existing Release. The workflow refuses to start its prepare job in a private repository. A patch conflict fails the job; it never silently drops the filter. Official in-app auto-updates are disabled so they cannot replace the custom client.

Ordinary production updates compile Release only. The initial full Debug has already validated the filter; full Debug remains an explicit manual option. Every update still checks patch application, source tracking tests and the complete Release build dependency graph.

The optimized workflow saves the Release build tree, including object files and compiler dependency tracking, in a separate remote cache. It hashes tracked source files and restores old timestamps only when their contents are identical, allowing MSBuild to reuse unaffected results after a fresh checkout. Cache compatibility includes the dependency key, compiler, runner image, SDK, source location and application credentials (only an opaque digest is used as the key). A changed toolchain or evicted cache requires a cold build.

MSVC precompiled headers are machine-specific ([Microsoft documentation](https://learn.microsoft.com/en-us/cpp/build/creating-precompiled-header-files)). On a restored build, `/Y-` prevents loading a cached PCH while CMake's forced header includes remain active. Reuse is deliberately conservative: identical sources or edits limited to ordinary `.cpp`/`.cc`/`.c` files under `Telegram/SourceFiles` can reuse objects. Header, generator, asset or build-input changes discard the cached output tree. Upstream Telegram version changes may therefore still need a full Release build. This path still needs remote warm-cache validation.

Previous private builds were stopped after the included-minute alert. Run 46750269874 successfully saved a 1,997,990,797-byte compressed Release object cache. Restoring it on a subsequent machine and actual warm-build speed remain unverified. Warm-cache speed has not yet been measured. Larger upstream changes may still take hours; the final executable must be linked when its inputs change.

Release compilation now has a 300-minute checkpoint and monitors available memory and disk. A checkpoint exits the compiler step with code 75, then snapshots source timestamps and saves partial objects. Rerunning the workflow can resume from that cache. The pagefile is placed on the remote D: drive, preserving C: space for build files. Cache saving is attempted after ordinary compiler failures too; an abrupt runner shutdown can still prevent it.

The Windows machine needs substantial temporary storage and can take hours on a cold build. Those files and dependency caches stay at GitHub, not on your PC. Standard GitHub-hosted build compute is free for public repositories. Cache and artifact storage still have their own limits and billing rules; keep the account Actions budget at zero. Windows must report at least four logical CPUs and 15 GiB of physical memory before expensive preparation starts. Keep paid Actions spending disabled in your GitHub billing settings if you want a strict zero-cost limit. No paid runner is configured here.

Updating the local application is currently a manual download from Releases. No GitHub token is embedded in the application, and no Telegram session or message history is uploaded for building. Fully automatic local installation is not implemented. Public code, build logs and release downloads are visible to everyone. Telegram application credentials remain in repository Actions secrets and are never committed; as with any Telegram client, application credentials are compiled into the executable. Telegram account sessions and local filtering rules are never part of the build.

## Verification and provenance

`project.json` records the base version and patch hash. Each release includes `build-info.json`, the exact patch, GPL license, executable SHA-256 and a link to the build logs. SHA-256 detects accidental corruption; it is not independent proof of safety. Sources come from https://github.com/telegramdesktop/tdesktop and retain GPL-3.0 licensing.

Runtime checklist before relying on a build: hide/unhide text, stickers and albums; reopen the group; restart the client; test a forum topic; receive a new message while the group is closed; verify another participant and private messages remain visible; confirm the participant is absent from Telegram's blocked list.
