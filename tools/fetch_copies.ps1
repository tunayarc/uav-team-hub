<#
.SYNOPSIS
Fetches the encrypted copies of the site from the server. Guide: docs/DEPLOY.md, chapter 9

.DESCRIPTION
Downloads every copy that is not in the folder yet, over SFTP. A copy that is already here is
never overwritten or deleted, whatever the server offers under its name. It ends with an
error when the newest copy is more than two days old: then the nightly job does not work.

.EXAMPLE
.\tools\fetch_copies.ps1 -Server uav.example.org -Folder D:\uav-copies
#>
# Plain ASCII, and no syntax newer than Windows PowerShell 5.1.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9.-]+$')][string]$Server,
    [Parameter(Mandatory)][string]$Folder,
    [string]$Key = (Join-Path $HOME '.ssh\uavhub_copy'),
    [ValidateRange(1, 65535)][int]$Port = 22
)
$ErrorActionPreference = 'Stop'
trap { Write-Host "$_" -ForegroundColor Red; exit 1 }
$Name = 'uav-hub-\d{8}T\d{6}Z\.zip\.age'

if (-not (Test-Path -LiteralPath $Key)) { throw "There is no key at $Key." }
if (-not (Test-Path -LiteralPath $Folder)) { New-Item -ItemType Directory -Path $Folder | Out-Null }
$Folder = (Resolve-Path -LiteralPath $Folder).ProviderPath

function Invoke-Sftp([string[]]$Commands) {
    $batch = [IO.Path]::GetTempFileName()
    try {
        [IO.File]::WriteAllLines($batch, $Commands)
        # The server must be known already, from the first connection by hand.
        & sftp.exe -q -b $batch -P $Port -i $Key -o IdentitiesOnly=yes `
            -o StrictHostKeyChecking=yes -o ConnectTimeout=20 "uavhub-copy@$Server"
        if ($LASTEXITCODE) { throw "The server did not answer as expected (sftp: $LASTEXITCODE)." }
    }
    finally { Remove-Item -LiteralPath $batch }
}

$there = @(Invoke-Sftp 'ls -1 outbox' | ForEach-Object {
        if ($_ -match "^outbox/($Name)\s*$") { $Matches[1] }
    } | Sort-Object -Unique)
if (-not $there) { throw 'There is no copy on the server. Does the nightly job run?' }

$new = @($there | Where-Object { -not (Test-Path -LiteralPath (Join-Path $Folder $_)) })
foreach ($copy in $new) {
    $part = Join-Path $Folder "$copy.part"
    Invoke-Sftp "get `"outbox/$copy`" `"$($part -replace '\\', '/')`"" | Out-Null
    Move-Item -LiteralPath $part -Destination (Join-Path $Folder $copy)
    Write-Host "Fetched $copy"
}
Write-Host "$($new.Count) new, $($there.Count) on the server, all in $Folder"

$stamp = $there[-1].Substring(8, 16)
$made = [datetime]::ParseExact($stamp, "yyyyMMdd'T'HHmmss'Z'", [cultureinfo]::InvariantCulture,
    [Globalization.DateTimeStyles]'AssumeUniversal, AdjustToUniversal')
if (([datetime]::UtcNow - $made).TotalDays -gt 2) {
    throw "The newest copy is from $($made.ToString('yyyy-MM-dd')). Tell the people who run the server."
}
