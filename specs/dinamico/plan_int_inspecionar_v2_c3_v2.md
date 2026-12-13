inspecionar_arquivo(arquivo: str, *, identificar: Callable[[str], List[Dict]], importar: Callable[[str], ModuleType]) -> Dict
1. Obtém formatos = identificar(arquivo).
2. Se algum formato['id'] == 'ps3_disc_candidate': resultado = importar('dc.ps3_disco').info(arquivo).
3. Senão: resultado = dc.inspecionar_v2.main(arquivo, formatos).
4. Retorna {'arquivo': arquivo, 'formatos': formatos, 'codigo': 0, 'ok': True, 'erro': None, 'resultado': resultado}.
5. Não escreve em stdout; não levanta exceção mesmo se formato sem leitor (erro vai em resultado).
