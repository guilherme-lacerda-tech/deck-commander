import json
import urllib.request
import subprocess
import time
import datetime
import pathlib
import argparse

# Configurações padrão
DEFAULT_CONSULTAS = [
    "ps2 renderer vulkan", "pcsx2 texture replacement", "ps2 recompiler",
    "ps2 static recompilation", "texture upscaling esrgan model",
    "game texture upscale ai", "ps2 model extraction",
    "god of war ps2 tools", "devil may cry 3 modding", "tim2 texture",
    "webgpu rasterizer emulator", "reshade shader", "fsr upscaling shader",
    "steam deck performance", "ps2 gs emulation"
]

DEFAULT_DEMANDAS = [
    "portar jogos de PS2 para nativo no Steam Deck a 60 FPS",
    "renderizar em 2x/3x/4x com a placa de video (rasterizador)",
    "extrair e aumentar texturas para HD",
    "extrair e trocar modelos 3D",
    "filtros de imagem (luz, sombra, nitidez, bordas)",
    "traducao de jogos para PT-BR"
]

def carregar_configuracao():
    config_file = (pathlib.Path(__file__).parent / "pesquisa_config.json")
    if not config_file.exists():
        config = {
            "consultas": DEFAULT_CONSULTAS,
            "demandas": DEFAULT_DEMANDAS,
            "ssh_host": "worker-aux",
            "modelo": "qwen2.5-coder:7b",
            "dias": 30
        }
        with open(config_file, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        return config
    else:
        with open(config_file, "r", encoding="utf-8") as f:
            return json.load(f)

def carregar_estado():
    estado_file = (pathlib.Path(__file__).parent / "pesquisa_estado.json")
    if not estado_file.exists():
        return set()
    else:
        with open(estado_file, "r", encoding="utf-8") as f:
            return set(json.load(f))

def salvar_estado(vistos):
    with open(pathlib.Path(__file__).parent / "pesquisa_estado.json", "w", encoding="utf-8") as f:
        json.dump(list(vistos), f, indent=2, ensure_ascii=False)

def buscar_repositorios(consulta, dias, vistos):
    data_inicio = (datetime.datetime.now() - datetime.timedelta(days=dias)).strftime("%Y-%m-%d")
    url = f"https://api.github.com/search/repositories?q={urllib.parse.quote(consulta + f' pushed:>{data_inicio}')}&sort=updated&order=desc&per_page=15"
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "pesquisa-ferramentas")
    req.add_header("Accept", "application/vnd.github+json")
    
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.loads(response.read().decode())
            repos = []
            for item in data.get("items", []):
                full_name = item["full_name"]
                if full_name not in vistos:
                    repos.append({
                        "full_name": full_name,
                        "description": item["description"],
                        "stargazers_count": item["stargazers_count"],
                        "html_url": item["html_url"],
                        "pushed_at": item["pushed_at"],
                        "language": item["language"]
                    })
                    vistos.add(full_name)
            return repos
    except Exception as e:
        print(f"Erro ao buscar {consulta}: {e}")
        return []

def gerar_prompt(demandas, itens):
    prompt = f"Analise os seguintes projetos e classifique-os com base nas demandas:\n\n"
    for i, demanda in enumerate(demandas, 1):
        prompt += f"{i}. {demanda}\n"
    prompt += "\nProjetos:\n"
    for i, item in enumerate(itens, 1):
        prompt += f"{i}. {item['full_name']}: {item['description']} (estrelas: {item['stargazers_count']}, linguagem: {item['language']})\n"
    prompt += "\nResponda apenas com um JSON array de objetos com campos: n (número do projeto), nota (0-10), porque (frase curta em português), demanda (qual demanda)."
    return prompt

def avaliar_itens(itens, demandas, ssh_host, modelo):
    if not itens:
        return []
    
    resultados = []
    for i in range(0, len(itens), 10):
        batch = itens[i:i+10]
        prompt = gerar_prompt(demandas, batch)
        
        payload = {
            "model": modelo,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.1, "num_ctx": 8192}
        }
        
        try:
            result = subprocess.run([
                "ssh", ssh_host,
                "curl -s -m 600 http://localhost:11434/api/generate -d @-"
            ], input=json.dumps(payload).encode(), capture_output=True, timeout=700)
            
            if result.returncode != 0 or not result.stdout.strip():
                # PC auxiliar ocupado/travado: usa o Ollama deste PC (mesmo modelo)
                import urllib.request
                try:
                    req = urllib.request.Request("http://localhost:11434/api/generate", data=json.dumps(payload).encode(),
                                                 headers={"Content-Type": "application/json"})
                    out = urllib.request.urlopen(req, timeout=900).read()
                    result = subprocess.CompletedProcess(args=[], returncode=0, stdout=out, stderr=b"")
                    print("worker-aux sem resposta: avaliado no Ollama do PC")
                except Exception as e:
                    print(f"Ollama local também falhou: {e}")
            if result.returncode == 0:
                response_text = result.stdout.decode()
                try:
                    response_data = json.loads(response_text)
                    resposta_json = json.loads(response_data["response"])
                    if isinstance(resposta_json, dict):
                        resposta_json = resposta_json.get("resposta", [])
                    for item in resposta_json:
                        n = item["n"]
                        nota = item["nota"]
                        porque = item["porque"]
                        demanda = item["demanda"]
                        resultados.append({
                            "n": i + int(n),
                            "nota": float(nota) if str(nota).replace(".", "", 1).lstrip("-").isdigit() else -1,
                            "porque": porque,
                            "demanda": demanda
                        })
                except Exception as e:
                    print(f"Erro ao processar resposta: {e}")
                    for j, _ in enumerate(batch):
                        resultados.append({
                            "n": i + j + 1,
                            "nota": -1,
                            "porque": "sem avaliação",
                            "demanda": ""
                        })
            else:
                print("Falha na chamada SSH")
                for j, _ in enumerate(batch):
                    resultados.append({
                        "n": i + j + 1,
                        "nota": -1,
                        "porque": "sem avaliação",
                        "demanda": ""
                    })
        except Exception as e:
            print(f"Erro ao chamar o modelo: {e}")
            for j, _ in enumerate(batch):
                resultados.append({
                    "n": i + j + 1,
                    "nota": -1,
                    "porque": "sem avaliação",
                    "demanda": ""
                })
        time.sleep(7)
    return resultados

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--saida", default="D:/DeckCommander/pesquisa")
    args = parser.parse_args()
    
    saida_dir = pathlib.Path(args.saida)
    saida_dir.mkdir(parents=True, exist_ok=True)
    
    config = carregar_configuracao()
    consultas = config["consultas"]
    demandas = config["demandas"]
    ssh_host = config["ssh_host"]
    modelo = config["modelo"]
    dias = config["dias"]
    
    vistos = carregar_estado()
    
    todos_novos = []
    for consulta in consultas:
        novos = buscar_repositorios(consulta, dias, vistos)
        todos_novos.extend(novos)
        time.sleep(7)
    
    if not todos_novos:
        salvar_estado(vistos)
        print("Nenhum novo item encontrado.")
        return
    
    print(f"Encontrados {len(todos_novos)} novos projetos.")
    
    resultados = avaliar_itens(todos_novos, demandas, ssh_host, modelo)
    
    # Mapear resultados para itens
    mapa_resultados = {}
    for r in resultados:
        mapa_resultados[r["n"]] = r
    
    # Preparar relatório
    relatorio_file = saida_dir / "relatorio.md"
    with open(relatorio_file, "a", encoding="utf-8") as f:
        data_hora = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        f.write(f"## Pesquisa de {data_hora}\n\n")
        f.write("| Nota | Projeto (link) | Estrelas | Demanda | Porque |\n")
        f.write("|------|----------------|----------|---------|--------|\n")
        
        # Ordenar por nota decrescente
        sorted_resultados = sorted(resultados, key=lambda x: x["nota"], reverse=True)
        for r in sorted_resultados:
            item = todos_novos[r["n"] - 1]
            link = f"[{item['full_name']}]({item['html_url']})"
            f.write(f"| {r['nota']} | {link} | {item['stargazers_count']} | {r['demanda']} | {r['porque']} |\n")
        f.write("\n")
    
    # Salvar último JSON
    ultimo_file = saida_dir / "ultimo.json"
    with open(ultimo_file, "w", encoding="utf-8") as f:
        json.dump(todos_novos, f, indent=2, ensure_ascii=False)
    
    # Resumo
    novos_com_nota = [r for r in resultados if r["nota"] >= 7]
    salvar_estado(vistos)
    print(f"Novos itens: {len(todos_novos)}")
    print(f"Itens com nota >= 7: {len(novos_com_nota)}")

if __name__ == "__main__":
    main()
