# Windows x64 portable setup, recovery and validation

## Start here — user instructions

**No separate Python or Node.js installation, administrator service, model account or paid API is required for the standard complete Windows x64 portable folder.** A desktop shortcut or individual EXE does not contain the application. If you have only a source staging archive and no compiled EXEs, use the separate developer build section below.

1. Keep the previous version and personal state. Extract the complete verified portable package into a new local folder (paths with spaces or Chinese text are supported). Do not run directly inside the ZIP.
2. Double-click **SkillsPulse.exe**. It verifies the 37 pinned bundled Python runtime files and checks application files before starting a verified local loopback process. It opens the default browser; an occupied preferred port is replaced safely by a different local port. The browser may open a new tab or window; this is not a public website.
3. Use **Stop SkillsPulse.exe** before upgrading, moving the folder or switching to the optional AI build. Closing only the browser does not stop the local process. Distinct installed copies can use separate ports, but their default user preferences/workspace and watches share the same user state directory: avoid using old and new copies concurrently for editing. Conflicting revisions are refused instead of silently overwriting local work.
4. **SkillsPulse AI.exe** is optional. Standard analytics works without any model. Follow [model setup](LOCAL-AI.md) only if desired, verify both publisher downloads before extraction, and stop the standard instance first. Create `models` and `models\llama` inside the extracted portable folder if they are absent; ZIP archives may omit empty directories. Place the verified GGUF at `models\qwen2.5-0.5b-instruct-q4_k_m.gguf` and the extracted llama-server.exe with its companion DLLs in `models\llama`. Use the portable AI launcher, not a system Python command. No automatic download or payment. Missing, corrupt or unavailable optional model files fall back to rules-only mode.
5. **SkillsPulse Maintenance.exe** is for explicit reviewed data changes. Stop the main service first. It requires a writable target data directory; ordinary read-only statistical analysis can use a read-only installation folder with a writable user state directory. If the default browser cannot open, maintenance safely closes rather than leaving an invisible session. Never share its authentication fragment or local state file.

Local state is outside the application version folders under `%LOCALAPPDATA%\SkillsPulseNZ` (or an explicit `SKILLSPULSE_STATE_DIR`). Keep it private. Preserve previous installed folders, saved workspaces and verified backups; do not delete any of them to fix a launch error.

### What to do if it does not open

| Short repair code | Safe action |
|---|---|
| `runtime_incomplete`, `runtime_unreadable`, `runtime_invalid` | Preserve the old installation; extract the complete verified package to a new folder. Verify the original archive. It is unsafe to attempt launching an incomplete/corrupt runtime. |
| `app_incomplete`, `ui_incomplete` | Application modules or required browser assets are missing or unreadable; extract the complete verified package. |
| `data_missing`, `data_invalid` | Main database absent/corrupt/empty/unverified; do not delete, overwrite or repair the only copy. Use a complete verified package or a separately reviewed backup. |
| `state_unavailable` | Check the existing local user state directory is writable. Preserve an existing file or folder; the app will not silently create a different profile. |
| `instance_busy`, `listener_unverified`, `listener_unavailable`, `stop_unverified` | Retry status or authenticated Stop; never terminate an unrelated process by port or PID. |
| `browser_unavailable` | Maintenance browser could not open; its own service was closed without a data change. Retry with a working default browser. |

The main application's bounded local `desktop.log` includes a short failure code, event, UTC, numeric OS error codes and lifecycle result only. No paths, raw questions, credentials or tokens are written. If the state directory cannot be written, the repair message is shown but a log cannot be recorded there. Never share `state.json`, which contains the local control secret. A runtime verification failure occurs before Python launches; normal GUI use shows a repair dialog, and `--no-browser` automation returns failure without a modal. Source archive authenticity and Windows unsigned-binary/SmartScreen handling remain separate operator concerns; bundled member hashes detect incomplete or corrupt runtime files, not a guarantee against replacement of the entire unsigned package.

For an operator checking the exact instance from the extracted folder, in PowerShell set the current directory to `app` and invoke `..\runtime\python.exe -B -m skillspulse.desktop status --no-browser`. This outputs authenticated process status; the actual chart and health endpoint separately confirm usable data/asset responses. A native start launcher is asynchronous; an early process failure can be propagated, but its initial exit code is not proof of eventual readiness. Silent native Stop/status wait for their own finite child operation. If the primary DB or UI asset is lost after start, intact runtime/application modules still permit authenticated Stop. Do not stop any other installation. If the runtime itself is missing or corrupt, preserve files and seek controlled recovery with the same verified runtime; do not use force-kill as a workaround.

## Developer build (source staging only)

The Windows portable route is independent from installed Python, npm, Node.js or cloud-model accounts. It uses the publisher's [Python 3.14.11 Windows embeddable package](https://www.python.org/downloads/release/python-31411/), 12,663,205 bytes, [exact ZIP](https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip) SHA-256 `52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964`. Original PSF license retained in runtime/LICENSE.txt. The public project source includes the launchers' C# source and original geometric icon. No model binaries included; optional AI retains the prior Qwen model's explicit size, licence and checksums in LOCAL-AI.md.

Build staging folder on any Python 3.10+ developer machine:

```bash
python tools/package_windows.py --runtime-zip /path/python-3.14.11-embed-amd64.zip --output /new/Skillspulse-Portable
```

Inside the fresh folder, Windows developer compiles the 4 narrow native x64 GUI launcher EXEs with the existing Windows .NET Framework `csc.exe` and included `launcher/Build-Launchers.ps1`. No third-party compiler installer, admin elevation, startup registration, firewall rule, unsigned binary signing bypass or arbitrary script policy change is required. If script policy disallows PS1, perform the explicit compiler command in that existing shell, no policy change. Build outputs are unsigned: do not claim SmartScreen will never warn. Independently verify hashes and inspect source. Release packaging must include the entire folder, not just a launcher.


## Windows acceptance checklist

- Extract into a fresh path containing spaces and/or Chinese text; verify `PACKAGE-MANIFEST.json` checksums. Compile and hash all launchers. Inspect actual PE x64 headers, no admin manifest. Keep originals in their prior directory.
- `SkillsPulse.exe --no-browser` launches through the same native EXE/Python runtime without taking over the user's desktop. Poll `..\runtime\python.exe -B -m skillspulse.desktop status --no-browser` from the `app` directory; root must be actual installed app. Verify internal localhost URL, `/api/overview`, `/api/question?q=NZ+unemployment+rate` are exact known values (5.7%, 2,270,691 filled jobs). Wrong token/foreign origin denied. Duplicate double-click reuses exact URL, no second server. A separate dummy listener on 8765 must remain untouched and app picks another port. Actual UI real Chrome tests as resources allow.
- `Stop SkillsPulse.exe --no-browser` cleanly stops only the verified instance; status false and old URL unreachable. Preserve other processes. Optional test `SkillsPulse AI.exe` without installed model should return to rules-only rather than download anything or silently misrepresent AI.
- Windows refresh: stop SkillsPulse, run `..\runtime\python.exe -B -m skillspulse.refresh check --deep` from `app`; only for the explicit reviewed rebuild workflow, run `..\runtime\python.exe -B -m skillspulse.refresh rebuild --backup data\prior.sqlite3` from the same directory. No automatic data change without explicit operation. On success, verify same source IDs and 37,081 actual observations; current database backup remains. If any step fails, do not replace the existing desktop shortcut or claim Windows release is complete.

Phase5 cloud staging is not a signed production installer. Native compile/test must occur on Windows, and physical Windows browser/device acceptance is a separate evidence gate. No root privileges or global installation; remove the portable folder only after stopping the app and preserving desired data backups.

Phase 5: verify the decision workspace using a temporary `SKILLSPULSE_STATE_DIR` for tests, save an official observation, save a comparison, stop and restart at a different occupied-port situation, and verify the same two original quarter/value references. Export and import a verified backup into separate empty test state; test stale revisions and reject invalid evidence. Never alter the user’s real workspace in acceptance tests. Real default user state is outside installed version folders; desktop update should preserve it.

Phase 6 extra acceptance: use a separate ephemeral Windows state directory. Seed a legitimate v1 workspace from the retained Phase5 application (actual saved official indicator), stop Phase5, start Phase6 and verify read-only preview, old file byte hash unchanged, explicit migrate, create/switch/rename two boards, save/compare, stale-tab refusal, actual CSV and offline HTML print, all-board backup into different empty temporary state, then stop/restart on a different localhost port. Check stable old v1 backup for rollback and ensure desktop update does not touch the actual user state. New visible runtime version 0.6; Windows exclusive listener/self-auth readiness fix remains unchanged.

Phase 7 extra Windows acceptance: use disposable database/state and actual 0.7 EXE. In the dashboard verify included data 2026-Q3 and publication 2026-12-08, three planned source dates, explicit no-due check (no network until due), actual safe diagnostic download excluding temporary workspace name/question/tokens/paths/ports, retry, restart and old workspace recovery. For maintenance test only in an independent copy, stop app, stage reviewed candidate, create review receipt, prove activation without it fails, explicitly activate with exact unchanged review then rollback from verified backup while preserving displaced bytes, deep reconcile every original data row. See [data operations](PHASE7-DATA-OPERATIONS.md). No user production file changes.


### Independent visual maintenance console (Phase 8)

The build script creates a fourth native executable, `SkillsPulse Maintenance.exe`. Stop the main application before opening it. See [operator guide](PHASE8-MAINTENANCE.md); no model, Node, admin or paid service is needed.


## Separate Census occupation reference and workforce brief
The package includes the unchanged seven quarterly raw source files and database plus a distinct pinned historical profile database and its original public CSV under `app/data/reference/`. The existing maintenance console only manages the reviewed quarterly database, not this separate reference file. Keep the prior installation and local workspaces untouched; replace the desktop shortcut only after independent actual native acceptance.

From the extracted candidate `app` folder, the included Python runtime can run `..\runtime\python.exe -B -m skillspulse.census_occupation --check`, validating all selected profile rows and raw checksum. The profile is separately frozen for each local server session; missing/tampered reference returns 503 for occupation endpoints, while unchanged quarterly data remains usable. No explicit new data download is needed for a complete verified package.

Open Occupation profile from Overview in actual browser, search software developer / 2613, select Waikato Region and optional Total New Zealand, check 2,286 / 38,946 and reference date 2023-03-07, export both digest-bound CSVs with source SHA and snapshot logical SHA; verify confidential cells stay unavailable and no quarterly count changes. Review the source evidence and limitations. Keep old application and exact data bytes for rollback. The profile does not alter saved evidence or activate a real customer deployment.
