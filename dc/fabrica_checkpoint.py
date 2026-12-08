import os
import json
import hashlib
import tempfile
import shutil

def carregar(path):
    if not os.path.exists(path):
        return {}
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return {}

def gravar(path, estado):
    if not isinstance(estado, dict):
        raise TypeError("Estado deve ser um dicionário")
    
    # Validação simples de estrutura para evitar corrupção
    for chave, valor in estado.items():
        if not isinstance(chave, str):
            raise TypeError("Chaves devem ser strings")
        if not isinstance(valor, dict):
            raise TypeError(f"Valor da chave '{chave}' deve ser um dicionário")
        if 'fingerprint' not in valor:
            raise ValueError(f"Chave '{chave}' deve conter 'fingerprint'")
        if not isinstance(valor['fingerprint'], str):
            raise TypeError(f"Valor 'fingerprint' deve ser string")

    # Criar diretório pai se necessário
    os.makedirs(os.path.dirname(path), exist_ok=True)

    # Criar arquivo temporário no mesmo diretório
    temp_fd, temp_path = tempfile.mkstemp(dir=os.path.dirname(path), prefix='.tmp_')
    try:
        with os.fdopen(temp_fd, 'w', encoding='utf-8') as f:
            json.dump(estado, f, ensure_ascii=False, indent=2)
        
        # Atomic replace
        os.replace(temp_path, path)
    except Exception:
        # Limpar temp em falha
        if os.path.exists(temp_path):
            os.remove(temp_path)
        raise

def main():
    pass

if __name__ == "__main__":
    main()
