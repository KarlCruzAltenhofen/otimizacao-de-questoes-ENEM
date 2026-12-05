#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Textos compartilhados que não cabem numa página com todas as suas questões: garante que, na prova remontada,
nenhuma questão estranha fique entre o texto e suas questões, nem entre elas, sem mudar o modelo.

As páginas do modelo não têm ordem e a ordem dentro da página é livre. Então basta:
 1. fundir o texto com um prefixo de suas questões (bloco) e as restantes num segundo item (continuação); cada
    ponto de corte possível vira uma instância (variante), resolvida pelo Gurobi;
 2. exigir, na alocação, que o bloco feche sua página e a continuação abra a página seguinte, o que só falha se
    duas pontas caírem na mesma página, se a continuação cair na página 1 (do título) ou se os grupos formarem
    um ciclo; a ordem das páginas e dos itens é construída a partir disso;
 3. testar a diagramação de cada página com monta_pdf.fecha, mantendo os itens do grupo presos ao início ou ao
    fim da página (só os demais podem ser permutados).
Entre as variantes de menor ótimo, procura-se uma solução que passe em 2 e 3, também entre as soluções ótimas
alternativas do pool do Gurobi; se nenhuma, recua para ótimo + 1 página, como em verifica_solucoes.py. Se a
solução final tem o mesmo número de páginas do empacotamento sem contiguidade, ela é ótima também com ela.

Grava no CSV de resultados da seção: alocação com páginas e itens já na ordem final, coluna 'pinos' com os itens
presos de cada página (monta_pdf.py respeita), páginas, economia e observação. Rode depois de verifica_solucoes.

Uso: python scripts/contiguidade.py <pdf> <instancias/> <resultados.csv> [limite_s=120] [sementes=10]
     ex.: python scripts/contiguidade.py provao/provas/provao2024_dia1_LC_CN.pdf provao/dados/instancias provao/dados/resultados_scip.csv
"""
import sys, os, csv, json, glob, itertools, tempfile, time
import gurobipy as gp
from extrai_linhas import Prova
from gera_modelo import monta, nome_var
from monta_pdf import Montador
from verifica_solucoes import solucoes_otimas, canonica


def variantes(inst):
    """Uma instância por combinação de pontos de corte dos grupos: (descrição, instância, composição, grupos)."""
    w, L = dict(zip(inst["ids"], inst["w"])), inst["L"]
    opcoes = []
    for g in inst["grupos"]:
        t, qs = g["texto"], g["questoes"]
        ops = []
        for s in range(len(qs)):            # s questões junto do texto; todas juntas não cabem, por definição
            if w[t] + sum(w[q] for q in qs[:s]) > L:
                break
            ops.append(s)
        opcoes.append(ops)
    out = []
    for cortes in itertools.product(*opcoes):
        comp, dono, grupos, desc = {}, {}, [], []
        for g, s in zip(inst["grupos"], cortes):
            t, qs = g["texto"], g["questoes"]
            bloco, cont = [t] + qs[:s], qs[s:]
            b_id = t if s == 0 else f"{t}+{s}"
            c_id = cont[0] if len(cont) == 1 else f"{t}c"
            comp[b_id], comp[c_id] = bloco, cont
            for i in bloco:
                dono[i] = b_id
            for i in cont:
                dono[i] = c_id
            grupos.append((b_id, c_id))
            desc.append(f"{t} com {s} questão(ões), continuação com {len(cont)}")
        ids, ws = [], []
        for i in inst["ids"]:
            cid = dono.get(i, i)
            if cid in comp and comp[cid][0] != i:
                continue                    # o composto entra na posição do seu primeiro membro
            ids.append(cid)
            ws.append(sum(w[j] for j in comp[cid]) if cid in comp else w[i])
        if max(ws) > L:                     # continuação maior que uma página: exigiria páginas só do grupo
            continue
        inst_v = dict(inst, ids=ids, w=ws, n=len(ids), nome=inst["nome"] + "_c" + "".join(map(str, cortes)))
        out.append(("; ".join(desc), inst_v, comp, grupos))
    return out


def resolve(mps, limite, env):
    m = gp.read(mps, env=env)
    m.Params.TimeLimit = limite
    m.optimize()
    pages = {}
    if m.SolCount == 0:
        return None, False, pages
    for v in m.getVars():
        if v.VarName.startswith("x_") and v.X > 0.5:
            q, pg = v.VarName[2:].rsplit("_p", 1)
            pages.setdefault(int(pg), []).append(q)
    return int(round(m.ObjVal)), m.Status == gp.GRB.OPTIMAL, pages


def ordena(pages, grupos):
    """Ordem das páginas e pontas de cada grupo para uma alocação (ids de variável), ou None se não há como."""
    pos = {i: pg for pg, ids in pages.items() for i in ids}
    inicio, fim, seguinte = {}, {}, {}
    p1 = min(pages)
    for b, c in grupos:
        pb, pc = pos[nome_var(b)], pos[nome_var(c)]
        if pb == pc or pb in fim or pc in inicio or pc == p1 or pb in seguinte:
            return None
        fim[pb], inicio[pc], seguinte[pb] = b, c, pc
    com_anterior = set(seguinte.values())
    ordem, vistos = [], set()
    for pg in sorted(pages):                # cadeias começam em páginas sem predecessor; p1 vem primeiro
        if pg in vistos or pg in com_anterior:
            continue
        while pg is not None and pg not in vistos:
            ordem.append(pg); vistos.add(pg); pg = seguinte.get(pg)
    if len(ordem) != len(pages) or ordem[0] != p1:
        return None                         # ciclo entre grupos, ou a página do título não abre a seção
    return ordem, inicio, fim


def paginas_finais(pages, ordem, inicio, fim, comp, orig, mont):
    """Por página, na ordem final: (ids originais na ordem final, ids presos no início, ids presos no fim)."""
    out = []
    for pg in ordem:
        ini = comp[inicio[pg]] if pg in inicio else []
        fi = comp[fim[pg]] if pg in fim else []
        presos = set(ini) | set(fi)
        meio = sorted((i for v in pages[pg] for i in comp.get(orig[v], [orig[v]]) if i not in presos),
                      key=lambda i: mont.ordem[i])
        out.append((ini + meio + fi, ini, fi))
    return out


def contiguo_no_leiaute(ids, ini, fi, mont):
    """A remontagem põe os itens de largura total no topo da página; a contiguidade precisa sobreviver a isso."""
    full = [i for i in ids if mont.by_id[nome_var(i)]["coluna_unica"]]
    final = full + [i for i in ids if not mont.by_id[nome_var(i)]["coluna_unica"]]
    return final[:len(ini)] == ini and (not fi or final[-len(fi):] == fi)


def fecha(mont, ids, ini, fi, banner):
    mont.pinos = {i: k for k, i in enumerate(ids)}
    mont.pinos_livres = set(ids) - set(ini) - set(fi)
    try:
        ok, _ = mont.fecha([mont.by_id[nome_var(i)] for i in ids], banner)
    finally:
        mont.pinos, mont.pinos_livres = None, set()
    return ok


def main():
    pdf, inst_dir, res_csv = sys.argv[1:4]
    limite = float(sys.argv[4]) if len(sys.argv) > 4 else 120
    nsem = int(sys.argv[5]) if len(sys.argv) > 5 else 10
    pv = Prova(pdf); pv.ler(); pv.calibrar(); pv.extrair()
    mont = Montador(pv)
    rows = list(csv.DictReader(open(res_csv, encoding="utf-8-sig")))
    campos = list(rows[0].keys()) + [c for c in ("observacao", "pinos") if c not in rows[0]]
    col = "paginas_scip" if "paginas_scip" in rows[0] else "paginas_gurobi"
    env = gp.Env(params={"OutputFlag": 0})
    tmp = tempfile.mkdtemp(prefix="contiguidade_")
    for path in sorted(glob.glob(os.path.join(inst_dir, f"instancia_{pv.nome}_*.json"))):
        inst = json.load(open(path, encoding="utf-8"))
        if not inst.get("grupos"):
            continue
        r = next(x for x in rows if x["prova"] == pv.nome and x["secao"] == inst["secao"])
        r.setdefault("observacao", ""); r.setdefault("pinos", "")
        banner = mont.banner_de(inst["secao"])
        t0 = time.time()
        print(f"{pv.nome} {inst['secao']}: {len(inst['grupos'])} grupo(s); sem contiguidade {r[col]} páginas")
        resolvidas = []
        for desc, inst_v, comp, grupos in variantes(inst):
            mps = os.path.join(tmp, inst_v["nome"] + ".mps")
            monta(inst_v, inst_v["n"], False).write_mps(mps)
            otimo, provado, pages = resolve(mps, limite, env)
            if otimo is None:
                print(f"   variante [{desc}]: sem solução no limite de tempo")
                continue
            resolvidas.append({"desc": desc, "mps": mps, "comp": comp, "grupos": grupos, "otimo": otimo,
                               "pages": pages, "orig": {nome_var(i): i for i in inst_v["ids"]}})
            print(f"   variante [{desc}]: ótimo {otimo}{'' if provado else ' (não provado)'}")
        if not resolvidas:
            print("   nenhuma variante viável"); continue
        melhor = min(v["otimo"] for v in resolvidas)
        achou, testadas = None, 0
        for alvo in (melhor, melhor + 1):
            for v in sorted(resolvidas, key=lambda v: v["otimo"]):
                if v["otimo"] > alvo:
                    continue
                vistas = set()
                def candidatas():
                    if v["otimo"] == alvo:
                        yield v["pages"]
                    for seed in range(nsem):
                        yield from solucoes_otimas(v["mps"], v["otimo"], seed, limite, "gurobi",
                                                   alvo=None if v["otimo"] == alvo else alvo)
                for pages in candidatas():
                    chave = canonica(pages)
                    if chave in vistas:
                        continue
                    vistas.add(chave); testadas += 1
                    res = ordena(pages, v["grupos"])
                    if res is None:
                        continue
                    finais = paginas_finais(pages, *res, v["comp"], v["orig"], mont)
                    if not all(contiguo_no_leiaute(ids, ini, fi, mont) for ids, ini, fi in finais):
                        continue
                    if all(fecha(mont, ids, ini, fi, banner if k == 0 else None) for k, (ids, ini, fi) in enumerate(finais)):
                        achou = (v, finais)
                        break
                if achou:
                    break
            if achou:
                break
        dt = time.time() - t0
        if achou is None:
            print(f"   nenhuma solução contígua diagramável até {melhor + 1} páginas ({testadas} testadas, {dt:.0f} s)")
            r["observacao"] = (r["observacao"] + " | " if r["observacao"] else "") + "contiguidade: não encontrada"
            continue
        v, finais = achou
        antes = int(r[col])
        r["alocacao"] = "; ".join(f"p{k}: {' '.join(nome_var(i) for i in ids)}" for k, (ids, _, _) in enumerate(finais, 1))
        r["pinos"] = "; ".join(f"p{k}: {' '.join(nome_var(i) for i in ini + fi)}"
                               for k, (_, ini, fi) in enumerate(finais, 1) if ini or fi)
        r[col] = str(len(finais)); r["economia"] = str(int(r["paginas_enem"]) - len(finais))
        r["observacao"] = (f"textos compartilhados contíguos ({v['desc']}): {len(finais)} páginas, "
                           + ("igual ao ótimo sem contiguidade" if len(finais) == antes else f"antes {antes}")
                           + f"; {testadas} soluções testadas")
        print(f"   CONTÍGUA e diagramável: {len(finais)} páginas ({'=' if len(finais) == antes else '≠'} {antes} sem contiguidade); "
              f"corte [{v['desc']}]; {testadas} soluções testadas em {dt:.0f} s")
        for k, (ids, ini, fi) in enumerate(finais, 1):
            marca = lambda i: f"[{i}]" if i in ini or i in fi else i
            print(f"      p{k}: {' '.join(marca(i) for i in ids)}")
    with open(res_csv, "w", newline="", encoding="utf-8-sig") as f:
        wr = csv.DictWriter(f, fieldnames=campos); wr.writeheader(); wr.writerows(rows)


if __name__ == "__main__":
    main()
