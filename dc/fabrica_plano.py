import importlib.util
from pathlib import Path
MAPA=dict(vag='vag_wav',xvag='xvag_cabecalho',dds='dds_miniatura',psarc='psarc_leitor',ps3_disc_candidate='ps3_disco',npdrm_pkg='ps3_pkg',ps4_pkg='ps4_pkg_resumo',glb='gltf_resumo',pbp='pbp_leitor',pfs0='pfs_hfs_leitor',hfs0='pfs_hfs_leitor',iso9660='iso_pvd')
def planejar(acervo,*,identificar=None,disponivel=None):
    p=acervo['plataforma'].upper();out=[]
    if disponivel is None:disponivel=lambda n:importlib.util.find_spec(n) is not None
    for a in acervo['arquivos']:
        c=a['caminho'];f=list(a['formatos']);erro=False
        if not f:
            try:
                if identificar is not None:f=[r['id'] for r in identificar(c)]
                elif Path(c).is_file() and not Path(c).is_symlink():
                    from dc.receitas_formato import identificar as ident
                    f=[r['id'] for r in ident(c)]
            except (OSError,ValueError,TypeError,KeyError,ImportError):erro=True
        mapa=dict(MAPA)
        if p=='PS2':mapa.update(elf32_le='r5900_manifesto',png_ihdr='pcsx2_pacote')
        t=sorted({'dc.'+mapa[x] for x in f if x in mapa and not (x=='iso9660' and 'ps3_disc_candidate' in f)})
        estado='erro_identificacao' if erro else 'sem_rota' if not t else 'pronto_para_inspecao' if all(disponivel(n) for n in t) else 'aguarda_ferramenta'
        out.append(dict(caminho=c,formatos=f,ferramentas=t,estado=estado))
    return dict(jogo=acervo['jogo'],plataforma=p,politica='preservar_otimizar_60fps' if p in ('PS3','PS4','X360','XONE','XBOX360','XBOXONE') else 'adaptar_ao_hardware',arquivos=out)
