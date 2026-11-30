"""
 Actividad 2.2. Codigo para comparar los dias 25, 26 y 30 con los sketches guardados por
 actividad2_2_corridas.py y con la referencia exacta de bin/exacto.

 Calcula L entre dias por intervalo y entre trazas completas (sketch y exacto), el r entre dias
 frente al r de minutos consecutivos, el efecto de usar semillas distintas, el perfil de cada dia
 y las IPs que mas aportan a L, guardando la info en resultados/actividad2_2/*.csv y
 resultados/figuras/actividad2_2_*.png (y .pdf)

 Se corre por terminal desde la carpeta Tarea 2, despues de actividad2_2_corridas.py y
 actividad2_2_barridos.py.
"""

#%% rutas y variables
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

DIR_EXACTO = "resultados/exacto"
DIR_SALIDA = "resultados/actividad2_2"
DIR_SKETCHES = os.path.join(DIR_SALIDA, "sketches")
DIR_CONSECUTIVOS = os.path.join(DIR_SALIDA, "consecutivos")
DIR_FIGURAS = "resultados/figuras"

DIAS = [25, 26, 30]
PARES = [(25, 26), (26, 30)]
SIGMAS = [1, 2, 3, 4, 5]
KS = [32, 128, 512]
T_US = 60 * 10**6
TOP_TABLA = 10

# Semillas distintas: el dia (o intervalo) A usa sigma y el B la siguiente: 1-2, 2-3, ..., 5-1
OTRA_SIGMA = {s: SIGMAS[(i + 1) % len(SIGMAS)] for i, s in enumerate(SIGMAS)}

# Paleta categorica en orden fijo y tintas neutras para referencias y texto
AZUL, NARANJO, VIOLETA = "#2a78d6", "#eb6834", "#6250d6"
TINTA, TINTA_2, GRILLA = "#0b0b0b", "#8a8984", "#e4e3df"
plt.rcParams.update({
    "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9, "legend.fontsize": 8,
    "axes.edgecolor": TINTA_2, "axes.linewidth": 0.6, "axes.labelcolor": TINTA,
    "xtick.color": TINTA_2, "ytick.color": TINTA_2, "xtick.labelcolor": TINTA,
    "ytick.labelcolor": TINTA, "axes.grid": True, "grid.color": GRILLA, "grid.linewidth": 0.6,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
    "savefig.dpi": 200, "savefig.bbox": "tight",
})

os.makedirs(DIR_SALIDA, exist_ok=True)
os.makedirs(DIR_FIGURAS, exist_ok=True)
pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 40)
pd.set_option("display.max_colwidth", 40)


def reportar(titulo, tabla, archivo=None):
    """Imprime una tabla y, si se indica, la guarda en CSV."""
    print(f"\n== {titulo} ==\n" + tabla.to_string(index=False))
    if archivo:
        tabla.to_csv(os.path.join(DIR_SALIDA, archivo), index=False)


def guardar_figura(fig, nombre):
    """Guarda la figura en PNG y en PDF (para el informe) y la cierra."""
    for formato in ["png", "pdf"]:
        fig.savefig(os.path.join(DIR_FIGURAS, f"{nombre}.{formato}"))
    plt.close(fig)


#%% lectura de la referencia exacta
def leer_resumen(nombre):
    """Resumen campo,valor de bin/exacto como diccionario de numeros."""
    df = pd.read_csv(os.path.join(DIR_EXACTO, nombre))
    return dict(zip(df.campo, df.valor.astype(float)))


def leer_exacto(nombre, **opciones):
    return pd.read_csv(os.path.join(DIR_EXACTO, nombre), **opciones)


comparar = {par: leer_exacto(f"comparar_{par[0]}_{par[1]}_T60.csv") for par in PARES}
resumen = {par: leer_resumen(f"resumen_comparar_{par[0]}_{par[1]}_T60.csv") for par in PARES}
consec = {d: leer_exacto(f"consecutivos_{d}_T60.csv") for d in DIAS}
resumen_consec = {d: leer_resumen(f"resumen_consecutivos_{d}_T60.csv") for d in DIAS}
top = {par: leer_exacto(f"top_{par[0]}_{par[1]}.csv", dtype={"dia": str}) for par in PARES}


#%% lectura de los sketches guardados por bin/cauchy
def leer_sketches(dia, sigma):
    """Sketches de un dia y una semilla: y de cada intervalo cerrado, el abierto y N por q."""
    ruta = os.path.join(DIR_SKETCHES, f"sketches_dia{dia}_sigma{sigma}.csv")
    # round_trip: lee los %.17g de bin/cauchy sin perder ningun bit del double
    df = pd.read_csv(ruta, float_precision="round_trip")
    columnas_y = [c for c in df.columns if c.startswith("y")]
    S = {"cerrados": {}, "abierto": None, "N": {}}
    for _, fila in df.iterrows():
        k, sig, T_us, q, N, cerrado = (int(fila[c]) for c in ["k", "sigma", "T_us", "q", "N", "cerrado"])
        assert sig == sigma and T_us == T_US and k == len(columnas_y) >= max(KS), f"fila inesperada en {ruta}"
        y = fila[columnas_y].to_numpy(dtype=float)
        S["N"][q] = N
        if cerrado:
            S["cerrados"][q] = y
        else:
            S["abierto"] = (q, y)
    return S


SK = {(d, s): leer_sketches(d, s) for d in DIAS for s in SIGMAS}


def estimar(ya, yb, k):
    """EstimarDistancia con las primeras k filas: mediana de |ya - yb| (como CauchySketch.h)."""
    return float(np.median(np.abs(ya[:k] - yb[:k])))


#%% verificaciones: N de los sketches y estimaciones de Python frente a bin/cauchy
for (a, b), ex in comparar.items():
    for s in SIGMAS:
        assert all(SK[(a, s)]["N"][q] == n for q, n in zip(ex.q, ex.N_A)), f"N del dia {a}"
        assert all(SK[(b, s)]["N"][q] == n for q, n in zip(ex.q, ex.N_B)), f"N del dia {b}"

dif_max = 0.0
for d in DIAS:
    for s in SIGMAS:
        cauchy = pd.read_csv(os.path.join(DIR_CONSECUTIVOS, f"cauchy_dia{d}_sigma{s}.csv"))
        assert list(cauchy.q) == list(consec[d].q), f"intervalos distintos en el dia {d}"
        for _, fila in cauchy.iterrows():
            q = int(fila.q)
            for k in KS:
                L_py = estimar(SK[(d, s)]["cerrados"][q], SK[(d, s)]["cerrados"][q - 1], k)
                dif_max = max(dif_max, abs(L_py - fila[f"L{k}"]) / fila[f"L{k}"])
print(f"\nverificacion: N de los sketches = N exacto en cada intervalo comun; L consecutivo "
     f"recalculado en Python desde los archivos frente a stdout de bin/cauchy: dif. relativa "
     f"maxima {dif_max:.1e}")


#%% 1. L entre dias por intervalo, con la misma semilla en ambos dias
def completar(df):
    df["r"] = df.L / (df.N_A + df.N_B)
    df["r_est"] = df.L_est / (df.N_A + df.N_B)
    df["cociente"] = df.L_est / df.L
    df["err_rel"] = (df.L_est - df.L).abs() / df.L
    return df


def entre_dias(a, b, semillas_distintas=False):
    """L entre el intervalo q del dia a y el q del dia b, para cada q cerrado en ambos."""
    ex = comparar[(a, b)]
    filas = []
    for sa in SIGMAS:
        sb = OTRA_SIGMA[sa] if semillas_distintas else sa
        for q, NA, NB, L in zip(ex.q, ex.N_A, ex.N_B, ex.L):
            for k in KS:
                L_est = estimar(SK[(a, sa)]["cerrados"][q], SK[(b, sb)]["cerrados"][q], k)
                filas.append({"caso": f"{a}-{b}", "sigma_A": sa, "sigma_B": sb, "k": k, "q": q,
                              "N_A": NA, "N_B": NB, "L": L, "L_est": L_est})
    return completar(pd.DataFrame(filas))


def consecutivos(dia, semillas_distintas=False):
    """L entre los intervalos q y q-1 del mismo dia. Con semillas distintas, q usa sigma y
    q-1 la siguiente, como dos routers que no acordaron la semilla."""
    ex = consec[dia]
    filas = []
    for sa in SIGMAS:
        sb = OTRA_SIGMA[sa] if semillas_distintas else sa
        for q, NA, NB, L in zip(ex.q, ex.N_q, ex.N_prev, ex.L):
            for k in KS:
                L_est = estimar(SK[(dia, sa)]["cerrados"][q], SK[(dia, sb)]["cerrados"][q - 1], k)
                filas.append({"caso": f"consecutivos {dia}", "sigma_A": sa, "sigma_B": sb, "k": k,
                              "q": q, "N_A": NA, "N_B": NB, "L": L, "L_est": L_est})
    return completar(pd.DataFrame(filas))


mismo = {par: entre_dias(*par) for par in PARES}
# Error relativo medio, percentil 95 y desviacion de L_est/L por caso y k
todos = pd.concat(mismo.values())
filas = []
for (caso, k), g in todos.groupby(["caso", "k"]):
    filas.append({"caso": caso, "k": k, "n": len(g),
                  "err_medio_%": round(100 * g.err_rel.mean(), 2),
                  "err_p95_%": round(100 * np.percentile(g.err_rel, 95), 2),
                  "media_Lest/L": round(g.cociente.mean(), 4),
                  "desv_Lest/L": round(g.cociente.std(), 4),
                  "pi/(2 raiz k)": round(np.pi / (2 * np.sqrt(k)), 4)})
reportar("error relativo entre dias por k (14 intervalos x 5 semillas)", pd.DataFrame(filas),
         "tabla_error_por_k.csv")


#%% 2. cambio entre las trazas completas, sumando los sketches de cada dia (linealidad)
def sumar_sketches(S):
    """Suma de todos los sketches de un dia, incluido el ultimo intervalo (vaciado), y su N."""
    y = np.sum(list(S["cerrados"].values()) + [S["abierto"][1]], axis=0)
    N = sum(S["N"].values())
    return y, N


def trazas_completas(a, b, semillas_distintas=False):
    R = resumen[(a, b)]
    filas = []
    for sa in SIGMAS:
        sb = OTRA_SIGMA[sa] if semillas_distintas else sa
        yA, NA = sumar_sketches(SK[(a, sa)])
        yB, NB = sumar_sketches(SK[(b, sb)])
        assert NA == R["N_A_completas"] and NB == R["N_B_completas"]
        for k in KS:
            filas.append({"caso": f"{a}-{b}", "sigma_A": sa, "sigma_B": sb, "k": k,
                          "N_A": NA, "N_B": NB, "L": R["L_completas"], "L_est": estimar(yA, yB, k)})
    return completar(pd.DataFrame(filas))


def del_par(df, a, b):
    return df[df.caso == f"{a}-{b}"]


completas = pd.concat([trazas_completas(*par) for par in PARES])
filas = []
for (caso, k), g in completas.groupby(["caso", "k"], sort=False):
    filas.append({"caso": caso, "k": k,
                  "N_A": int(g.N_A.iloc[0]), "N_B": int(g.N_B.iloc[0]),
                  "L_exacto": int(g.L.iloc[0]), "r_exacto": round(g.r.iloc[0], 6),
                  "Lest_media": round(g.L_est.mean()), "Lest_desv": round(g.L_est.std()),
                  "err_medio_%": round(100 * g.err_rel.mean(), 2),
                  "err_max_%": round(100 * g.err_rel.max(), 2)})
reportar("cambio entre trazas completas: suma de sketches frente a la referencia exacta",
         pd.DataFrame(filas), "tabla_trazas_completas.csv")


#%% 3. r entre dias frente a r de minutos consecutivos, y L frente a |N_A - N_B|
cons_mismo = {d: consecutivos(d) for d in DIAS}
filas = []


def fila_r(nombre, df):
    g = df[df.k == KS[-1]]
    ex = g[g.sigma_A == SIGMAS[0]]
    dN = (ex.N_A - ex.N_B).abs()
    return {"comparacion": nombre, "n_comparaciones": len(ex),
            "r_exacto_medio": round(ex.r.mean(), 4), "r_exacto_min": round(ex.r.min(), 4),
            "r_exacto_max": round(ex.r.max(), 4), f"r_est_k{KS[-1]}_medio": round(g.r_est.mean(), 4),
            "L_medio": round(ex.L.mean()), "|dN|_medio": round(dN.mean()),
            "L/|dN|_mediana": round((ex.L / dN).median(), 1)}


for (a, b), df in mismo.items():
    filas.append(fila_r(f"entre dias {a}-{b} (mismo q)", df))
for d in DIAS:
    filas.append(fila_r(f"consecutivos dia {d}", cons_mismo[d]))
for (a, b) in PARES:
    filas.append(fila_r(f"trazas completas {a}-{b}", del_par(completas, a, b)))
tabla_r = pd.DataFrame(filas)
reportar("r entre dias frente a r consecutivo, y L frente a |N_A - N_B| (k = 512, 5 semillas)",
         tabla_r, "tabla_r_y_dN.csv")

# Ejemplo para la Pregunta 4: el par de minutos consecutivos con menor |N_q - N_(q-1)|
filas = []
for d in DIAS:
    ex = consec[d].copy()
    ex["dN"] = (ex.N_q - ex.N_prev).abs()
    f = ex.loc[ex.dN.idxmin()]
    est = cons_mismo[d]
    est = est[(est.k == KS[-1]) & (est.q == f.q)].L_est.mean()
    filas.append({"caso": f"dia {d}, q = {int(f.q)} contra q = {int(f.q) - 1}",
                  "N_A": int(f.N_q), "N_B": int(f.N_prev), "|N_A-N_B|": int(f.dN),
                  "L_exacto": int(f.L), f"Lest_k{KS[-1]}_media": round(est),
                  "L/|dN|": round(f.L / f.dN, 1), "r": round(f.r, 4)})
for (a, b) in PARES:
    R = resumen[(a, b)]
    g = del_par(completas, a, b)
    g = g[g.k == KS[-1]]
    dN = abs(R["N_A_completas"] - R["N_B_completas"])
    filas.append({"caso": f"trazas completas {a}-{b}", "N_A": int(R["N_A_completas"]),
                  "N_B": int(R["N_B_completas"]), "|N_A-N_B|": int(dN),
                  "L_exacto": int(R["L_completas"]), f"Lest_k{KS[-1]}_media": round(g.L_est.mean()),
                  "L/|dN|": round(R["L_completas"] / dN, 1), "r": round(R["r_completas"], 4)})
reportar("Pregunta 4: casos con |N_A - N_B| chico y L grande", pd.DataFrame(filas),
         "tabla_pregunta4.csv")


#%% 4. semillas distintas para cada dia (o para cada intervalo)
# EstimarDistancia en C++ exige la misma sigma, por eso aqui se restan los vectores en Python.
distinta = {par: entre_dias(*par, semillas_distintas=True) for par in PARES}
cons_distinta = {d: consecutivos(d, semillas_distintas=True) for d in DIAS}
completas_distinta = pd.concat([trazas_completas(*par, semillas_distintas=True) for par in PARES])

filas = []


def fila_semillas(nombre, semillas, df, k):
    g = df[df.k == k]
    suma = g.N_A + g.N_B
    return {"comparacion": nombre, "semillas": semillas, "k": k, "n": len(g),
            "r_exacto_medio": round(g.r.mean(), 4),
            "media_Lest/L": round(g.cociente.mean(), 3), "desv_Lest/L": round(g.cociente.std(), 3),
            "media_Lest/(N_A+N_B)": round((g.L_est / suma).mean(), 3),
            "desv_Lest/(N_A+N_B)": round((g.L_est / suma).std(), 3),
            "err_medio_%": round(100 * g.err_rel.mean(), 1)}


for k in KS:
    for (a, b) in PARES:
        filas.append(fila_semillas(f"entre dias {a}-{b} por q", "misma", mismo[(a, b)], k))
        filas.append(fila_semillas(f"entre dias {a}-{b} por q", "distintas", distinta[(a, b)], k))
    for d in DIAS:
        filas.append(fila_semillas(f"consecutivos dia {d}", "misma", cons_mismo[d], k))
        filas.append(fila_semillas(f"consecutivos dia {d}", "distintas", cons_distinta[d], k))
    for (a, b) in PARES:
        filas.append(fila_semillas(f"trazas completas {a}-{b}", "misma",
                                   del_par(completas, a, b), k))
        filas.append(fila_semillas(f"trazas completas {a}-{b}", "distintas",
                                   del_par(completas_distinta, a, b), k))
tabla_semillas = pd.DataFrame(filas)
tabla_semillas.to_csv(os.path.join(DIR_SALIDA, "tabla_semillas_distintas.csv"), index=False)
reportar("misma semilla frente a semillas distintas (k = 512)",
         tabla_semillas[tabla_semillas.k == KS[-1]])


#%% 5. contraste 26-30: perfil de cada dia y top de IPs de destino
# IPs de destino distintas y destinos de un solo paquete de cada dia, de actividad2_2_barridos.py
destinos = pd.read_csv(os.path.join(DIR_SALIDA, "tabla_destinos_por_dia.csv")).set_index("dia")
filas = []
for d in DIAS:
    N, ips, un_paquete = destinos.loc[d, ["paquetes", "IPs_destino", "destinos_1_paquete"]]
    est = cons_mismo[d][cons_mismo[d].k == KS[-1]]
    filas.append({"dia": d, "paquetes": int(N), "D_s": round(resumen_consec[d]["D_s"], 3),
                  "Q": int(resumen_consec[d]["Q"]),
                  "IPs_destino": int(ips), "destinos_1_paquete": int(un_paquete),
                  "frac_IPs_1_paquete_%": round(100 * un_paquete / ips, 1),
                  "r_consecutivo_exacto": round(consec[d].r.mean(), 4),
                  f"r_consecutivo_k{KS[-1]}": round(est.r_est.mean(), 4)})
reportar("perfil de cada dia (T = 60 s)", pd.DataFrame(filas), "tabla_perfil_dias.csv")

def tabla_top(par, n):
    """Top n de IPs de destino por |a_i - b_i|, con el perfil del dia en que tienen trafico."""
    df = top[par]
    dia = {"A": par[0], "B": par[1]}     # bin/exacto marca las trazas como A y B
    filas = []
    for rango, g in df[df.rango <= n].groupby("rango"):
        for _, f in g[g.paquetes > 0].iterrows():
            filas.append({"rango": rango, "ip_destino": f.ip, "dia": dia[f.dia],
                          "paquetes": int(f.paquetes), "aporte_L": int(f.aporte),
                          "frac_L_%": round(100 * f.frac_L, 2),
                          "proto": f"{f.proto} {100 * f.frac_proto:.0f}%",
                          "sport": f"{int(f.sport)} ({100 * f.frac_sport:.0f}%)",
                          "dport": f"{int(f.dport)} ({100 * f.frac_dport:.0f}%)",
                          "len_medio_B": round(f.len_medio), "origenes": int(f.src_distintas)})
    return pd.DataFrame(filas)


for (a, b) in PARES:
    reportar(f"top {TOP_TABLA} IPs de destino que mas aportan a L, dias {a}-{b} (trazas completas)",
             tabla_top((a, b), TOP_TABLA), f"tabla_top{TOP_TABLA}_{a}_{b}.csv")


#%% figura 1: L entre dias por intervalo, exacto y sketch
fig, ejes = plt.subplots(1, 2, figsize=(9.5, 3.9), sharey=True)
techo = 0
for eje, (a, b) in zip(ejes, PARES):
    df = mismo[(a, b)]
    ex = comparar[(a, b)]
    eje.plot(ex.q, ex.L / 1e6, color=TINTA, lw=1.6, label="L exacto", zorder=3)
    g = df[df.k == KS[-1]].groupby("q").L_est
    eje.errorbar(g.mean().index, g.mean() / 1e6, yerr=g.std() / 1e6, fmt="o", ms=4.5,
                 color=AZUL, ecolor=AZUL, elinewidth=1, capsize=2,
                 label=f"$\\hat{{L}}$, k = {KS[-1]}", zorder=4)
    techo = max(techo, ((g.mean() + g.std()) / 1e6).max())
    eje.plot(ex.q, (ex.N_A - ex.N_B).abs() / 1e6, color=VIOLETA, lw=1.2, marker="D", ms=3,
             label="$|N_A - N_B|$", zorder=3)
    eje.set_title(f"Días {a} y {b}, T = 60 s")
    eje.set_xlabel("intervalo q (minuto desde el inicio de cada captura)")
    eje.set_xticks(ex.q)
ejes[0].set_ylim(0, 1.05 * techo)
ejes[0].set_ylabel("paquetes (millones)")
manijas, etiquetas = ejes[0].get_legend_handles_labels()
fig.legend(manijas, etiquetas, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.01),
           title="sketch: media ± desv. estándar de 5 semillas", title_fontsize=8)
fig.tight_layout(rect=(0, 0.1, 1, 1))
guardar_figura(fig, "actividad2_2_L_entre_dias")


#%% figura 2: efecto de usar semillas distintas
fig, ejes = plt.subplots(1, 2, figsize=(9.5, 3.6), sharey=True)
casos = [("Minutos consecutivos del día 26", cons_mismo[26], cons_distinta[26]),
         ("Días 25 y 26 (mismo q)", mismo[(25, 26)], distinta[(25, 26)])]
for eje, (titulo, df_m, df_d) in zip(ejes, casos):
    ex = df_m[(df_m.k == KS[-1]) & (df_m.sigma_A == SIGMAS[0])]
    eje.axhline(1, color=TINTA_2, lw=1, label="$L = N_A + N_B$ (sin IPs en común)")
    eje.plot(ex.q, ex.r, color=TINTA, lw=1.6, label="exacto")
    for df, color, marca, dx, nombre in [(df_m, AZUL, "o", -0.15, "misma semilla"),
                                         (df_d, NARANJO, "s", 0.15, "semillas distintas")]:
        g = df[df.k == KS[-1]].groupby("q").r_est
        eje.errorbar(g.mean().index + dx, g.mean(), yerr=g.std(), fmt=marca, ms=4.5, color=color,
                     ecolor=color, elinewidth=1, capsize=2,
                     label=f"sketch k = {KS[-1]}, {nombre}")
    eje.set_title(titulo)
    eje.set_xlabel("intervalo q (minuto)")
    eje.set_xticks(ex.q)
ejes[0].set_ylabel("$r = L\\,/\\,(N_A + N_B)$")
ejes[0].set_ylim(0, 1.3)
ejes[0].legend(loc="lower right")
fig.tight_layout()
guardar_figura(fig, "actividad2_2_semillas_distintas")
