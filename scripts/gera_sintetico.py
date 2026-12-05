#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Gera instâncias sintéticas de empacotamento no mesmo formato das instâncias reais, para comparar SCIP, Gurobi e,
depois, heurísticas, em tamanhos que variam por ordens de magnitude.

Uma única família, calibrada nas provas reais: página de L = 120 linhas e tamanho de cada questão sorteado da
distribuição empírica dos itens do ENEM, da Fuvest e do Provão Paulista (cada w real é normalizado para L = 120
pela capacidade da própria prova). Com --distribuicao normal, os tamanhos vêm de uma normal com a média e o
desvio padrão dessa distribuição, truncada ao intervalo observado.

Saída: sintetico/dados/instancias/instancia_n<n>_s<semente>_GERAL.json e sintetico/dados/resumo.csv
(n, L, soma_w, lim_inferior, ffd). A coluna paginas_enem recebe o FFD, de modo que a "economia" dos scripts de
resolução passa a medir quanto o solver ganha da heurística.

Uso: python scripts/gera_sintetico.py [--tamanhos 10,30,100,300,1000] [--sementes 1] [--distribuicao empirica|normal]
"""
import sys, os, json, csv, glob, math, random, argparse, statistics

from extrai_linhas import ffd

L = 120


def pool_empirico(raiz):
    ws = []
    for d in ("enem/dados", "fuvest/dados", "provao/dados"):
        for f in glob.glob(os.path.join(raiz, d, "instancias", "*.json")):
            inst = json.load(open(f, encoding="utf-8"))
            ws += [min(L, max(1, round(w * L / inst["L"]))) for w in inst["w"]]
    return ws


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tamanhos", default="10,30,100,300,1000")
    ap.add_argument("--sementes", type=int, default=1)
    ap.add_argument("--distribuicao", choices=["empirica", "normal"], default="empirica")
    ap.add_argument("--saida", default=os.path.join("sintetico", "dados"))
    a = ap.parse_args()
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    pool = pool_empirico(raiz)
    mu, sd, lo, hi = statistics.mean(pool), statistics.pstdev(pool), min(pool), max(pool)
    print(f"distribuição empírica: {len(pool)} itens reais normalizados para L={L}; média {mu:.1f}, desvio {sd:.1f}, "
          f"mín {lo}, máx {hi}; amostragem: {a.distribuicao}")
    os.makedirs(os.path.join(a.saida, "instancias"), exist_ok=True)
    resumo = []
    for n in [int(x) for x in a.tamanhos.split(",")]:
        for s in range(1, a.sementes + 1):
            rng = random.Random(1000 * n + s)
            if a.distribuicao == "empirica":
                ws = [rng.choice(pool) for _ in range(n)]
            else:
                ws = [min(hi, max(lo, round(rng.gauss(mu, sd)))) for _ in range(n)]
            prova, nome = f"n{n}_s{s}", f"n{n}_s{s}_GERAL"
            ids = [f"i{k:04d}" for k in range(1, n + 1)]
            inst = {"nome": nome, "prova": prova, "semente": s, "distribuicao": a.distribuicao, "secao": "GERAL",
                    "descricao": f"instância sintética realista, n={n}, L={L}, distribuição {a.distribuicao}",
                    "n": n, "L": L, "titulo_linhas": 0, "L_pagina1": L, "ids": ids, "w": ws}
            with open(os.path.join(a.saida, "instancias", f"instancia_{nome}.json"), "w", encoding="utf-8") as f:
                json.dump(inst, f, ensure_ascii=False, indent=1)
            lb, f_ = math.ceil(sum(ws) / L), ffd(ws, L)
            resumo.append({"prova": prova, "secao": "GERAL", "n_itens": n, "L": L, "titulo_linhas": 0,
                           "soma_w": sum(ws), "w_min": min(ws), "w_max": max(ws), "lim_inferior": lb, "ffd": f_,
                           "paginas_enem": f_, "comeca_em_pagina_nova": 1})
            print(f"{nome:<18} n={n:>5} soma_w={sum(ws):>7} LB={lb:>5} FFD={f_:>5}")
    with open(os.path.join(a.saida, "resumo.csv"), "w", newline="", encoding="utf-8-sig") as f:
        wr = csv.DictWriter(f, fieldnames=list(resumo[0].keys())); wr.writeheader(); wr.writerows(resumo)


if __name__ == "__main__":
    main()
