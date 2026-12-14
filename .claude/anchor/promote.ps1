<#
promote.ps1 (step 4R): makes a pushed, reviewed commit of origin/main the one that runs.

Lives in the admin folder (C:\Program Files\ClaudeCode\system\promote.ps1) and refuses to run from anywhere else:
if it lived where an agent can write, an agent could change what Kyran runs elevated.
Kyran runs it elevated, after merging and pushing, only in the administrator account's own Windows session (Switch
user; INSTALL.md), never from the everyday account's desktop (it refuses there: F-4r-21):
    & "C:\Program Files\ClaudeCode\system\promote.ps1" -Commit <H>
H is the hash of the commit the Checker reviewed and Kyran merged (--ff-only) and pushed, written down and typed by
him; never read off GitHub or this script's output (agents may be able to push to main: F-4r-24).

What it does:
  1. Fetches main straight from GitHub into the admin folder's own copy of the repo (staging.git). Nothing is read
     from the live tree or from the user's git config, so an agent can't steer what gets promoted.
  2. Refuses unless -Commit is exactly the commit main points at on GitHub.
  3. Shows what changes (every commit since the last promote with its author, a diff stat of every file, the full
     diff of the hooks and of promote/install themselves, protected files, managed settings; red lines when
     promote.ps1 itself changes or a file goes back to how it was before the last promote) and waits for Kyran to
     type yes; a change to promote.ps1 needs a second answer, update.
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
    [switch]$AllowUserWritableAdminDirForTests,
    # Tests only: stand in for the desktop owner's SID, to show the refusal below (anyone able to pass parameters to
    # this script already runs code as the administrator, so it opens nothing).
    [string]$DesktopOwnerSidForTests = ""
)
$ErrorActionPreference = "Stop"
Set-StrictMode -Version 2

# --- environment hygiene: user-writable settings must not steer PowerShell or git in an elevated run ---
# Module folders this console may have loaded from: the variable as it came in, plus the Documents known folder's
# module folders, which PowerShell searches whatever the variable says (a parent window may have reset it: F-4r-19).
$docs = [Environment]::GetFolderPath("MyDocuments")
$userModulePath = (@("$env:PSModulePath".Split(";")) +
    @($(if ($docs) { "$docs\WindowsPowerShell\Modules"; "$docs\PowerShell\Modules" })) |
    Where-Object { $_ } | Select-Object -Unique) -join ";"
$env:PSModulePath = "$PSHOME\Modules"

# Everything this script prints passes through here: commit messages, file names and diffs come from the repo, and a
# control character (ESC, CSI, BEL) or a bidi override in them could redraw or hide lines of the summary Kyran reads
# before typing yes (F-4r-17). Each one is shown as a visible <U+XXXX> marker instead. Tab stays.
# The class is written in escapes only and the file is ASCII with a UTF-8 BOM, so Windows PowerShell 5.1 (which
# reads a BOM-less script as the ANSI code page) and PowerShell 7 read the same characters (F-4r-22).
function Protect-Text([string]$text) {
    return [regex]::Replace($text, "[\x00-\x08\x0B-\x1F\x7F-\x9F\u200E\u200F\u202A-\u202E\u2066-\u2069]",
        { param($m) "<U+{0:X4}>" -f [int][char]$m.Value })
}
function Write-Host {
    # Shadows the cmdlet for this whole script, so no line can skip Protect-Text.
    param([Parameter(Position = 0, ValueFromRemainingArguments = $true)]$Object, [ConsoleColor]$ForegroundColor)
    $text = Protect-Text ((@($Object) | ForEach-Object { "$_" }) -join " ")
    if ($PSBoundParameters.ContainsKey("ForegroundColor")) {
        Microsoft.PowerShell.Utility\Write-Host $text -ForegroundColor $ForegroundColor
    } else {
        Microsoft.PowerShell.Utility\Write-Host $text
    }
}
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
    if (@("claude.md", "claude.local.md", "agents.md", "stop") -contains $last) { return $true }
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

# --- 0c. only in the administrator account's own Windows session (F-4r-21) ---
# Elevated from the everyday account's desktop (Win+R, "Run as administrator", Ctrl+Shift+Enter), this window is fed
# by that desktop's clipboard and Run box, which any agent process running there can rewrite. In the administrator
# account's own session (Switch user) the desktop, clipboard and Run box are the administrator's. Whose desktop this
# is: the owner of Explorer in this process's session.
function Get-DesktopOwners {
    $sessionId = (Get-Process -Id $PID).SessionId
    $owners = @()
    foreach ($p in @(Get-CimInstance Win32_Process -Filter "Name='explorer.exe' AND SessionId=$sessionId" -ErrorAction SilentlyContinue)) {
        $o = Invoke-CimMethod -InputObject $p -MethodName GetOwnerSid -ErrorAction SilentlyContinue
        if ($o -and $o.ReturnValue -eq 0 -and $o.Sid) { $owners += "$($o.Sid)" }
    }
    return @($owners | Select-Object -Unique)
}
$mySid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$deskOwners = @(if ($DesktopOwnerSidForTests) { $DesktopOwnerSidForTests } else { Get-DesktopOwners })
if ($deskOwners.Count -eq 0 -or @($deskOwners | Where-Object { $_ -ne $mySid }).Count) {
    Stop-Promote ("this window runs on another account's desktop (desktop owner: " + $(if ($deskOwners.Count) { $deskOwners -join ", " } else { "unknown" }) +
        "; this window: $mySid). Run promote only in the administrator account's own session: Switch user, sign in as " +
        "the administrator account, open the administrator window there (INSTALL.md), and type the command there.")
}
Write-Host "  session: the administrator account's own desktop ($([Security.Principal.WindowsIdentity]::GetCurrent().Name))"

# --- 0a. this elevated process must not have loaded code the user account (and so any agent) can plant (F-4r-6) ---
# Profiler and OpenSSL variables load a DLL into a process; a module folder in Documents is searched before Windows'
# own modules when the console starts (PSReadLine), before this script can reset PSModulePath.
$loaders = @()
foreach ($scope in "Process", "User") {
    foreach ($e in ([Environment]::GetEnvironmentVariables($scope)).Keys) {
        if ("$e" -match "^(COR_ENABLE_PROFILING|COR_PROFILER|CORECLR_ENABLE_PROFILING|CORECLR_PROFILER|OPENSSL_)") { $loaders += "$scope variable $e" }
    }
}
# The system roots come from Windows' known folders, not from variables the user account can set (F-4r-18's class).
$systemModuleRoots = @("$PSHOME", [Environment]::GetFolderPath("ProgramFiles"), [Environment]::GetFolderPath("ProgramFilesX86"),
    [Environment]::GetFolderPath("Windows")) | Where-Object { $_ } | ForEach-Object { $_.TrimEnd("\") + "\" }
Write-Host "  user module folders checked: $($userModulePath.Replace(';', '; '))"
foreach ($dir in ("$userModulePath".Split(";") | Where-Object { $_ })) {
    $isSystem = $false
    foreach ($r in $systemModuleRoots) { if ($dir.StartsWith($r, [StringComparison]::OrdinalIgnoreCase)) { $isSystem = $true } }
    if (-not $isSystem -and (Test-Path -LiteralPath $dir) -and @(Get-ChildItem -LiteralPath $dir -Force -ErrorAction SilentlyContinue).Count) {
        $loaders += "user-writable PowerShell modules in $dir"
    }
}
if ($loaders.Count) {
    Stop-Promote ("this elevated window may already be running code from user-writable places: " + ($loaders -join "; ") +
        ". Remove them (and check who put them there), open a new elevated window, and run promote again.")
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
    Stop-Promote ("$Commit is not origin/main (GitHub's main is $main). If $Commit is the commit you reviewed, merged " +
        "and pushed, something was pushed to main after it: do NOT promote main's hash instead; find out who pushed what " +
        "(git log). If you haven't pushed yet, push, then promote the reviewed hash.")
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
    if (($cfg.PSObject.Properties.Name -contains "disable_auto_mode") -and $cfg.disable_auto_mode) {
        # Kyran's install option (install.ps1 -DisableAutoMode): no auto mode in any session on this PC.
        $rendered = $rendered -replace "^\s*\{", "{`n  `"disableAutoMode`": `"disable`","
    }
    try { $null = $rendered | ConvertFrom-Json } catch { Stop-Promote "the rendered managed settings are not valid JSON." }

    # --- 4. summary, then wait for yes ---
    $oldFiles = @{}
    $prevFiles = @{}
    $oldCommit = "(none: first promote)"
    $manifestPath = Join-Path $AdminDir "manifest.json"
    if (Test-Path -LiteralPath $manifestPath) {
        $old = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
        $oldCommit = $old.commit
        foreach ($p in $old.files.PSObject.Properties) { $oldFiles[$p.Name] = $p.Value }
        if (($old.PSObject.Properties.Name -contains "previous") -and $old.previous) {
            foreach ($p in $old.previous.files.PSObject.Properties) { $prevFiles[$p.Name] = $p.Value }
        }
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
    $curPromote = Join-Path $AdminDir "promote.ps1"
    $promoteChanged = (Get-FileHash -LiteralPath $curPromote).Hash -ne (Get-FileHash -LiteralPath $newPromote).Hash
    # Files this promote puts back the way they were before the last promote: a revert committed between merge and
    # promote (F-4r-11) looks exactly like this. Shown in red; Kyran decides.
    $undoes = @($changed + $removed + $added | Where-Object {
        $prevFiles.Count -and $oldFiles[$_] -ne $prevFiles[$_] -and $files[$_] -eq $prevFiles[$_] } | Sort-Object)

    # What changed, from git's view: every commit since the last promote, and every file it touches.
    $known = $oldCommit -match "^[0-9a-fA-F]{40}$"
    if ($known) {
        $ErrorActionPreference = "Continue"
        & $Git -C $staging cat-file -e "$oldCommit^{commit}" 2>$null
        $known = ($LASTEXITCODE -eq 0)
        $ErrorActionPreference = "Stop"
    }
    Write-Host ""
    if ($known) {
        $ErrorActionPreference = "Continue"
        & $Git -C $staging merge-base --is-ancestor $oldCommit $main 2>$null
        $ancestor = ($LASTEXITCODE -eq 0)
        $ErrorActionPreference = "Stop"
        if (-not $ancestor) {
            Write-Host "  WARNING: main no longer contains the last promoted commit $oldCommit (history was rewritten)." -ForegroundColor Red
        }
        Write-Host "COMMITS since the last promote ($oldCommit..$main):"
        foreach ($l in @(Invoke-Git -C $staging log --no-color "--format=  %h %ad %an <%ae>  %s" --date=short "$oldCommit..$main")) { Write-Host $l }
        Write-Host "FILES changed (every file, lines added/removed):"
        foreach ($l in @(Invoke-Git -C $staging -c core.quotepath=off diff --no-color "--stat=200,150" $oldCommit $main)) { Write-Host "  $l" }
        $runs = @(Invoke-Git -C $staging diff --no-color $oldCommit $main '--' .claude/anchor .claude/hooks ":(exclude).claude/hooks/test_*")
        if ($runs.Count) {
            Write-Host "FULL DIFF of what runs (hooks and anchor; the hooks run on every tool call, promote runs elevated):"
            foreach ($l in $runs) { Write-Host "  $l" }
        }
    } else {
        Write-Host "COMMITS (first promote, or the last promoted commit isn't on GitHub; the latest 20):"
        foreach ($l in @(Invoke-Git -C $staging log --no-color "--format=  %h %ad %an <%ae>  %s" --date=short -20 $main)) { Write-Host $l }
    }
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
    if ($promoteChanged) {
        Write-Host "  PROMOTE.PS1 ITSELF CHANGES: the new version is what you run elevated next time (see the full diff above)." -ForegroundColor Red
    }
    foreach ($r in $undoes) {
        Write-Host "  WARNING: $r goes back to how it was BEFORE the last promote (a revert committed between merge and promote?)" -ForegroundColor Red
    }
    # Sources Claude Code ranks with or above this file (docs, managed-settings page, 2026-12-13): an HKLM policy value
    # wins over the file outright; managed-settings.d\*.json merge over it. Only admins can write either; say so if any exist.
    $dropins = Join-Path (Split-Path $ManagedSettings -Parent) "managed-settings.d"
    if (Test-Path -LiteralPath $dropins) {
        foreach ($f in Get-ChildItem -LiteralPath $dropins -Filter "*.json" -File) { Write-Host "  WARNING: drop-in $($f.FullName) merges over these settings" -ForegroundColor Yellow }
    }
    if (Get-ItemProperty -Path "HKLM:\SOFTWARE\Policies\ClaudeCode" -Name Settings -ErrorAction SilentlyContinue) {
        Write-Host "  WARNING: HKLM\SOFTWARE\Policies\ClaudeCode\Settings exists; Claude Code uses it INSTEAD of this file" -ForegroundColor Yellow
    }
    # A user-level policy key is ignored while this file exists, but its presence means something (an agent?) wrote it.
    # Every loaded user hive is checked, not only HKCU: promote runs in the separate admin account, so HKCU is that
    # account's hive, while the agents run as the everyday account.
    $hives = @(Get-ChildItem -LiteralPath "Registry::HKEY_USERS" -ErrorAction SilentlyContinue |
        Where-Object { $_.PSChildName -notlike "*_Classes" } | ForEach-Object { $_.PSChildName })
    foreach ($h in $hives) {
        if (Test-Path -LiteralPath "Registry::HKEY_USERS\$h\SOFTWARE\Policies\ClaudeCode") {
            Write-Host "  WARNING: HKEY_USERS\$h\SOFTWARE\Policies\ClaudeCode exists (a user-level policy; ignored while this file exists). Find out who wrote it, then remove it." -ForegroundColor Yellow
        }
    }
    Write-Host ""
    $answer = Read-Host "Type yes to promote, anything else to stop"
    if ($answer -cne "yes") { Stop-Promote "not confirmed; nothing changed." }
    if ($promoteChanged) {
        $answer2 = Read-Host "promote.ps1 itself changes. Type update to accept the new promote.ps1, anything else to stop"
        if ($answer2 -cne "update") { Stop-Promote "the change to promote.ps1 was not accepted; nothing changed." }
    }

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
                            promoted_by = "$env:USERDOMAIN\$env:USERNAME"; files = [ordered]@{};
                            previous = [ordered]@{ commit = $oldCommit; files = [ordered]@{} } }
    foreach ($rel in ($files.Keys | Sort-Object)) { $manifest.files[$rel] = $files[$rel] }
    foreach ($rel in ($oldFiles.Keys | Sort-Object)) { $manifest.previous.files[$rel] = $oldFiles[$rel] }
    $utf8 = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText("$manifestPath.new", ($manifest | ConvertTo-Json -Depth 6), $utf8)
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
Write-Host "(NOT elevated) PowerShell window, signed in as the everyday account (not this administrator account):"
Write-Host "  '{}' | & `"$($cfg.python)`" -I -S -B `"$(Join-Path $AdminDir 'hooks\run_hook.py')`" effect_guard sync"
Write-Host "Managed settings take effect in Claude Code sessions started from now on."
exit 0
