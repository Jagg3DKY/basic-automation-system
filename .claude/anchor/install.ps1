<#
install.ps1 (step 4R): one-time setup of the admin folder. Kyran runs it by hand, elevated, from the copy that was
checked out of GitHub's main into the admin folder (see INSTALL.md), never from the live tree or a working copy.

It:
  1. checks it runs elevated, and that Python and Git live in admin-only folders (a user-writable interpreter would
     let an agent change what the hooks do);
  2. locks C:\Program Files\ClaudeCode down: owner Administrators; SYSTEM and Administrators full control; Users
     read and run only; no inherited or CREATOR OWNER entries;
  3. writes anchor.json (live tree, repo URL, python, git, bash, fallback folder, the auto-mode choice) and copies
     promote.ps1 into the admin folder.
Then Kyran runs promote.ps1 for main's commit (INSTALL.md, step 5). Install changes nothing in Claude Code until
promote writes managed-settings.json.
#>
param(
    [string]$Root = "C:\Program Files\ClaudeCode",
    [string]$LiveRoot = "C:\Users\kyran\system",
    [string]$RepoUrl = "https://github.com/Jagg3DKY/basic-automation-system.git",
    [string]$Python = "C:\Program Files\Python313\python.exe",
    [string]$Git = "C:\Program Files\Git\cmd\git.exe",
    [string]$Bash = "C:\Program Files\Git\bin\bash.exe",
    # Where the effect check keeps copies and its log when the live tree's quarantine\ or notes\ can't be used.
    # Default: <the live tree's user profile>\AppData\Local\ClaudeSystem (never inside the live tree).
    [string]$FallbackDir = "",
    # Kyran's choice: no auto mode in any Claude Code session on this PC (managed disableAutoMode). Off by default.
    [switch]$DisableAutoMode
)
$ErrorActionPreference = "Stop"
$env:PSModulePath = "$PSHOME\Modules"

function Stop-Install([string]$why) { Write-Host "INSTALL STOPPED: $why" -ForegroundColor Red; exit 1 }

$me = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Stop-Install "not elevated. Open the administrator window as INSTALL.md shows (in the administrator account's own session) and run it again."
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
$deskOwners = @(Get-DesktopOwners)
if ($deskOwners.Count -eq 0 -or @($deskOwners | Where-Object { $_ -ne $mySid }).Count) {
    Stop-Install "this window runs on another account's desktop. Install only in the administrator account's own session: Switch user, sign in as the administrator account, open the administrator window there (INSTALL.md)."
}
foreach ($exe in $Python, $Git, $Bash) {
    if (-not (Test-Path -LiteralPath $exe)) { Stop-Install "$exe not found." }
}
$TrustedSids = @("S-1-5-18", "S-1-5-32-544", "S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464")
$write = [System.Security.AccessControl.FileSystemRights]"WriteData, AppendData, WriteExtendedAttributes, WriteAttributes, Delete, DeleteSubdirectoriesAndFiles, ChangePermissions, TakeOwnership"
foreach ($dir in (Split-Path $Python -Parent), (Split-Path $Git -Parent), (Split-Path $Bash -Parent)) {
    foreach ($r in (Get-Acl -LiteralPath $dir).Access) {
        if ($r.AccessControlType -ne "Allow" -or ($r.FileSystemRights -band $write) -eq 0) { continue }
        $sid = $r.IdentityReference.Translate([System.Security.Principal.SecurityIdentifier]).Value
        if ($TrustedSids -notcontains $sid -and $sid -ne "S-1-3-0") {
            Stop-Install "$dir is writable by $($r.IdentityReference). Install Python for all users (winget install --id Python.Python.3.13 --scope machine) and point -Python at it."
        }
    }
}
$live = [System.IO.Path]::GetFullPath($LiveRoot)
if (-not (Test-Path -LiteralPath (Join-Path $live ".git"))) { Stop-Install "$live is not the live tree (no .git)." }
if (-not $FallbackDir) { $FallbackDir = Join-Path (Split-Path $live -Parent) "AppData\Local\ClaudeSystem" }
$FallbackDir = [System.IO.Path]::GetFullPath($FallbackDir)
if ($FallbackDir.StartsWith($live.TrimEnd("\") + "\", [StringComparison]::OrdinalIgnoreCase)) {
    Stop-Install "-FallbackDir $FallbackDir is inside the live tree."
}

$sys = Join-Path $Root "system"
New-Item -ItemType Directory -Force -Path $sys | Out-Null
# Lock the folder down. /inheritance:r drops inherited entries (incl. CREATOR OWNER); /grant:r sets exactly these.
& icacls $Root /inheritance:r /grant:r "*S-1-5-18:(OI)(CI)F" "*S-1-5-32-544:(OI)(CI)F" "*S-1-5-32-545:(OI)(CI)RX" /T /C /Q | Out-Null
if ($LASTEXITCODE -ne 0) { Stop-Install "icacls could not set the folder permissions." }
& icacls $Root /setowner "*S-1-5-32-544" /T /C /Q | Out-Null
if ($LASTEXITCODE -ne 0) { Stop-Install "icacls could not set the owner." }

$cfg = [ordered]@{
    live_root = ($live -replace "\\", "/"); repo_url = $RepoUrl; python = ($Python -replace "\\", "/");
    git = $Git; bash = ($Bash -replace "\\", "/"); budget_s = 10;
    fallback_dir = ($FallbackDir -replace "\\", "/"); disable_auto_mode = [bool]$DisableAutoMode
}
$utf8 = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText((Join-Path $sys "anchor.json"), ($cfg | ConvertTo-Json), $utf8)
Copy-Item -LiteralPath (Join-Path $PSScriptRoot "promote.ps1") -Destination (Join-Path $sys "promote.ps1") -Force
& icacls $Root /setowner "*S-1-5-32-544" /T /C /Q | Out-Null   # new files inherit the entries set above

Write-Host ""
Write-Host "Admin folder ready: $sys" -ForegroundColor Green
& icacls $Root
Write-Host "Next (INSTALL.md): run promote.ps1 with -Commit <main's full commit hash>, as INSTALL.md shows."
exit 0
