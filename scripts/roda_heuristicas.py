#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Roda as heurísticas de solucoes_heuristicas.py (FFD e BFD) sobre uma pasta de instâncias e grava um CSV por
heurística no formato que compara_solvers.py aceita como coluna extra (prova, secao, paginas, tempo_s, alocacao).

Diferente do carregador original (que supõe nomes do ENEM), aqui cada instância .json é lida diretamente:
páginas candidatas m = n, a primeira com capacidade L - titulo_linhas. O tempo é só o da heurística
(time.perf_counter em torno da chamada), excluindo leitura dos arquivos.

Uso: python scripts/roda_heuristicas.py <pasta_instancias> <pasta_saida>
     ex.: python scripts/roda_heuristicas.py enem/dados/instancias enem/dados
          -> enem/dados/resultados_ffd.csv e enem/dados/resultados_bfd.csv
"""
import sys, os, json, glob, csv, time
import solucoes_heuristicas as sh

HEURISTICAS = {"ffd": sh.ffd, "bfd": sh.bfd}


def carrega(caminho):
    d = json.load(open(caminho, encoding="utf-8"))
    n, L = d["n"], d["L"]
    return d, {"secao": d["secao"], "ids": d["ids"], "w": d["w"],
               "capacidades": [L - d.get("titulo_linhas", 0)] + [L] * (n - 1)}


def main():
    pasta, saida = sys.argv[1], sys.argv[2]
    linhas = {h: [] for h in HEURISTICAS}
    for caminho in sorted(glob.glob(os.path.join(pasta, "instancia_*.json"))):
        d, secao = carrega(caminho)
        for nome, f in HEURISTICAS.items():
            t = time.perf_counter()
            paginas = f(secao)
            dt = time.perf_counter() - t
            carga = [sum(secao["w"][secao["ids"].index(i)] for i in p) for p in paginas]
            cap = secao["capacidades"]
            assert all(c <= cp for c, cp in zip(carga, cap)), f"{nome} violou capacidade em {d['nome']}"
            assert sorted(i for p in paginas for i in p) == sorted(secao["ids"]), f"{nome} perdeu questões em {d['nome']}"
            linhas[nome].append({"prova": d["prova"], "secao": d["secao"], "paginas": len(paginas),
                                 "tempo_s": round(dt, 6), "status": "heuristica",
                                 "alocacao": "; ".join(f"p{j}: {' '.join(p)}" for j, p in enumerate(paginas, 1)),
                                 "arquivo": os.path.basename(caminho)})
            print(f"{d['nome']:<28} {nome.upper()} {len(paginas):>4} páginas  {dt * 1000:8.3f} ms")
    for nome, rows in linhas.items():
        with open(os.path.join(saida, f"resultados_{nome}.csv"), "w", newline="", encoding="utf-8-sig") as f:
            wr = csv.DictWriter(f, fieldnames=list(rows[0].keys())); wr.writeheader(); wr.writerows(rows)
        print(f"{len(rows)} seções gravadas em {os.path.join(saida, f'resultados_{nome}.csv')}")


if __name__ == "__main__":
    main()
