"""Imagens com texto do Duck Life 4, geradas no PC de quem instala a partir dos arquivos do próprio jogo.

1) Texturas do torneio (texto desenhado na imagem): o texto em inglês é apagado (preenchido com a cor em volta)
   e o texto em português é desenhado com a fonte Abadi do jogo, na mesma altura e na mesma cor.
2) Placas vetoriais (sprites sem textura, feitos de milhares de triângulos coloridos): o texto é composto por
   triângulos de uma cor só. O instalador tira esses triângulos, rasteriza a placa e desenha o texto em português;
   depois o sprite passa a usar essa imagem (textura nova + retângulo de 4 vértices).
Nada disso é distribuído: o que vai no instalador são só as receitas (cores, janelas, textos, fontes, escalas).
"""
import io
import itertools
import os
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ARIAL = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "arialbd.ttf")


def _fonte(src, tam):
    return ImageFont.truetype(io.BytesIO(src) if isinstance(src, (bytes, bytearray)) else src, tam)


# ---------------------------------------------------------------- texturas do torneio
TORNEIO = {
    "Tournament_select_bg": [((320, 20, 710, 100), "TORNEIO", 400), ((250, 370, 790, 440), "ESCOLHA SEUS 3 CORREDORES", 620)],
    "Tournament_name_panel": [((110, 40, 930, 130), "DIGITE O NOME DA SUA EQUIPE", 860)],
}


def _dil(mask, n):
    return np.array(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * n + 1))) > 0


def _inpaint(rgb, mask, iters=40):
    out = rgb.astype(np.float32).copy()
    for y in np.nonzero(mask.any(axis=1))[0]:
        xs = np.nonzero(~mask[y])[0]
        if len(xs) == 0:
            continue
        for c in range(3):
            out[y, mask[y], c] = np.interp(np.nonzero(mask[y])[0], xs, out[y, xs, c])
    m = mask[1:-1, 1:-1]
    for _ in range(iters):
        viz = (out[:-2, 1:-1] + out[2:, 1:-1] + out[1:-1, :-2] + out[1:-1, 2:]) / 4
        cen = out[1:-1, 1:-1]
        cen[m] = viz[m]
    return out


def textura_torneio(original, zonas, abadi):
    """original: PIL RGBA da textura do jogo. Devolve a imagem RGBA com o texto em português."""
    a = np.array(original.convert("RGBA"))
    rgb = a[:, :, :3].astype(int)
    lum = rgb.mean(axis=2)
    mask = np.zeros(a.shape[:2], bool)
    caixas = []
    for (x0, y0, x1, y1), texto, larg_max in zonas:
        sub = np.zeros(a.shape[:2], bool)
        sub[y0:y1, x0:x1] = lum[y0:y1, x0:x1] < 110
        ys = np.nonzero(sub.any(axis=1))[0]
        xs = np.nonzero(sub.any(axis=0))[0]
        caixas.append((xs.min(), ys.min(), xs.max(), ys.max(), texto, larg_max, (x0, y0, x1, y1)))
        mask |= sub
    cor = tuple(int(v) for v in np.median(rgb[mask], axis=0))
    md = _dil(mask, 3)
    res = a.copy()
    for c in caixas:
        x0, y0, x1, y1 = c[6]
        pad = 12
        X0, Y0, X1, Y1 = max(0, x0 - pad), max(0, y0 - pad), min(a.shape[1], x1 + pad), min(a.shape[0], y1 + pad)
        res[Y0:Y1, X0:X1, :3] = np.clip(_inpaint(a[Y0:Y1, X0:X1, :3], md[Y0:Y1, X0:X1]), 0, 255).astype(np.uint8)
    out = Image.fromarray(res)
    for bx0, by0, bx1, by1, t, larg_max, _ in caixas:
        alt = by1 - by0 + 1
        cx = (bx0 + bx1) / 2
        tam = 200
        f = _fonte(abadi, tam)
        while f.getbbox("H")[3] - f.getbbox("H")[1] > alt and tam > 20:
            tam -= 1
            f = _fonte(abadi, tam)
        cam = Image.new("RGBA", (int(f.getlength(t)) + 40, tam * 2), (0, 0, 0, 0))
        ImageDraw.Draw(cam).text((20, tam + 20), t, font=f, fill=cor + (255,), anchor="ls")
        bb = cam.getbbox()
        cam = cam.crop(bb)
        if cam.width > larg_max:
            cam = cam.resize((larg_max, cam.height), Image.LANCZOS)
        py = int(by1 - (bb[3] - (tam + 20)) - cam.height + 1)
        out.alpha_composite(cam, (int(cx - cam.width / 2), py))
    return out


# ---------------------------------------------------------------- sprites vetoriais: leitura e rasterização
def malha(o):
    t = o.read_typetree()
    rd = t["m_RD"]
    vd = rd["m_VertexData"]
    n = vd["m_VertexCount"]
    dados = bytes(vd["_typelessdata"]) if "_typelessdata" in vd else bytes(vd["m_DataSize"])
    ch = vd["m_Channels"]
    strides = {}
    for c in ch:
        if c["dimension"]:
            tam = {0: 4, 1: 2, 2: 1, 3: 1}.get(c["format"], 4) * c["dimension"]
            strides[c["stream"]] = max(strides.get(c["stream"], 0), c["offset"] + tam)
    inicio = {}
    pos = 0
    for s in sorted(strides):
        inicio[s] = pos
        pos += (strides[s] * n + 15) // 16 * 16
    P = np.zeros((n, 3), np.float32)
    C = np.zeros((n, 4), np.uint8)
    for i in range(n):
        o0 = inicio[0] + i * strides[0]
        P[i] = struct.unpack_from("<3f", dados, o0 + ch[0]["offset"])
        if ch[3]["dimension"]:
            C[i] = list(dados[inicio[1] + i * strides[1] + ch[3]["offset"]: inicio[1] + i * strides[1] + ch[3]["offset"] + 4])
    idx = np.frombuffer(bytes(rd["m_IndexBuffer"]), np.uint16).reshape(-1, 3)
    return P, C, idx


def rasterizar(P, C, idx, escala=4, margem=2):
    x0, y0 = P[:, 0].min(), P[:, 1].min()
    x1, y1 = P[:, 0].max(), P[:, 1].max()
    W = int((x1 - x0) * escala) + 2 * margem
    H = int((y1 - y0) * escala) + 2 * margem
    img = np.zeros((H, W, 4), np.float32)

    def px(p):
        return ((p[0] - x0) * escala + margem, (y1 - p[1]) * escala + margem)
    for a, b, c in idx:
        A, B, Cc = px(P[a]), px(P[b]), px(P[c])
        minx = int(max(0, np.floor(min(A[0], B[0], Cc[0]))))
        maxx = int(min(W - 1, np.ceil(max(A[0], B[0], Cc[0]))))
        miny = int(max(0, np.floor(min(A[1], B[1], Cc[1]))))
        maxy = int(min(H - 1, np.ceil(max(A[1], B[1], Cc[1]))))
        if maxx < minx or maxy < miny:
            continue
        den = (B[1] - Cc[1]) * (A[0] - Cc[0]) + (Cc[0] - B[0]) * (A[1] - Cc[1])
        if abs(den) < 1e-9:
            continue
        xs, ys = np.meshgrid(np.arange(minx, maxx + 1) + 0.5, np.arange(miny, maxy + 1) + 0.5)
        l1 = ((B[1] - Cc[1]) * (xs - Cc[0]) + (Cc[0] - B[0]) * (ys - Cc[1])) / den
        l2 = ((Cc[1] - A[1]) * (xs - Cc[0]) + (A[0] - Cc[0]) * (ys - Cc[1])) / den
        l3 = 1 - l1 - l2
        m = (l1 >= -0.002) & (l2 >= -0.002) & (l3 >= -0.002)
        col = l1[..., None] * C[a] + l2[..., None] * C[b] + l3[..., None] * C[c]
        sub = img[miny:maxy + 1, minx:maxx + 1]
        al = (col[..., 3:4] / 255.0)
        sa = sub[..., 3:4] / 255.0
        oa = al + sa * (1 - al)
        rgb = np.where(oa > 0, (col[..., :3] * al + sub[..., :3] * sa * (1 - al)) / np.maximum(oa, 1e-6), 0)
        sub[m] = np.concatenate([rgb, oa * 255], axis=-1)[m]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGBA"), (x0, y0, x1, y1)


# ---------------------------------------------------------------- remoção do texto e desenho do texto novo
def _tri_cor(C, tri):
    cs = [tuple(int(v) for v in C[a][:3]) for a in tri]
    return cs[0] if cs[0] == cs[1] == cs[2] else None


def selecionar(P, C, idx, cores, janela, raio=None):
    x0, x1, y0, y1 = janela
    sel = np.zeros(len(idx), bool)
    for i, tri in enumerate(idx):
        c = _tri_cor(C, tri)
        if c in cores:
            m = P[tri][:, :2].mean(0)
            if x0 <= m[0] <= x1 and y0 <= m[1] <= y1:
                sel[i] = True
    if raio and sel.any():
        cent = np.array([P[t][:, :2].mean(0) for t in idx])
        med = np.median(cent[sel], axis=0)
        sel &= (np.linalg.norm(cent - med, axis=1) <= raio)
    return sel


def base_sem(P, C, idx, remover, fin, ss=2):
    im, (x0, y0, x1, y1) = rasterizar(P, C, idx[~remover], fin * ss, margem=0)
    W = int(round((x1 - x0) * fin))
    H = int(round((y1 - y0) * fin))
    a = np.array(im.resize((W * ss, H * ss), Image.NEAREST)).astype(np.float32) if im.size != (W * ss, H * ss) else np.array(im).astype(np.float32)
    al = a[..., 3:4] / 255.0
    a[..., :3] *= al
    a = a.reshape(H, ss, W, ss, 4).mean((1, 3))
    al = a[..., 3:4] / 255.0
    a[..., :3] = np.where(al > 0, a[..., :3] / np.maximum(al, 1e-6), 0)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA"), (x0, y0, x1, y1)


def caixa(P, idx, sel, ang=None, filtrar=True):
    v = np.unique(idx[sel].reshape(-1))
    pts = P[v][:, :2]
    if filtrar:      # ignora vértices isolados que a triangulação liga longe do texto
        pts = pts[np.linalg.norm(pts - np.median(pts, axis=0), axis=1) <= 0.95]
    if ang is None:
        c = np.cov((pts - pts.mean(0)).T)
        ang = 0.5 * np.arctan2(2 * c[0, 1], c[0, 0] - c[1, 1])
        if abs(ang) > np.radians(25):
            ang = 0.0
    ca, sa = np.cos(-ang), np.sin(-ang)
    q = (pts - pts.mean(0)) @ np.array([[ca, -sa], [sa, ca]]).T
    return pts.mean(0), q.max(0) - q.min(0), np.degrees(ang), (q.min(0), q.max(0))


def _razao_caps(fonte):
    b = fonte.getbbox("H")
    return (b[3] - b[1]) / fonte.size


def texto(img, bb, linhas, fonte_src, cap_u, cor, centro_u, angulo, larg_u, fin, stroke_u=0.0, stroke_cor=None, sombra=None, pitch_mul=1.25, altura_u=None):
    x0, y0, x1, y1 = bb

    def px(p):
        return ((p[0] - x0) * fin, (y1 - p[1]) * fin)
    f0 = _fonte(fonte_src, 200)
    r = _razao_caps(f0)
    em = cap_u * fin / r
    f = _fonte(fonte_src, max(4, int(em)))
    st = int(round(stroke_u * fin))
    larg = max(f.getlength(l) + 2 * st for l in linhas)
    esc = 1.0
    if larg > larg_u * fin:
        esc = larg_u * fin / larg
    if altura_u:
        alt = (cap_u * fin / r * r) * (1 + (len(linhas) - 1) * pitch_mul) + 2 * st
        esc = min(esc, altura_u * fin / alt)
    if esc < 1.0:
        f = _fonte(fonte_src, max(4, int(em * esc)))
        st = int(round(stroke_u * fin * esc))
    em = f.size
    capp = _razao_caps(f) * em
    pitch = capp * pitch_mul
    Wc = int(max(f.getlength(l) for l in linhas) + 4 * st + 80)
    Hc = int(pitch * len(linhas) + em + 4 * st + 80)

    def camada(cor_fill, cor_stroke, dx=0, dy=0):
        c = Image.new("RGBA", (Wc, Hc), (0, 0, 0, 0))
        d = ImageDraw.Draw(c)
        for i, l in enumerate(linhas):
            cy = Hc / 2 + (i - (len(linhas) - 1) / 2) * pitch + dy
            d.text((Wc / 2 + dx, cy), l, font=f, fill=cor_fill + (255,), anchor="mm", stroke_width=st, stroke_fill=(cor_stroke or cor_fill) + (255,))
        return c
    lay = Image.new("RGBA", (Wc, Hc), (0, 0, 0, 0))
    if sombra:
        sdx, sdy, scor = sombra
        lay.alpha_composite(camada(scor, scor, sdx * fin, -sdy * fin))
    lay.alpha_composite(camada(cor, stroke_cor))
    lay = lay.rotate(angulo, resample=Image.BICUBIC, expand=True)
    cx, cy = px(centro_u)
    img.alpha_composite(lay, (int(round(cx - lay.width / 2)), int(round(cy - lay.height / 2))))
    return round(esc, 2)


def _grupo(P, C, idx, cores, jan, raio=None, filtrar=True):
    sel = selecionar(P, C, idx, cores, jan, raio)
    return sel, caixa(P, idx, sel, filtrar=filtrar)


# ---------------------------------------------------------------- receitas
# Placas do mundo 1: arquivo, id, texto, inclinação (graus), largura e altura úteis (px a 400 px/unidade)
MUNDO1 = [("sharedassets4.assets", 15, "GANHE MAIS DINHEIRO COM TREINO DE CORRIDA", 2.4, 780, 350),
          ("sharedassets4.assets", 17, "ARRASTE SEUS PATOS PARA PEGÁ-LOS", -4.55, 860, 330)]
COR_MUNDO1 = (102, 35, 0)
# Lojas (SHOP -> LOJA): arquivo, id, cor do texto
LOJAS = [("sharedassets4.assets", 22, (112, 0, 0)), ("sharedassets36.assets", 3, (69, 24, 38)), ("sharedassets37.assets", 12, (74, 0, 0)),
         ("sharedassets38.assets", 14, (54, 38, 112)), ("sharedassets39.assets", 5, (64, 31, 77)), ("sharedassets40.assets", 15, (48, 31, 59))]
# Ordem em que as texturas novas são criadas (decide o id de cada uma no arquivo)
ORDEM = [("resources.assets", 1115), ("resources.assets", 1133), ("sharedassets36.assets", 3), ("sharedassets37.assets", 12),
         ("sharedassets38.assets", 14), ("sharedassets39.assets", 3), ("sharedassets39.assets", 5), ("sharedassets4.assets", 15),
         ("sharedassets4.assets", 17), ("sharedassets4.assets", 22), ("sharedassets40.assets", 15), ("sharedassets68.assets", 12)]


def _melhor_layout(txt, caixa_w, caixa_h, cap_orig, pitch_orig):
    pal = txt.split()
    melhor = None
    for n in (2, 3, 4):
        for cortes in itertools.combinations(range(1, len(pal)), n - 1):
            lin = [" ".join(pal[a:b]) for a, b in zip((0,) + cortes, cortes + (len(pal),))]
            em = cap_orig / 0.716
            f = ImageFont.truetype(ARIAL, int(em))
            larg = max(f.getlength(l) for l in lin)
            alt = cap_orig + (len(lin) - 1) * pitch_orig
            s = min(1.0, caixa_w / larg, caixa_h / alt)
            larguras = [f.getlength(l) for l in lin]
            desb = (max(larguras) - min(larguras)) / max(larguras)
            chave = (round(s, 1), -desb)
            if melhor is None or chave > melhor[2]:
                melhor = (s, lin, chave)
    return melhor[0], melhor[1]


def _mundo1(o, txt, ang, cw, ch):
    ESC, FIN = 800, 400
    P, C, idx = malha(o)
    sel = np.array([all(tuple(C[v][:3]) == COR_MUNDO1 for v in tri) for tri in idx])
    im, (x0, y0, x1, y1) = rasterizar(P, C, idx[~sel], ESC, margem=0)
    im = im.resize((int(round((x1 - x0) * FIN)), int(round((y1 - y0) * FIN))), Image.LANCZOS)
    vt = np.unique(idx[sel].reshape(-1))
    tx0, ty0 = P[vt].min(0)[:2]
    tx1, ty1 = P[vt].max(0)[:2]
    cx = ((tx0 + tx1) / 2 - x0) * FIN
    cy = (y1 - (ty0 + ty1) / 2) * FIN
    cap, pitch = 64, 125
    s, linhas = _melhor_layout(txt, cw, ch, cap, pitch)
    em = int(cap / 0.716 * s)
    f = ImageFont.truetype(ARIAL, em)
    lh = pitch * s
    W = int(max(f.getlength(l) for l in linhas)) + 80
    H = int(lh * len(linhas) + em)
    cam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(cam)
    for i, l in enumerate(linhas):
        d.text((W / 2, H / 2 + (i - (len(linhas) - 1) / 2) * lh), l, font=f, fill=COR_MUNDO1 + (255,), anchor="mm")
    cam = cam.rotate(ang, resample=Image.BICUBIC, expand=True)
    im.alpha_composite(cam, (int(cx - cam.width / 2), int(cy - cam.height / 2)))
    return im, (x0, y0, x1, y1)


def gerar(achar, hey_comic, abadi, log=print):
    """achar(arquivo, id) -> objeto Sprite do jogo. Devolve {(arquivo, id): (imagem RGBA, (x0, y0, x1, y1))}."""
    res = {}
    for arq, pid, txt, ang, cw, ch in MUNDO1:
        res[(arq, pid)] = _mundo1(achar(arq, pid), txt, ang, cw, ch)
        log(f"  placa {pid} de {arq}")
    for arq, pid, cor in LOJAS:
        P, C, idx = malha(achar(arq, pid))
        jan = (-1.6, 0.0, 0.4, 1.15) if pid == 14 else (-2.2, 0.2, 0.2, 1.8)
        sel, (cen, tam, ang, _) = _grupo(P, C, idx, [cor], jan, 0.9)
        img, bb = base_sem(P, C, idx, sel, 160)
        texto(img, bb, ["LOJA"], hey_comic, tam[1] * 0.98, cor, cen, ang, tam[0] * 1.02, 160)
        res[(arq, pid)] = (img, bb)
        log(f"  loja {pid} de {arq}")
    arq, pid = "sharedassets39.assets", 3          # JUMP -> SALTO
    P, C, idx = malha(achar(arq, pid))
    sel, (cen, tam, ang, _) = _grupo(P, C, idx, [(255, 204, 144), (102, 39, 107)], (-0.8, 0.9, 0.0, 0.5))
    img, bb = base_sem(P, C, idx, sel, 300)
    texto(img, bb, ["SALTO"], abadi, tam[1] * 0.9, (255, 204, 144), cen, ang, tam[0] * 1.05, 300, stroke_u=0.02, stroke_cor=(102, 39, 107))
    res[(arq, pid)] = (img, bb)
    log("  salto")
    arq, pid = "sharedassets68.assets", 12         # painel START/TURN/END -> INÍCIO/VIRAR/FIM
    P, C, idx = malha(achar(arq, pid))
    rot = [((0, 0, 84), (-1.4, -0.6, 0.4, 0.7), "INÍCIO"), ((202, 46, 0), (-0.4, 0.4, 0.4, 0.7), "VIRAR"), ((162, 0, 84), (0.7, 1.4, 0.4, 0.7), "FIM")]
    sels = [(_grupo(P, C, idx, [c], j), tx, c) for c, j, tx in rot]
    rem = np.zeros(len(idx), bool)
    for (s, _), tx, c in sels:
        rem |= s
    img, bb = base_sem(P, C, idx, rem, 400)
    for (s, (cen, tam, ang, _)), tx, c in sels:
        texto(img, bb, [tx], ARIAL, tam[1] * 0.95, c, cen, ang, 1.0, 400)
    res[(arq, pid)] = (img, bb)
    log("  painel")
    for pid, linhas, cap, lw, lh in ((1115, ["FIM DA", "CORRIDA"], 0.72, 2.05, 1.75), (1133, ["JÁ!"], 1.15, 2.2, 1.6)):
        arq = "resources.assets"                    # RACE OVER -> FIM DA CORRIDA, GO -> JÁ!
        P, C, idx = malha(achar(arq, pid))
        sel, (cen, tam, ang, _) = _grupo(P, C, idx, [(255, 255, 255), (0, 0, 0), (35, 31, 32)], (-1.2, 1.2, -1.0, 1.0), filtrar=False)
        img, bb = base_sem(P, C, idx, sel, 250)
        texto(img, bb, linhas, abadi, cap, (255, 255, 255), cen, 0, lw, 250, stroke_u=0.05, stroke_cor=(0, 0, 0),
              sombra=(0.05, 0.08, (0, 0, 0)), pitch_mul=1.3, altura_u=lh)
        res[(arq, pid)] = (img, bb)
        log(f"  {'fim da corrida' if pid == 1115 else 'já'}")
    return res
