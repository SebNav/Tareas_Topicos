"""
 Actividad 2.1. Codigo para correr bin/exacto y bin/cauchy sobre la traza del dia 26 con
 intervalos consecutivos.

 Corre la referencia exacta para T = 10, 30, 60 y 120 s y el sketch con k = 512 (que entrega
 tambien k = 128 y 32) con las semillas 1 a 5 y B = 4096, guardando la info en
 resultados/actividad2_1/crudos/ y el resumen de cada corrida en resultados/actividad2_1/corridas.csv

 Se corre por terminal desde la carpeta Tarea 2.
"""

#%% rutas y variables
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

TRAZA = "datos/base/201801261400.bin"
DIR_SALIDA = "resultados/actividad2_1"
DIR_CRUDOS = os.path.join(DIR_SALIDA, "crudos")

PERIODOS = [10, 30, 60, 120]      # T en segundos
SEMILLAS = [1, 2, 3, 4, 5]        # sigma
K = 512                            # las primeras 32 y 128 filas dan k = 32 y 128
B = 4096
PROCESOS = 8                       # corridas del sketch a la vez

os.makedirs(DIR_CRUDOS, exist_ok=True)


def correr(comando, base):
    """Corre un programa guardando stdout en base.csv y stderr en base.log."""
    with open(base + ".csv", "w") as salida, open(base + ".log", "w") as log:
        subprocess.run(comando, stdout=salida, stderr=log, check=True)
    print(f"listo {base}", flush=True)


#%% referencia exacta (unos 6 s por T, en serie)
for T in PERIODOS:
    base = os.path.join(DIR_CRUDOS, f"exacto_T{T}")
    correr(["bin/exacto", TRAZA, "--T", str(T), "--out-resumen", base + "_resumen.csv"], base)


#%% sketch (20 corridas de unos 3 min, en paralelo)
# Los tiempos de estas corridas no sirven como throughput (ver actividad2_1_rendimiento.py)
trabajos = [(T, s) for T in PERIODOS for s in SEMILLAS]
with ThreadPoolExecutor(max_workers=PROCESOS) as ejecutor:
    futuros = [ejecutor.submit(correr, ["bin/cauchy", TRAZA, "--T", str(T), "--k", str(K),
                                        "--sigma", str(s), "--B", str(B)],
                               os.path.join(DIR_CRUDOS, f"cauchy_T{T}_s{s}"))
               for T, s in trabajos]
for f in futuros:
    f.result()      # si alguna corrida fallo, aqui se detiene el script


#%% resumen de cada corrida del sketch, leido de su stderr
filas = []
for T, s in trabajos:
    # lineas "clave : valor" del log de bin/cauchy
    c = {}
    with open(os.path.join(DIR_CRUDOS, f"cauchy_T{T}_s{s}.log")) as f:
        for linea in f:
            if ":" in linea and not linea.startswith(" "):
                clave, valor = linea.split(":", 1)
                c[clave.strip()] = valor.strip()
    comparaciones = c["comparaciones"]                 # "13 (Q - 2 = 13)   OK"
    memoria = c["memoria"]                             # "sketches 2k doubles = 8192 B, cache = 32768 B, ..."
    filas.append({
        "T_s": T, "sigma": s, "k": K, "B": B,
        "D_s": float(c["D"].split()[0]),
        "Q": int(c["Q = ceil(D/T)"].split()[0]),
        "comparaciones": int(comparaciones.split()[0]),
        "Q_menos_2": int(comparaciones.split("Q - 2 =")[1].split(")")[0]),
        "comparaciones_ok": comparaciones.endswith("OK"),
        "paquetes": int(c["paquetes"]),
        "llamadas_actualizar": int(c["llamadas Actualizar"].split()[0]),
        "phi_B": float(c["phi_B"]),
        "mem_sketches_B": int(memoria.split("sketches 2k doubles =")[1].split("B")[0]),
        "mem_cache_B": int(memoria.split("cache =")[1].split("B")[0]),
    })
resumen = pd.DataFrame(filas)
resumen.to_csv(os.path.join(DIR_SALIDA, "corridas.csv"), index=False)
print(resumen[["T_s", "sigma", "D_s", "Q", "comparaciones", "comparaciones_ok", "phi_B"]])
