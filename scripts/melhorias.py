#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Monta a pasta de melhorias: uma subpasta por prova cuja solução ótima usa menos páginas que a prova impressa,
com cópia dos arquivos pertinentes (PDF original, CSVs, instâncias .json, modelos .mps, linhas de resumo.csv e
do CSV de resultados) e o PDF remontado pelo monta_pdf.py.

Uso: python scripts/melhorias.py <provas/> <dados/> <modelos/> <resultados.csv> <melhorias/> [--incluir prova1,prova2]
     ex.: python scripts/melhorias.py enem/provas enem/dados enem/modelos enem/dados/resultados_scip.csv enem/melhorias

A prova entra se a soma dos ótimos das seções for menor que o número real de páginas de questões da prova
impressa, ou se estiver na lista --incluir.
"""
import sys, os, csv, glob, shutil, subprocess
from extrai_linhas import Prova


def main():
    provas_dir, dados_dir, modelos_dir, res_csv, saida = sys.argv[1:6]
    incluir = set()
    if "--incluir" in sys.argv:
        incluir = set(sys.argv[sys.argv.index("--incluir") + 1].split(","))
    res = list(csv.DictReader(open(res_csv, encoding="utf-8-sig")))
    col = "paginas_scip" if "paginas_scip" in res[0] else "paginas_gurobi"
    resumo = list(csv.DictReader(open(os.path.join(dados_dir, "resumo.csv"), encoding="utf-8-sig")))
    pdf_de = {}
    for pdf in glob.glob(os.path.join(provas_dir, "*.pdf")):
        try:
            pdf_de[Prova(pdf).nome] = pdf
        except ValueError:
            pass
    for prova in sorted(set(r["prova"] for r in res)):
        otimo = sum(int(r[col]) for r in res if r["prova"] == prova)
        pags = list(csv.DictReader(open(os.path.join(dados_dir, f"paginas_{prova}.csv"), encoding="utf-8-sig")))
        reais = sum(1 for r in pags if r["tipo"] == "questoes")
        if otimo >= reais and prova not in incluir:
            print(f"{prova}: {reais} páginas impressas, ótimo {otimo}: sem melhoria")
            continue
        dest = os.path.join(saida, prova)
        if os.path.isdir(dest):
            shutil.rmtree(dest)
        os.makedirs(dest)
        for src in [pdf_de[prova], os.path.join(dados_dir, f"questoes_{prova}.csv"), os.path.join(dados_dir, f"paginas_{prova}.csv")] \
                   + sorted(glob.glob(os.path.join(dados_dir, "instancias", f"instancia_{prova}_*.json"))) \
                   + sorted(glob.glob(os.path.join(modelos_dir, f"{prova}_*.mps"))):
            shutil.copy2(src, dest)
        for nome, rows in [("resumo.csv", [r for r in resumo if r["prova"] == prova]), (os.path.basename(res_csv), [r for r in res if r["prova"] == prova])]:
            with open(os.path.join(dest, nome), "w", newline="", encoding="utf-8-sig") as f:
                wr = csv.DictWriter(f, fieldnames=list(rows[0].keys())); wr.writeheader(); wr.writerows(rows)
        out_pdf = os.path.join(dest, f"{prova}_otimizada.pdf")
        print(f"{prova}: {reais} páginas impressas, ótimo {otimo} -> remontando {out_pdf}")
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "monta_pdf.py"), pdf_de[prova], res_csv, out_pdf], capture_output=True, text=True, encoding="utf-8", errors="replace")
        print("\n".join("   " + l for l in (r.stdout + r.stderr).splitlines() if "FutureWarning" not in l and "warnings.warn" not in l))


if __name__ == "__main__":
    main()
