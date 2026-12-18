# CBAM AIA1 Updater - one-click setup and start for an internal Windows Server.
# Run through start_server.bat (it asks for administrator rights).
#   first run : asks for password / API keys, installs Python + libraries, opens the firewall,
#               registers auto-start, starts the web app and shows the address to share.
#   later runs: starts (or re-shows) the running web app; reinstalls libraries only if they changed.
# Works with Windows PowerShell 5.1 (built into Windows Server 2016+).
param(
    [switch]$Service,      # used by the scheduled task at boot: no prompts, no browser
    [switch]$Reconfigure,  # ask the settings again (change_settings.bat)
    [switch]$Stop          # stop the web app (stop_server.bat)
)

$ErrorActionPreference = 'Stop'
$Root      = Split-Path -Parent $MyInvocation.MyCommand.Path
$EnvFile   = Join-Path $Root 'server.env'
$LogDir    = Join-Path $Root 'logs'
$PyDir     = Join-Path $Root 'python'
$Py        = Join-Path $PyDir 'tools\python.exe'
$VPy       = Join-Path $Root '.venv\Scripts\python.exe'
$TaskName  = 'CBAM AIA1 Updater'
$PyVersion = '3.13.17'   # official Python build published by the PSF on nuget.org
$PyUrl     = "https://api.nuget.org/v3-flatcontainer/python/$PyVersion/python.$PyVersion.nupkg"
$Placeholder = 'change-me-to-a-long-password'

Set-Location $Root
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$SetupLog = Join-Path $LogDir 'setup.log'

function Say([string]$msg, [string]$color = 'Gray') {
    Add-Content -Path $SetupLog -Value ("{0}  {1}" -f (Get-Date -Format s), $msg)
    if (-not $Service) { Write-Host $msg -ForegroundColor $color }
}

function Fail([string]$msg) {
    Say "ERROR: $msg" 'Red'
    if (-not $Service) { Write-Host ''; Read-Host 'Press Enter to close' | Out-Null }
    exit 1
}

function Read-EnvFile {
    $h = @{}
    if (Test-Path $EnvFile) {
        foreach ($line in Get-Content $EnvFile) {
            $t = $line.Trim()
            if ($t -eq '' -or $t.StartsWith('#')) { continue }
            $i = $t.IndexOf('=')
            if ($i -gt 0) { $h[$t.Substring(0, $i).Trim()] = $t.Substring($i + 1).Trim() }
        }
    }
    return $h
}

function Write-EnvFile($h) {
    $keys = 'APP_PASSWORD', 'ANTHROPIC_API_KEY', 'GEMINI_API_KEY', 'PORT', 'AUTOSTART', 'CBAM_KEEP_HOURS', 'HTTPS_PROXY', 'HTTP_PROXY'
    $out = @('# CBAM AIA1 Updater server settings. Readable by Administrators and SYSTEM only.',
             '# Edit with change_settings.bat (or edit here, then run start_server.bat again).')
    foreach ($k in $keys) { if ($h.ContainsKey($k)) { $out += "$k=$($h[$k])" } else { $out += "$k=" } }
    foreach ($k in $h.Keys) { if ($keys -notcontains $k) { $out += "$k=$($h[$k])" } }
    Set-Content -Path $EnvFile -Value $out -Encoding ASCII
    # Only Administrators and SYSTEM may read the file (it holds the password and API keys).
    & icacls $EnvFile /inheritance:r /grant:r '*S-1-5-32-544:F' '*S-1-5-18:F' | Out-Null
}

function Read-Secret([string]$prompt) {
    $s = Read-Host -Prompt $prompt -AsSecureString
    $b = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b) }
}

function Ask-Settings($h) {
    Write-Host ''
    Write-Host '=== CBAM AIA1 Updater - server settings ===' -ForegroundColor Cyan
    while ($true) {
        $p1 = Read-Secret 'Web page password for all users (min 8 characters)'
        if ($p1.Length -lt 8) { Write-Host 'Too short, use at least 8 characters.' -ForegroundColor Yellow; continue }
        if ($p1.Contains('=') -or $p1.Contains('#')) { Write-Host 'Please do not use = or #.' -ForegroundColor Yellow; continue }
        $p2 = Read-Secret 'Type the password again'
        if ($p1 -ne $p2) { Write-Host 'Passwords do not match.' -ForegroundColor Yellow; continue }
        $h['APP_PASSWORD'] = $p1
        break
    }
    Write-Host ''
    Write-Host 'AI keys (optional): press Enter to skip. You can also set them later on the web page (sidebar, API key).' -ForegroundColor Cyan
    $k = Read-Secret 'Claude API key (starts with sk-ant-)'
    if ($k) {
        if (-not $k.StartsWith('sk-ant-')) { Write-Host 'Note: Claude keys normally start with sk-ant-' -ForegroundColor Yellow }
        $h['ANTHROPIC_API_KEY'] = $k
    }
    $k = Read-Secret 'Gemini API key (starts with AIza or AQ.)'
    if ($k) {
        if (-not ($k.StartsWith('AIza') -or $k.StartsWith('AQ.'))) { Write-Host 'Note: Gemini keys normally start with AIza or AQ.' -ForegroundColor Yellow }
        $h['GEMINI_API_KEY'] = $k
    }
    $start = 8501
    if ($h['PORT'] -match '^\d{2,5}$') { $start = [int]$h['PORT'] }
    $port = $start
    if (-not (Test-OurApp $start) -and -not (Test-PortFree $start)) { $f = Find-FreePort $start; if ($f -gt 0) { $port = $f } }
    if ($port -ne $start) { Write-Host "Port $start is already used by another program; suggesting free port $port." -ForegroundColor Yellow }
    while ($true) {
        $a = Read-Host "Port [$port]"
        if (-not $a) { break }
        if ($a -notmatch '^\d{2,5}$' -or [int]$a -gt 65535) { Write-Host 'Not a port number.' -ForegroundColor Yellow; continue }
        if (-not (Test-OurApp ([int]$a)) -and -not (Test-PortFree ([int]$a))) { Write-Host "Port $a is in use, choose another." -ForegroundColor Yellow; continue }
        $port = [int]$a; break
    }
    $h['PORT'] = "$port"
    $a = Read-Host 'Start automatically when the server restarts? [Y/n]'
    $h['AUTOSTART'] = if ($a -match '^[nN]') { 'no' } else { 'yes' }
    if (-not $h['CBAM_KEEP_HOURS']) { $h['CBAM_KEEP_HOURS'] = '2' }
    Write-EnvFile $h
    Say 'Settings saved to server.env' 'Green'
    return $h
}

function Stop-App {
    $procs = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -and $_.CommandLine -like '*streamlit*' -and $_.ExecutablePath -like "$Root*" }
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
        Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    }
    foreach ($p in $procs) { Invoke-CimMethod -InputObject $p -MethodName Terminate | Out-Null }
    Start-Sleep -Seconds 2
}

function Test-Listening([int]$port) {
    return [bool](Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
}

function Get-PortOwner([int]$port) {
    $c = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $c) { return $null }
    return Get-CimInstance Win32_Process -Filter "ProcessId=$($c.OwningProcess)" -ErrorAction SilentlyContinue
}

function Test-OurApp([int]$port) {
    $p = Get-PortOwner $port
    return [bool]($p -and $p.CommandLine -like '*streamlit*' -and $p.ExecutablePath -like "$Root*")
}

function Test-PortFree([int]$port) {
    # A real bind test also catches ports Windows reserves (excluded port ranges).
    if (Test-Listening $port) { return $false }
    try {
        $l = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Any, $port)
        $l.Start(); $l.Stop(); return $true
    } catch { return $false }
}

function Find-FreePort([int]$start) {
    for ($p = $start; $p -lt $start + 500 -and $p -le 65535; $p++) { if (Test-PortFree $p) { return $p } }
    return 0
}

function Open-Firewall([int]$port) {
    try {
        Get-NetFirewallRule -DisplayName $TaskName -ErrorAction SilentlyContinue | Remove-NetFirewallRule
        New-NetFirewallRule -DisplayName $TaskName -Direction Inbound -Protocol TCP -LocalPort $port -Action Allow -Profile Any | Out-Null
        Say "Firewall opened for TCP port $port." 'Green'
    } catch { Say "Could not change the firewall: $($_.Exception.Message)" 'Yellow' }
}

function Show-Addresses([int]$port) {
    $names = @($env:COMPUTERNAME)
    try { $fqdn = [System.Net.Dns]::GetHostEntry('').HostName; if ($fqdn -and $names -notcontains $fqdn) { $names += $fqdn } } catch {}
    $ips = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } |
        Select-Object -ExpandProperty IPAddress
    Write-Host ''
    Write-Host '==============================================================' -ForegroundColor Green
    Write-Host ' CBAM AIA1 Updater is running. Users open one of these:' -ForegroundColor Green
    foreach ($n in $names + $ips) { Write-Host ("   http://{0}:{1}" -f $n, $port) -ForegroundColor White }
    Write-Host '==============================================================' -ForegroundColor Green
}

# ------------------------------------------------------------------ stop
if ($Stop) {
    Stop-App
    Say 'CBAM AIA1 Updater stopped.' 'Green'
    if (-not $Service) { Read-Host 'Press Enter to close' | Out-Null }
    exit 0
}

# ------------------------------------------------------------------ settings
$cfg = Read-EnvFile
$needAsk = $Reconfigure -or (-not $cfg['APP_PASSWORD']) -or ($cfg['APP_PASSWORD'] -eq $Placeholder)
if ($needAsk) {
    if ($Service) { Fail 'server.env has no APP_PASSWORD. Run start_server.bat once by hand.' }
    $cfg = Ask-Settings $cfg
    if ($Reconfigure) { Stop-App }
}
$Port = 8501
if ($cfg['PORT']) { $Port = [int]$cfg['PORT'] }

# Make the settings visible to pip and to the web app.
foreach ($k in $cfg.Keys) { if ($cfg[$k]) { [Environment]::SetEnvironmentVariable($k, $cfg[$k], 'Process') } }
[Environment]::SetEnvironmentVariable('CBAM_SERVER', '1', 'Process')
[Environment]::SetEnvironmentVariable('CBAM_WORK_DIR', (Join-Path $Root 'work'), 'Process')
$proxy = $cfg['HTTPS_PROXY']

# ------------------------------------------------------------------ port: ours, free, or taken by something else?
if (-not (Test-OurApp $Port) -and -not (Test-PortFree $Port)) {
    $owner = Get-PortOwner $Port
    $who = if ($owner) { "$($owner.Name) (PID $($owner.ProcessId))" } else { 'Windows / another program' }
    $new = Find-FreePort ($Port + 1)
    if ($new -eq 0) { Fail "Port $Port is used by $who and no free port was found." }
    Say "Port $Port is already used by $who. Switching to free port $new and saving it in server.env." 'Yellow'
    $Port = $new
    $cfg['PORT'] = "$new"
    Write-EnvFile $cfg
    Open-Firewall $Port
}

# ------------------------------------------------------------------ already running?
if (Test-OurApp $Port) {
    if ($Service) { exit 0 }
    Show-Addresses $Port
    Start-Process "http://localhost:$Port"
    Read-Host 'Already running. Press Enter to close this window (the web app keeps running)' | Out-Null
    exit 0
}

# ------------------------------------------------------------------ Python
Get-ChildItem -Path $Root -Recurse -File -ErrorAction SilentlyContinue | Unblock-File -ErrorAction SilentlyContinue
if (-not (Test-Path $Py)) {
    Say "Downloading Python $PyVersion (one time)..." 'Cyan'
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $zip = Join-Path $env:TEMP "python.$PyVersion.zip"
    $iw = @{ Uri = $PyUrl; OutFile = $zip; UseBasicParsing = $true }
    if ($proxy) { $iw['Proxy'] = $proxy; $iw['ProxyUseDefaultCredentials'] = $true }
    try { Invoke-WebRequest @iw } catch { Fail "Cannot download Python from api.nuget.org: $($_.Exception.Message). If the server uses a proxy, set HTTPS_PROXY in server.env." }
    if (Test-Path $PyDir) { Remove-Item -Recurse -Force $PyDir }
    Expand-Archive -Path $zip -DestinationPath $PyDir -Force
    Remove-Item $zip -Force
    if (-not (Test-Path $Py)) { Fail 'Python package did not contain tools\python.exe' }
    Say 'Python installed.' 'Green'
}

# ------------------------------------------------------------------ libraries
$ErrorActionPreference = 'Continue'   # pip writes progress to stderr
if (-not (Test-Path $VPy)) {
    Say 'Creating the program environment...' 'Cyan'
    & $Py -m venv (Join-Path $Root '.venv')
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $VPy)) { Fail 'Could not create .venv' }
}
$req = Join-Path $Root 'requirements.txt'
$mark = Join-Path $Root '.venv\requirements.sha256'
$hash = (Get-FileHash $req -Algorithm SHA256).Hash
$have = if (Test-Path $mark) { (Get-Content $mark -Raw).Trim() } else { '' }
if ($hash -ne $have) {
    Say 'Installing libraries (first run or after an update, a few minutes)...' 'Cyan'
    $pipLog = Join-Path $LogDir 'pip.log'
    & $VPy -m pip install --disable-pip-version-check --upgrade pip *>> $pipLog
    & $VPy -m pip install --disable-pip-version-check -r $req *>> $pipLog
    if ($LASTEXITCODE -ne 0) { Fail "Library installation failed, see $pipLog. If the server uses a proxy, set HTTPS_PROXY in server.env." }
    Set-Content -Path $mark -Value $hash -Encoding ASCII
    Say 'Libraries installed.' 'Green'
}
$ErrorActionPreference = 'Stop'

# ------------------------------------------------------------------ web settings file (API keys saved from the page)
$WebCfg = Join-Path $Root 'config.local.json'
if (-not (Test-Path $WebCfg)) { Set-Content -Path $WebCfg -Value '{}' -Encoding ASCII }
& icacls $WebCfg /inheritance:r /grant:r '*S-1-5-32-544:F' '*S-1-5-18:F' | Out-Null

# ------------------------------------------------------------------ firewall + auto-start (admin)
if (-not $Service) {
    Open-Firewall $Port

    $existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($cfg['AUTOSTART'] -ne 'no') {
        $action = New-ScheduledTaskAction -Execute 'powershell.exe' -WorkingDirectory $Root `
            -Argument ("-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"{0}`" -Service" -f (Join-Path $Root 'server_setup.ps1'))
        $trigger = New-ScheduledTaskTrigger -AtStartup
        $principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
        $settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 `
            -RestartInterval (New-TimeSpan -Minutes 1) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
        Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
        Say 'Auto-start at server boot is on.' 'Green'
    } elseif ($existing) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Say 'Auto-start at server boot is off.' 'Yellow'
    }
}

# ------------------------------------------------------------------ run
# Start-Process in Windows PowerShell 5.1 does not quote array items, so build the line ourselves.
$stArgs = ('-m streamlit run "{0}" --server.address 0.0.0.0 --server.port {1} --server.headless true --server.fileWatcherType none' -f (Join-Path $Root 'app.py'), $Port)
$outLog = Join-Path $LogDir 'server.log'
$errLog = Join-Path $LogDir 'server.err.log'

if ($Service) {
    # Scheduled task: keep the process in the foreground so the task stays "running".
    $p = Start-Process -FilePath $VPy -ArgumentList $stArgs -WorkingDirectory $Root -NoNewWindow -PassThru `
        -RedirectStandardOutput $outLog -RedirectStandardError $errLog
    $p.WaitForExit()
    exit $p.ExitCode
}

if ($cfg['AUTOSTART'] -ne 'no') {
    Say 'Starting the web app in the background...' 'Cyan'
    Start-ScheduledTask -TaskName $TaskName
} else {
    $p = Start-Process -FilePath $VPy -ArgumentList $stArgs -WorkingDirectory $Root -NoNewWindow -PassThru `
        -RedirectStandardOutput $outLog -RedirectStandardError $errLog
}

$ok = $false
for ($i = 0; $i -lt 60; $i++) { if (Test-Listening $Port) { $ok = $true; break }; Start-Sleep -Seconds 1 }
if (-not $ok) { Fail "The web app did not start within 60 seconds. See $errLog" }

Show-Addresses $Port
Start-Process "http://localhost:$Port"
if ($cfg['AUTOSTART'] -ne 'no') {
    Write-Host ' It keeps running in the background and after restarts. You can close this window.' -ForegroundColor Green
    Write-Host ' To stop it: stop_server.bat   To change password/keys: change_settings.bat' -ForegroundColor Gray
    Read-Host 'Press Enter to close' | Out-Null
} else {
    Write-Host ' Keep this window open. Closing it stops the web app.' -ForegroundColor Yellow
    $p.WaitForExit()
}
