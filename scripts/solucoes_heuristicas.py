"""
    Cada prova é um dia do ENEM (ex.: "enem2025_dia2"), um ano da Fuvest (ex.: "fuvest2026") ou um
    caderno do Provão Paulista (ex.: "provao2025_dia1"). Cada prova tem seções, e cada seção
    é um problema de bin packing independente (o total da prova é a soma das seções) pois seção 
    é separada das outras: ela começa em página nova e nunca divide página com outra seção.
    (Fuvest: uma seção só, GERAL; Provão: duas áreas por caderno, LT/CNT ou MT/CHSA.)
    As instâncias sintéticas (ex.: "n100_s1", seção GERAL) são lidas do mesmo jeito.
"""
import json, glob, os, time, sys

# Ordem das seções dentro de uma prova (ENEM dia 1, ENEM dia 2, Provão dia 1, Provão dia 2, Fuvest/sintético)
ORDEM = ["ING", "ESP", "LC", "CH", "CN", "MT", "LT", "CNT", "CHSA", "GERAL"]

# First-fit decreasing: ordena as questões da maior para a menor 
# e coloca cada uma na primeira página candidata em que cabe.
def ffd(secao):
    ids, w, capacidades = secao["ids"], secao["w"], secao["capacidades"]

    # Índices das questões em razão do tamanho da maior para a menor
    ordem = sorted(range(len(w)), key=lambda i: -w[i])  
    # carga[j] = linhas já ocupadas na página candidata j 
    carga = [0] * len(capacidades)     
    # paginas[j] = ids das questões alocadas na página j                         
    paginas = [[] for _ in capacidades]                         

    # Percorre as questões da maior para a menor
    for i in ordem:
        alocada = False

        # Para cada questão, percorre as páginas candidatas
        for j in range(len(capacidades)):
            # Primeira página candidata onde cabe
            if carga[j] + w[i] <= capacidades[j]:
                carga[j] += w[i] # Ocupa w[i] linhas na página j
                paginas[j].append(ids[i]) # Atribui questão à página
                alocada = True
                break
        
        if not alocada:
            raise ValueError(f"Questão {ids[i]} não foi alocada!")
    
    # Descarta as páginas candidatas não usadas
    while paginas and not paginas[-1]:                   
        paginas.pop()

    return paginas   

# Best-fit decreasing: ordena as questões da maior para a menor e coloca cada uma
# na página candidata onde ela cabe e que fica com a menor sobra de espaço depois de
# recebê-la (ou seja, a página mais "justa"). Em caso de empate, vale a primeira página.
def bfd(secao):
    ids, w, capacidades = secao["ids"], secao["w"], secao["capacidades"]

    # Índices das questões em razão do tamanho da maior para a menor
    ordem = sorted(range(len(w)), key=lambda i: -w[i])
    # carga[j] = linhas já ocupadas na página candidata j
    carga = [0] * len(capacidades)
    # paginas[j] = ids das questões alocadas na página j
    paginas = [[] for _ in capacidades]

    # Percorre as questões da maior para a menor
    for i in ordem:
        menor_sobra = float("inf")
        melhor_j = -1

        # Para cada questão, procura a página onde ela cabe com a menor sobra
        for j in range(len(capacidades)):
            # Espaço que restaria na página j se a questão fosse colocada nela
            sobra = capacidades[j] - carga[j] - w[i]
            if sobra >= 0 and sobra < menor_sobra:
                menor_sobra, melhor_j = sobra, j
        
        if melhor_j != -1:
            carga[melhor_j] += w[i]            # Ocupa w[i] linhas na página escolhida
            paginas[melhor_j].append(ids[i])   # Atribui a questão à página
        else:
            raise ValueError(f"Questão {ids[i]} não foi alocada!")

    # Descarta as páginas candidatas não usadas
    while paginas and not paginas[-1]:
        paginas.pop()

    return paginas

def preparacao(provas, metodo, mostra_paginas=False):
    # Resultado de cada prova inteira: {nome da prova: (total de páginas, tempo total em segundos)}
    resultados = {}

    # Para cada prova aplicamos o método heurístico indicado no parâmetro "metodo"
    for nome, secoes in provas.items():
        print(f"PROVA {nome}")
        total_paginas, total_tempo = 0, 0.0

        # Cada seção é um problema independente
        for secao in secoes:                             
            inicio = time.perf_counter()                 
            paginas = metodo(secao)
            tempo = time.perf_counter() - inicio
            total_paginas += len(paginas)
            total_tempo += tempo

            # Imprime tempo e solução da seção
            print(f"  seção {secao['secao']:<4} {len(secao['w']):>3} questões -> "
                  f"{len(paginas):>2} páginas   ({tempo * 1000:.3f} ms)")
            if mostra_paginas:
                for j, p in enumerate(paginas, 1):
                    print(f"      página {j:>2}: {p}")
        
        # Resultado total para a prova
        print(f"  TOTAL da prova: {total_paginas} páginas   ({total_tempo * 1000:.3f} ms)\n")
        resultados[nome] = (total_paginas, total_tempo)

    return resultados

# Tabela comparando as heurísticas
def imprime_tabela(resultados):
    metodos = list(resultados)
    provas = list(resultados[metodos[0]])

    # Cabeçalho
    cabecalho = f"{'prova':<16}" + "".join(f"{m + ' (pág)':>14}{m + ' (ms)':>13}" for m in metodos)
    print("\n--------- Comparação das heurísticas (prova inteira) ---------\n")
    print(cabecalho)
    print("-" * len(cabecalho))

    # Uma linha por prova
    for p in provas:
        linha = f"{p:<16}"
        for m in metodos:
            paginas, tempo = resultados[m][p]
            linha += f"{paginas:>14}{tempo * 1000:>13.3f}"
        print(linha)

    # Soma de todas as provas
    print("-" * len(cabecalho))
    linha = f"{'TOTAL':<16}"
    for m in metodos:
        linha += f"{sum(r[0] for r in resultados[m].values()):>14}{sum(r[1] for r in resultados[m].values()) * 1000:>13.3f}"
    print(linha)


def carregar_provas(pasta="enem/dados/instancias"):
    provas = {}
    for caminho in sorted(glob.glob(os.path.join(pasta, "instancia_*.json"))):
        d = json.load(open(caminho, encoding="utf-8"))
        n, L = d["n"], d["L"]
        secao = {
            "secao": d["secao"],
            "ids":   d["ids"], # Questões                                  
            "w":     d["w"], # Tamanho das questões                                   
            "capacidades":  [L - d.get("titulo_linhas", 0)] + [L] * (n - 1),  # Páginas candidatas (m = n): a 1ª perde o título
        }
        provas.setdefault(d["prova"], []).append(secao)

    for secoes in provas.values(): # Ordena as seções como na prova
        secoes.sort(key=lambda s: ORDEM.index(s["secao"]))
    return provas

if __name__ == "__main__":
    provas = carregar_provas(sys.argv[1] if len(sys.argv) > 1 else "enem/dados/instancias")
    print("\n--------- First-fit Decreasing ---------\n")
    res_ffd = preparacao(provas, ffd, mostra_paginas=True)
    print("\n--------- Best-fit Decreasing --------- \n")
    res_bfd = preparacao(provas, bfd, mostra_paginas=True)
    imprime_tabela({"FFD": res_ffd, "BFD": res_bfd})