def veredito(item):
    def r(ok, rec, nd, mot):
        return {"reaproveitavel": ok, "recuperacao": rec, "novo_dump": nd, "motivo": mot}
    if not item.get("completo"):
        return r(False, "completar_download", False, "arquivo_incompleto")
    if item.get("integro") is False:
        return r(False, "baixar_de_novo", False, "falha_integridade")
    if item.get("formato") is None:
        return r(False, "investigar_formato", False, "formato_desconhecido")
    if item.get("adaptador") is None:
        return r(False, "aguardar_adaptador", False, "adaptador_indisponivel")
    ps4 = item.get("plataforma") == "ps4"
    if item.get("protegido"):
        return r(False, "dump_pelo_console" if ps4 else "sem_caminho_autorizado", ps4, "conteudo_protegido")
    ex = item.get("executavel")
    if ex == "ausente":
        return r(False, "dump_pelo_console" if ps4 else "sem_caminho_autorizado", ps4, "executavel_ausente")
    if ex == "cifrado":
        return r(False, "dump_pelo_console" if ps4 else "sem_caminho_autorizado", ps4, "executavel_cifrado")
    if ex != "claro":
        return r(False, "analisar_executavel", False, "executavel_indeterminado")
    return r(True, "pronto", False, "ok")


def resumo(linhas):
    por = {}
    for l in linhas:
        por[l["motivo"]] = por.get(l["motivo"], 0) + 1
    return {"total": len(linhas), "reaproveitaveis": sum(1 for l in linhas if l["reaproveitavel"]),
            "novo_dump": sum(1 for l in linhas if l["novo_dump"]), "por_motivo": por}
