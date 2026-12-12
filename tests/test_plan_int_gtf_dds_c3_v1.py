import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.converter import converter_gtf_para_dds
    tmp_path = __import__('pathlib').Path(__import__('tempfile').mkdtemp())
    import struct
    def _gtf(path, entries):
        count = len(entries)
        table = b''
        blobs = []
        offset = 12 + count * 36
        for ident, fmt, w, h, payload, remap in entries:
            table += struct.pack('>IIIBBBBIHHHBBII', ident, offset, len(payload), fmt, 1, 2, 0, remap, w, h, 1, 0, 0, 0, 0)
            blobs.append(payload)
            offset += len(payload)
        total = 12 + len(table) + sum(len(b) for b in blobs)
        path.write_bytes(struct.pack('>III', 0x020200ff, total, count) + table + b''.join(blobs))
    src = tmp_path / 't.gtf'
    dst = tmp_path / 't.dds'
    payload = bytes([0, 248, 31, 0, 17, 34, 51, 68])
    _gtf(src, [(0x1234, 0x86, 4, 4, payload, 0xaae4)])
    converter_gtf_para_dds(src, dst)
    data = dst.read_bytes()
    assert data[:4] == b'DDS '
    assert struct.unpack_from('<I', data, 12)[0] == 4
    assert struct.unpack_from('<I', data, 16)[0] == 4
    assert data[84:88] == b'DXT1'
    assert data[128:] == payload
    assert len(data) == 136

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.converter import converter_gtf_para_dds
    tmp_path = __import__('pathlib').Path(__import__('tempfile').mkdtemp())
    import struct
    def _gtf(path, entries):
        count = len(entries)
        table = b''
        blobs = []
        offset = 12 + count * 36
        for ident, fmt, w, h, payload, remap in entries:
            table += struct.pack('>IIIBBBBIHHHBBII', ident, offset, len(payload), fmt, 1, 2, 0, remap, w, h, 1, 0, 0, 0, 0)
            blobs.append(payload)
            offset += len(payload)
        total = 12 + len(table) + sum(len(b) for b in blobs)
        path.write_bytes(struct.pack('>III', 0x020200ff, total, count) + table + b''.join(blobs))
    src = tmp_path / 't.gtf'
    dst = tmp_path / 't.dds'
    _gtf(src, [(0x1111, 0x86, 4, 4, bytes([1] * 8), 0xaae4), (0x2222, 0x86, 4, 4, bytes([2] * 8), 0xaae4)])
    converter_gtf_para_dds(src, dst, texture_id=0x2222)
    data = dst.read_bytes()
    assert data[:4] == b'DDS '
    assert data[128:] == bytes([2] * 8)
    assert len(data) == 136

def test_ancora_c3():
    import pytest  # noqa: F401
    from dc.converter import converter_gtf_para_dds
    tmp_path = __import__('pathlib').Path(__import__('tempfile').mkdtemp())
    import struct
    def _gtf(path, entries):
        count = len(entries)
        table = b''
        blobs = []
        offset = 12 + count * 36
        for ident, fmt, w, h, payload, remap in entries:
            table += struct.pack('>IIIBBBBIHHHBBII', ident, offset, len(payload), fmt, 1, 2, 0, remap, w, h, 1, 0, 0, 0, 0)
            blobs.append(payload)
            offset += len(payload)
        total = 12 + len(table) + sum(len(b) for b in blobs)
        path.write_bytes(struct.pack('>III', 0x020200ff, total, count) + table + b''.join(blobs))
    src = tmp_path / 't.gtf'
    _gtf(src, [(0x1234, 0x86, 4, 4, bytes([9] * 8), 0xaae4)])
    dst = tmp_path / 't.dds'
    dst.write_bytes(b'SENTINEL')
    raised = False
    try:
        converter_gtf_para_dds(src, dst)
    except Exception:
        raised = True
    assert raised
    assert dst.read_bytes() == b'SENTINEL'
    bad = tmp_path / 'bad.gtf'
    bad.write_bytes(b'lixo')
    dst2 = tmp_path / 'bad.dds'
    raised = False
    try:
        converter_gtf_para_dds(bad, dst2)
    except Exception:
        raised = True
    assert raised
    assert not dst2.exists()
