---
name: intra-service
description: Use when building, deploying or changing a board, page or data program on intra.ramsden-international.com (vsprod / rivsprod01) — a new /<board>/ page, its CGI, its Apache conf in the Intra repo, its portal card, or a vault password it needs at runtime as www-data. Also when someone asks "why is this a service, not a CGI".
---

# Intra service

`https://intra.ramsden-international.com/` is Apache 2.4 on **vsprod** (= rivsprod01, `ssh vsprod`;
`matt@rivsprod01` for the Intra deploy). A board is a folder:

    /var/www/html/intra/<board>/html/      the page
    /var/www/html/intra/<board>/cgi-bin/   its data program

The **Intra repo** (`C:\Sprout\Intra`, its README is the authority) owns each board's Apache conf
(`conf/<board>.conf`) and the portal (`portal/portal.json`). The board's own repo owns its page, its
program and its deploy. For TinyWeb CGIs on RIVSPROD02 and the old dw portal, see `ri-service-toolkit`;
for the pogs ProxyPass setup, `Reverse Proxy Deployment`.

## A CGI, not a service

The data program is a **CGI**: Apache (mod_cgid, enabled) runs it as `www-data` once per request, and
nothing runs between visits. Matt's decision (2026-12-07): a resident systemd service held 157 MB idle
for a board used a few times a month. Insomniass, Helga, SurveyDonkey and the Waitrose scorecard are
services from before this; don't copy them (Slipway was one too, until it moved to the pattern below).
A service is only for something that must hold state or keep a connection between requests, and then
say why. **A slow cache is not a reason for a service**: put it in files and rebuild them with a timer
(next section).

A self-contained single-file .NET 9 CGI answers through Apache in about 0.25 s (measured
2026-12-07), so start-up cost is no reason for a service.

**Worked example: Leipzig** (`C:\Sprout\Leipzig`): `example-board.conf` and
`example-deploy-vsprod.ps1` in this folder are its conf and deploy, and `Program.cs`'s `Cgi()` is
the request shape (route in `PATH_INFO`, `Status:` header, upload body from stdin).

## A CGI with a slow cache: files and a timer

When part of the data is too slow to read per request but changes slowly, the CGI still holds nothing:
the cache lives in **files**, and a **systemd timer** rebuilds them. **Worked example: Slipway**
(`C:\Sprout\Slipway`, 2026-12-07): its product checks and customer-ban tags take ~45-50 s to read from
Exportmaster. As a service it sat at 254 MB idle; now a oneshot runs about 50 s an hour.

- **The files:** `/var/lib/<board>/<name>.json`, www-data's. Write beside the file and rename over it
  (`File.Move(temp, path, overwrite: true)`), so a request never reads half a file. Slipway's
  `CacheFile.cs`; `SLIPWAY_CACHE_DIR` overrides the folder, `%TEMP%` on Windows for local runs.
- **The rebuild:** the same exe with `--refresh`, from `<board>-refresh.service` (`Type=oneshot`,
  `User=www-data`, `TimeoutStartSec` generous) started by `<board>-refresh.timer` (`OnCalendar=hourly`,
  `Persistent=true`). Give the unit the CGI's environment as `Environment=` lines:
  `CREDENTIALS_DIRECTORY=/etc/kdbx`, `CGILOG_ROOT`, `DOTNET_BUNDLE_EXTRACT_BASE_DIR`. Chestnut logs it
  as a `schedule` run by itself (no `REQUEST_METHOD`). Slipway's `linux/slipway-refresh.*`.
- **A request** reads the files and fetches live only what they can't answer (Slipway: a product never
  seen before), so a new row is never served unchecked. With no file at all (first ever request) it
  builds the cache live and saves it. Log a warning when a file is older than a few runs: the timer has
  stopped.
- **Per-request data stays live.** Only the slow, slow-changing part is cached.
- **The deploy** installs both units, `systemctl enable --now <board>-refresh.timer`, then
  `systemctl start <board>-refresh.service` (a oneshot, so it waits), and only then smokes, so the
  caches match the build being tested.
- **Line endings:** the units are copied from the working tree, and Git on Windows checks out CRLF;
  systemd then reads `ExecStart=...exe\r`. Add `.gitattributes` with `*.service text eol=lf` and
  `*.timer text eol=lf`.
- **Cost:** start-up plus reading the files. Slipway's board went from 4.4-5.7 s (warm service) to
  5.5-6.6 s (CGI reading an 11 MB file); its lines tab, which reads no cache, was unchanged at 4.5-5 s.

## Vault passwords as www-data

- The master password is **`/etc/kdbx/kdbx-services`**, `root:www-data` 0440, on vsprod (since
  2026-12-07) and beast (since 2026-09). Never print it; compare with `cmp`.
- **C# (KdbxCredentials):** on Linux it reads only `$CREDENTIALS_DIRECTORY/<key>`, so the conf sets
  `SetEnv CREDENTIALS_DIRECTORY /etc/kdbx`. Without it: `PermissionDeniedException ... not running
  under a systemd unit`.
- **Shell / Python:** `/usr/local/bin/kdbx-getfield <vault> kdbx-services <group/title> <field>`
  finds `/etc/kdbx/kdbx-services` by itself.
- Vault path on Linux: `/mnt/RIVSPROD02_RI_SERVICES/Credentials/ServicePasswords.kdbx` (www-data can
  read it). Entries and fields: the **Credentials** skill.
- Also in `/etc/kdbx`: `services-master` (the same password, `root:matt`) and `kdbx-master` (for
  `MasterPasswords.kdbx` on RIVSTS05, `root:matt`). Not for CGIs.

## The conf

`SetEnv` in a `<Location /<board>/cgi-bin/>` block: `CREDENTIALS_DIRECTORY /etc/kdbx`,
`CGILOG_ROOT /var/log/ri-services` (Chestnut, trigger `http` detected from `REQUEST_METHOD`) and
`DOTNET_BUNDLE_EXTRACT_BASE_DIR /var/cache/<board>/bundle` (www-data's home `/var/www` is not where
.NET may unpack). `ScriptAliasMatch ^/<board>/cgi-bin(/.*)?$ .../cgi-bin/<Prog>.exe$1` gives one exe
several routes as `PATH_INFO`. The page's `AliasMatch` must exclude `cgi-bin/`.

## Deploying

1. The board's own deploy (`linux/deploy-vsprod.ps1`): publish linux-x64 self-contained single-file,
   check the ELF header, install as www-data, make `/var/lib/<board>` (anything it writes),
   `/var/log/ri-services/<board>` and `/var/cache/<board>/bundle` www-data's, hash-verify, smoke
   **through Apache**, then `register-deploy.sh` and `record-deploy.sh` from
   `/mnt/RIVSPROD02_RI_SERVICES/Scripts` (artefacts `linux-cgi|<exe>||<program>`, `html|<page>`).
   Plus a `deploy.mk` for Monarch.
2. The Intra side: add `conf/<board>.conf`, list it in Intra's `deploy.mk`, add the card to
   `portal/portal.json` (section `Apps`, one catalogue-style line), commit, **push** (its deploy pulls
   from Gitea), then `ssh matt@rivsprod01 'cd /nonreplicated/Git/Intra && git pull --ff-only -q &&
   ./deploy/deploy.sh'`. It configtests before reloading and restores on failure.
3. On a new board, step 1's smoke fails at the page until step 2 is done: run 1, then 2, then 1
   again to smoke and record. The portal generator fetches every card's URL, so a card for a board
   not yet deployed is marked dead.

## Gotchas

- `Microsoft.Data.SqlClient` throws "Globalization Invariant Mode is not supported": don't set
  `InvariantGlobalization`. vsprod has ICU.
- X3's SQL Server (`X3/sagex3`, 10.80.42.21, database `sagex3`, schema from the entry's Notes) is
  reachable from vsprod; use `TrustServerCertificate=true`, `Encrypt=false`.
- Pages log in through Helga (`/helga/emhash.js`, POST `/helga/cgi-bin/Helga.exe` with `code` and
  `hash`, user kept in `sessionStorage.emUser`). That gates the page only: the CGI does not check
  who is asking.
- Request headers reach a CGI as `HTTP_<NAME>` (`X-File-Name` → `HTTP_X_FILE_NAME`).
- Moving a service to a CGI: disable and remove the unit, then `systemctl reset-failed <unit>`, or
  it lingers as failed (it exits non-zero on SIGTERM). The board is down between the two deploys:
  the board's deploy removes the service, but Apache keeps proxying to its port (503) until the
  Intra deploy swaps the conf's `ProxyPass` for `ScriptAliasMatch`. Run the board's deploy (its smoke
  fails at the data route), then Intra's, then the board's again to smoke and record. Slipway's took
  about three minutes.
