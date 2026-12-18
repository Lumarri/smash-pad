$ErrorActionPreference = 'Stop'
$taskIdentity = [Security.Principal.WindowsIdentity]::GetCurrent()
$taskPrincipal = New-Object Security.Principal.WindowsPrincipal($taskIdentity)
if (-not $taskPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Start-Process -FilePath 'powershell.exe' -WindowStyle Hidden -Verb RunAs -Wait -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"' + $PSCommandPath + '"'))
    Write-Host 'Si aceptaste el aviso de Windows, la regla de red quedo preparada.'
    exit
}
$taskPrograms = @()
foreach ($taskName in @('SmashPad.exe', 'SmashPad-Consola.exe')) {
    $taskPath = Join-Path $PSScriptRoot $taskName
    if (Test-Path -LiteralPath $taskPath) { $taskPrograms += $taskPath }
}
if ($taskPrograms.Count -eq 0) {
    $taskPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $taskPython)) { throw 'Abre INICIAR.cmd primero.' }
    $taskPrograms += (& $taskPython -c 'import sys; print(sys._base_executable)')
}
for ($taskIndex = 0; $taskIndex -lt $taskPrograms.Count; $taskIndex++) {
    $taskRuleName = 'SmashPad-Android-8765' + $(if ($taskIndex -eq 0) { '' } else { '-Consola' })
    $taskProgram = $taskPrograms[$taskIndex]
    $taskExistingRule = Get-NetFirewallRule -Name $taskRuleName -ErrorAction SilentlyContinue
    if ($taskExistingRule) {
        $taskExistingRule | Set-NetFirewallRule -Enabled True -Action Allow -Profile Any
        $taskExistingRule | Get-NetFirewallApplicationFilter | Set-NetFirewallApplicationFilter -Program $taskProgram
    } else {
        New-NetFirewallRule -Name $taskRuleName -DisplayName ('Smash Pad - Android Wi-Fi ' + $taskIndex) -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8765 -RemoteAddress LocalSubnet -Profile Any -Program $taskProgram | Out-Null
    }
}
Write-Host 'Smash Pad permitido en el puerto 8765, solo desde la red local.'
