"""As etapas da tradução do Duck Life 4.

Onde fica o texto do jogo:
- data.unity3d: tabelas do seletor de jogos (UITranslations, GameDescriptions), diálogos, tutoriais e itens (XML),
  textos das cenas, as fontes TTF e as imagens (torneio e placas).
- Managed/Assembly-CSharp.dll: textos que estão no código (feito por dll.ps1, com o Mono.Cecil).

A tradução vem indexada pelo hash (SHA-1, 16 primeiros dígitos) da frase em inglês (ou pela posição do texto no
arquivo): o texto original do jogo não é distribuído. As imagens com texto são geradas aqui, a partir dos arquivos
do próprio jogo (veja placas.py).
"""
import collections
import copy
import hashlib
import io
import json
import os
import re
import struct
from xml.sax.saxutils import escape

from . import placas
from .core import DATA, carregar_dados, dados_dir

CAMPOS = {"m_text", "m_Text", "detail", "header", "itemName", "newText"}
FONTES = {"Hey Comic", "chumbly"}
ABADI = "AbadiMTCondensedExtraBold"


def chave(texto):
    return hashlib.sha1(texto.encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------- fontes
_ACENTOS = {"acute": ("`", True), "grave": ("`", False), "circ": ("^", False), "tilde": ("~", False)}
_LISTA = {
    "á": ("a", "acute"), "à": ("a", "grave"), "â": ("a", "circ"), "ã": ("a", "tilde"),
    "é": ("e", "acute"), "ê": ("e", "circ"),
    "í": ("i", "acute"), "ó": ("o", "acute"), "ô": ("o", "circ"), "õ": ("o", "tilde"), "ú": ("u", "acute"),
    "Á": ("A", "acute"), "À": ("A", "grave"), "Â": ("A", "circ"), "Ã": ("A", "tilde"),
    "É": ("E", "acute"), "Ê": ("E", "circ"), "Í": ("I", "acute"),
    "Ó": ("O", "acute"), "Ô": ("O", "circ"), "Õ": ("O", "tilde"), "Ú": ("U", "acute"),
    "ç": ("c", "cedilla"), "Ç": ("C", "cedilla"), "º": ("o", "ordinal"),
}


def _sem_pingo(gs, nome, pen):
    """Desenha o glifo sem o contorno mais alto (o pingo do i) e devolve os novos limites."""
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    rp = DecomposingRecordingPen(gs)
    gs[nome].draw(rp)
    contornos, atual = [], []
    for op, args in rp.value:
        atual.append((op, args))
        if op in ("closePath", "endPath"):
            contornos.append(atual)
            atual = []
    if len(contornos) >= 2:
        contornos.remove(max(contornos, key=lambda c: min(p[1] for op, a in c for p in a if p is not None)))
    bp = BoundsPen(gs)
    for c in contornos:
        for op, args in c:
            getattr(pen, op)(*args)
            getattr(bp, op)(*args)
    return bp.bounds


def consertar_fonte(ttf, usados=None):
    """Acrescenta as letras acentuadas do português que faltam, compondo letra + acento com os próprios
    glifos da fonte (` ^ ~ ,). Devolve (bytes da fonte nova, lista de letras acrescentadas)."""
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib import TTFont
    font = TTFont(io.BytesIO(ttf))
    gs = font.getGlyphSet()
    cmap = font.getBestCmap()
    ordem = font.getGlyphOrder()
    novos = []

    def limites(nome):
        bp = BoundsPen(gs)
        gs[nome].draw(bp)
        return bp.bounds
    for ch, (base, ac) in _LISTA.items():
        if ord(ch) in cmap or ord(base) not in cmap or (usados is not None and ch not in usados):
            continue
        marca = {"acute": "`", "grave": "`", "circ": "^", "tilde": "~", "cedilla": ","}.get(ac)
        if marca and ord(marca) not in cmap:
            continue
        bn = cmap[ord(base)]
        bb = limites(bn)
        adv = font["hmtx"][bn][0]
        pen = TTGlyphPen(gs)
        if ac == "ordinal":      # "o" pequeno elevado (como em 1º)
            alt = limites(cmap[ord("H")] if ord("H") in cmap else bn)[3]
            esc = 0.55
            gs[bn].draw(TransformPen(pen, (esc, 0, 0, esc, adv * (1 - esc) / 2, alt - bb[3] * esc)))
        elif ac == "cedilla":
            gs[bn].draw(pen)
            cn = cmap[ord(",")]
            cb = limites(cn)
            esc = 0.62
            gs[cn].draw(TransformPen(pen, (esc, 0, 0, esc, adv / 2 - (cb[0] + cb[2]) / 2 * esc, bb[1] - cb[3] * esc + 40)))
        else:
            if base == "i":
                bb = _sem_pingo(gs, bn, pen)
            else:
                gs[bn].draw(pen)
            src, espelho = _ACENTOS[ac]
            an = cmap[ord(src)]
            ab = limites(an)
            esc = 0.62
            sx = -esc if espelho else esc
            gs[an].draw(TransformPen(pen, (sx, 0, 0, esc, adv / 2 - (ab[0] + ab[2]) / 2 * sx, bb[3] + 60 - ab[1] * esc)))
        nome = "uni%04X" % ord(ch)
        font["glyf"].glyphs[nome] = pen.glyph()
        ordem.append(nome)
        font["hmtx"].metrics[nome] = (adv, font["hmtx"][bn][1])
        for t in font["cmap"].tables:
            if t.isUnicode():
                t.cmap[ord(ch)] = nome
        novos.append(ch)
    font.setGlyphOrder(ordem)
    font["glyf"].glyphOrder = ordem
    for t in ("LTSH", "hdmx", "VDMX", "kern", "GPOS", "GSUB"):
        if t in font:
            del font[t]
    if "post" in font:
        font["post"].formatType = 3.0
    out = io.BytesIO()
    font.save(out)
    return out.getvalue(), novos



# ---------------------------------------------------------------- textos
def _trocar_xml(txt, mapa):
    def bloco(m):
        tid, corpo, j = m.group(1), m.group(0), [0]

        def linha(mm):
            if mm.group(0).startswith("<!--"):      # linha comentada: não conta e não troca
                return mm.group(0)
            k = j[0]
            j[0] += 1
            novo = mapa.get(f"{tid}|{k}")
            return mm.group(0) if novo is None else mm.group(1) + escape(novo) + mm.group(3)
        return re.sub(r"<!--.*?-->|(<line>)(.*?)(</line>)", linha, corpo, flags=re.S)
    return re.sub(r"<text\s+id\s*=\s*\"([^\"]+)\"\s*>.*?</text>", bloco, txt, flags=re.S)


def _trocar_itens(txt, mapa):
    k = [-1]

    def item(m):
        corpo = m.group(0)
        if corpo.startswith("<!--"):                # item comentado: não conta
            return corpo
        k[0] += 1
        for campo in ("name", "detail"):
            novo = mapa.get(f"{k[0]}|{campo}")
            if novo is not None:
                corpo = re.sub(r"(<%s>)(.*?)(</%s>)" % (campo, campo), lambda mm: mm.group(1) + escape(novo) + mm.group(3), corpo, count=1, flags=re.S)
        return corpo
    return re.sub(r"<!--.*?-->|<item>.*?</item>", item, txt, flags=re.S)


def _textassets(env, dados, log):
    jsn, xml, itens = dados["json"], dados["xml"], dados["itens"]
    n_json = n_xml = n_it = 0
    for o in env.objects:
        if o.type.name != "TextAsset":
            continue
        d = o.read()
        nome = d.m_Name
        if nome not in jsn and nome not in xml and nome not in itens:
            continue
        txt = d.m_Script if isinstance(d.m_Script, str) else bytes(d.m_Script).decode("utf-8", "surrogateescape")
        if nome in jsn:
            bom = txt.startswith("\ufeff")
            tabela = json.loads(txt.lstrip("\ufeff"))
            lista = tabela["descriptions" if nome == "GameDescriptions" else "translations"]
            for idx, (h, pt) in jsn[nome].items():
                linha = lista[int(idx)]
                if chave(linha["en"]) == h:         # só troca se a linha ainda é a mesma do original
                    linha["pt"] = pt
                    n_json += 1
            d.m_Script = ("\ufeff" if bom else "") + json.dumps(tabela, ensure_ascii=False, indent=2)
        elif nome in xml:
            d.m_Script = _trocar_xml(txt, xml[nome])
            n_xml += len(xml[nome])
        else:
            d.m_Script = _trocar_itens(txt, itens[nome])
            n_it += len(itens[nome])
        d.save()
    log(f"  {n_json} linhas das tabelas do seletor de jogos, {n_xml} linhas de diálogo e tutorial e {n_it} textos de itens")


def _letras(t):
    return len(re.sub(r"<[^>]*>|\s", "", t))


def _cena(env, dados, log):
    mapa = dados["cena"]
    alvos = {(a, p) for a, p in dados["objs"]}
    reduzidos = [0]

    def trocar(x):
        n = 0
        if isinstance(x, dict):
            original_m_text = x.get("m_Text") if isinstance(x.get("m_Text"), str) else None
            for k, v in list(x.items()):
                if isinstance(v, str):
                    if k in CAMPOS:
                        pt = mapa.get(chave(v))
                        if pt is not None:
                            x[k] = pt
                            n += 1
                else:
                    n += trocar(v)
            # texto mais longo que o original encolhe sozinho até 80% (Best Fit)
            fd = x.get("m_FontData")
            if original_m_text is not None and isinstance(fd, dict) and x.get("m_Text") != original_m_text:
                if _letras(x["m_Text"]) >= _letras(original_m_text) and fd.get("m_FontSize"):
                    tam = fd["m_FontSize"]
                    piso = max(1, int(tam * 0.8))
                    if fd.get("m_BestFit"):
                        fd["m_MinSize"] = min(fd.get("m_MinSize", piso), piso)
                    else:
                        fd["m_BestFit"] = True
                        fd["m_MaxSize"] = tam
                        fd["m_MinSize"] = piso
                    reduzidos[0] += 1
        elif isinstance(x, list):
            for v in x:
                if not isinstance(v, str):
                    n += trocar(v)
        return n
    total = 0
    for o in env.objects:
        if o.type.name != "MonoBehaviour" or ((o.assets_file.name if o.assets_file else "?"), o.path_id) not in alvos:
            continue
        t = o.read_typetree()
        k = trocar(t)
        if k:
            o.save_typetree(t)
            total += k
    log(f"  {total} textos das cenas ({reduzidos[0]} com ajuste automático de tamanho)")


# ---------------------------------------------------------------- placas vetoriais -> sprites com textura
def _aplicar_placas(env, imagens, log):
    sprites = {(o.assets_file.name, o.path_id): o for o in env.objects if o.type.name == "Sprite"}
    texturas = collections.defaultdict(list)
    for o in env.objects:
        if o.type.name == "Texture2D":
            texturas[o.assets_file.name].append(o)
    modelo = next(o for o in sprites.values() if o.read_typetree()["m_RD"]["texture"]["m_PathID"] != 0)
    ch_modelo = modelo.read_typetree()["m_RD"]["m_VertexData"]["m_Channels"]   # layout de um sprite com textura: posição + uv
    n = 0
    for arq, pid in placas.ORDEM:
        png, bb = imagens[(arq, pid)]
        x0, y0, x1, y1 = (float(v) for v in bb)      # float32 -> float64, como no projeto
        spr = sprites[(arq, pid)]
        sf = spr.assets_file
        # textura nova no próprio arquivo, se ele já tem Texture2D; senão em resources.assets (as externals do arquivo apontam para ele)
        alvo_arq = arq if texturas.get(arq) else "resources.assets"
        base = texturas[alvo_arq][0]
        tf = base.assets_file
        if alvo_arq == arq:
            fid = 0
        else:
            fid = next(i + 1 for i, e in enumerate(sf.externals) if e.path.endswith("resources.assets"))
        nova = copy.copy(base)
        nova.path_id = max(tf.objects) + 1
        tf.objects[nova.path_id] = nova
        d = nova.read()
        d.m_Name = "pt_%d_%d" % (pid, nova.path_id)
        d.m_Width, d.m_Height = png.size
        d.m_TextureFormat = 4          # RGBA32: tem de ser definido ANTES de d.image
        d.image = png
        d.save()
        t = spr.read_typetree()
        rd = t["m_RD"]
        quad = ((x0, y1, 0, 1), (x1, y1, 1, 1), (x0, y0, 0, 0), (x1, y0, 1, 0))
        pos = b"".join(struct.pack("<3f", x, y, 0.0) for x, y, u, v in quad)
        uvs = b"".join(struct.pack("<2f", u, v) for x, y, u, v in quad)
        rd["m_VertexData"]["m_VertexCount"] = 4
        rd["m_VertexData"]["m_Channels"] = ch_modelo
        rd["m_VertexData"]["m_DataSize"] = pos + uvs
        rd["m_IndexBuffer"] = list(struct.pack("<6H", 0, 1, 2, 2, 1, 3))
        sm = rd["m_SubMeshes"][0]
        sm["indexCount"], sm["vertexCount"], sm["firstByte"], sm["firstVertex"], sm["baseVertex"] = 6, 4, 0, 0, 0
        rd["texture"] = {"m_FileID": fid, "m_PathID": nova.path_id}
        rd["textureRect"] = {"x": 0.0, "y": 0.0, "width": float(png.width), "height": float(png.height)}
        rd["textureRectOffset"] = {"x": 0.0, "y": 0.0}
        rd["settingsRaw"] = 64
        ex = png.width / (x1 - x0)
        ey = png.height / (y1 - y0)
        rd["uvTransform"] = {"x": ex, "y": -x0 * ex, "z": ey, "w": -y0 * ey}
        spr.save_typetree(t)
        n += 1
    log(f"  {n} placas vetoriais refeitas")


def data_unity3d(bk, log=print):
    import UnityPy
    from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
    rel = DATA + "/data.unity3d"
    orig = bk.original(rel)
    env = UnityPy.load(orig)
    gen = TypeTreeGenerator(env.objects[0].assets_file.unity_version)
    gen.load_local_game(bk.game)
    env.typetree_generator = gen
    dados = carregar_dados("dados.json")
    _textassets(env, dados, log)
    _cena(env, dados, log)
    fontes = {}
    for o in env.objects:       # fontes com os acentos do português
        if o.type.name == "Font":
            d = o.read()
            if d.m_Name in FONTES and d.m_FontData:
                novo, letras = consertar_fonte(bytes(d.m_FontData), dados["usados"])
                fontes[d.m_Name] = novo
                d.m_FontData = list(novo)
                d.save()
                log(f"  fonte {d.m_Name}: acentos acrescentados: {''.join(letras) or 'nenhum (já tinha)'}")
            elif d.m_Name == ABADI:
                fontes[ABADI] = bytes(d.m_FontData)
    if "Hey Comic" not in fontes or ABADI not in fontes:
        raise SystemExit("Não achei as fontes do jogo; a versão do jogo mudou?")
    n_img = 0
    for o in env.objects:       # texturas do torneio
        if o.type.name == "Texture2D":
            d = o.read()
            if d.m_Name in placas.TORNEIO:
                d.image = placas.textura_torneio(d.image.convert("RGBA"), placas.TORNEIO[d.m_Name], fontes[ABADI])
                d.save()
                n_img += 1
    log(f"  {n_img} imagens do torneio com texto desenhado")
    sprites = {(o.assets_file.name, o.path_id): o for o in env.objects if o.type.name == "Sprite"}
    imagens = placas.gerar(lambda a, p: sprites[(a, p)], fontes["Hey Comic"], fontes[ABADI], log)
    _aplicar_placas(env, imagens, log)
    dest = bk.atual(rel)
    with open(dest, "wb") as f:
        f.write(env.file.save(packer="lz4"))
    bk.registrar(rel)


def dll(bk, log=print):
    import subprocess
    import tempfile
    rel = DATA + "/Managed/Assembly-CSharp.dll"
    orig = bk.original(rel)
    d = dados_dir()
    with tempfile.TemporaryDirectory() as tmp:
        saida = os.path.join(tmp, "Assembly-CSharp.dll")
        cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(d, "dll.ps1"),
               "-Cecil", os.path.join(d, "Mono.Cecil.dll"), "-Origem", orig, "-Destino", saida,
               "-Managed", os.path.dirname(bk.atual(rel)), "-Mapa", os.path.join(d, "dll.json")]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        for linha in (r.stdout or "").splitlines():
            if linha.strip():
                log("  " + linha.strip())
        if r.returncode != 0 or not os.path.isfile(saida):
            raise SystemExit("Falhou a etapa dos textos do código do jogo:\n" + (r.stderr or r.stdout or "")[-1500:])
        with open(saida, "rb") as f:
            novo = f.read()
    with open(bk.atual(rel), "wb") as f:
        f.write(novo)
    bk.registrar(rel)
