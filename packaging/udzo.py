"""Converts a raw disk image into a compressed DMG (UDZO)."""
import base64, plistlib, struct, sys, zlib

SETOR, BLOCO = 512, 2048  # sectors per compressed block (1 MiB)


def converter(origem, destino):
    dados = open(origem, "rb").read()
    dados += bytes(-len(dados) % SETOR)
    setores = len(dados) // SETOR
    blocos, saida = [], bytearray()
    for ini in range(0, setores, BLOCO):
        n = min(BLOCO, setores - ini)
        comp = zlib.compress(dados[ini * SETOR:(ini + n) * SETOR], 9)
        blocos.append((0x80000005, ini, n, len(saida), len(comp)))
        saida += comp
    blocos.append((0xFFFFFFFF, setores, 0, len(saida), 0))
    crc_dados = zlib.crc32(saida)
    crc_cru = zlib.crc32(dados)
    soma = lambda c: struct.pack(">III", 2, 32, c) + bytes(124)
    mish = struct.pack(">4sIQQQII24x", b"mish", 1, 0, setores, 0, BLOCO + 8, 0)
    mish += soma(crc_cru) + struct.pack(">I", len(blocos))
    for tipo, ini, n, off, tam in blocos:
        mish += struct.pack(">IIQQQQ", tipo, 0, ini, n, off, tam)
    xml = plistlib.dumps({"resource-fork": {"blkx": [{
        "Attributes": "0x0050", "CFName": "disco (Apple_ISO : 0)", "Name": "disco (Apple_ISO : 0)",
        "ID": "0", "Data": mish}]}})
    mestre = zlib.crc32(struct.pack(">I", crc_cru))
    koly = struct.pack(">4sIII", b"koly", 4, 512, 1)
    koly += struct.pack(">QQQQQII16s", 0, 0, len(saida), 0, 0, 1, 1, bytes(range(1, 17)))
    koly += soma(crc_dados) + struct.pack(">QQ", len(saida), len(xml)) + bytes(120)
    koly += soma(mestre) + struct.pack(">IQ12x", 1, setores)
    assert len(koly) == 512, len(koly)
    open(destino, "wb").write(bytes(saida) + xml + koly)


if __name__ == "__main__":
    converter(sys.argv[1], sys.argv[2])
