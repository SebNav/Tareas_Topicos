"""
 Actividad 2.2. Codigo para procesar los dias 25, 26 y 30 con el sketch de Cauchy y con la
 referencia exacta, que son los insumos de la comparacion entre dias.

 Corre bin/exacto para los pares 25-26 y 26-30 y para los intervalos consecutivos de cada dia, y
 bin/cauchy con T = 60 s, k = 512 y sigma = 1..5 en cada dia, guardando la info en
 resultados/exacto/ (comparar_*, top_*, resumen_*, consecutivos_*),
 resultados/actividad2_2/sketches/sketches_dia{D}_sigma{S}.csv, resultados/actividad2_2/consecutivos/
 y resultados/actividad2_2/logs/

 Se corre por terminal desde la carpeta Tarea 2.
"""

#%% rutas y variables
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor

DIR_DATOS = "datos/base"
DIR_EXACTO = "resultados/exacto"
DIR_SALIDA = "resultados/actividad2_2"
DIR_SKETCHES = os.path.join(DIR_SALIDA, "sketches")
DIR_CONSECUTIVOS = os.path.join(DIR_SALIDA, "consecutivos")
DIR_LOGS = os.path.join(DIR_SALIDA, "logs")

TRAZA = {25: "201801251400.bin", 26: "201801261400.bin", 30: "201801301400.bin"}
PARES = [(25, 26), (26, 30)]
SIGMAS = [1, 2, 3, 4, 5]
T = 60          # segundos
K = 512         # con k = 512 se obtienen tambien k = 32 y k = 128 (primeras filas)
B = 4096        # ranuras del cache
TOP = 20        # IPs de destino que mas aportan a L
PROCESOS = 4    # corridas del sketch a la vez

for carpeta in [DIR_EXACTO, DIR_SKETCHES, DIR_CONSECUTIVOS, DIR_LOGS]:
    os.makedirs(carpeta, exist_ok=True)


def ruta_traza(dia):
    return os.path.join(DIR_DATOS, TRAZA[dia])


def correr(comando, salida, log):
    """Corre un programa con stdout a 'salida' y stderr a 'log'."""
    with open(salida, "w") as fout, open(log, "w") as ferr:
        subprocess.run(comando, stdout=fout, stderr=ferr, check=True)
    print(f"listo {salida}", flush=True)


#%% referencia exacta entre dias: L por intervalo, trazas completas y top de IPs (en serie)
# Cada comparacion usa unos 2 GiB de RAM, por eso no se corren a la vez.
for a, b in PARES:
    par = f"{a}_{b}"
    correr(["bin/exacto", ruta_traza(a), "--comparar", ruta_traza(b), "--T", str(T),
            "--top", str(TOP), "--out-top", os.path.join(DIR_EXACTO, f"top_{par}.csv"),
            "--out-resumen", os.path.join(DIR_EXACTO, f"resumen_comparar_{par}_T{T}.csv")],
           os.path.join(DIR_EXACTO, f"comparar_{par}_T{T}.csv"),
           os.path.join(DIR_EXACTO, f"log_comparar_{par}_T{T}.txt"))


#%% referencia exacta de intervalos consecutivos de cada dia (r consecutivo)
for dia in TRAZA:
    correr(["bin/exacto", ruta_traza(dia), "--T", str(T),
            "--out-resumen", os.path.join(DIR_EXACTO, f"resumen_consecutivos_{dia}_T{T}.csv")],
           os.path.join(DIR_EXACTO, f"consecutivos_{dia}_T{T}.csv"),
           os.path.join(DIR_EXACTO, f"log_consecutivos_{dia}_T{T}.txt"))


#%% sketch de Cauchy de cada intervalo, por dia y semilla (en paralelo)
with ThreadPoolExecutor(max_workers=PROCESOS) as ejecutor:
    futuros = []
    for dia in TRAZA:
        for sigma in SIGMAS:
            nombre = f"dia{dia}_sigma{sigma}"
            comando = ["bin/cauchy", ruta_traza(dia), "--T", str(T), "--k", str(K),
                       "--sigma", str(sigma), "--B", str(B),
                       "--guardar-sketches", os.path.join(DIR_SKETCHES, f"sketches_{nombre}.csv")]
            futuros.append(ejecutor.submit(correr, comando,
                                           os.path.join(DIR_CONSECUTIVOS, f"cauchy_{nombre}.csv"),
                                           os.path.join(DIR_LOGS, f"cauchy_{nombre}.txt")))
for f in futuros:
    f.result()      # si alguna corrida fallo, aqui se detiene el script
