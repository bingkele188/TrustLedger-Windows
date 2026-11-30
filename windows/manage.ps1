param(
    [ValidateSet('Install','Start','Stop','Status','Diagnose')]
    [string]$Action = 'Start',
    [string]$Distro = 'Ubuntu-24.04'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$OutputEncoding = New-Object System.Text.UTF8Encoding($false)
[Console]::OutputEncoding = $OutputEncoding
$SourceRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$AllowUbuntuFallback = -not $PSBoundParameters.ContainsKey('Distro')

function Require-Distro {
    if (-not (Get-Command wsl.exe -ErrorAction SilentlyContinue)) {
        throw '找不到 WSL。请在管理员 PowerShell 中运行 wsl --install -d Ubuntu-24.04。'
    }
    # Windows PowerShell treats redirected native stderr as an error record.
    $ErrorActionPreference = 'Continue'
    $listing = (& wsl.exe --list --verbose 2>&1 | Out-String).Replace([string][char]0, '')
    $code = $LASTEXITCODE
    if ($code -ne 0) {
        Write-Host $listing.Trim()
        if ($listing -match '0x80070422') {
            Write-Host '如果服务显示 Disabled，请将对应服务的启动类型设为 Manual，再执行 Start-Service -Name <服务名>。'
            throw 'WSL 服务可能被禁用。请在管理员 PowerShell 中运行 Get-Service -Name WslService,LxssManager -ErrorAction SilentlyContinue，检查启动类型后再启动对应服务。'
        }
        throw '无法列出 WSL 发行版。请先在 PowerShell 运行 wsl -l -v，并检查上方的原始错误。'
    }
    $candidates = @($Distro)
    if ($AllowUbuntuFallback) {
        $candidates += 'Ubuntu'
    }
    foreach ($candidate in $candidates) {
        $pattern = '(?m)^\s*\*?\s*' + [Regex]::Escape($candidate) + '\s+\S+\s+([12])\s*$'
        if ($listing -notmatch $pattern) { continue }
        $wslVersion = $Matches[1]
        if ($wslVersion -ne '2') {
            Write-Host "$candidate 使用 WSL $wslVersion。可运行 wsl --set-version $candidate 2。"
            continue
        }
        $release = & wsl.exe -d $candidate --exec cat /etc/os-release
        if ($LASTEXITCODE -ne 0) {
            throw "无法读取 $candidate 的系统版本。请先打开该 Ubuntu 实例并完成用户初始化。"
        }
        $releaseText = ($release | Out-String).Replace([string][char]0, '')
        $versionMatch = [Regex]::Match($releaseText, '(?m)^VERSION_ID="?([^"\r\n]+)"?\r?$')
        $ubuntuVersion = $versionMatch.Groups[1].Value
        Write-Host "$candidate 使用 WSL $wslVersion，系统版本 $ubuntuVersion。"
        if ($releaseText -match '(?m)^ID="?ubuntu"?\r?$' -and $ubuntuVersion -eq '24.04') {
            return $candidate
        }
    }
    Write-Host $listing.Trim()
    throw '链证需要 Ubuntu 24.04（WSL2）。如尚未安装，请运行 wsl --install -d Ubuntu-24.04，然后打开新安装的 Ubuntu 完成初始化。'
}

try {
    $Distro = Require-Distro
    if ($Action -eq 'Install') {
        $linuxSource = (& wsl.exe -d $Distro --exec wslpath -a -u $SourceRoot | Out-String).Trim()
        if ($LASTEXITCODE -ne 0 -or -not $linuxSource.StartsWith('/')) {
            throw "安装路径转换失败：$SourceRoot。请确认该目录所在磁盘可从 Ubuntu 访问，并查看上方 wslpath 原始报错。"
        }
        & wsl.exe -d $Distro --exec python3 ($linuxSource + '/scripts/install-wsl.py') --source $linuxSource
        if ($LASTEXITCODE -ne 0) { throw 'Installation stopped. Your existing data has not been reset; read the message above.' }
    } else {
        $linuxAction = $Action.ToLowerInvariant()
        $script = @'
set -eu
controller="$HOME/trustledger-windows/scripts/service.py"
if [ ! -f "$controller" ]; then
  echo "Project is not installed. Run 01-install.cmd first." >&2
  exit 1
fi
exec python3 "$controller" "$1"
'@
        # End the exec line with LF before PowerShell appends its native CRLF.
        (($script -replace "`r`n", "`n") + "`n") | & wsl.exe -d $Distro -- bash -s -- $linuxAction
        if ($LASTEXITCODE -ne 0) { throw 'Action did not complete; see the message above or run 04-diagnose.cmd.' }
        if ($Action -eq 'Start' -and $env:TRUSTLEDGER_NO_BROWSER -ne '1') { Start-Process 'http://localhost:4192/' }
    }
    exit 0
} catch {
    Write-Host ('ERROR: ' + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
