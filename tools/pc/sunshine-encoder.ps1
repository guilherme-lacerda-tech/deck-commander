# Troca o encoder do Sunshine com cópia de segurança e volta automática (pedido do dono, 29/11/2026).
#   sunshine-encoder.ps1 nvenc      -> testa NVENC; se o Sunshine não conseguir usar, volta sozinho para QuickSync
#   sunshine-encoder.ps1 quicksync  -> volta para QuickSync (o que funcionava desde 23/10)
# Pede administrador (aviso do Windows): a configuração do Sunshine fica em C:\Program Files.
param([ValidateSet("nvenc", "quicksync")][string]$Encoder = "quicksync")
$ErrorActionPreference = "Stop"
$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Start-Process powershell -Verb RunAs -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" $Encoder"
    exit
}
$conf = "C:\Program Files\Sunshine\config\sunshine.conf"
$log = "C:\Program Files\Sunshine\config\sunshine.log"
$copias = "$env:LOCALAPPDATA\DeckCommander\sunshine-copias"
New-Item -ItemType Directory -Force $copias | Out-Null

function Definir($enc) {
    $texto = Get-Content $conf -Raw
    $novo = [regex]::Replace($texto, '(?m)^encoder\s*=.*$', "encoder = $enc")
    Set-Content -Path $conf -Value $novo -Encoding utf8 -NoNewline
    Restart-Service SunshineService -Force
}

Copy-Item $conf "$copias\sunshine.conf.$(Get-Date -Format yyyyMMdd-HHmmss)" -Force
$inicio = (Get-Item $log -ErrorAction SilentlyContinue).Length
Definir $Encoder
if ($Encoder -eq "quicksync") { Write-Host "Sunshine voltou para QuickSync."; Start-Sleep 3; exit }

# NVENC: espera o Sunshine testar o encoder e lê só o que o log ganhou depois da troca
Start-Sleep -Seconds 20
$novo = ""
if (Test-Path $log) { $fs = [IO.File]::Open($log, 'Open', 'Read', 'ReadWrite'); $fs.Seek([int64]$inicio, 'Begin') | Out-Null
    $novo = (New-Object IO.StreamReader($fs)).ReadToEnd(); $fs.Close() }
if ($novo -match "(?i)(nvenc.*(fail|error|not supported|unable)|no encoder|failed to create encoder|Encoder \[nvenc\] failed)") {
    Definir "quicksync"
    Write-Host "O Sunshine não conseguiu usar o NVENC nesta tela virtual: voltei para QuickSync (nada perdido)."
} else {
    Write-Host "NVENC ativo. Teste uma partida pelo Moonlight. Se a imagem ficar preta ou travar, use o atalho"
    Write-Host "'Sunshine - voltar para QuickSync' na área de trabalho."
}
Start-Sleep 6
