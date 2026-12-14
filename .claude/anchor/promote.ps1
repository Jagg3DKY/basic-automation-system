<#
promote.ps1 (step 4R): makes a pushed, reviewed commit of origin/main the one that runs.

Lives in the admin folder (C:\Program Files\ClaudeCode\system\promote.ps1) and refuses to run from anywhere else:
if it lived where an agent can write, an agent could change what Kyran runs elevated.
Kyran runs it elevated, after merging and pushing:
    & "C:\Program Files\ClaudeCode\system\promote.ps1" -Commit <full commit hash of origin/main>

What it does:
  1. Fetches main straight from GitHub into the admin folder's own copy of the repo (staging.git). Nothing is read
     from the live tree or from the user's git config, so an agent can't steer what gets promoted.
  2. Refuses unless -Commit is exactly the commit main points at on GitHub.
  3. Shows what changes (hooks, protected files, managed settings) and waits for Kyran to type yes.
  4. Writes the admin folder: hooks\, approved\ + manifest.json (the approved copy of every protected file),
     promote.ps1 itself, and the managed settings. Logs who, when, which commit to promote-log.txt.
  5. Does NOT write the live tree (an elevated write could be steered by a junction an agent planted). The effect
     check makes the live tree match the new admin copy at the next tool call, as the user; or run the sync line
     printed at the end from a normal (not elevated) window.
#>
param(
    [Parameter(Mandatory = $true)][string]$Commit,
    [string]$AdminDir = "C:\Program Files\ClaudeCode\system",
    [string]$ManagedSettings = "C:\Program Files\ClaudeCode\managed-settings.json",
    [switch]$AllowUserWritableAdminDirForTests
)
$ErrorActionPreference = "Stop"
Set-StrictMode -Version 2

# --- environment hygiene: user-writable settings must not steer PowerShell or git in an elevated run ---
$env:PSModulePath = "$PSHOME\Modules"
Get-ChildItem env: | Where-Object { $_.Name -like "GIT_*" -or $_.Name -like "XDG_*" } |
    ForEach-Object { Remove-Item -LiteralPath "env:$($_.Name)" }
$env:GIT_CONFIG_GLOBAL = Join-Path $AdminDir "gitconfig"   # admin-only; may not exist (git then reads no global config)
$env:GIT_TERMINAL_PROMPT = "0"
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)   # read git output as UTF-8

function Stop-Promote([string]$why) {
    Write-Host ""
    Write-Host "PROMOTE REFUSED: $why" -ForegroundColor Red
    exit 1
}

$ProtectedDirs = @("protocols", "rules", ".claude")
function Test-Protected([string]$rel) {
    $parts = @($rel.ToLowerInvariant().Split("/") | Where-Object { $_ -ne "" -and $_ -ne "." })
    if ($parts.Count -eq 0) { return $false }
    $last = $parts[$parts.Count - 1]
    if ($last -eq "claude.md" -or $last -eq "stop") { return $true }
    foreach ($p in $parts) { if ($ProtectedDirs -contains $p) { return $true } }
    return $false
}

function Get-NormalHash([byte[]]$bytes) {
    # Same hash as effect_guard.digest: CRLF normalized to LF, sha256, lowercase hex.
    $out = New-Object System.IO.MemoryStream
    for ($i = 0; $i -lt $bytes.Length; $i++) {
        if ($bytes[$i] -eq 13 -and ($i + 1) -lt $bytes.Length -and $bytes[$i + 1] -eq 10) { continue }
        $out.WriteByte($bytes[$i])
    }
    $sha = [System.Security.Cryptography.SHA256]::Create()
    return (-join ($sha.ComputeHash($out.ToArray()) | ForEach-Object { $_.ToString("x2") }))
}

$TrustedSids = @("S-1-5-18", "S-1-5-32-544", "S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464")
function Get-WriteHolders([string]$path) {
    # Identities other than SYSTEM / Administrators / TrustedInstaller that own or can write $path.
    $acl = Get-Acl -LiteralPath $path
    $bad = @()
    try { $owner = (New-Object System.Security.Principal.NTAccount($acl.Owner)).Translate([System.Security.Principal.SecurityIdentifier]).Value }
    catch { $owner = $acl.Owner }
    if ($TrustedSids -notcontains $owner) { $bad += "owner $($acl.Owner)" }
    $write = [System.Security.AccessControl.FileSystemRights]"WriteData, AppendData, WriteExtendedAttributes, WriteAttributes, Delete, DeleteSubdirectoriesAndFiles, ChangePermissions, TakeOwnership"
    foreach ($r in $acl.Access) {
        if ($r.AccessControlType -ne "Allow") { continue }
        if (($r.FileSystemRights -band $write) -eq 0) { continue }
        try { $sid = $r.IdentityReference.Translate([System.Security.Principal.SecurityIdentifier]).Value }
        catch { $sid = "$($r.IdentityReference)" }
        if ($TrustedSids -notcontains $sid -and $sid -ne "S-1-3-0") { $bad += "$($r.IdentityReference) can write" }  # S-1-3-0 CREATOR OWNER: only for creators, and Users cannot create here
    }
    return $bad
}

# --- 0. where this runs, and the admin folder's own config ---
$AdminDir = [System.IO.Path]::GetFullPath($AdminDir)
$self = [System.IO.Path]::GetFullPath($PSCommandPath)
if ($self -ine (Join-Path $AdminDir "promote.ps1")) {
    Stop-Promote "promote.ps1 must run from the admin folder ($AdminDir), not from $self."
}
$cfgPath = Join-Path $AdminDir "anchor.json"
if (-not (Test-Path -LiteralPath $cfgPath)) { Stop-Promote "no $cfgPath (run install.ps1 first)." }
$cfg = Get-Content -LiteralPath $cfgPath -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($k in "live_root", "repo_url", "python", "git", "bash") {
    if (-not ($cfg.PSObject.Properties.Name -contains $k) -or -not $cfg.$k) { Stop-Promote "anchor.json has no '$k'." }
}
$Git = $cfg.git
if (-not $AllowUserWritableAdminDirForTests) {
    $holders = @()
    foreach ($p in @($AdminDir, (Split-Path $AdminDir -Parent), (Split-Path $cfg.python -Parent), (Split-Path $Git -Parent))) {
        $holders += @(Get-WriteHolders $p | ForEach-Object { "${p}: $_" })
    }
    if ($holders.Count) { Stop-Promote ("not admin-only: " + ($holders -join "; ")) }
}

function Invoke-Git {
    # Windows PowerShell turns a native command's stderr into errors under "Stop"; judge git by its exit code only.
    # stdout is the result; stderr only goes into the message when git fails.
    $ErrorActionPreference = "Continue"
    $errFile = Join-Path $AdminDir "git-stderr.txt"
    $out = @(& $Git @args 2> $errFile)
    $code = $LASTEXITCODE
    $err = if (Test-Path -LiteralPath $errFile) { (Get-Content -LiteralPath $errFile -Raw); Remove-Item -LiteralPath $errFile -Force } else { "" }
    if ($code -ne 0) { Stop-Promote ("git " + ($args -join " ") + " failed: $err") }
    return $out
}

# --- 1. fetch main from GitHub into the admin folder's own repo ---
$staging = Join-Path $AdminDir "staging.git"
if (-not (Test-Path -LiteralPath $staging)) {
    Invoke-Git clone --bare --quiet $cfg.repo_url $staging | Out-Null
}
Invoke-Git -C $staging fetch --quiet --no-tags $cfg.repo_url "+refs/heads/main:refs/heads/main" | Out-Null
$main = ((Invoke-Git -C $staging rev-parse --verify "refs/heads/main^{commit}") | Out-String).Trim()

# --- 2. the commit must be main on GitHub ---
if ($Commit -notmatch "^[0-9a-fA-F]{40}$") { Stop-Promote "give the full 40-character commit hash (got '$Commit')." }
if ($Commit.ToLowerInvariant() -ne $main.ToLowerInvariant()) {
    Stop-Promote "$Commit is not origin/main. main on GitHub is $main. Merge and push first, then promote that commit."
}

# --- 3. build the new admin content from that commit (never from the live tree) ---
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$build = Join-Path $AdminDir "build-$stamp"
New-Item -ItemType Directory -Path $build | Out-Null
try {
    Invoke-Git --git-dir=$staging --work-tree=$build -c core.autocrlf=false -c core.symlinks=false checkout -f $main -- . | Out-Null
    $tree = @(Invoke-Git -C $staging -c core.quotepath=off ls-tree -r --full-tree $main)
    $files = @{}
    foreach ($line in $tree) {
        $meta, $rel = "$line".Split("`t", 2)
        $mode = $meta.Split(" ")[0]
        if (-not (Test-Protected $rel) -or $rel.ToLowerInvariant() -eq "stop") { continue }
        if ($mode -ne "100644" -and $mode -ne "100755") { Stop-Promote "protected path '$rel' is not a plain file (mode $mode)." }
        $bytes = [System.IO.File]::ReadAllBytes((Join-Path $build $rel))
        $files[$rel] = Get-NormalHash $bytes
    }
    $hooksSrc = Join-Path $build ".claude\hooks"
    $hookFiles = @(Get-ChildItem -LiteralPath $hooksSrc -Filter "*.py" -File | Where-Object { $_.Name -notlike "test_*" })
    foreach ($req in "run_hook.py", "_common.py", "effect_guard.py") {
        if (-not ($hookFiles.Name -contains $req)) { Stop-Promote "the commit has no .claude/hooks/$req." }
    }
    $template = Join-Path $build ".claude\anchor\managed-settings.template.json"
    $newPromote = Join-Path $build ".claude\anchor\promote.ps1"
    if (-not (Test-Path -LiteralPath $template)) { Stop-Promote "the commit has no .claude/anchor/managed-settings.template.json." }
    if (-not (Test-Path -LiteralPath $newPromote)) { Stop-Promote "the commit has no .claude/anchor/promote.ps1." }
    $slash = { param($p) ($p -replace "\\", "/") }
    $rendered = (Get-Content -LiteralPath $template -Raw -Encoding UTF8).
        Replace("{{PYTHON}}", (& $slash $cfg.python)).Replace("{{ADMIN}}", (& $slash $AdminDir)).Replace("{{BASH}}", (& $slash $cfg.bash))
    try { $null = $rendered | ConvertFrom-Json } catch { Stop-Promote "the rendered managed settings are not valid JSON." }

    # --- 4. summary, then wait for yes ---
    $oldFiles = @{}
    $oldCommit = "(none: first promote)"
    $manifestPath = Join-Path $AdminDir "manifest.json"
    if (Test-Path -LiteralPath $manifestPath) {
        $old = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
        $oldCommit = $old.commit
        foreach ($p in $old.files.PSObject.Properties) { $oldFiles[$p.Name] = $p.Value }
    }
    $added = @($files.Keys | Where-Object { -not $oldFiles.ContainsKey($_) } | Sort-Object)
    $removed = @($oldFiles.Keys | Where-Object { -not $files.ContainsKey($_) } | Sort-Object)
    $changed = @($files.Keys | Where-Object { $oldFiles.ContainsKey($_) -and $oldFiles[$_] -ne $files[$_] } | Sort-Object)
    $hooksDir = Join-Path $AdminDir "hooks"
    $hookChanges = @()
    foreach ($h in $hookFiles) {
        $cur = Join-Path $hooksDir $h.Name
        if (-not (Test-Path -LiteralPath $cur)) { $hookChanges += "+ $($h.Name)" }
        elseif ((Get-FileHash -LiteralPath $cur).Hash -ne (Get-FileHash -LiteralPath $h.FullName).Hash) { $hookChanges += "~ $($h.Name)" }
    }
    if (Test-Path -LiteralPath $hooksDir) {
        foreach ($h in Get-ChildItem -LiteralPath $hooksDir -File) {
            if (-not ($hookFiles.Name -contains $h.Name)) { $hookChanges += "- $($h.Name)" }
        }
    }
    $msChanged = -not (Test-Path -LiteralPath $ManagedSettings) -or
        ((Get-Content -LiteralPath $ManagedSettings -Raw -Encoding UTF8) -ne $rendered)

    Write-Host ""
    Write-Host "PROMOTE  $oldCommit  ->  $main"
    Write-Host "  admin folder:      $AdminDir"
    Write-Host "  live tree:         $($cfg.live_root)  (catches up at the next tool call)"
    Write-Host "  protected files:   $($files.Count) in total; $($added.Count) new, $($changed.Count) changed, $($removed.Count) removed"
    foreach ($r in $added) { Write-Host "      + $r" }
    foreach ($r in $changed) { Write-Host "      ~ $r" }
    foreach ($r in $removed) { Write-Host "      - $r" }
    Write-Host "  hooks:             $(if ($hookChanges.Count) { $hookChanges -join ', ' } else { 'unchanged' })"
    Write-Host "  managed settings:  $(if ($msChanged) { "CHANGED ($ManagedSettings)" } else { 'unchanged' })"
    # Sources Claude Code ranks with or above this file (docs, managed-settings page, 2026-12-13): an HKLM policy value
    # wins over the file outright; managed-settings.d\*.json merge over it. Only admins can write either; say so if any exist.
    $dropins = Join-Path (Split-Path $ManagedSettings -Parent) "managed-settings.d"
    if (Test-Path -LiteralPath $dropins) {
        foreach ($f in Get-ChildItem -LiteralPath $dropins -Filter "*.json" -File) { Write-Host "  WARNING: drop-in $($f.FullName) merges over these settings" -ForegroundColor Yellow }
    }
    if (Get-ItemProperty -Path "HKLM:\SOFTWARE\Policies\ClaudeCode" -Name Settings -ErrorAction SilentlyContinue) {
        Write-Host "  WARNING: HKLM\SOFTWARE\Policies\ClaudeCode\Settings exists; Claude Code uses it INSTEAD of this file" -ForegroundColor Yellow
    }
    # HKCU is user-writable: ignored while this file exists, but its presence means something (an agent?) wrote it.
    if (Test-Path -LiteralPath "HKCU:\SOFTWARE\Policies\ClaudeCode") {
        Write-Host "  WARNING: HKCU\SOFTWARE\Policies\ClaudeCode exists (user-writable; ignored while this file exists). Find out who wrote it, then remove it." -ForegroundColor Yellow
    }
    Write-Host ""
    $answer = Read-Host "Type yes to promote, anything else to stop"
    if ($answer -cne "yes") { Stop-Promote "not confirmed; nothing changed." }

    # --- 5. write the admin folder: new copies beside the old, then swap ---
    $newApproved = Join-Path $AdminDir "approved.new"
    $newHooks = Join-Path $AdminDir "hooks.new"
    foreach ($d in $newApproved, $newHooks) { if (Test-Path -LiteralPath $d) { Remove-Item -LiteralPath $d -Recurse -Force } }
    foreach ($rel in $files.Keys) {
        $dest = Join-Path $newApproved $rel
        New-Item -ItemType Directory -Force -Path (Split-Path $dest -Parent) | Out-Null
        Copy-Item -LiteralPath (Join-Path $build $rel) -Destination $dest
    }
    New-Item -ItemType Directory -Path $newHooks | Out-Null
    foreach ($h in $hookFiles) { Copy-Item -LiteralPath $h.FullName -Destination (Join-Path $newHooks $h.Name) }
    $manifest = [ordered]@{ commit = $main; promoted_at = (Get-Date -Format "yyyy-MM-ddTHH:mm:ss");
                            promoted_by = "$env:USERDOMAIN\$env:USERNAME"; files = [ordered]@{} }
    foreach ($rel in ($files.Keys | Sort-Object)) { $manifest.files[$rel] = $files[$rel] }
    $utf8 = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText("$manifestPath.new", ($manifest | ConvertTo-Json -Depth 4), $utf8)
    [System.IO.File]::WriteAllText("$ManagedSettings.new", $rendered, $utf8)

    foreach ($pair in @(@($hooksDir, $newHooks), @((Join-Path $AdminDir "approved"), $newApproved))) {
        $cur, $new = $pair
        if (Test-Path -LiteralPath $cur) {
            $old = "$cur.old-$stamp"
            Move-Item -LiteralPath $cur -Destination $old
            Move-Item -LiteralPath $new -Destination $cur
            Remove-Item -LiteralPath $old -Recurse -Force
        } else {
            Move-Item -LiteralPath $new -Destination $cur
        }
    }
    Move-Item -LiteralPath "$manifestPath.new" -Destination $manifestPath -Force
    Copy-Item -LiteralPath $newPromote -Destination (Join-Path $AdminDir "promote.ps1.new") -Force
    Move-Item -LiteralPath (Join-Path $AdminDir "promote.ps1.new") -Destination (Join-Path $AdminDir "promote.ps1") -Force
    Move-Item -LiteralPath "$ManagedSettings.new" -Destination $ManagedSettings -Force

    $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  $env:USERDOMAIN\$env:USERNAME  promoted $main (from $oldCommit): " +
            "$($files.Count) protected files ($($added.Count) new, $($changed.Count) changed, $($removed.Count) removed); " +
            "hooks $(if ($hookChanges.Count) { $hookChanges -join ' ' } else { 'unchanged' }); managed settings $(if ($msChanged) { 'changed' } else { 'unchanged' })"
    Add-Content -LiteralPath (Join-Path $AdminDir "promote-log.txt") -Value $line -Encoding UTF8
}
finally {
    if (Test-Path -LiteralPath $build) { Remove-Item -LiteralPath $build -Recurse -Force }
}

Write-Host ""
Write-Host "PROMOTED $main." -ForegroundColor Green
Write-Host "The live tree catches up at the next tool call in any Claude Code session. To do it now, from a normal"
Write-Host "(NOT elevated) PowerShell window:"
Write-Host "  '{}' | & `"$($cfg.python)`" -I -S -B `"$(Join-Path $AdminDir 'hooks\run_hook.py')`" effect_guard sync"
Write-Host "Managed settings take effect in Claude Code sessions started from now on."
exit 0
