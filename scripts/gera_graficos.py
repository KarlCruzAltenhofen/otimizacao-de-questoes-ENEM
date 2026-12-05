#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Gera as figuras do README (docs/figuras/*.png) a partir dos CSVs de resultados das três provas e do sintético:

  tempo_por_prova.png    tempo por caderno (soma das seções, barras empilhadas por seção) de SCIP, Gurobi, FFD e
                         BFD para ENEM, Fuvest e Provão, e por instância sintética (linhas)
  paginas_por_prova.png  mesmo leiaute com páginas: por caderno, e páginas acima do limite inferior no sintético

Os valores exatos ficam nos CSVs (`*/dados/resultados_*.csv`, `sintetico/dados/comparacao.csv`); as figuras só
os resumem. Também imprime os totais citados no texto do README.

Uso: python scripts/gera_graficos.py
"""
import csv, glob, os, re, statistics
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.path import Path
from matplotlib.patches import PathPatch, Patch
from matplotlib.lines import Line2D
from matplotlib.transforms import IdentityTransform

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAIDA = os.path.join(RAIZ, "docs", "figuras")
DPI = 150

# cores: SCIP, Gurobi e heurísticas são sempre as mesmas (paleta categórica validada); cinza = contexto
COR = {"scip": "#257de0", "gurobi": "#f47230", "heur": "#00b894", "bfd": "#f2a600", "impressa": "#8c8c8c"}
TINTA, TINTA2, GRADE, EIXO, FUNDO = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#ffffff"
PROVAS = [("enem", "ENEM"), ("fuvest", "Fuvest 1ª fase"), ("provao", "Provão Paulista")]

plt.rcParams.update({
    "figure.facecolor": FUNDO, "axes.facecolor": FUNDO, "savefig.facecolor": FUNDO,
    "axes.edgecolor": EIXO, "axes.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
    "axes.spines.left": False, "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRADE, "grid.linewidth": 0.8,
    "grid.linestyle": "-", "axes.axisbelow": True, "xtick.color": EIXO, "ytick.color": EIXO,
    "xtick.labelcolor": TINTA2, "ytick.labelcolor": TINTA2, "xtick.labelsize": 9, "ytick.labelsize": 9,
    "axes.labelcolor": TINTA2, "axes.labelsize": 9, "axes.titlecolor": TINTA, "axes.titlesize": 10,
    "axes.titlelocation": "left", "legend.frameon": False, "legend.fontsize": 9, "legend.labelcolor": TINTA,
    "font.size": 9, "ytick.left": False, "xtick.major.size": 3,
})


# ----------------------------------------------------------------------------------------------- dados
def ler(caminho):
    with open(caminho, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def secoes(pasta):
    """Uma linha por seção com páginas e tempos de SCIP, Gurobi, FFD e BFD, mais a versão levada ao papel."""
    d = os.path.join(RAIZ, pasta, "dados")
    por = {}
    for nome in ("scip", "gurobi", "ffd", "bfd"):
        for r in ler(os.path.join(d, f"resultados_{nome}.csv")):
            por.setdefault((r["prova"], r["secao"]), {})[nome] = r
    out = []
    for (prova, secao), r in por.items():
        s, g = r["scip"], r["gurobi"]
        obs = s.get("observacao", "") or g.get("observacao", "")
        m = re.search(r"usada solução diagramável com (\d+) páginas", obs)
        # quando nenhuma solução ótima coube no papel, verifica_solucoes gravou em paginas_<solver> a versão usada
        # (ótimo + 1) e deixou o ótimo na observação: "... soluções ótimas (28 páginas) ..."
        m_ot = re.search(r"soluções ótimas \((\d+) páginas\)", obs)
        otimo = {k: int(m_ot.group(1)) if m_ot else int(v) for k, v in (("scip", s["paginas_scip"]),
                                                                        ("gurobi", g["paginas_gurobi"]))}
        out.append({"prova": prova, "secao": secao, "n": int(s["n_itens"]), "L": int(s["L"]),
                    "impressa": int(s["paginas_enem"]), "lb": int(s["lim_inferior"]),
                    "scip": otimo["scip"], "gurobi": otimo["gurobi"],
                    "ffd": int(r["ffd"]["paginas"]), "bfd": int(r["bfd"]["paginas"]),
                    "usado": int(m.group(1)) if m else otimo["scip"],
                    "t_scip": float(s["tempo_s"]), "t_gurobi": float(g["tempo_s"]),
                    "t_ffd": float(r["ffd"]["tempo_s"]), "t_bfd": float(r["bfd"]["tempo_s"]),
                    "st_scip": s["status"], "st_gurobi": g["status"], "nos_gurobi": int(g["nos"] or 0)})
    return out


def paginas_impressas(pasta):
    """Páginas com questões na prova impressa (seções vizinhas podem dividir página, então não é a soma por seção)."""
    out = {}
    for f in glob.glob(os.path.join(RAIZ, pasta, "dados", "paginas_*.csv")):
        rows = ler(f)
        out[rows[0]["prova"]] = sum(1 for r in rows if int(r["n_itens"] or 0) > 0)
    return out


def rotulo_prova(prova):
    m = re.match(r"(enem|fuvest|provao)(\d{4})(?:_dia(\d))?", prova)
    return m.group(2) + (f"\nd{m.group(3)}" if m.group(3) else "")


def fmt(x, casas=0):
    """Número em português: milhar com espaço fino, decimal com vírgula."""
    s = f"{x:,.{casas}f}".replace(",", " ").replace(".", ",")
    return s


# ----------------------------------------------------------------------------------------------- desenho
def barra_px(ax, x0, x1, b, t, cor, raio_px=4, cheio=True, folga_px=0):
    """Coluna em coordenadas de pixel (x0..x1, b..t): cantos superiores arredondados, base reta. folga_px encurta
    o topo (vão branco entre segmentos de uma pilha). A barra vazada tem o contorno desenhado por dentro, para
    ocupar exatamente a área da barra cheia."""
    t = max(b, t - folga_px)
    lw = 1.4
    if not cheio:
        d = lw * DPI / 72 / 2
        x0, x1, b, t = x0 + d, x1 - d, b + d, max(b + d, t - d)
    r = max(0, min(raio_px, (x1 - x0) / 2, (t - b) / 2))
    k = 0.5523
    v = [(x0, b), (x1, b), (x1, t - r), (x1, t - r + k * r), (x1 - r + k * r, t), (x1 - r, t),
         (x0 + r, t), (x0 + r - k * r, t), (x0, t - r + k * r), (x0, t - r), (x0, b)]
    c = [Path.MOVETO, Path.LINETO, Path.LINETO, Path.CURVE4, Path.CURVE4, Path.CURVE4,
         Path.LINETO, Path.CURVE4, Path.CURVE4, Path.CURVE4, Path.CLOSEPOLY]
    ax.add_patch(PathPatch(Path(v, c), facecolor=cor if cheio else FUNDO, edgecolor=cor if not cheio else "none",
                           lw=lw, transform=IdentityTransform(), zorder=3))


def titulo(fig, texto, sub):
    h = fig.get_figheight()   # posições em polegadas a partir do topo, iguais em figuras de alturas diferentes
    fig.text(0.01, 1 - 0.07 / h, texto, ha="left", va="top", fontsize=12, fontweight="semibold", color=TINTA)
    fig.text(0.01, 1 - 0.30 / h, sub, ha="left", va="top", fontsize=9, color=TINTA2)


def eixo_log_tempo(ax, lim, limite_s=None, x_rotulo=None):
    ax.set_yscale("log")
    ax.set_ylim(*lim)
    ticks = [1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1, 1, 10, 100, 1000]
    nomes = ["1 µs", "10 µs", "0,1 ms", "1 ms", "10 ms", "0,1 s", "1 s", "10 s", "100 s", "1000 s"]
    sel = [(t, n) for t, n in zip(ticks, nomes) if lim[0] <= t <= lim[1]]
    ax.set_yticks([t for t, _ in sel]); ax.set_yticklabels([n for _, n in sel])
    ax.yaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    if limite_s:
        ax.axhline(limite_s, color=EIXO, lw=0.8, zorder=2)
        ax.text(x_rotulo or ax.get_xlim()[0], limite_s * 1.15, f"limite de {limite_s:.0f} s", color=TINTA2, fontsize=8,
                ha="left", va="bottom")


def eixo_log_x(ax, ticks, rotulo):
    ax.set_xscale("log")
    ax.set_xticks(ticks); ax.set_xticklabels([fmt(t) for t in ticks])
    ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.set_xlabel(rotulo)


def marcador(ax, x, y, cor, forma="o", cheio=True, z=5):
    ax.plot(x, y, forma, ms=7, mfc=cor if cheio else FUNDO, mec=cor if not cheio else FUNDO,
            mew=1.6 if not cheio else 1.0, zorder=z, linestyle="none")
    if cheio:  # anel branco de 2 px + preenchimento da série
        ax.plot(x, y, forma, ms=7, mfc=cor, mec=FUNDO, mew=1.0, zorder=z, linestyle="none")


# ----------------------------------------------------------------------------------------------- por caderno
ORDEM = ["ING", "ESP", "LC", "CH", "CN", "MT", "LT", "CNT", "CHSA", "GERAL"]   # ordem das seções no caderno
METODOS = [("scip", "SCIP", COR["scip"]), ("gurobi", "Gurobi", COR["gurobi"]),
           ("ffd", "FFD", COR["heur"]), ("bfd", "BFD", COR["bfd"])]


def casos_por_prova(dados):
    """Um caso por caderno (soma das seções) e um por instância sintética, em painéis por prova."""
    paineis = []
    for pasta, nome in PROVAS:
        imp = paginas_impressas(pasta)
        por = {}
        for s in dados[pasta]:
            g = por.setdefault(s["prova"], {"rotulo": rotulo_prova(s["prova"]), "ref": imp[s["prova"]], "usado": 0,
                                            "secoes": [],
                                            "limite": 0, "st_scip": "optimal", "st_gurobi": "optimal",
                                            **{"t_" + m: 0.0 for m, _, _ in METODOS},
                                            **{"p_" + m: 0 for m, _, _ in METODOS}})
            for m, _, _ in METODOS:
                g["t_" + m] += s["t_" + m]
                g["p_" + m] += s[m]
            g["usado"] += s["usado"]
            g["limite"] += 600          # limite de 600 s por seção, somado como os tempos
            g["secoes"].append({"secao": s["secao"], "st_scip": s["st_scip"], "st_gurobi": s["st_gurobi"],
                                **{"t_" + m: s["t_" + m] for m, _, _ in METODOS},
                                **{"p_" + m: s[m] for m, _, _ in METODOS}})
            for m in ("scip", "gurobi"):
                if s["st_" + m] != "optimal":
                    g["st_" + m] = "timelimit"
        for g in por.values():
            g["secoes"].sort(key=lambda q: ORDEM.index(q["secao"]))
        paineis.append((nome, [por[k] for k in sorted(por)]))
    rows = sorted(ler(os.path.join(RAIZ, "sintetico", "dados", "comparacao.csv")), key=lambda r: int(r["n"]))
    itens = []
    for r in rows:
        g = {"rotulo": fmt(int(r["n"])), "n": int(r["n"]), "ref": int(r["lim_inferior"]), "usado": None, "limite": 300,
             "st_scip": r["scip_status"], "st_gurobi": r["gurobi_status"]}
        for m, _, _ in METODOS:
            k = m if m in ("scip", "gurobi") else m.upper()
            g["t_" + m] = float(r[k + "_tempo_s"])
            g["p_" + m] = int(r[k + "_paginas"])
        itens.append(g)
    paineis.append(("Sintético, por n (L = 120)", itens))
    return paineis


PISO = 1e-4   # menor tempo mostrado (0,1 ms); valores abaixo viram um traço no pé do eixo
MIN_SEG_PX = 5   # altura mínima visível de cada seção na pilha, em pixels


def espalha(ax, ys, min_px=20):
    """Afasta rótulos verticalmente (em pixels) para não se sobreporem; devolve as posições em unidades de dados."""
    ordem = sorted(range(len(ys)), key=lambda i: ys[i])
    pix = [ax.transData.transform((0, ys[i]))[1] for i in ordem]
    for j in range(1, len(pix)):
        pix[j] = max(pix[j], pix[j - 1] + min_px)
    inv = ax.transData.inverted()
    out = [0] * len(ys)
    for i, pj in zip(ordem, pix):
        out[i] = inv.transform((0, pj))[1]
    return out


def fig_por_prova(paineis, metrica):
    """metrica = "tempo" (log) ou "paginas". Mesmo leiaute nas duas figuras: barras por caderno, empilhadas por
    seção, para o ENEM (1ª linha) e para Fuvest e Provão (2ª linha); o sintético é um gráfico de linhas por n
    na 3ª linha."""
    fig = plt.figure(figsize=(11, 10.5), dpi=DPI)
    gs = fig.add_gridspec(3, 1, left=0.075, right=0.975, top=0.885, bottom=0.075, hspace=0.45)
    reais = paineis[:-1]
    ymax_reais = max(max(g["ref"], *[g["p_" + m] for m, _, _ in METODOS]) for _, it in reais for g in it)
    ax0 = None
    for r, indices in enumerate([[0], [1, 2]]):
        sub = gs[r].subgridspec(1, len(indices), width_ratios=[len(paineis[k][1]) for k in indices], wspace=0.08)
        for c, k in enumerate(indices):
            nome, itens = paineis[k]
            ax = fig.add_subplot(sub[0, c], sharey=ax0)
            ax0 = ax0 or ax
            n = len(itens)
            ax.set_xlim(-0.6, n - 0.4)
            if metrica == "tempo":
                eixo_log_tempo(ax, (PISO, 1e4))
                destaca_1s(ax)
            else:
                ax.set_ylim(0, ymax_reais * 1.08)
            ax.set_autoscale_on(False)
            ax.set_title(nome, pad=6)
            ax.tick_params(axis="x", length=0, labelsize=8)
            if c > 0:
                ax.tick_params(labelleft=False)
            if k == 0:
                ax.set_ylabel("tempo por caderno (soma das seções)" if metrica == "tempo" else "páginas de questões")
            ax.set_xticks(range(n))
            ax.set_xticklabels([g["rotulo"] for g in itens])
            pix = lambda dx: ax.transData.transform((dx, 0))[0] - ax.transData.transform((0, 0))[0]
            w_px = min(24, (pix(0.8) - 3 * 2) / 4)
            w, passo = w_px / pix(1), (w_px + 2) / pix(1)
            for i, g in enumerate(itens):
                xs = [i + (j - 1.5) * passo for j in range(4)]
                ref = g["limite"] if metrica == "tempo" else g["ref"]
                ax.plot([xs[0] - w / 2, xs[-1] + w / 2], [ref] * 2, color=COR["impressa"], lw=1.6, zorder=6,
                        solid_capstyle="butt")   # traço cinza: limite de tempo somado, ou prova impressa
                for x, (m, _, cor) in zip(xs, METODOS):
                    # pilha em pixels: um segmento por seção, na ordem do caderno, cada um com altura mínima
                    y_px = lambda v: ax.transData.transform((0, v))[1]
                    xp0, xp1 = ax.transData.transform((x - w / 2, 0))[0], ax.transData.transform((x + w / 2, 0))[0]
                    acumulado = PISO if metrica == "tempo" else 0
                    b_px = y_px(acumulado)
                    for q, sec in enumerate(g["secoes"]):
                        ultimo = q == len(g["secoes"]) - 1
                        acumulado += sec[("t_" if metrica == "tempo" else "p_") + m]
                        t_px = max(y_px(acumulado), b_px + MIN_SEG_PX + (0 if ultimo else 2))
                        cheio = metrica == "paginas" or m not in ("scip", "gurobi") or sec["st_" + m] == "optimal"
                        barra_px(ax, xp0, xp1, b_px, t_px, cor, raio_px=4 if ultimo else 0, cheio=cheio,
                                 folga_px=0 if ultimo else 2)
                        b_px = t_px
                    v = g["t_" + m]
                    if metrica == "tempo" and v >= 10 and g["st_" + m] == "optimal":   # rótulo só nas lentas
                        y_r = v * 1.5 if v * 1.5 < g["limite"] / 2 else g["limite"] * 1.6   # acima do traço cinza
                        ax.text(x, y_r, f"{fmt(v, 1 if v < 100 else 0)} s", ha="center", va="bottom", fontsize=7,
                                color=TINTA)
    # 3ª linha: sintético, uma linha por método em função de n
    nome, itens = paineis[-1]
    ax = fig.add_subplot(gs[2])
    ns = [g["n"] for g in itens]
    eixo_log_x(ax, ns, "número de questões n (L = 120, m = n)")
    ax.set_xlim(7, 1400)
    ax.set_title(nome, pad=6)
    if metrica == "tempo":
        eixo_log_tempo(ax, (PISO, 1e4))
        destaca_1s(ax)
        ax.axhline(itens[0]["limite"], color=COR["impressa"], lw=1.6, zorder=2)
        ax.set_ylabel("tempo por instância")
        series = {m: [max(g["t_" + m], PISO * 1.25) for g in itens] for m, _, _ in METODOS}
    else:   # páginas acima do limite inferior LI = ceil(soma w / L), escala linear; o LI vai no rótulo de cada n
        series = {m: [g["p_" + m] - g["ref"] for g in itens] for m, _, _ in METODOS}
        topo = max(max(v) for v in series.values())
        ax.set_ylim(-0.6, topo + 2)
        ax.set_yticks(range(0, topo + 2, 2))
        ax.set_ylabel("páginas acima do limite inferior")
        ax.set_xticklabels([fmt(g["n"]) + chr(10) + "LI " + fmt(g["ref"]) for g in itens])
    ax.set_autoscale_on(False)
    for m, rot, cor in METODOS:
        ys = series[m]
        if metrica == "paginas" and m == "bfd":   # BFD empata com FFD: linha fina por cima da do FFD
            ax.plot(ns, ys, color=cor, lw=1.0, zorder=5)
            continue
        ax.plot(ns, ys, color=cor, lw=3.2 if (metrica == "paginas" and m == "ffd") else 1.6, zorder=4,
                solid_capstyle="round")
        for g, x, y in zip(itens, ns, ys):
            cheio = metrica == "paginas" or m not in ("scip", "gurobi") or g["st_" + m] == "optimal"
            marcador(ax, x, y, cor, "^" if (m == "bfd") else "o", cheio, z=6)
    rotulos = [(m, rot) for m, rot, _ in METODOS if not (metrica == "paginas" and m == "bfd")]
    for (m, rot), y in zip(rotulos, espalha(ax, [series[m][-1] for m, _ in rotulos])):
        ax.text(ns[-1] * 1.12, y, "FFD = BFD" if (metrica == "paginas" and m == "ffd") else rot, color=TINTA,
                fontsize=8.5, va="center", ha="left")
    legenda = [Patch(color=cor, label=nome) for _, nome, cor in METODOS]
    if metrica == "tempo":
        legenda += [Patch(facecolor=FUNDO, edgecolor=TINTA2, lw=1.2, label="seção que atingiu o limite (sem prova)"),
                    Line2D([], [], color=COR["impressa"], lw=1.6,
                           label="limite de tempo do caderno (600 s por seção; 300 s no sintético)")]
        ncol = 4
    else:
        legenda.append(Line2D([], [], color=COR["impressa"], lw=1.6, label="prova impressa"))
        ncol = 5
    fig.legend(handles=legenda, loc="upper left", bbox_to_anchor=(0.005, 1 - 0.46 / fig.get_figheight()), ncol=ncol,
               handlelength=1.2, columnspacing=1.4)
    if metrica == "tempo":
        titulo(fig, "Tempo por caderno: solvers e heurísticas",
               "Barras divididas por seção (acumulado, cada seção com altura mínima), eixo log com 1 s em destaque. "
               "Cinza: limite somado; vazado: seção que esgotou o limite.")
    else:
        titulo(fig, "Páginas por caderno: solvers e heurísticas",
               "Barras por seção, na ordem do caderno; a linha cinza é a prova impressa. No sintético, páginas acima do "
               "limite inferior LI = ⌈Σw / L⌉, com o LI sob cada n.")
    fig.savefig(os.path.join(SAIDA, f"{metrica}_por_prova.png"), dpi=DPI)
    plt.close(fig)


def destaca_1s(ax):
    """Linha de 1 s mais escura e rótulo em negrito, para ler a escala logarítmica."""
    ax.axhline(1, color=TINTA2, lw=1.0, zorder=1.5)
    for t in ax.get_yticklabels():
        if t.get_text() == "1 s":
            t.set_color(TINTA); t.set_fontweight("semibold")


# ----------------------------------------------------------------------------------------------- resumo
def resumo(dados, paineis):
    print(chr(10) + "Totais para o texto do README")
    for pasta, nome in PROVAS:
        ss = dados[pasta]
        tot = lambda k: sum(s[k] for s in ss)
        print(f"  {nome}: {len(ss)} seções | SCIP total {fmt(tot('t_scip'), 1)} s (máx {fmt(max(s['t_scip'] for s in ss), 1)} s)"
              f" | Gurobi total {fmt(tot('t_gurobi'), 2)} s (máx {fmt(max(s['t_gurobi'] for s in ss), 2)} s)"
              f" | FFD máx {fmt(1000 * max(s['t_ffd'] for s in ss), 2)} ms | BFD máx {fmt(1000 * max(s['t_bfd'] for s in ss), 2)} ms")
    todas = [s for p, _ in PROVAS for s in dados[p]]
    print(f"  heurística = ótimo em {sum(s['ffd'] == s['scip'] for s in todas)} de {len(todas)} seções; "
          f"+1 em {sum(s['ffd'] == s['scip'] + 1 for s in todas)}; pior {max(s['ffd'] - s['scip'] for s in todas)}")
    print(f"  ótimo = limite inferior em {sum(s['scip'] == s['lb'] for s in todas)} seções")
    for nome, itens in paineis[:-1]:
        print(f"  {nome}: impressas {sum(g['ref'] for g in itens)}, heurística {sum(g['p_ffd'] for g in itens)}, "
              f"ótimo {sum(g['p_scip'] for g in itens)}, no papel {sum(g['usado'] for g in itens)}")


def main():
    os.makedirs(SAIDA, exist_ok=True)
    dados = {pasta: secoes(pasta) for pasta, _ in PROVAS}
    paineis = casos_por_prova(dados)
    fig_por_prova(paineis, "tempo")
    fig_por_prova(paineis, "paginas")
    resumo(dados, paineis)
    print(chr(10) + f"figuras gravadas em {os.path.relpath(SAIDA, RAIZ)}/")


if __name__ == "__main__":
    main()
