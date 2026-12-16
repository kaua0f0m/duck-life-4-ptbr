# Gera a pasta dados/ do instalador a partir do projeto de traducao (fora do repositorio: ..\textos_todos.json etc.).
#   dados/dados.json : traducoes indexadas pelo hash (SHA-1, 16 digitos) do original em ingles (tabelas, cena) ou pelo indice (dialogos, itens)
#   dados/dll.json   : textos do codigo do jogo, {"Tipo::Metodo#n": {"<hash do ingles>": "portugues"}}
# O texto original do jogo nao e distribuido.
import collections, hashlib, json, os, shutil

PROJ = r"C:\Users\kaua0f0m\Documents\Traducoes\Duck Life 4"
REPO = os.path.join(PROJ, "DuckLife4-PTBR")
DADOS = os.path.join(REPO, "dados")
os.makedirs(DADOS, exist_ok=True)

def chave(s): return hashlib.sha1(s.encode("utf-8")).hexdigest()[:16]
def unesc(s):
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            n = s[i + 1]; out.append({"n": "\n", "r": "\r", "t": "\t", "\\": "\\"}.get(n, c + n)); i += 2
        else: out.append(c); i += 1
    return "".join(out)

todos = {d["id"]: d for d in json.load(open(PROJ + r"\textos_todos.json", encoding="utf-8"))}
trad = json.load(open(PROJ + r"\traducao.json", encoding="utf-8"))
cena = json.load(open(PROJ + r"\cena_textos.json", encoding="utf-8"))

jsn = collections.defaultdict(dict)       # tabelas com coluna pt: {arquivo: {indice: [hash do en, pt]}}
xml = collections.defaultdict(dict)       # dialogos/tutoriais: {arquivo: {"idTexto|n": pt}}
itens = collections.defaultdict(dict)     # itens de loja: {arquivo: {"indice|campo": pt}}
for i, d in todos.items():
    if i not in trad: continue
    if d["tipo"] in "UG":
        jsn[{"U": "UITranslations", "G": "GameDescriptions"}[d["tipo"]]][str(int(i[1:]))] = [chave(d["en"]), trad[i]]
    elif d["tipo"] == "X":
        _, arq, tid, j = i.split(":", 3); xml[arq][tid + "|" + j] = trad[i]
    elif d["tipo"] == "I":
        _, arq, k, campo = i.split(":", 3); itens[arq][k + "|" + campo] = trad[i]

# cena: {hash do texto original exato: pt}; os dois newText (versao PC dos textos de toque) foram traduzidos a mao
mapa = {d["en"]: trad[i] for i, d in todos.items() if d["tipo"] == "S" and i in trad}
mapa.update({
    "1 year after the ban of genetically modified ducks... (click to continue)": "1 ano após a proibição dos patos geneticamente modificados... (clique para continuar)",
    "HE WANTS TO RACE YOU!  JUST CLICK ON HIM TO START THE RACE": "ELE QUER CORRER COM VOCÊ!  É SÓ CLICAR NELE PARA COMEÇAR A CORRIDA",
})
cena_map = {chave(en): pt for en, pt in mapa.items()}
objs = sorted({(it["arq"], it["pid"]) for it in cena["itens"] if it["texto"] in mapa})
usados = "".join(sorted({c for t in trad.values() for c in t if ord(c) > 127}))
json.dump({"json": jsn, "xml": xml, "itens": itens, "cena": cena_map, "objs": objs, "usados": usados},
          open(DADOS + r"\dados.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("dados.json:", {k: len(v) for k, v in jsn.items()}, "| xml", {k: len(v) for k, v in xml.items()}, "| itens", sum(len(v) for v in itens.values()),
      "| cena", len(cena_map), "| objetos de cena", len(objs), "| caracteres", usados)

dll = collections.defaultdict(dict); n = 0
for ln in open(PROJ + r"\mapa_dll.tsv", encoding="utf-8").read().split("\n"):
    c = ln.split("\t")
    if len(c) < 3: continue
    dll[c[0]][chave(unesc(c[1]))] = unesc(c[2]); n += 1
json.dump(dll, open(DADOS + r"\dll.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("dll.json:", n, "textos em", len(dll), "ids")
shutil.copy(PROJ + r"\ferramentas\Mono.Cecil.dll", DADOS + r"\Mono.Cecil.dll")
