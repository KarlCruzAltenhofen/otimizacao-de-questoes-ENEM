#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Tabela comparativa SCIP x Gurobi (x heurísticas) a partir de resumo.csv e dos CSVs de resultados de uma pasta de
dados. Colunas: instância, n, L, limite inferior, FFD, ótimo conhecido (se houver), e por solver: páginas,
limitante, status, tempo (s), nós (Gurobi). Grava <dados>/comparacao.csv e imprime em Markdown.

Uso: python scripts/compara_solvers.py sintetico/dados [outras colunas de heurística: nome=arquivo.csv ...]
     Cada CSV extra deve ter colunas prova, secao, paginas e tempo_s (formato livre para heurísticas futuras).
"""
import sys, os, csv


def main():
    dados = sys.argv[1]
    extras = [a.split("=", 1) for a in sys.argv[2:]]
    resumo = {(r["prova"], r["secao"]): r for r in csv.DictReader(open(os.path.join(dados, "resumo.csv"), encoding="utf-8-sig"))}
    res = {}
    for solver in ("scip", "gurobi"):
        p = os.path.join(dados, f"resultados_{solver}.csv")
        if os.path.exists(p):
            res[solver] = {(r["prova"], r["secao"]): r for r in csv.DictReader(open(p, encoding="utf-8-sig"))}
    for nome, p in extras:
        res[nome] = {(r["prova"], r["secao"]): r for r in csv.DictReader(open(p, encoding="utf-8-sig"))}
    linhas = []
    for k, r in resumo.items():
        row = {"instancia": k[0] if k[1] == "GERAL" else f"{k[0]}_{k[1]}",
               "n": r["n_itens"], "L": r["L"], "lim_inferior": r["lim_inferior"], "ffd": r["ffd"]}
        for solver, tab in res.items():
            s = tab.get(k, {})
            col = "paginas_scip" if solver == "scip" else "paginas_gurobi" if solver == "gurobi" else "paginas"
            row[f"{solver}_paginas"] = s.get(col, "")
            row[f"{solver}_limitante"] = s.get("limitante", "")
            row[f"{solver}_status"] = s.get("status", "")
            row[f"{solver}_tempo_s"] = s.get("tempo_s", "")
            if solver == "gurobi":
                row["gurobi_nos"] = s.get("nos", "")
        linhas.append(row)
    linhas.sort(key=lambda r: (int(r["n"]), r["instancia"]))
    with open(os.path.join(dados, "comparacao.csv"), "w", newline="", encoding="utf-8-sig") as f:
        wr = csv.DictWriter(f, fieldnames=list(linhas[0].keys())); wr.writeheader(); wr.writerows(linhas)
    cols = list(linhas[0].keys())
    print("| " + " | ".join(cols) + " |")
    print("|" + "---|" * len(cols))
    for r in linhas:
        print("| " + " | ".join(str(r[c]) for c in cols) + " |")


if __name__ == "__main__":
    main()
