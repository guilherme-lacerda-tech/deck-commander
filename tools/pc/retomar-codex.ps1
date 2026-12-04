[CmdletBinding()]
param(
    [ValidateSet('status', 'vincular', 'aguardar-cota', 'parar', 'desvincular', 'simular', 'tick')]
    [string]$Acao = 'status',
    [string]$Sessao,
    [datetime]$Renovacao,
    [string]$Motivo = 'limite de utilização informado oficialmente',
    [string]$Mensagem = 'Retome a próxima tarefa autorizada do Deck Commander usando o checkpoint e a fila local.'
)

$ErrorActionPreference = 'Stop'
$raiz = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$env:DC_ROOT = Join-Path $raiz '.automation-state'
Set-Location $raiz

function Estado { python -c 'from dc.paths import get_paths; from dc import retomada_codex as r; import json; print(json.dumps(r.obter(get_paths().ensure()), ensure_ascii=False))' }
function Chamar([string]$Codigo, [string[]]$Argumentos) { python -c $Codigo @Argumentos }

switch ($Acao) {
    'status' { Estado; break }
    'vincular' {
        if (-not $Sessao) { throw 'Informe -Sessao com o UUID/nome da sessão CLI autorizada.' }
        Chamar 'from dc.paths import get_paths; from dc import retomada_codex as r; import sys,json; print(json.dumps(r.vincular(get_paths().ensure(),sys.argv[1],mensagem=sys.argv[2]),ensure_ascii=False))' @($Sessao,$Mensagem); break
    }
    'aguardar-cota' {
        if (-not $Renovacao) { throw 'Informe -Renovacao no horário oficial informado.' }
        $epoch = [DateTimeOffset]$Renovacao.ToUniversalTime(); $unix = $epoch.ToUnixTimeSeconds()
        Chamar 'from dc.paths import get_paths; from dc import retomada_codex as r; import sys,json; print(json.dumps(r.aguardar_cota(get_paths().ensure(),float(sys.argv[1]),motivo=sys.argv[2]),ensure_ascii=False))' @($unix,$Motivo); break
    }
    'parar' { Chamar 'from dc.paths import get_paths; from dc import retomada_codex as r; import sys,json; print(json.dumps(r.parar(get_paths().ensure(),motivo=sys.argv[1]),ensure_ascii=False))' @($Motivo); break }
    'desvincular' { Chamar 'from dc.paths import get_paths; from dc import retomada_codex as r; import sys,json; print(json.dumps(r.desvincular(get_paths().ensure(),motivo=sys.argv[1]),ensure_ascii=False))' @($Motivo); break }
    'simular' { Chamar 'from dc.paths import get_paths; from dc import retomada_codex as r; import json,time; print(json.dumps(r.decidir(get_paths().ensure(),agora=time.time()+86400),ensure_ascii=False))' @(); break }
    'tick' {
        $decisao = python -c 'from dc.paths import get_paths; from dc import retomada_codex as r; import json; print(json.dumps(r.decidir(get_paths().ensure()),ensure_ascii=False))' | ConvertFrom-Json
        if ($decisao.acao -ne 'enfileirar') { $decisao | ConvertTo-Json -Depth 5; break }
        & codex queue --thread $decisao.sessao_cli --message $decisao.mensagem --resume -C $raiz
        $ok = $LASTEXITCODE -eq 0
        Chamar 'from dc.paths import get_paths; from dc import retomada_codex as r; import sys,json; print(json.dumps(r.registrar_enfileiramento(get_paths().ensure(),sucesso=sys.argv[1]=="1",detalhe=sys.argv[2]),ensure_ascii=False))' @($(if($ok){'1'}else{'0'}), "codex queue exit=$LASTEXITCODE")
        if (-not $ok) { exit $LASTEXITCODE }
    }
}
