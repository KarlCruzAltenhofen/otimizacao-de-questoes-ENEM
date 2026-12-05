#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Quantos cadernos diferentes (como as cores do ENEM) dá para montar com soluções ótimas válidas no papel?

Para cada seção com economia: (1) gera soluções ótimas distintas resolvendo o modelo com sementes aleatórias
diferentes do SCIP e recolhendo do pool de cada execução as soluções de valor ótimo; (2) testa cada uma na
diagramação de monta_pdf.py (sem redução, título na página 1); (3) entre as válidas, procura a maior família de
soluções "suficientemente diferentes" duas a duas: nenhuma página com exatamente as mesmas questões, em qualquer
ordem. A família encontrada é gravada em enem/dados/cadernos.csv.

Uso: python scripts/cadernos.py enem/provas/2023_D1_CD1.pdf enem/dados/resultados_scip.csv [sementes=100] [limite_s=60]
"""
import sys, os, csv, time, random
from pyscipopt import Model
from extrai_linhas import Prova
from monta_pdf import Montador
from verifica_solucoes import alocacao_de, canonica, testa


def familia_diferente(sols, tentativas=200):
    """Maior conjunto (heurístico) de soluções sem página em comum. sols: lista de dicts {pg: [ids]}."""
    paginas = [frozenset(frozenset(ids) for ids in s.values()) for s in sols]
    n = len(sols)
    conflito = [[bool(paginas[i] & paginas[j]) for j in range(n)] for i in range(n)]
    melhor = []
    rng = random.Random(0)
    for t in range(tentativas):
        ordem = sorted(range(n), key=lambda i: (sum(conflito[i]), rng.random())) if t else sorted(range(n), key=lambda i: sum(conflito[i]))
        if t:
            rng.shuffle(ordem)
            ordem.sort(key=lambda i: sum(conflito[i]) + rng.random() * 3)
        escolhidos = []
        for i in ordem:
            if all(not conflito[i][j] for j in escolhidos):
                escolhidos.append(i)
        if len(escolhidos) > len(melhor):
            melhor = escolhidos
    return melhor


def main():
    pdf, res_csv = sys.argv[1:3]
    nsem = int(sys.argv[3]) if len(sys.argv) > 3 else 100
    limite = float(sys.argv[4]) if len(sys.argv) > 4 else 60
    pv = Prova(pdf); pv.ler(); pv.calibrar(); pv.extrair()
    mont = Montador(pv)
    rows = list(csv.DictReader(open(res_csv, encoding="utf-8-sig")))
    saida = os.path.join(os.path.dirname(res_csv) or ".", "cadernos.csv")
    antigos = [r for r in csv.DictReader(open(saida, encoding="utf-8-sig"))] if os.path.exists(saida) else []
    antigos = [r for r in antigos if r["prova"] != pv.nome]
    novos = []
    for r in rows:
        if r["prova"] != pv.nome or int(r["paginas_scip"]) >= int(r["paginas_enem"]):
            continue
        secao, otimo = r["secao"], int(r["paginas_scip"])
        mps = os.path.join("enem", "modelos", r["arquivo"])
        banner = mont.banner_de(secao)
        t0 = time.time()
        vistas, distintas = set(), []
        for seed in range(nsem):
            m = Model(); m.hideOutput(); m.readProblem(mps)
            m.setParam("limits/time", limite)
            m.setParam("randomization/randomseedshift", seed)
            m.setParam("randomization/permutationseed", seed)
            m.setParam("randomization/permutevars", True)
            m.optimize()
            for sol in m.getSols():
                if round(m.getSolObjVal(sol)) != otimo:
                    continue
                pages = alocacao_de(sol, m)
                chave = canonica(pages)
                if chave not in vistas:
                    vistas.add(chave); distintas.append(pages)
        t1 = time.time()
        validas = [p for p in distintas if testa(mont, p, banner)[0]]
        fam = familia_diferente(validas)
        print(f"{pv.nome} {secao}: ótimo {otimo} páginas; {nsem} sementes em {t1 - t0:.0f} s -> {len(distintas)} soluções ótimas distintas; "
              f"{len(validas)} válidas no papel; maior família sem página em comum: {len(fam)} cadernos")
        for k, i in enumerate(fam, 1):
            pages = validas[i]
            novos.append({"prova": pv.nome, "secao": secao, "caderno": k,
                          "alocacao": "; ".join(f"p{pg}: {' '.join(pages[pg])}" for pg in sorted(pages))})
    with open(saida, "w", newline="", encoding="utf-8-sig") as f:
        wr = csv.DictWriter(f, fieldnames=["prova", "secao", "caderno", "alocacao"]); wr.writeheader(); wr.writerows(antigos + novos)


if __name__ == "__main__":
    main()
