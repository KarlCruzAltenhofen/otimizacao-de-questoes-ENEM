#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Resolve os modelos MPS de todas as seções com o Gurobi (gurobipy) e grava um CSV geral no mesmo formato de
resolve_scip.py, para comparação: prova, seção, dados do ENEM (de dados/resumo.csv), ótimo, economia, status,
limitante, tempo e alocação de questões por página.

Requer licença do Gurobi (a licença de teste do pip é limitada a 2 000 variáveis).

Uso:  python scripts/resolve_gurobi.py "enem/modelos/*.mps" enem/dados/resultados_gurobi.csv [limite_s]
"""
import sys, glob, os, time, csv
import gurobipy as gp
from gurobipy import GRB

ORDEM_SECOES = ["ING", "ESP", "LC", "CH", "CN", "MT", "LT", "CNT", "CHSA", "GERAL"]
STATUS = {GRB.OPTIMAL: "optimal", GRB.TIME_LIMIT: "timelimit", GRB.INFEASIBLE: "infeasible", GRB.INTERRUPTED: "interrupted"}


def resolve(path, limite, env):
    m = gp.read(path, env=env)
    m.Params.TimeLimit = limite
    t = time.time(); m.optimize(); dt = time.time() - t
    pages = {}
    if m.SolCount > 0:
        for v in m.getVars():
            if v.VarName.startswith("x_") and v.X > 0.5:
                q, pg = v.VarName[2:].rsplit("_p", 1)
                pages.setdefault(int(pg), []).append(q)
    aloc = "; ".join(f"p{pg}: {' '.join(pages[pg])}" for pg in sorted(pages))
    nome = os.path.basename(path)[:-4]
    prova, secao = nome.rsplit("_", 1)
    return {"prova": prova, "secao": secao, "status": STATUS.get(m.Status, str(m.Status)),
            "paginas_gurobi": int(round(m.ObjVal)) if m.SolCount > 0 else "",
            "limitante": round(m.ObjBound, 3), "tempo_s": round(dt, 3), "nos": int(m.NodeCount),
            "alocacao": aloc, "arquivo": os.path.basename(path)}


def main():
    padrao = sys.argv[1] if len(sys.argv) > 1 else "enem/modelos/*.mps"
    saida = sys.argv[2] if len(sys.argv) > 2 else "enem/dados/resultados_gurobi.csv"
    limite = float(sys.argv[3]) if len(sys.argv) > 3 else 600
    resumo_path = os.path.join(os.path.dirname(saida) or ".", "resumo.csv")
    resumo = {}
    if os.path.exists(resumo_path):
        resumo = {(r["prova"], r["secao"]): r for r in csv.DictReader(open(resumo_path, encoding="utf-8-sig"))}
    env = gp.Env(params={"OutputFlag": 0})
    print(f"Gurobi {'.'.join(map(str, gp.gurobi.version()))}")
    rows = []
    for p in sorted(glob.glob(padrao)):
        r = resolve(p, limite, env)
        e = resumo.get((r["prova"], r["secao"]), {})
        r = {"prova": r["prova"], "secao": r["secao"],
             "n_itens": e.get("n_itens", ""), "L": e.get("L", ""), "soma_w": e.get("soma_w", ""),
             "paginas_enem": e.get("paginas_enem", ""), "lim_inferior": e.get("lim_inferior", ""), "ffd": e.get("ffd", ""),
             "paginas_gurobi": r["paginas_gurobi"],
             "economia": (int(e["paginas_enem"]) - r["paginas_gurobi"]) if e and r["paginas_gurobi"] != "" else "",
             "status": r["status"], "limitante": r["limitante"], "tempo_s": r["tempo_s"], "nos": r["nos"],
             "alocacao": r["alocacao"], "arquivo": r["arquivo"]}
        rows.append(r)
        print(f"{r['prova']:<14}{r['secao']:<5}{r['status']:<10} ENEM={r['paginas_enem']:>3} Gurobi={r['paginas_gurobi']:>3} "
              f"economia={r['economia']:>2} tempo={r['tempo_s']}s nós={r['nos']}", flush=True)
    rows.sort(key=lambda r: (r["prova"], ORDEM_SECOES.index(r["secao"]) if r["secao"] in ORDEM_SECOES else 99))
    with open(saida, "w", newline="", encoding="utf-8-sig") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0].keys())); wr.writeheader(); wr.writerows(rows)
    print(f"{len(rows)} seções gravadas em {saida}")


if __name__ == "__main__":
    main()
