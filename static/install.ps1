# SlenderEngine resilient Windows PowerShell installer (PowerShell 5.1+ / 7+).
# Zero curl or wget dependencies: uses built-in .NET HttpWebRequest over TLS 1.2+.
# Usage: irm https://slenderengine.com/install.ps1 | iex
& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'

    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    } catch { }

    $feed = if ($env:SLENDER_FEED) { $env:SLENDER_FEED.TrimEnd('/') } else { 'https://slenderengine.com/releases/latest' }
    if (-not $feed.StartsWith('https://')) {
        throw "SLENDER_FEED must use https:// (got: $feed)"
    }
    if ([Environment]::OSVersion.Platform -ne 'Win32NT') {
        throw 'This is the Windows installer; on Linux or macOS use /install.'
    }
    $arch = if ($env:PROCESSOR_ARCHITEW6432) { $env:PROCESSOR_ARCHITEW6432 } else { $env:PROCESSOR_ARCHITECTURE }
    if ($arch -ne 'AMD64') {
        throw "Unsupported Windows architecture '$arch' (x64 / AMD64 required)."
    }

    $platform = 'windows-x86_64'
    $dataDir = if ($env:SLENDER_DATA_DIR) { $env:SLENDER_DATA_DIR } else { Join-Path $env:LOCALAPPDATA 'SlenderEngine' }
    $work = Join-Path ([IO.Path]::GetTempPath()) ('slender-install-' + [Guid]::NewGuid().ToString('N').Substring(0, 8))
    New-Item -ItemType Directory -Path $work | Out-Null

    function Download-Https([string]$url, [string]$outFile) {
        $req = [Net.WebRequest]::Create($url)
        $req.Timeout = 15000
        if ($req -is [Net.HttpWebRequest]) {
            $req.ReadWriteTimeout = 60000
            $req.UserAgent = 'slenderengine-installer'
        }
        $resp = $req.GetResponse()
        try {
            $stream = $resp.GetResponseStream()
            $fs = [IO.File]::Create($outFile)
            try {
                $buf = New-Object byte[] 1048576
                while (($n = $stream.Read($buf, 0, $buf.Length)) -gt 0) { $fs.Write($buf, 0, $n) }
            } finally { $fs.Dispose(); $stream.Dispose() }
        } finally { $resp.Dispose() }
    }

    try {
        Write-Host 'SlenderEngine Windows Installer'
        Write-Host "  Platform: $platform"
        Write-Host "  Feed:     $feed"

        $manifestPath = Join-Path $work 'install-manifest.txt'
        Download-Https "$feed/install-manifest.txt" $manifestPath

        $entryLine = Get-Content $manifestPath | Where-Object { $_ -match "^$platform\s+" } | Select-Object -First 1
        if (-not $entryLine) { throw "No package entry for '$platform' in install-manifest.txt." }

        $parts = $entryLine.Trim() -split '\s+'
        if ($parts.Length -lt 3) { throw "Malformed manifest line for '$platform'." }
        $archive = $parts[1]
        $expectedSha = $parts[2].ToLowerInvariant()
        if ($archive -match '[/\\]|\.\.') { throw "Unsafe archive filename in manifest: $archive" }

        $archivePath = Join-Path $work $archive
        Write-Host "  Downloading $archive ..."
        Download-Https "$feed/$archive" $archivePath

        $actualSha = (Get-FileHash -Path $archivePath -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($actualSha -ne $expectedSha) {
            throw "SHA-256 mismatch for $archive (expected $expectedSha, got $actualSha)."
        }
        Write-Host "  SHA-256 verified: $actualSha"

        $targetDir = Join-Path $dataDir 'current'
        New-Item -ItemType Directory -Force -Path $targetDir | Out-Null
        if ($archive.EndsWith('.zip')) {
            Expand-Archive -Path $archivePath -DestinationPath $targetDir -Force
        } else {
            tar -xzf $archivePath -C $targetDir
        }

        $binDir = Join-Path $targetDir 'bin'
        if ((Test-Path $binDir) -and (-not $env:SLENDER_NO_PATH)) {
            $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true)
            try {
                $raw = $key.GetValue('Path', '', [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
                $kind = try { $key.GetValueKind('Path') } catch { [Microsoft.Win32.RegistryValueKind]::ExpandString }
                $items = ($raw -split ';') | ForEach-Object { $_.Trim() } | Where-Object { $_ }
                if ($items -notcontains $binDir) {
                    $newPath = if ($raw.Trim() -eq '') { $binDir } elseif ($raw.EndsWith(';')) { $raw + $binDir } else { $raw + ';' + $binDir }
                    $key.SetValue('Path', $newPath, $kind)
                }
            } finally { $key.Close() }
        }

        Write-Host "Installed SlenderEngine to $targetDir"
        Write-Host 'Open a new terminal and run: slender launch --plan'
    } finally {
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $work
    }
}
