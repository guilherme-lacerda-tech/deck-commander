"""Leitura de estruturas públicas; não valida o jogo integral nem decifra conteúdo."""
import json
import subprocess
import sys
import pytest
from dc import receitas_formato as rf

# Cada caso fixa magic e campos de forma independente dos JSON em produção.
CASES = [
    # https://www.psdevwiki.com/ps3/PARAM.SFO
    ('param_sfo', 20, [(0, '00505346')], [('version', 4, 4, 'uintle', 4660), ('key_table_offset', 8, 4, 'uintle', 4660), ('data_table_offset', 12, 4, 'uintle', 4660), ('entry_count', 16, 4, 'uintle', 4660)]),
    # https://www.psdevwiki.com/ps4/PKG_files
    ('ps4_pkg', 128, [(0, '7f434e54')], [('pkg_type', 4, 4, 'uintbe', 4660), ('file_count', 12, 4, 'uintbe', 4660), ('entry_count', 16, 4, 'uintbe', 4660), ('table_offset', 24, 4, 'uintbe', 4660), ('body_offset', 32, 8, 'uintbe', 4660), ('body_size', 40, 8, 'uintbe', 4660), ('content_id', 64, 36, 'ascii', 'Amostra'), ('content_type', 116, 4, 'uintbe', 4660)]),
    # https://playstationdev.wiki/ps3/Certified_File
    ('sce_be', 32, [(0, '53434500')], [('version', 4, 4, 'uintbe', 4660), ('category', 10, 2, 'uintbe', 4660), ('extended_header_size', 12, 4, 'uintbe', 4660), ('header_length', 16, 8, 'uintbe', 4660), ('data_length', 24, 8, 'uintbe', 4660)]),
    # https://playstationdev.wiki/ps3/PKG_files
    ('npdrm_pkg', 96, [(0, '7f504b47')], [('revision', 4, 2, 'uintbe', 4660), ('pkg_type', 6, 2, 'uintbe', 4660), ('metadata_offset', 8, 4, 'uintbe', 4660), ('metadata_count', 12, 4, 'uintbe', 4660), ('metadata_size', 16, 4, 'uintbe', 4660), ('item_count', 20, 4, 'uintbe', 4660), ('total_size', 24, 8, 'uintbe', 4660), ('data_offset', 32, 8, 'uintbe', 4660), ('data_size', 40, 8, 'uintbe', 4660), ('content_id', 48, 36, 'ascii', 'Amostra')]),
    # https://reverseengineering.wiki/index.php/Format%3ASTFS_%28Xbox_360_package%29 (Xenia XContentMetadata; UTF-16BE)
    ('stfs_con', 1297, [(0, '434f4e20')], [('header_size', 832, 4, 'uintbe', 4660), ('content_type', 836, 4, 'uintbe', 4660), ('metadata_version', 840, 4, 'uintbe', 4660), ('content_size', 844, 8, 'uintbe', 4660), ('title_id', 864, 4, 'uintbe', 4660), ('display_name_first_locale', 1041, 256, 'utf16be', 'Jogo Á')]),
    # https://reverseengineering.wiki/index.php/Format%3ASTFS_%28Xbox_360_package%29 (Xenia XContentMetadata; UTF-16BE)
    ('stfs_live', 1297, [(0, '4c495645')], [('header_size', 832, 4, 'uintbe', 4660), ('content_type', 836, 4, 'uintbe', 4660), ('metadata_version', 840, 4, 'uintbe', 4660), ('content_size', 844, 8, 'uintbe', 4660), ('title_id', 864, 4, 'uintbe', 4660), ('display_name_first_locale', 1041, 256, 'utf16be', 'Jogo Á')]),
    # https://reverseengineering.wiki/index.php/Format%3ASTFS_%28Xbox_360_package%29 (Xenia XContentMetadata; UTF-16BE)
    ('stfs_pirs', 1297, [(0, '50495253')], [('header_size', 832, 4, 'uintbe', 4660), ('content_type', 836, 4, 'uintbe', 4660), ('metadata_version', 840, 4, 'uintbe', 4660), ('content_size', 844, 8, 'uintbe', 4660), ('title_id', 864, 4, 'uintbe', 4660), ('display_name_first_locale', 1041, 256, 'utf16be', 'Jogo Á')]),
    # https://github.com/Free60Project/wiki/blob/master/docs/System-Software/Formats/STFS.md
    ('god_live_candidate', 941, [(0, '4c495645'), (836, '00007000')], [('title_id', 864, 4, 'uintbe', 4660), ('descriptor_type', 937, 4, 'uintbe', 4660)]),
    # https://xboxdevwiki.net/XDVDFS
    ('xdvdfs_partition', 67584, [(65536, '4d4943524f534f46542a58424f582a4d45444941'), (67564, '4d4943524f534f46542a58424f582a4d45444941')], [('root_sector', 65556, 4, 'uintle', 4660), ('root_size', 65560, 4, 'uintle', 4660)]),
    # https://switchbrew.org/wiki/NCA
    ('pfs0', 16, [(0, '50465330')], [('file_count', 4, 4, 'uintle', 4660), ('string_table_size', 8, 4, 'uintle', 4660)]),
    # https://switchbrew.org/wiki/XCI
    ('hfs0', 16, [(0, '48465330')], [('file_count', 4, 4, 'uintle', 4660), ('string_table_size', 8, 4, 'uintle', 4660)]),
    # https://switchbrew.org/wiki/XCI
    ('xci_head', 320, [(256, '48454144')], [('secure_area_start', 260, 4, 'uintle', 4660), ('root_hfs0_offset', 304, 8, 'uintle', 4660), ('root_hfs0_header_size', 312, 8, 'uintle', 4660)]),
    # https://switchbrew.org/wiki/XCI
    ('xci_hfs0_common', 61456, [(256, '48454144'), (61440, '48465330')], [('file_count', 61444, 4, 'uintle', 4660), ('string_table_size', 61448, 4, 'uintle', 4660)]),
    # https://switchbrew.org/wiki/NRO0
    ('nro0', 64, [(16, '4e524f30')], [('version', 20, 4, 'uintle', 4660), ('file_size', 24, 4, 'uintle', 4660), ('flags', 28, 4, 'uintle', 4660), ('text_offset', 32, 4, 'uintle', 4660), ('text_size', 36, 4, 'uintle', 4660), ('ro_offset', 40, 4, 'uintle', 4660), ('ro_size', 44, 4, 'uintle', 4660), ('data_offset', 48, 4, 'uintle', 4660), ('data_size', 52, 4, 'uintle', 4660), ('bss_size', 56, 4, 'uintle', 4660)]),
    # https://switchbrew.org/wiki/NSO0
    ('nso0', 64, [(0, '4e534f30')], [('version', 4, 4, 'uintle', 4660), ('flags', 12, 4, 'uintle', 4660), ('text_file_offset', 16, 4, 'uintle', 4660), ('text_memory_offset', 20, 4, 'uintle', 4660), ('text_size', 24, 4, 'uintle', 4660), ('ro_file_offset', 32, 4, 'uintle', 4660), ('ro_size', 40, 4, 'uintle', 4660), ('data_file_offset', 48, 4, 'uintle', 4660), ('data_size', 56, 4, 'uintle', 4660)]),
    # https://wiibrew.org/wiki/Wii_disc
    ('gamecube_disc', 96, [(28, 'c2339f3d')], [('game_id', 0, 4, 'ascii', 'Amos'), ('maker', 4, 2, 'ascii', 'Am'), ('disc_number', 6, 1, 'uintle', 1), ('disc_version', 7, 1, 'uintle', 1), ('title', 32, 64, 'ascii', 'Amostra')]),
    # https://wiibrew.org/wiki/Wii_disc
    ('wii_disc', 96, [(24, '5d1c9ea3')], [('game_id', 0, 4, 'ascii', 'Amos'), ('maker', 4, 2, 'ascii', 'Am'), ('disc_number', 6, 1, 'uintle', 1), ('disc_version', 7, 1, 'uintle', 1), ('title', 32, 64, 'ascii', 'Amostra')]),
    # https://github.com/dolphin-emu/dolphin/blob/master/docs/WiaAndRvz.md
    ('rvz', 12, [(0, '52565a01')], [('version', 4, 4, 'uintbe', 4660), ('compatible_version', 8, 4, 'uintbe', 4660)]),
    # https://github.com/dolphin-emu/dolphin/blob/master/docs/WiaAndRvz.md
    ('wia', 12, [(0, '57494101')], [('version', 4, 4, 'uintbe', 4660), ('compatible_version', 8, 4, 'uintbe', 4660)]),
    # https://www.3dbrew.org/wiki/NCSD
    ('ncsd', 296, [(256, '4e435344')], [('media_size_units', 260, 4, 'uintle', 4660), ('media_id', 264, 8, 'uintle', 4660), ('partition0_offset_units', 288, 4, 'uintle', 4660), ('partition0_size_units', 292, 4, 'uintle', 4660)]),
    # https://www.3dbrew.org/wiki/NCCH
    ('ncch', 288, [(256, '4e434348')], [('content_size_units', 260, 4, 'uintle', 4660), ('partition_id', 264, 8, 'uintle', 4660), ('maker_code', 272, 2, 'ascii', 'Am'), ('version', 274, 2, 'uintle', 4660), ('program_id', 280, 8, 'uintle', 4660)]),
    # https://www.3dbrew.org/wiki/3DSX_Format
    ('three_dsx', 32, [(0, '33445358')], [('header_size', 4, 2, 'uintle', 4660), ('relocation_header_size', 6, 2, 'uintle', 4660), ('version', 8, 4, 'uintle', 4660), ('flags', 12, 4, 'uintle', 4660), ('code_size', 16, 4, 'uintle', 4660), ('rodata_size', 20, 4, 'uintle', 4660), ('data_size', 24, 4, 'uintle', 4660), ('bss_size', 28, 4, 'uintle', 4660)]),
    # https://www.3dbrew.org/wiki/CIA
    ('cia_candidate', 8224, [(0, '20200000')], [('type', 4, 2, 'uintle', 4660), ('version', 6, 2, 'uintle', 4660), ('certificate_chain_size', 8, 4, 'uintle', 4660), ('ticket_size', 12, 4, 'uintle', 4660), ('tmd_size', 16, 4, 'uintle', 4660), ('meta_size', 20, 4, 'uintle', 4660), ('content_size', 24, 8, 'uintle', 4660)]),
    # https://www.psdevwiki.com/ps3/PBP
    ('pbp', 40, [(0, '00504250')], [('version', 4, 4, 'uintle', 4660), ('param_sfo_offset', 8, 4, 'uintle', 4660), ('icon0_offset', 12, 4, 'uintle', 4660), ('icon1_offset', 16, 4, 'uintle', 4660), ('pic0_offset', 20, 4, 'uintle', 4660), ('pic1_offset', 24, 4, 'uintle', 4660), ('snd0_offset', 28, 4, 'uintle', 4660), ('data_psp_offset', 32, 4, 'uintle', 4660), ('data_psar_offset', 36, 4, 'uintle', 4660)]),
    # https://titlescreen.org/spec/fp1
    ('saturn_ip', 208, [(0, '53454741205345474153415455524e20')], [('maker', 16, 16, 'ascii', 'Amostra'), ('product_number', 32, 10, 'ascii', 'Amostra'), ('version', 42, 6, 'ascii', 'Amostr'), ('release_date', 48, 8, 'ascii', 'Amostra'), ('area', 64, 10, 'ascii', 'Amostra'), ('title', 96, 112, 'ascii', 'Amostra')]),
    # https://dreamcast.wiki/IP.BIN
    ('dreamcast_ip', 256, [(0, '5345474120534547414b4154414e4120')], [('maker', 16, 16, 'ascii', 'Amostra'), ('area', 48, 8, 'ascii', 'Amostra'), ('product_number', 64, 10, 'ascii', 'Amostra'), ('version', 74, 6, 'ascii', 'Amostr'), ('release_date', 80, 8, 'ascii', 'Amostra'), ('title', 128, 128, 'ascii', 'Amostra')]),
    # https://www.smspower.org/Development/ROMHeader
    ('sega8_1ff0', 8192, [(8176, '544d522053454741')], [('checksum', 8186, 2, 'uintle', 4660), ('product_code_low', 8188, 2, 'uintle', 4660), ('product_high_version', 8190, 1, 'uintle', 1), ('region_size', 8191, 1, 'uintle', 1)]),
    # https://www.smspower.org/Development/ROMHeader
    ('sega8_3ff0', 16384, [(16368, '544d522053454741')], [('checksum', 16378, 2, 'uintle', 4660), ('product_code_low', 16380, 2, 'uintle', 4660), ('product_high_version', 16382, 1, 'uintle', 1), ('region_size', 16383, 1, 'uintle', 1)]),
    # https://www.smspower.org/Development/ROMHeader
    ('sega8_7ff0', 32768, [(32752, '544d522053454741')], [('checksum', 32762, 2, 'uintle', 4660), ('product_code_low', 32764, 2, 'uintle', 4660), ('product_high_version', 32766, 1, 'uintle', 1), ('region_size', 32767, 1, 'uintle', 1)]),
    # https://7800.8bitdev.org/index.php/A78_Header_Specification
    ('atari7800', 128, [(1, '415441524937383030')], [('version', 0, 1, 'uintle', 1), ('title', 17, 32, 'ascii', 'Amostra'), ('rom_size', 49, 4, 'uintbe', 4660), ('cart_type', 53, 2, 'uintbe', 4660)]),
    # https://atarigamer.github.io/lynxcc/lnx.html
    ('lynx_lnx', 64, [(0, '4c594e58')], [('bank0_page_size', 4, 2, 'uintle', 4660), ('bank1_page_size', 6, 2, 'uintle', 4660), ('version', 8, 2, 'uintle', 4660), ('title', 10, 32, 'ascii', 'Amostra'), ('manufacturer', 42, 16, 'ascii', 'Amostra'), ('rotation', 58, 1, 'uintle', 1)]),
    # https://learn.microsoft.com/en-us/windows/win32/debug/pe-format
    ('dos_mz', 64, [(0, '4d5a')], [('last_page_bytes', 2, 2, 'uintle', 4660), ('pages', 4, 2, 'uintle', 4660), ('relocation_count', 6, 2, 'uintle', 4660), ('header_paragraphs', 8, 2, 'uintle', 4660), ('pe_candidate_offset', 60, 4, 'uintle', 4660)]),
    # https://psx-spx.consoledev.net/cdromfileformats/#ps-x-exe-files
    ('psx_exe', 2048, [(0, '50532d5820455845')], [('initial_pc', 16, 4, 'uintle', 4660), ('initial_gp', 20, 4, 'uintle', 4660), ('load_address', 24, 4, 'uintle', 4660), ('file_size', 28, 4, 'uintle', 4660), ('stack_base', 48, 4, 'uintle', 4660)]),
    # https://refspecs.linuxfoundation.org/elf/gabi4+/ch4.eheader.html
    ('elf32_le', 52, [(0, '7f454c46010101')], [('type', 16, 2, 'uintle', 4660), ('machine', 18, 2, 'uintle', 4660), ('version', 20, 4, 'uintle', 4660), ('entry', 24, 4, 'uintle', 4660), ('program_header_offset', 28, 4, 'uintle', 4660), ('section_header_offset', 32, 4, 'uintle', 4660)]),
    # https://refspecs.linuxfoundation.org/elf/gabi4+/ch4.eheader.html
    ('elf32_be', 52, [(0, '7f454c46010201')], [('type', 16, 2, 'uintbe', 4660), ('machine', 18, 2, 'uintbe', 4660), ('version', 20, 4, 'uintbe', 4660), ('entry', 24, 4, 'uintbe', 4660), ('program_header_offset', 28, 4, 'uintbe', 4660), ('section_header_offset', 32, 4, 'uintbe', 4660)]),
    # https://refspecs.linuxfoundation.org/elf/gabi4+/ch4.eheader.html
    ('elf64_le', 64, [(0, '7f454c46020101')], [('type', 16, 2, 'uintle', 4660), ('machine', 18, 2, 'uintle', 4660), ('version', 20, 4, 'uintle', 4660), ('entry', 24, 8, 'uintle', 4660), ('program_header_offset', 32, 8, 'uintle', 4660), ('section_header_offset', 40, 8, 'uintle', 4660)]),
    # https://refspecs.linuxfoundation.org/elf/gabi4+/ch4.eheader.html
    ('elf64_be', 64, [(0, '7f454c46020201')], [('type', 16, 2, 'uintbe', 4660), ('machine', 18, 2, 'uintbe', 4660), ('version', 20, 4, 'uintbe', 4660), ('entry', 24, 8, 'uintbe', 4660), ('program_header_offset', 32, 8, 'uintbe', 4660), ('section_header_offset', 40, 8, 'uintbe', 4660)]),
    # https://titlescreen.org/spec/fp1
    ('segacd_header', 512, [(0, '534547414449534353595354454d')], [('domestic_title', 288, 48, 'ascii', 'Amostra'), ('overseas_title', 336, 48, 'ascii', 'Amostra'), ('product_number_version', 384, 14, 'ascii', 'Amostra'), ('region', 496, 3, 'ascii', 'Amo')]),
    # https://www.w3.org/TR/png-3/#11IHDR
    ('png_ihdr', 33, [(0, '89504e470d0a1a0a'), (8, '0000000d49484452')], [('width', 16, 4, 'uintbe', 4660), ('height', 20, 4, 'uintbe', 4660), ('bit_depth', 24, 1, 'uintle', 1), ('color_type', 25, 1, 'uintle', 1)]),
    # https://www.rfc-editor.org/rfc/rfc3533
    ('ogg_page', 27, [(0, '4f676753'), (4, '00')], [('header_type', 5, 1, 'uintle', 1), ('granule_position_raw', 6, 8, 'uintle', 4660), ('serial_number', 14, 4, 'uintle', 4660), ('sequence', 18, 4, 'uintle', 4660), ('page_segments', 26, 1, 'uintle', 1)]),
]

def fixture(case):
    rid, minimum, signatures, fields = case
    data = bytearray(minimum)
    for off, hx in signatures:
        magic = bytes.fromhex(hx); data[off:off+len(magic)] = magic
    expected = {}
    for name, off, length, enc, value in fields:
        raw = (value.encode("utf-16-be" if enc == "utf16be" else "ascii").ljust(length, b"\0") if enc in ("ascii", "utf16be") else value.to_bytes(length, "little" if enc == "uintle" else "big"))
        data[off:off+length] = raw; expected[name] = value
    return bytes(data), expected

@pytest.mark.parametrize("case", CASES, ids=[c[0] for c in CASES])
def test_positive_negative_and_truncated(case):
    rid, minimum, signatures, fields = case
    recipe = next(r for r in rf.carregar() if r["id"] == rid)
    data, expected = fixture(case)
    assert len(data) == minimum
    res = rf.ler(recipe, data)
    assert res is not None
    assert {k: res[k] for k in expected} == expected
    assert rf.ler(recipe, data[:-1]) is None
    for off, hx in signatures:
        bad = bytearray(data); bad[off] ^= 0xff
        assert rf.ler(recipe, bytes(bad)) is None

def test_cli_recognizes_all_fixtures(tmp_path):
    files = []
    expected_by_file = {}
    for case in CASES:
        p = tmp_path / (case[0] + ".bin")
        data, expected = fixture(case); p.write_bytes(data)
        files.append(str(p)); expected_by_file[str(p)] = (case[0], expected)
    cp = subprocess.run([sys.executable, "-m", "dc.receitas_formato", *files], capture_output=True, text=True, encoding="utf-8", timeout=30, check=True)
    results = json.loads(cp.stdout)
    for name, (rid, expected) in expected_by_file.items():
        found = {r["id"]: r["campos"] for r in results[name]}
        assert rid in found
        assert {k: found[rid][k] for k in expected} == expected

def test_leitura_limitada_e_sem_lista_implicita():
    case = next(c for c in CASES if c[0] == "xdvdfs_partition")
    data, _ = fixture(case)
    assert not any(r["id"] == case[0] for r in rf.identificar(data, max_bytes=4096))
    assert rf.identificar(data, receitas=[]) == []
    with pytest.raises(ValueError): rf.identificar(data, max_bytes=rf.MAX_HEADER_BYTES+1)

def test_limites_de_schema():
    import copy
    r = next(r for r in rf.carregar() if r["id"] == "param_sfo")
    r = copy.deepcopy(r); r["minimum"] = rf.MAX_HEADER_BYTES+1
    with pytest.raises(ValueError): rf.validar(r)
    r = next(r for r in rf.carregar() if r["id"] == "stfs_live")
    r = copy.deepcopy(r); r["fields"][-1]["length"] = 255
    with pytest.raises(ValueError): rf.validar(r)
