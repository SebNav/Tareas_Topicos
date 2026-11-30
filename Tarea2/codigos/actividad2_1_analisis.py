"""
 Actividad 2.1. Codigo para calcular las tablas y figuras de intervalos consecutivos a partir de
 lo que dejan actividad2_1_corridas.py y actividad2_1_rendimiento.py

 Calcula el error relativo de L_q por T y k, la desviacion de L_q estimado / L_q frente a
 pi/(2 raiz(k)), la memoria, D, el numero de
 comparaciones, phi_B y el throughput, guardando la info en resultados/actividad2_1/*.csv y
 resultados/figuras/actividad2_1_*.png (y .pdf)

 Se corre por terminal desde la carpeta Tarea 2.
"""

#%% rutas y variables
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd

DIR_SALIDA = "resultados/actividad2_1"
DIR_CRUDOS = os.path.join(DIR_SALIDA, "crudos")
DIR_FIGURAS = "resultados/figuras"

PERIODOS = [10, 30, 60, 120]
SEMILLAS = [1, 2, 3, 4, 5]
VALORES_K = [32, 128, 512]
B = 4096
BYTES_DOUBLE = 8
BYTES_RANURA = 8           # par (IP, cuenta) de 4 + 4 bytes, ver CauchySketch.h

# Colores (paleta categorica de referencia, en orden fijo) y tinta para el valor exacto
COLOR_EXACTO = "#0b0b0b"
COLOR_TEXTO = "#52514e"
COLOR_K = "#2a78d6"            # estimado con el sketch

plt.rcParams.update({
    "font.size": 9,
    "axes.titlesize": 9,
    "axes.labelsize": 9,
    "legend.fontsize": 8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#8a8984",
    "axes.labelcolor": COLOR_EXACTO,
    "xtick.color": COLOR_TEXTO,
    "ytick.color": COLOR_TEXTO,
    "axes.grid": True,
    "grid.color": "#e4e3df",
    "grid.linewidth": 0.6,
    "savefig.dpi": 200,
    "savefig.bbox": "tight",
})
pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 30)
os.makedirs(DIR_SALIDA, exist_ok=True)
os.makedirs(DIR_FIGURAS, exist_ok=True)


def leer_resumen_exacto(T):
    r = pd.read_csv(os.path.join(DIR_CRUDOS, f"exacto_T{T}_resumen.csv"))
    return dict(zip(r["campo"], r["valor"]))


def resumir_error(largo, por):
    """Error medio, p95, media y desviacion de L_est/L por grupo, frente a pi/(2 raiz k)."""
    tabla = (largo.groupby(por)
             .agg(n=("cociente", "size"), error_medio=("error_relativo", "mean"),
                  error_p95=("error_relativo", lambda e: e.quantile(0.95)),
                  media_cociente=("cociente", "mean"), desv_cociente=("cociente", "std"))
             .reset_index())
    tabla["teorico_pi_2raizk"] = np.pi / (2 * np.sqrt(tabla["k"]))
    tabla["desv_sobre_teorico"] = tabla["desv_cociente"] / tabla["teorico_pi_2raizk"]
    return tabla


def guardar(fig, nombre):
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(DIR_FIGURAS, f"{nombre}.{ext}"))
    plt.close(fig)


#%% tabla larga: una fila por (T, sigma, k, q) con L exacto, L estimado y el error relativo
corridas = pd.read_csv(os.path.join(DIR_SALIDA, "corridas.csv"))
filas = []
for T in PERIODOS:
    exacto = pd.read_csv(os.path.join(DIR_CRUDOS, f"exacto_T{T}.csv"))
    for sigma in SEMILLAS:
        sketch = pd.read_csv(os.path.join(DIR_CRUDOS, f"cauchy_T{T}_s{sigma}.csv"))
        unidos = exacto.merge(sketch, on="q", suffixes=("", "_sk"), validate="one_to_one")
        # Los dos programas deben ver los mismos intervalos y los mismos paquetes
        assert len(unidos) == len(exacto) == len(sketch)
        assert (unidos["N_q"] == unidos["N_q_sk"]).all()
        assert (unidos["N_prev"] == unidos["N_prev_sk"]).all()
        for k in VALORES_K:
            filas.append(pd.DataFrame({
                "T_s": T, "sigma": sigma, "k": k, "q": unidos["q"],
                "t_fin_s": unidos["q"] * T,       # fin del intervalo q, en s desde t0
                "N_q": unidos["N_q"], "N_prev": unidos["N_prev"],
                "L_exacto": unidos["L"], "L_estimado": unidos[f"L{k}"],
                "r_exacto": unidos["r"], "r_estimado": unidos[f"r{k}"],
            }))
largo = pd.concat(filas, ignore_index=True)
largo["cociente"] = largo["L_estimado"] / largo["L_exacto"]
largo["error_relativo"] = (largo["cociente"] - 1).abs()
largo.to_csv(os.path.join(DIR_SALIDA, "errores_por_intervalo.csv"), index=False)


#%% D, Q y comparaciones por T, y memoria de la tabla exacta
filas = []
for T in PERIODOS:
    res = leer_resumen_exacto(T)
    sk = corridas[corridas["T_s"] == T]
    D_exacto = float(res["D_s"])
    # Todas las semillas deben dar el mismo D, Q y numero de comparaciones
    assert np.allclose(sk["D_s"], D_exacto, atol=1e-6)
    assert sk["Q"].nunique() == 1 and sk["comparaciones"].nunique() == 1
    Q = int(res["Q"])
    filas.append({
        "T_s": T, "D_s": D_exacto, "Q": Q, "Q_menos_2": Q - 2,
        "comparaciones_exacto": int(res["comparaciones"]),
        "comparaciones_sketch": int(sk["comparaciones"].iloc[0]),
        "coincide_Q_menos_2": bool(int(res["comparaciones"]) == Q - 2
                                   and sk["comparaciones_ok"].all()
                                   and int(sk["comparaciones"].iloc[0]) == Q - 2),
        "paquetes": int(res["paquetes"]),
        "N_q_medio_comparados": largo[(largo["T_s"] == T) & (largo["k"] == 512)
                                      & (largo["sigma"] == 1)]["N_q"].mean(),
        "ips_distintas_medio": float(res["ips_media"]),
        "phi_B_4096": sk["phi_B"].iloc[0],
        "mem_exacta_dos_tablas_MiB": float(res["mem_dos_tablas_MiB"]),
    })
intervalos = pd.DataFrame(filas)
intervalos.to_csv(os.path.join(DIR_SALIDA, "tabla_intervalos.csv"), index=False)
print(intervalos.to_string(index=False))


#%% error por T y k, juntando todos los intervalos y las 5 semillas, y memoria
resumen = resumir_error(largo, ["T_s", "k"])

# Memoria del sketch: 2k doubles (sketch actual y anterior) mas el cache de B ranuras. La formula
# debe coincidir con lo que informa bin/cauchy para k = 512.
assert (corridas["mem_sketches_B"] == 2 * 512 * BYTES_DOUBLE).all()
assert (corridas["mem_cache_B"] == B * BYTES_RANURA).all()
resumen["mem_sketch_y_cache_B"] = 2 * resumen["k"] * BYTES_DOUBLE + B * BYTES_RANURA
resumen = resumen.merge(intervalos[["T_s", "mem_exacta_dos_tablas_MiB"]], on="T_s")
resumen["razon_memoria_exacta_sobre_sketch"] = (
    resumen["mem_exacta_dos_tablas_MiB"] * 2**20 / resumen["mem_sketch_y_cache_B"])
resumen.to_csv(os.path.join(DIR_SALIDA, "tabla_resumen.csv"), index=False)
print(resumen[["T_s", "k", "n", "error_medio", "error_p95", "media_cociente",
               "desv_cociente", "teorico_pi_2raizk", "mem_sketch_y_cache_B", "mem_exacta_dos_tablas_MiB"]].round(4).to_string(index=False))


#%% rendimiento: phi_B y throughput (mediana de las repeticiones)
crudo = pd.read_csv(os.path.join(DIR_SALIDA, "rendimiento_crudo.csv"), dtype={"B": str})
filas = []
for (alcance, B_caso), g in crudo.groupby(["alcance", "B"], sort=False):
    # phi_B no depende de la repeticion: el procesamiento es determinista
    assert g["phi_B"].nunique() == 1 and g["llamadas_actualizar"].nunique() == 1
    tiempo = g["tiempo_s"].median()
    filas.append({
        "alcance": alcance, "B": B_caso, "repeticiones": len(g),
        "paquetes": int(g["paquetes"].iloc[0]),
        "llamadas_actualizar": int(g["llamadas_actualizar"].iloc[0]),
        "phi_B": g["phi_B"].iloc[0],
        "inverso_phi_B": 1 / g["phi_B"].iloc[0],
        "throughput_mediana_pps": g["throughput_pps"].median(),
        "throughput_min_pps": g["throughput_pps"].min(),
        "throughput_max_pps": g["throughput_pps"].max(),
        "tiempo_mediana_s": tiempo,
        "us_por_actualizar": tiempo / g["llamadas_actualizar"].iloc[0] * 1e6,
    })
rendimiento = pd.DataFrame(filas)

# Aceleracion frente al caso sin cache del mismo intervalo
en_intervalo = rendimiento["alcance"] == "intervalo 1"
base = rendimiento[en_intervalo & (rendimiento["B"] == "sin cache")]["throughput_mediana_pps"].iloc[0]
rendimiento["aceleracion_vs_sin_cache"] = np.nan
rendimiento.loc[en_intervalo, "aceleracion_vs_sin_cache"] = (
    rendimiento.loc[en_intervalo, "throughput_mediana_pps"] / base)

# El cache no debe cambiar las estimaciones: L512 de la traza completa con cada B
dir_rend = os.path.join(DIR_CRUDOS, "rendimiento")
ref_B4096 = pd.read_csv(os.path.join(dir_rend, "trazacompleta_B4096_rep1.csv"))
rendimiento["dif_rel_max_L512_vs_B4096"] = np.nan
for i, fila in rendimiento[rendimiento["alcance"] == "traza completa"].iterrows():
    otra = pd.read_csv(os.path.join(dir_rend, f"trazacompleta_B{fila['B']}_rep1.csv"))
    rendimiento.loc[i, "dif_rel_max_L512_vs_B4096"] = (
        (otra["L512"] - ref_B4096["L512"]).abs() / ref_B4096["L512"]).max()
rendimiento.to_csv(os.path.join(DIR_SALIDA, "tabla_rendimiento.csv"), index=False)
print(rendimiento.round(4).to_string(index=False))


#%% figura: r_q exacto y estimado con k = 512 a lo largo de la traza, un panel por T
# Numeros de los ejes con coma decimal, como en el informe
COMA_DECIMAL = FuncFormatter(lambda v, _: f"{v:g}".replace(".", ","))
k = 512
fig, ejes = plt.subplots(2, 2, figsize=(9.0, 5.2), sharex=True, sharey=True)
for eje, T in zip(ejes.flat, PERIODOS):
    datos = largo[(largo["T_s"] == T) & (largo["k"] == k)]
    banda = datos.groupby("t_fin_s")["r_estimado"].agg(["min", "max"])
    eje.fill_between(banda.index, banda["min"], banda["max"], color=COLOR_K,
                     alpha=0.25, linewidth=0,
                     label=f"estimado, k = {k}, mín. a máx. de las 5 semillas")
    eje.scatter(datos["t_fin_s"], datos["r_estimado"], s=7, color=COLOR_K,
                linewidths=0, zorder=3, label=f"estimado, k = {k}, cada semilla")
    exacto = datos[datos["sigma"] == SEMILLAS[0]]
    eje.plot(exacto["t_fin_s"], exacto["r_exacto"], color=COLOR_EXACTO, linewidth=1.4,
             marker="o" if T >= 60 else None, markersize=3, zorder=4, label="exacto")
    eje.set_title(f"T = {T} s ({len(exacto)} comparaciones)", loc="left")
    eje.yaxis.set_major_formatter(COMA_DECIMAL)
for eje in ejes[:, 0]:
    eje.set_ylabel(r"$r_q$")
for eje in ejes[1, :]:
    eje.set_xlabel("fin del intervalo q, segundos desde $t_0$")
ejes[0, 0].set_xlim(0, 900)
ejes[0, 0].set_xticks(range(0, 900, 150))     # sin 900, para que no choque con el 0 del panel derecho
manejadores, etiquetas = ejes[0, 0].get_legend_handles_labels()
fig.legend(manejadores, etiquetas, loc="upper center", ncol=3, frameon=False,
           bbox_to_anchor=(0.5, 1.0))
fig.tight_layout(rect=(0, 0, 1, 0.95))
guardar(fig, "actividad2_1_r_consecutivos")
