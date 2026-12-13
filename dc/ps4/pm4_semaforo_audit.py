import json
import sys


def inspecionar(words: list[int]) -> list[dict]:
    if not isinstance(words, list):
        raise ValueError("Entrada deve ser uma lista.")
    if not all(isinstance(w, int) and not isinstance(w, bool) for w in words):
        raise ValueError("Todos os elementos devem ser inteiros (bool não permitido).")
    if not all(0 <= w <= 0xFFFFFFFF for w in words):
        raise ValueError("Todos os valores devem estar no intervalo 0..0xffffffff.")

    results = []
    i = 0
    n = len(words)

    while i < n:
        header_word = words[i]
        if (header_word >> 30) != 3:
            raise ValueError(f"Pacote inválido no índice {i}: bits 31:30 não são 3.")

        opcode = (header_word >> 8) & 0xFF
        count = ((header_word >> 16) & 0x3FFF) + 1

        if i + 1 + count > n:
            raise ValueError(f"Pacote truncado no índice {i}.")

        if opcode == 0x39:
            if count != 2:
                raise ValueError(
                    f"MEM_SEMAPHORE no índice {i} tem corpo com {count} palavras, "
                    "mas deve ter exatamente 2."
                )
            lo = words[i + 1]
            hi = words[i + 2]
            results.append(
                {
                    "indice": i,
                    "endereco": ((hi & 255) << 32) | (lo & 0xFFFFFFF8),
                    "sinaliza": ((hi >> 29) & 7) == 6,
                    "escreve_um": bool((hi >> 20) & 1),
                }
            )

        i += 1 + count

    return results


def main() -> None:
    if len(sys.argv) != 2:
        print(
            "Uso: python -m dc.ps4.pm4_semaforo_audit <arquivo.json>",
            file=sys.stderr,
        )
        sys.exit(1)

    filename = sys.argv[1]
    try:
        with open(filename, "r", encoding="utf-8") as f:
            data = json.load(f)
    except OSError as e:
        print(f"Erro: não foi possível ler '{filename}': {e}", file=sys.stderr)
        sys.exit(1)
    except ValueError as e:
        print(f"Erro: JSON inválido em '{filename}': {e}", file=sys.stderr)
        sys.exit(1)

    try:
        resultado = inspecionar(data)
    except ValueError as e:
        print(f"Erro de inspeção: {e}", file=sys.stderr)
        sys.exit(1)

    print(json.dumps(resultado, indent=2))


if __name__ == "__main__":
    main()
