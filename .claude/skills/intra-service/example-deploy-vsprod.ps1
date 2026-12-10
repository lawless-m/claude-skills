# The deploy: Leipzig on vsprod, served by Apache, after Slipway's linux/deploy-vsprod.ps1.
#   https://intra.ramsden-international.com/leipzig/  ->  /var/www/html/intra/leipzig/
#     html/     the board (leipzig.html), which uses Helga's login and emhash.js from /helga/
#     cgi-bin/  Leipzig built for linux-x64, keeping the name Leipzig.exe, a CGI: Apache runs it as
#               www-data once per request, nothing runs between requests
#   /var/lib/leipzig/uploads   the uploaded DHL sheets, www-data's; never touched by a deploy
# The vault's master password: /etc/kdbx/kdbx-services (root:www-data 0440, as on beast), which the
# library reads because the conf sets CREDENTIALS_DIRECTORY=/etc/kdbx. This script checks it is there;
# it never writes it.
# Apache's routing belongs to the Intra repo (conf/leipzig.conf) and ships with its deploy, not this one.
# Usage: pwsh -File linux/deploy-vsprod.ps1 [-AllowDirty] [-Note "why"]
param([switch]$AllowDirty, [string]$Note = '')
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot
Set-Location $repo
$hostName = 'vsprod'
$root = '/var/www/html/intra/leipzig'
$base = 'https://intra.ramsden-international.com/leipzig/'

if (-not $AllowDirty -and (git status --porcelain --untracked-files=no)) { throw 'Uncommitted changes; commit first (or -AllowDirty).' }
$sha = git rev-parse HEAD

$out = Join-Path $repo 'tmp/linux-publish'
if (Test-Path $out) { Remove-Item -Recurse -Force $out }
dotnet publish src/Leipzig -c Release -r linux-x64 "-p:PublishDir=$out/" -v q -m:1
if ($LASTEXITCODE) { throw 'publish failed' }
$elf = Join-Path $out 'Leipzig'
$head = [IO.File]::ReadAllBytes($elf)[0..3]
if (-not ($head[0] -eq 0x7F -and $head[1] -eq 0x45 -and $head[2] -eq 0x4C -and $head[3] -eq 0x46)) { throw "$elf is not a Linux (ELF) binary" }

# What goes where: [local file, remote path].
$files = @(
    @($elf, "$root/cgi-bin/Leipzig.exe"),
    @('web/leipzig.html', "$root/html/leipzig.html")
)
$exeBefore = ((ssh $hostName "sha256sum $root/cgi-bin/Leipzig.exe 2>/dev/null") -split '\s+')[0]

# The CGI runs as www-data, which must be able to read the master password.
ssh $hostName 'sudo -n -u www-data test -r /etc/kdbx/kdbx-services'
if ($LASTEXITCODE) { throw '/etc/kdbx/kdbx-services is missing or www-data cannot read it' }

# The board's folders, and its runtime ones: the uploads, Chestnut's logs and .NET's unpacked native libraries.
ssh $hostName "sudo install -d -o www-data -g www-data -m 755 $root $root/html $root/cgi-bin /var/lib/leipzig /var/lib/leipzig/uploads /var/log/ri-services/leipzig /var/cache/leipzig /var/cache/leipzig/bundle"
if ($LASTEXITCODE) { throw 'could not make the folders' }

foreach ($f in $files) {
    scp -q $f[0] "${hostName}:/tmp/leipzig-$(Split-Path $f[1] -Leaf).new"
    if ($LASTEXITCODE) { throw "copy failed: $($f[0])" }
}
# Install as www-data's, then rename into place: the running service keeps its file until the restart.
$moves = ($files | ForEach-Object {
    $leaf = Split-Path $_[1] -Leaf
    "sudo install -o www-data -g www-data -m $(if ($leaf -eq 'Leipzig.exe') { 755 } else { 644 }) /tmp/leipzig-$leaf.new '$($_[1]).new' && sudo mv -f '$($_[1]).new' '$($_[1])' && rm -f /tmp/leipzig-$leaf.new"
}) -join ' && '
ssh $hostName $moves
if ($LASTEXITCODE) { throw 'install into place failed' }

# Verify every copy by hash.
$remote = @{}
foreach ($line in (ssh $hostName "sha256sum $($files.ForEach({ $_[1] }) -join ' ')")) {
    $hash, $path = $line -split '\s+', 2
    $remote[$path] = $hash.ToUpper()
}
$bad = @($files | Where-Object { (Get-FileHash $_[0] -Algorithm SHA256).Hash -ne $remote[$_[1]] })
if ($bad) { throw "hash mismatch: $($bad.ForEach({ $_[1] }) -join ', ')" }
Write-Host "copied and hash-verified $($files.Count) files to ${hostName}:$root"

# Leipzig was a systemd service until 2026-12-07; take the unit away if it is still there.
ssh $hostName 'if [ -e /etc/systemd/system/leipzig.service ]; then sudo systemctl disable --now leipzig && sudo rm -f /etc/systemd/system/leipzig.service && sudo systemctl daemon-reload && (sudo systemctl reset-failed leipzig.service || true) && echo "removed leipzig.service"; fi'
if ($LASTEXITCODE) { throw 'could not remove the old leipzig.service' }

# Smoke test through Apache: the page, the uploads list, and with an upload there, the newest board
# (which reaches RIVSEM01 and X3, so it proves the vault and both logins work from the CGI).
function Expect($what, $status, [hashtable]$req) {
    $r = Invoke-WebRequest @req -SkipHttpErrorCheck -TimeoutSec 180
    if ($r.StatusCode -ne $status) { throw "$what answered $($r.StatusCode), expected $status" }
    Write-Host "  $what -> $($r.StatusCode)"
    $r
}
$page = Expect 'page' 200 @{ Uri = $base }
if ($page.Content -notmatch 'DHL Charges - Leipzig') { throw 'the page is not leipzig.html' }
$list = (Expect 'uploads' 200 @{ Uri = "${base}cgi-bin/uploads" }).Content | ConvertFrom-Json
$smoke = "page 200, uploads 200 ($($list.uploads.Count))"
if ($list.uploads.Count -gt 0) {
    $id = $list.uploads[0].id
    $board = (Expect "board $id" 200 @{ Uri = "${base}cgi-bin/board?id=$id" }).Content | ConvertFrom-Json
    Write-Host "  board shipments: $($board.shipments.Count)"
    $smoke += ", board 200 with $($board.shipments.Count) shipments"
}

# Record the deploy and register the board (the Linux side of the drift board).
$exeAfter = $remote["$root/cgi-bin/Leipzig.exe"].ToLower()
$subject = git log -1 --format=%s
$recordNote = "Commit ${sha}: $subject. Smoke: $smoke. $Note".Trim()
$scripts = '/mnt/RIVSPROD02_RI_SERVICES/Scripts'
$artefacts = @("linux-cgi|$root/cgi-bin/Leipzig.exe||leipzig", "html|$root/html/leipzig.html")
$register = "sh $scripts/register-deploy.sh --program Leipzig " + (($artefacts | ForEach-Object { "--artefact '$_'" }) -join ' ')
ssh $hostName $register
if ($LASTEXITCODE) { throw 'register-deploy failed' }
ssh $hostName "DEPLOY_INBOX=/mnt/RIVSPROD02_RI_SERVICES/Outputs/deploy-inbox sh $scripts/record-deploy.sh Leipzig $exeAfter Leipzig '$exeBefore' '$($recordNote -replace "'", '')'"
if ($LASTEXITCODE) { throw 'record-deploy failed' }
Write-Host "recorded and registered; version $sha"
