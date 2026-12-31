# Windows x64 portable build and real validation guide

The Windows portable route is independent from installed Python, npm, Node.js or cloud-model accounts. It uses the publisher's [Python 3.14.11 Windows embeddable package](https://www.python.org/downloads/release/python-31411/), 12,663,205 bytes, [exact ZIP](https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip) SHA-256 `52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964`. Original PSF license retained in runtime/LICENSE.txt. The private project source includes the launchers' C# source and original geometric icon. No model binaries included; optional AI retains the prior Qwen model's explicit size, licence and checksums in LOCAL-AI.md.

Build staging folder on any Python 3.10+ developer machine:

```bash
python tools/package_windows.py --runtime-zip /path/python-3.14.11-embed-amd64.zip --output /new/Skillspulse-Portable
```

Inside the fresh folder, Windows developer compiles the 3 narrow native x64 GUI launcher EXEs with the existing Windows .NET Framework `csc.exe` and included `launcher/Build-Launchers.ps1`. No third-party compiler installer, admin elevation, startup registration, firewall rule, unsigned binary signing bypass or arbitrary script policy change is required. If script policy disallows PS1, perform the explicit compiler command in that existing shell, no policy change. Build outputs are unsigned: do not claim SmartScreen will never warn. Independently verify hashes and inspect source. Release packaging must include the entire folder, not just a launcher.

## User workflow after actual Windows approval

1. Extract the complete portable folder into a writable directory. Double-click **SkillsPulse.exe**. It starts a single loopback-only instance with the included pythonw.exe, opens the default browser, and reuses only an authenticated matching running instance. Port 8765 is preferred; if occupied by another process, an unused port is chosen without interfering with that process.
2. Closing the browser does not stop the local service; double-click **Stop SkillsPulse.exe** to request authenticated clean shutdown. No forced PID kills or other app closures.
3. **SkillsPulse AI.exe** is optional. If you want it, obtain the exact free and licensed Qwen GGUF and llama.cpp Windows CPU runtime per LOCAL-AI.md. Put the model at `models\qwen2.5-0.5b-instruct-q4_k_m.gguf` and extracted llama-server.exe plus accompanying DLLs under `models\llama\`. Stop the standard instance before opening AI. If missing/unavailable, the app warns and falls back to rules. No automatic large download; no paid API. CPU model ~469 MiB, runtime ZIP ~27.8 MB. Model performance and memory on a real Windows device require separate validation.
4. Local per-user instance descriptor and OS locks are not learning data; they are stored under `%LOCALAPPDATA%\SkillsPulseNZ` (or an explicitly configured `SKILLSPULSE_STATE_DIR`). Only the matching instance is verified; the random loopback control secret is not exposed through the browser or report. Bounded rolling `desktop.log` lifecycle diagnostics include UTC event, status, selected port and numeric OS error code only, not raw question, credentials or personal paths. State file can be stale after interruption; new OS lease owner safely replaces it. No personal data or raw user questions are persisted.

## Windows acceptance checklist

- Extract into a fresh path containing spaces and/or Chinese text; verify `PACKAGE-MANIFEST.json` checksums. Compile and hash all launchers. Inspect actual PE x64 headers, no admin manifest. Keep originals in their prior directory.
- `SkillsPulse.exe --no-browser` launches through the same native EXE/Python runtime without taking over the user's desktop. Poll `runtime\python.exe -B -m skillspulse.desktop status --no-browser` from the `app` directory; root must be actual installed app. Verify internal localhost URL, `/api/overview`, `/api/question?q=NZ+unemployment+rate` are exact known values (5.7%, 2,270,691 filled jobs). Wrong token/foreign origin denied. Duplicate double-click reuses exact URL, no second server. A separate dummy listener on 8765 must remain untouched and app picks another port. Actual UI real Chrome tests as resources allow.
- `Stop SkillsPulse.exe --no-browser` cleanly stops only the verified instance; status false and old URL unreachable. Preserve other processes. Optional test `SkillsPulse AI.exe` without installed model should return to rules-only rather than download anything or silently misrepresent AI.
- Windows refresh: stop SkillsPulse, run `runtime\python.exe -B -m skillspulse.refresh check --deep` from `app`; optionally `rebuild --backup data\prior.sqlite3`. No automatic data change without explicit operation. On success, verify same source IDs and 37,081 actual observations; current database backup remains. If any step fails, do not replace the existing desktop shortcut or claim Windows release is complete.

Phase4 cloud staging is not a signed production installer. Native compile/test must occur on Windows, and physical Windows browser/device acceptance is a separate evidence gate. No root privileges or global installation; remove the portable folder only after stopping the app and preserving desired data backups.
