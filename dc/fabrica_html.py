import html
import json
import os
from dc.fabrica_metricas import resumir

def renderizar(resumo: dict) -> str:
    try:
        fila = resumo.get('fila', {})
        por_equipamento = resumo.get('por_equipamento', {})
        concluidas_unicas = resumo.get('concluidas_unicas', 0)
        linhas_invalidas = resumo.get('linhas_invalidas', 0)
    except Exception:
        return ""

    lines = []
    lines.append('<!DOCTYPE html>')
    lines.append('<html lang="pt-BR"><head><meta charset="UTF-8"><title>Deck Commander</title>')
    lines.append('<style>body{font-family:Arial,sans-serif;max-width:800px;margin:0 auto;padding:20px;}table{width:100%;border-collapse:collapse;margin-bottom:20px;}th,td{border:1px solid #ddd;padding:8px;text-align:center;}th{background-color:#f2f2f2;}tr:nth-child(even){background-color:#f9f9f9;}h1{color:#333;}</style></head><body>')
    lines.append('<h1>Deck Commander</h1>')
    
    lines.append('<h2>Fila por Estado</h2>')
    lines.append('<table><tr><th>Estado</th><th>Contagem</th></tr>')
    for estado, count in fila.items():
        lines.append(f'<tr><td>{html.escape(estado)}</td><td>{html.escape(str(count))}</td></tr>')
    lines.append('</table>')
    
    lines.append('<h2>Métricas por Equipamento</h2>')
    lines.append('<table><tr><th>Equipamento</th><th>Tentativas</th><th>Aprovadas</th><th>Segundos</th><th>Tokens</th></tr>')
    for eq, metrics in por_equipamento.items():
        lines.append(f'<tr><td>{html.escape(eq)}</td><td>{html.escape(str(metrics["tentativas"]))}</td><td>{html.escape(str(metrics["aprovadas"]))}</td><td>{html.escape(str(metrics["segundos"]))}</td><td>{html.escape(str(metrics["tokens"]))}</td></tr>')
    lines.append('</table>')
    
    if concluidas_unicas > 0:
        lines.append(f'<p><strong>Concluídas Únicas:</strong> {html.escape(str(concluidas_unicas))}</p>')
    
    if linhas_invalidas > 0:
        lines.append(f'<p><strong>Linhas Inválidas:</strong> {html.escape(str(linhas_invalidas))}</p>')
    
    lines.append('</body></html>')
    return '\n'.join(lines)

def escrever(fila, metricas, destino):
    try:
        with open(fila, 'r', encoding='utf-8') as f_in:
            dados_fila = json.load(f_in)
    except Exception:
        raise ValueError("Fila inválida")
    
    try:
        with open(metricas, 'r', encoding='utf-8') as f_in:
            dados_metricas = json.load(f_in)
    except Exception:
        dados_metricas = {}
    
    try:
        resumo = resumir(fila, metricas)
    except ValueError:
        raise ValueError("Dados inválidos processados")
    
    html_content = renderizar(resumo)
    
    if os.path.exists(destino):
        raise FileExistsError(f"Arquivo de destino já existe: {destino}")
    
    with open(destino, 'w', encoding='utf-8') as f_out:
        f_out.write(html_content)

if __name__ == '__main__':
    import sys
    if len(sys.argv) != 4:
        print("Uso: python dc/fabrica_html.py <caminho_fila> <caminho_metricas> <caminho_destino>")
        sys.exit(1)
    
    try:
        escrever(sys.argv[1], sys.argv[2], sys.argv[3])
    except ValueError as e:
        print(f"Erro: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Erro inesperado: {e}", file=sys.stderr)
        sys.exit(1)
