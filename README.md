# Diagramação e alocação de questões em provas: ENEM, Fuvest e Provão Paulista

Estudo de diagramação de provas por programação linear inteira, aplicado a provas reais: ENEM 2021–2025,
Fuvest (1ª fase) 2022–2026 e Provão Paulista Seriado (3ª série) 2023–2025. O modelo, os dados extraídos dos PDFs
oficiais, a resolução com SCIP e Gurobi, as provas remontadas com a solução ótima e um conjunto sintético para
comparar solvers e heurísticas.

**Pergunta:** reordenando as questões, as provas poderiam ter sido impressas em menos páginas?

**Resposta curta:** depende da prova. O ENEM já é ótimo em 8 das 10 provas (economia de 1 página nas outras
duas). A Fuvest e o Provão deixam um quarto da página em branco e admitem economias de 1 a 7 páginas por caderno,
sempre sem fragmentar questão entre páginas, coisa que a Fuvest fazia em 2022 e 2023.

## 1. O problema de otimização

Cada questão `i` ocupa `w_i` linhas e não pode ser fragmentada entre páginas; a página `j` comporta `L_j`
linhas. Queremos o menor número de páginas que acomode todas as questões: um problema de empacotamento
unidimensional (*bin packing*), modelado como programa linear inteiro binário.

```
min   Σ_j y_j
s.a.  Σ_j x_ij = 1                 ∀ i          (cada questão em exatamente uma página)
      Σ_i w_i x_ij ≤ L_j y_j       ∀ j          (capacidade; página só recebe questões se usada)
      x_ij, y_j ∈ {0,1}
```

com `x_ij = 1` se a questão `i` vai para a página `j` e `y_j = 1` se a página `j` é usada; `m = n` páginas
candidatas, escolha segura (no pior caso, uma questão por página). Um limite inferior imediato é `⌈Σ w_i / L⌉`,
e a heurística *first-fit decreasing* (FFD) fornece um limite superior. A primeira página de cada seção carrega o
título da seção quando ele existe (só no ENEM): `L_1 = L − t`, com `t` de 2 a 4 linhas medido no PDF, e `y_1 = 1`;
nas demais páginas `L_j = L`.

**Seções.** Uma seção é um conjunto de questões que a prova mantém junto e separado dos demais por quebra de
página. O modelo é resolvido **uma vez por seção** e o total da prova é a soma dos ótimos; como as páginas são
bins intercambiáveis, isso equivale a proibir páginas com seções misturadas. No ENEM são seis (inglês 1–5,
espanhol 1–5, Linguagens 6–45, Humanas 46–90; Natureza 91–135, Matemática 136–180), e inglês e espanhol nunca
dividem página. O Provão não tem títulos, mas cada caderno traz duas áreas contíguas (dia 1: Linguagens 1–24 e
Natureza 25–48; dia 2: Matemática 1–21 e Humanas 22–42), a segunda sempre começando no topo de uma coluna; elas
são tratadas como seções, regra um pouco mais estrita que a do próprio Provão, que deixa a página de fronteira
com as duas. A Fuvest (1ª fase, "conhecimentos gerais") mistura as disciplinas ao longo das 90 questões, sem
blocos, e por isso cada caderno é uma seção; não há lista oficial de disciplina por questão para confirmar, e a
evidência é a classificação por palavras-chave do enunciado e o relato de professores sobre a prova de 2026.

**Textos compartilhados.** Um texto que serve a várias questões ("Texto para as questões 01 e 02") forma com
elas um único item indivisível (bloco `B01-02`) quando o conjunto cabe numa página. Quando não cabe (1 caso no
ENEM 2025, 5 no Provão), `contiguidade.py` garante, sem alterar o modelo, que nenhuma outra questão fique entre o
texto e suas questões nem entre elas: o texto é fundido com um prefixo das questões e as restantes viram um item de
continuação; cada ponto de corte possível é uma instância resolvida à parte; na solução, o bloco fecha uma página e
a continuação abre a seguinte, o que é só uma escolha de ordem, já que as páginas do modelo não têm ordem. Entre as
variantes de menor ótimo procura-se, também no pool de soluções ótimas do Gurobi, uma que admita essa ordem e feche
no papel. Nos 4 cadernos afetados o resultado tem o mesmo número de páginas do empacotamento sem a exigência, logo
é ótimo também com ela.

## 2. Dados: de PDF a `w_i` e `L`

Os dois parâmetros do modelo foram extraídos diretamente dos PDFs oficiais com a biblioteca PyMuPDF, pelo
script `extrai_linhas.py`: para cada questão, a altura que ela ocupa na página, do cabeçalho ao fim das
alternativas, figuras incluídas, dividida pela entrelinha do texto da prova; para a página, a altura útil das
duas colunas mais uma folga entre questões, na mesma unidade, arredondada para baixo. Os valores são inteiros:
`w_i` vai de 10 a 139 linhas e `L` de 104 a 140 conforme a prova e o ano.

O extrator tem um núcleo comum (geometria, calibração, corte em itens, medida, blocos, instâncias) e um perfil
por prova, escolhido pelo nome do arquivo, que decide só quatro coisas: como reconhecer o cabeçalho da questão,
se há títulos de seção, quais são as seções e como reconhecer um texto compartilhado ("Texto para as questões
17 e 18" no ENEM e na Fuvest; "Leia o texto para responder às questões de números 01 a 05" no Provão e, na
Fuvest 2022, "Leia os seguintes textos ... para responder às questões de 20 a 22").

| | ENEM | Fuvest 1ª fase | Provão Paulista 3ª série |
|---|---|---|---|
| fonte | INEP, 1 caderno por dia (azul/amarelo) | fuvest.br, acervo oficial, versão V/V1 | cópias não oficiais (Estratégia); Vunesp bloqueia download; só a versão 1 |
| página | 200 × 275 mm, 32 páginas | A4, 26 a 38 páginas | 200 × 250 (2023–24) ou 260 mm (2025); capa menor que o miolo; 20 a 32 páginas |
| cabeçalho | "QUESTÃO NN" em negrito | só o número: "{05}" 8 pt negrito (2025–26) ou "05" 13 pt (2022–24) | "QUESTÃO NN" em caixa sombreada |
| itens por caderno | 95 (1º dia, 1–5 em duas línguas) / 90 | 90 questões, 79 a 85 itens após blocos | 48 (dia 1) / 42 (dia 2); numeração reinicia por caderno |
| seções | 4 (1º dia) / 2 | 1 (disciplinas misturadas) | 2 áreas contíguas por caderno |
| textos compartilhados | 1 em cinco anos | 4 a 9 por prova | 5 a 7 no dia 1, nenhum no dia 2; 5 não cabem numa página |
| questões fragmentadas entre páginas | 0 | 5 (2022), 13 (2023), 1, 0, 2 | 0, 0, 2, 0, 2, 0 (só blocos de texto) |
| espaço vazio no fim das páginas | 5 a 9 % | 23 % | 23 % |
| outras peculiaridades | | marcas invisíveis "¬" no PDF de 2026 | rodapé fora da área recortada; marcas invisíveis de 6 pt nas alternativas |

A extração produz, por prova, um `.csv` por questão (com `w_i` e sua decomposição em texto, figura e
espaçamento, e a página e coluna em que foi impressa), um `.csv` por página (capacidade e ocupação real) e um
`.json` por seção, que é a instância entregue ao solver. Detalhes do método estão em `enem/dados/README.md`.

## 3. Resolução

`gera_modelo.py` escreve um arquivo MPS por seção (formato aceito por Gurobi, SCIP, CBC, HiGHS) com o modelo
exatamente como acima, `m = n`: de 1 640 a 7 310 variáveis binárias por seção. `resolve_scip.py` e
`resolve_gurobi.py` resolvem todos com o SCIP 9 (via PySCIPOpt) e com o Gurobi 14 (licença acadêmica),
parâmetros padrão, limite de 600 s. Os dois chegaram ao mesmo valor em todas as 47 seções, e o Gurobi provou
todas; o SCIP provou todas menos uma. A figura compara, caderno a caderno, o tempo dos dois solvers e das
heurísticas descritas logo abaixo, com as seções empilhadas; o painel inferior traz as instâncias sintéticas da
seção 6 (valores em `*/dados/resultados_*.csv` e `sintetico/dados/comparacao.csv`):

![Tempo por caderno de SCIP, Gurobi, FFD e BFD, com as seções empilhadas, e por instância sintética](docs/figuras/tempo_por_prova.png)

No ENEM (30 seções, até 2 070 binárias) o SCIP leva 67 s no total, com 38 s numa única seção, e o Gurobi 0,6 s,
sempre em 1 nó. No Provão (12 seções, 462 a 1 122 binárias) ambos ficam abaixo de 0,4 s, exceto em Natureza 2025:
17,5 s e 381 mil nós no Gurobi, 600 s sem prova no SCIP. Na Fuvest (5 cadernos, 6 320 a 7 310 binárias) o SCIP
leva 0,3 s em 2022 e 2023 e de 332 a 594 s em 2024–2026; o Gurobi, no máximo 0,5 s e 1 nó.

Em 45 das 47 seções o ótimo coincide com o limite inferior `⌈Σ w_i / L⌉`, e a diferença entre os solvers está só
nas heurísticas primais de raiz: o Gurobi encontra o empacotamento ótimo antes de ramificar; o SCIP ramifica
milhares de nós até achá-lo, e nas instâncias de 7 mil binárias chega perto do limite de tempo. As exceções são
duas seções do Provão 2025 em que questões de página inteira ou acima de meia página inviabilizam o
empacotamento perfeito: Humanas (limite 8, ótimo 9), que o pré-processamento de ambos os solvers resolve na raiz,
e Natureza (limite 9, ótimo 10), em que provar exige esgotar a árvore, o que o Gurobi fez em 381 mil nós e o SCIP
não concluiu em 600 s.

**Heurísticas.** `solucoes_heuristicas.py` implementa *first-fit decreasing* (FFD) e *best-fit decreasing* (BFD)
com as mesmas páginas candidatas do modelo (m = n, título na primeira); `roda_heuristicas.py` as aplica a qualquer
pasta de instâncias e grava CSVs que entram nas figuras. Nas provas reais as duas devolvem exatamente
as mesmas páginas em todas as 47 seções, em menos de 0,1 ms (FFD) e 0,25 ms (BFD) cada, contra centésimos de
segundo a minutos dos solvers; acertam o ótimo em 28 das 47 seções e erram por exatamente 1 página nas outras 19
(13 no ENEM, 3 na Fuvest, 3 no Provão). Ou seja, a heurística entrega em microssegundos uma solução a no máximo
uma página do ótimo, e o solver serve para fechar essa página: foi ela a diferença entre "empata com a prova
impressa" e "economiza" em 2023 e 2024 no ENEM.

## 4. Resultados

Páginas de questões por caderno para cada método, com as seções empilhadas; a linha cinza é a prova impressa.
SCIP e Gurobi coincidem em todas as seções, assim como FFD e BFD. Na Fuvest 2025 e 2026 a versão levada ao papel
tem 29 páginas, uma acima do ótimo (ver ressalva). O painel inferior mostra, para o sintético, quantas páginas
cada método fica acima do limite inferior.

![Páginas por caderno de SCIP, Gurobi, FFD e BFD, com as seções empilhadas, e páginas acima do limite inferior no sintético](docs/figuras/paginas_por_prova.png)

Em 2024, 1º dia, Ciências Humanas cai de 12 para 11 páginas, mas separar o bloco de espanhol do de inglês, que o
INEP imprimiu na mesma página, custa a página de volta; por isso a prova fica em 29.

- **ENEM**: o INEP diagrama cada seção com folga de no máximo uma página; só 2023 (1º dia, Linguagens 13 → 12)
  e 2024 (2º dia, Matemática 16 → 15) admitem economia.
- **Fuvest**: 1 página em 2022 e 2023 e 5, 4 e 8 em 2024–2026 no modelo. Em 2022 e 2023 a prova impressa
  fragmentava 5 e 13 questões entre páginas; a solução ótima elimina a fragmentação e ainda usa uma página a menos.
- **Provão**: 2 a 5 páginas por caderno (de 16 a 22 impressas; 117 → 95 no total), a maior folga das três
  provas. Manter cada área em páginas próprias custa 1 página em três cadernos, em relação a um empacotamento que
  misturasse as áreas.

**Ressalva.** Duas simplificações do modelo fazem com que nem toda solução ótima caiba no papel: a página é um
recipiente contínuo de `L` linhas, mas a prova tem duas colunas, e uma questão só continua na coluna seguinte
entre duas linhas de texto, nunca no meio de uma figura, perdendo uma fração de linha no pé da coluna; e `w_i`
é inteiro, então uma página com `Σ w_i = L` pode ter tamanho real um pouco maior que a página. Isso foi contornado
sem alterar o modelo: a capacidade `L` é arredondada para baixo e, quando a solução do solver tinha uma página que
não cabia, `verifica_solucoes.py` toma outra solução ótima (sementes do SCIP ou pool de soluções do Gurobi) e
testa cada uma na diagramação, ficando com a primeira que fecha sem reduzir nada. Bastou isso no ENEM (2 a 5
sementes), no Provão (1 a 9 sementes) e na Fuvest 2022–2024 (até 200 soluções testadas). Na Fuvest 2025 e 2026
nenhuma solução ótima coube (97 e 718 testadas): são provas de questões longas com poucos pontos de corte, e o
ótimo de 28 páginas é apertado demais para as duas colunas; usou-se então a primeira solução com 29 páginas que
cabe, ainda 3 e 7 páginas abaixo do impresso. É o único ponto em que o resultado levado ao papel difere do ótimo
do modelo.

## 5. Provas remontadas

Para cada prova com economia (`enem/melhorias/`, `fuvest/melhorias/`, `provao/melhorias/`), `monta_pdf.py` gera
`<prova>_otimizada.pdf`: cada questão é recortada do PDF original e reposicionada na página indicada pelo solver,
mantendo numeração, cabeçalhos e rodapés; seções sem economia, capa, redação e rascunho são copiadas. Dentro da
página as questões seguem a ordem original; uma questão que não cabe no fim da coluna esquerda é movida inteira
para a direita quando há folga e, se não há, continua na coluna seguinte cortada entre linhas, sem cabeçalho órfão
nem alternativa viúva; a ordem só é alterada quando essas regras não fecham a página. Nas seções com texto
compartilhado solto, a ordem das páginas e dos itens vem de `contiguidade.py` (coluna `pinos` do CSV de resultados)
e os itens do grupo não são permutados. Nenhum recorte foi reduzido
em nenhuma das 14 provas remontadas. Uma página a menos nem sempre é papel a menos: o caderno do ENEM é múltiplo
de 4 páginas, então 31 páginas ainda são 16 folhas; na Fuvest e no Provão, com cadernos de 2 em 2, as economias
de 2 a 7 páginas correspondem a 1 a 3 folhas por caderno.

## 6. Instâncias sintéticas

Para comparar os solvers (e, depois, heurísticas) em tamanhos que variam por ordens de magnitude,
`scripts/gera_sintetico.py` gera instâncias com `L = 120` e tamanhos sorteados da distribuição empírica das
1 595 questões reais, normalizadas para essa capacidade (média 37 linhas, desvio 17, de 10 a 120), com
`n = 10, 30, 100, 300, 1000` e `m = n` (de 110 a 1 001 000 binárias). `compara_solvers.py` reúne tudo em
`sintetico/dados/comparacao.csv` com limite inferior, FFD e, por solver, páginas, limitante, status e tempo
(limite de 300 s por instância); aceita CSVs extras de heurísticas (`roda_heuristicas.py`).

Os resultados estão no painel inferior das duas figuras acima: tempo por instância na seção 3 e páginas acima
do limite inferior na seção 4.

Leitura: até 100 itens os dois solvers provam o ótimo, mas o SCIP já leva 139 s onde o Gurobi leva 0,1 s. Em
300 itens o Gurobi fecha em 5 s e o SCIP esgota os 300 s com uma solução pior que o FFD (99 contra 97). Em
1 000 itens nenhum dos dois prova: o Gurobi fica a 1 página do limite inferior (308 contra 307, 55 nós), enquanto
o SCIP nem termina a relaxação linear da raiz (limitante 1,0) e devolve 323, nove páginas acima do FFD. As
heurísticas FFD e BFD coincidem em todas as instâncias e ficam a 1 página do limite inferior até n = 300 e a 7 em
n = 1000, em milissegundos; em 1 000 itens elas superam o SCIP e ficam 6 páginas atrás do Gurobi. Com `m = n` o
tamanho do modelo cresce com n², o que torna o arquivo de 1 000 itens (88 MB) um problema de leitura e de
relaxação antes mesmo de ser um problema de busca.

## 7. Limitações do modelo

- A capacidade por página soma as duas colunas; uma figura que não cabe no fim de uma coluna deixa espaço vazio
  que o modelo não vê. O ótimo é um limite inferior do que uma diagramação real alcança; a busca entre soluções
  ótimas alternativas contorna isso quando existe uma diagramável, o que falhou só na Fuvest 2025 e 2026.
- A contiguidade entre texto compartilhado e suas questões é garantida depois da resolução, não pelo modelo; ficou
  provada ótima porque, nos 4 cadernos, coincidiu com o ótimo sem a exigência. Se não coincidisse, a busca entre
  soluções ótimas alternativas não seria exaustiva.
- `w_i` é arredondado ao inteiro mais próximo; o erro acumulado por página é de até 2 linhas, atenuado pelo
  arredondamento de `L` para baixo.
- As cópias do Provão não são os PDFs oficiais da Vunesp, e só a versão 1 de cada caderno estava disponível.
- A ausência de blocos por disciplina na Fuvest foi inferida do conteúdo das questões, não de documento oficial.

## 8. Reprodução

```
pip install pymupdf pyscipopt gurobipy            # Gurobi exige licença (acadêmica: grbgetkey)
python scripts/extrai_linhas.py enem/provas enem/dados     # idem: fuvest/provas fuvest/dados ; provao/provas provao/dados
python scripts/gera_modelo.py enem/dados/instancias enem/modelos
python scripts/resolve_scip.py   "enem/modelos/*.mps" enem/dados/resultados_scip.csv   600
python scripts/resolve_gurobi.py "enem/modelos/*.mps" enem/dados/resultados_gurobi.csv 600
python scripts/verifica_solucoes.py enem/provas/2023_D1_CD1.pdf enem/dados/resultados_scip.csv 60 120 enem/modelos scip   # ou gurobi
python scripts/contiguidade.py provao/provas/provao2024_dia1_LC_CN.pdf provao/dados/instancias provao/dados/resultados_scip.csv   # textos soltos
python scripts/melhorias.py enem/provas enem/dados enem/modelos enem/dados/resultados_scip.csv enem/melhorias --incluir enem2024_dia1
python scripts/gera_sintetico.py && python scripts/gera_modelo.py sintetico/dados/instancias sintetico/modelos
python scripts/resolve_gurobi.py "sintetico/modelos/*.mps" sintetico/dados/resultados_gurobi.csv 300
python scripts/resolve_scip.py   "sintetico/modelos/*.mps" sintetico/dados/resultados_scip.csv   300
python scripts/roda_heuristicas.py sintetico/dados/instancias sintetico/dados      # FFD e BFD de solucoes_heuristicas.py
python scripts/compara_solvers.py sintetico/dados FFD=sintetico/dados/resultados_ffd.csv BFD=sintetico/dados/resultados_bfd.csv
python scripts/gera_graficos.py                   # figuras do README em docs/figuras/
```

Estrutura da pasta (todos os comandos são executados a partir da raiz):

```
scripts/     extrai_linhas.py (PDF -> instâncias), gera_modelo.py (.mps), resolve_scip.py, resolve_gurobi.py,
             verifica_solucoes.py (ótimos diagramáveis), contiguidade.py (textos compartilhados contíguos),
             monta_pdf.py e melhorias.py (provas remontadas),
             gera_sintetico.py, solucoes_heuristicas.py (FFD e BFD), roda_heuristicas.py, compara_solvers.py,
             gera_graficos.py (figuras do README);
             cadernos.py é um experimento à parte (famílias de cadernos ótimos sem página em comum)
enem/        provas/ (PDFs do INEP), dados/ (csv, instancias/, resultados; README.md com o método de extração),
             modelos/ (.mps), melhorias/ (uma pasta por prova remontada), solucoes_gurobi/ (.sol do gurobi_cl)
fuvest/      provas/, dados/, modelos/, melhorias/ — mesma organização
provao/      provas/, dados/, modelos/, melhorias/ — mesma organização
sintetico/   dados/ (instancias/, resultados, comparacao.csv) e modelos/ (gerados pelo gera_modelo; fora do git)
docs/        figuras/ (geradas por gera_graficos.py)
```
