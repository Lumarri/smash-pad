$ErrorActionPreference = 'Stop'
$taskIdentity = [Security.Principal.WindowsIdentity]::GetCurrent()
$taskPrincipal = New-Object Security.Principal.WindowsPrincipal($taskIdentity)
if (-not $taskPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Start-Process -FilePath 'powershell.exe' -WindowStyle Hidden -Verb RunAs -Wait -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"' + $PSCommandPath + '"'))
    Write-Host 'Si aceptaste el aviso de Windows, la regla de red quedo preparada.'
    exit
}
$taskPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $taskPython)) { throw 'Abre INICIAR.cmd primero.' }
$taskRuleName = 'SmashPad-Android-8765'
$taskExistingRule = Get-NetFirewallRule -Name $taskRuleName -ErrorAction SilentlyContinue
if ($taskExistingRule) {
    $taskExistingRule | Set-NetFirewallRule -Enabled True -Action Allow -Profile Any
} else {
    New-NetFirewallRule -Name $taskRuleName -DisplayName 'Smash Pad - Android por zona Wi-Fi' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8765 -RemoteAddress LocalSubnet -Profile Any -Program $taskPython | Out-Null
}
Write-Host 'Smash Pad permitido en el puerto 8765, solo desde la red local.'
