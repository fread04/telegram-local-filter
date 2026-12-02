# Personal Telegram Desktop: local sender filter

Public build project for Windows x64. The repository contains a small patch, not a copy of all Telegram sources or any account data. GitHub Actions downloads official sources and dependencies onto a remote Windows machine.

## Current status

Patch prepared against official Telegram Desktop v7.4.7. The original personal Release was published in run 46750269874, installed and confirmed working by its user. The v2 Release compiled and linked successfully in run 46832357999 at build commit 91f0229743446a5fab0f4e02f9d41767cb256796. With compatible cached objects, the Release build step took 14m46s; remote preparation, cache transfer and publication take additional time. The v2 archive and executable checksums, x64 architecture and source provenance passed; it was installed into the existing application folder with the profile and pinned shortcut preserved. Login, avatar Hide, phrase editing/replacement, temporary disclosure and individual restore were checked in the Windows UI, and the user confirmed the updated interface works. The next patch refines bubble geometry and controls; its build and runtime checks are pending.

## Use

Right-click a participant's name or photo in a group and choose **Hide** or **Restore**. This preference is local, separate for each group and account, and never blocks the participant.

Open the group menu → **Hidden members**. **Default mode** chooses **Hide completely** (the existing default) or **Replace with a phrase** for the group. Each member has a separate mode menu (**Default**, **Hide completely**, **Replace with a phrase**) and a **Restore** button on the right. Restore applies immediately and collapses that row; no Save or confirmation is needed. **Restore all** is in the header menu. Individual choices take priority over the group default and are cleared when that member is restored. Replacement bubbles use the native themed bubble renderer, tail and shadow, fit their text and author name, and reserve room for the timestamp on the last line. They show the author, time and a phrase instead of the original content, including media, quotes and forwarded headers. Albums have a replacement for each message.

**Shared phrases** edits one pool for all groups and accounts in this local profile. Use one phrase per line (up to 40 unique phrases, 240 characters each). Five initial phrases are included. A stable pseudorandom choice uses the account, group and message ID; editing the pool can change earlier replacements.

Right-click a replacement → **Show original** to disclose only that message, including its media. **Hide again** closes it immediately. Disclosure is temporary, never stored, and resets when the whole message leaves the visible chat area or the chat is closed. Other ordinary message actions are omitted while a replacement is shown. Revealing one album message does not reveal the other parts.

Existing v1 hidden-member rules are preserved. Notifications from hidden participants remain suppressed in both modes. Preview text uses the replacement phrase in phrase mode. Unread counters retain server counts; quotes in other people's messages, reactions, global search and shared media are not fully filtered. This remains a local presentation preference, not a privacy boundary.

The v2 Release is installed and usable. The newer per-member mode controls, compact bubbles with native tails, and queued offscreen masking require the next Release. Runtime checks for the refined controls, mixed individual modes, media/albums and scrolling remain pending for that build.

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

MSVC precompiled headers are machine-specific ([Microsoft documentation](https://learn.microsoft.com/en-us/cpp/build/creating-precompiled-header-files)). On a restored build, `/Y-` prevents loading a cached PCH while CMake's forced header includes remain active. Reuse is deliberately conservative: identical sources or edits limited to ordinary `.cpp`/`.cc`/`.c` files under `Telegram/SourceFiles` can reuse objects. Header, generator, asset or build-input changes discard the cached output tree. Upstream Telegram version changes may therefore still need a full Release build. Remote warm-cache reuse has been verified: one changed C++ file rebuilt in about 54 seconds in run 46825706113, and run 46832357999 reused the compiled objects and completed linking successfully. A real lookup-only Windows check found that a full existing object-cache key resolves but its shorter compatible prefix does not. The workflow now lists compatible cache metadata, selects the newest complete key for the same branch/compiler, restores by that exact key and saves under a new run key. Twelve build-helper tests cover source tracking, shutdown/resource handling and cache selection.

Previous private builds were stopped after the included-minute alert. Exact-key Release cache restore and incremental reuse have now succeeded on subsequent public Windows runners. The warm Release step completed in 14m46s in run 46832357999; this does not include runner preparation, dependency/object cache downloads, saving the next cache, packaging or publishing. Larger upstream changes may still take hours; the final executable must be linked when its inputs change.

Release compilation now has a 300-minute checkpoint and monitors available memory and disk. Low physical memory alone is allowed during linking when enough virtual-memory reserve remains; hard virtual-memory and disk limits remain enforced. A checkpoint exits the compiler step with code 75, then snapshots source timestamps and saves partial objects. Rerunning the workflow can resume from that cache. The pagefile is placed on the remote D: drive, preserving C: space for build files. Cache saving is attempted after ordinary compiler failures too; an abrupt runner shutdown can still prevent it.

The Windows machine needs substantial temporary storage and can take hours on a cold build. Those files and dependency caches stay at GitHub, not on your PC. Standard GitHub-hosted build compute is free for public repositories. Cache and artifact storage still have their own limits and billing rules; keep the account Actions budget at zero. Windows must report at least four logical CPUs and 15 GiB of physical memory before expensive preparation starts. Keep paid Actions spending disabled in your GitHub billing settings if you want a strict zero-cost limit. No paid runner is configured here.

Updating the local application is currently a manual download from Releases. No GitHub token is embedded in the application, and no Telegram session or message history is uploaded for building. Fully automatic local installation is not implemented. Public code, build logs and release downloads are visible to everyone. Telegram application credentials remain in repository Actions secrets and are never committed; as with any Telegram client, application credentials are compiled into the executable. Telegram account sessions and local filtering rules are never part of the build.

## Verification and provenance

`project.json` records the base version and patch hash. Each release includes `build-info.json`, the exact patch, GPL license, executable SHA-256 and a link to the build logs. SHA-256 detects accidental corruption; it is not independent proof of safety. Sources come from https://github.com/telegramdesktop/tdesktop and retain GPL-3.0 licensing.

Runtime checklist before relying on a build: hide/unhide text, stickers and albums; reopen the group; restart the client; test a forum topic; receive a new message while the group is closed; verify another participant and private messages remain visible; confirm the participant is absent from Telegram's blocked list.
