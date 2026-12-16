# Duck Life 4 — Tradução PT-BR

Tradução para português do Brasil do jogo **Duck Life 4** (MoFunZone, Steam).

> Tradução de fãs, sem fins lucrativos e sem vínculo com a MoFunZone, **feita por IA (Claude Code, da Anthropic) com revisão do criador**. Você precisa ter o jogo original na Steam; o instalador **não contém nem distribui nenhum arquivo do jogo**, ele altera a sua cópia local.

## O que está traduzido

- Diálogos de rivais, lojistas e treinadores, e os tutoriais dos minijogos (versões de toque e de PC).
- Menus, mapa, lojas, nomes e descrições de itens (cabelos, chapéus, fantasias, olhos e ovos), avisos e telas de fim de corrida.
- Textos que ficam no código do jogo (botões COMPRAR/ESCOLHER/REMOVER, resultados de corrida, avisos de chaves e outros).
- Rótulos de habilidade no fim dos minijogos (CORRIDA, NATAÇÃO, VOO, ESCALADA, SALTO, INTELIGÊNCIA) e "NV" no lugar de "LV".
- **Imagens com texto:** as telas do torneio ("TORNEIO", "ESCOLHA SEUS 3 CORREDORES", "DIGITE O NOME DA SUA EQUIPE"), as placas do mundo 1, as placas das lojas (LOJA), SALTO, o painel INÍCIO/VIRAR/FIM, "FIM DA CORRIDA" e "JÁ!".
- **Idioma fixo em português** no seletor de jogos, em qualquer Windows.
- **Acentos funcionando:** as fontes Hey Comic e chumbly ganham `á à â ã é ê í ó ô õ ú ç º` montados com os traços da própria fonte.
- Textos longos encolhem sozinhos até 80% do tamanho original para caber nas caixas.
- Os nomes de pessoas e de personagens ficam em inglês, como no original.

## Instalação (Windows)

1. Baixe o `DuckLife4-PTBR-vX.Y.Z.zip` na aba **Releases** e extraia.
2. Feche o jogo.
3. Execute `Instalar-DuckLife4-PTBR.exe` e escolha **1 — Instalar**. Leva alguns minutos (as imagens são geradas no seu PC).
4. Abra o jogo normalmente pela Steam.

O instalador encontra o jogo sozinho (biblioteca Steam); se não achar, ele pede a pasta que contém `Duck Life 4.exe`.

**Espaço em disco:** o instalador guarda uma cópia dos arquivos originais (cerca de 20 MB) em `_backup_ptbr`, dentro da pasta do jogo.

**Desinstalar:** rode o instalador de novo e escolha **2 — Restaurar**, ou use *Propriedades > Arquivos instalados > Verificar integridade* na Steam.

**Depois de uma atualização do jogo:** rode o instalador de novo. Ele percebe que a Steam trocou os arquivos e refaz o backup. Textos novos que a tradução ainda não tem aparecem em inglês.

### Aviso do Windows / antivírus

O `.exe` não é assinado digitalmente. O Windows SmartScreen pode mostrar "O Windows protegeu o computador": clique em **Mais informações > Executar assim mesmo**. Alguns antivírus marcam programas empacotados com PyInstaller por engano. Se preferir, use o código-fonte abaixo, que faz exatamente a mesma coisa.

## Rodando pelo código-fonte

Requer Python 3.11+ no Windows.

```bash
pip install -r requirements.txt
python instalar.py                 # menu interativo
python instalar.py instalar --jogo "C:\Program Files (x86)\Steam\steamapps\common\Duck Life 4"
python instalar.py restaurar
```

Para gerar o `.exe`: `compilar.bat`.

## Como funciona

| Etapa | O que faz |
|---|---|
| Textos | O `data.unity3d` guarda diálogos e tutoriais (XML), itens de loja (XML), as tabelas do seletor de jogos (JSON, coluna `pt`; a coluna `en` é a chave de busca e não muda) e os textos das cenas. O instalador troca só os textos traduzidos e regrava o arquivo. Linhas e itens comentados no XML são ignorados. |
| Tamanho do texto | Todo texto de interface que ficou do tamanho do original ou maior ganha ajuste automático de tamanho (Best Fit), com mínimo de 80%. |
| Fontes | Acrescenta as letras acentuadas que faltam, compondo letra + acento com os glifos da própria fonte. |
| Imagens do torneio | O texto em inglês é apagado da imagem do seu jogo (preenchido com a cor em volta) e o texto em português é desenhado com a fonte Abadi do próprio jogo, na mesma altura e cor. |
| Placas vetoriais | As placas do mundo 1, das lojas e do painel são desenhos feitos de triângulos coloridos, sem textura. O instalador tira os triângulos do texto, desenha a placa e escreve o texto novo (fontes Hey Comic e Abadi do jogo, ou Arial Bold do Windows), e então o sprite passa a usar essa imagem. |
| Código | Os textos do `Assembly-CSharp.dll` são trocados com o [Mono.Cecil](https://github.com/jbevain/cecil) (`dados/dll.ps1`). O seletor de jogos é fixado em português e os rótulos de habilidade são traduzidos sem mexer na chave interna do save. |

O texto original e a arte do jogo não são distribuídos: a tradução usa o hash (SHA-1) de cada frase em inglês como chave, e as imagens são geradas no seu PC a partir dos seus arquivos.

## Problemas conhecidos

- Logos e alguns ícones com texto desenhado continuam como no original.
- Alguns textos montados pelo código a partir de pedaços podem ficar com a ordem das palavras estranha.

## Créditos

- Criador: [kaua0f0m](https://github.com/kaua0f0m)
- Tradução: Claude Code (Anthropic), com revisão do criador
- Jogo original: MoFunZone
- Mono.Cecil: Jb Evain (licença MIT, `dados/Mono.Cecil-LICENSE.txt`)

Código do instalador: licença MIT (`LICENSE`). Textos traduzidos: CC BY-NC 4.0 (`LICENSE-TRADUCAO.txt`).
