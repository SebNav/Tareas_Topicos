"""
 Actividad 2.1. Codigo para medir phi_B y el throughput de bin/cauchy con T = 60 s, k = 512 y
 sigma = 1 sobre la traza del dia 26.

 Mide la traza completa con B = 256, 4096 y 65536 y el intervalo 1 sin cache y con cada B. Cada
 medicion se repite 3 veces, en serie, guardando la info en
 resultados/actividad2_1/rendimiento_crudo.csv

 Se corre por terminal desde la carpeta Tarea 2, sin otros programas pesados corriendo.
"""

#%% rutas y variables
import os
import subprocess

import pandas as pd

TRAZA = "datos/base/201801261400.bin"
DIR_SALIDA = "resultados/actividad2_1"
DIR_CRUDOS = os.path.join(DIR_SALIDA, "crudos", "rendimiento")

T = 60
K = 512
SIGMA = 1
VALORES_B = [256, 4096, 65536]
REPETICIONES = 3

# Cada medicion corre fijada a un nucleo de rendimiento (CPU 4 del i9-12900). Sin fijarla, el
# sistema la puede poner en un nucleo de eficiencia, que es mas lento.
CPU_MEDICION = 4

os.makedirs(DIR_CRUDOS, exist_ok=True)


#%% mediciones
# Casos: (alcance, B, max_intervalos). B = None es sin cache.
casos = [("traza completa", B, 0) for B in VALORES_B]
casos += [("intervalo 1", B, 1) for B in [None] + VALORES_B]

# Las repeticiones van por fuera para que una deriva lenta de la maquina no afecte a un solo caso
filas = []
for rep in range(1, REPETICIONES + 1):
    for alcance, B, max_int in casos:
        nombre_B = "sin_cache" if B is None else f"B{B}"
        base = os.path.join(DIR_CRUDOS, f"{alcance.replace(' ', '')}_{nombre_B}_rep{rep}")
        comando = ["taskset", "-c", str(CPU_MEDICION), "bin/cauchy", TRAZA, "--T", str(T),
                   "--k", str(K), "--sigma", str(SIGMA)]
        comando += ["--sin-cache"] if B is None else ["--B", str(B)]
        if max_int:
            comando += ["--max-intervalos", str(max_int)]
        print(f"rep {rep}: {alcance}, {nombre_B}", flush=True)
        with open(base + ".csv", "w") as salida, open(base + ".log", "w") as log:
            subprocess.run(comando, stdout=salida, stderr=log, check=True)

        # lineas "clave : valor" del log de bin/cauchy
        c = {}
        with open(base + ".log") as f:
            for linea in f:
                if ":" in linea and not linea.startswith(" "):
                    clave, valor = linea.split(":", 1)
                    c[clave.strip()] = valor.strip()
        filas.append({"alcance": alcance, "B": "sin cache" if B is None else B,
                      "repeticion": rep,
                      "paquetes": int(c["paquetes"]),
                      "llamadas_actualizar": int(c["llamadas Actualizar"].split()[0]),
                      "phi_B": float(c["phi_B"]),
                      "tiempo_s": float(c["tiempo"].split()[0]),
                      "throughput_pps": float(c["throughput"].split()[0])})
        print(f"  phi_B {filas[-1]['phi_B']:.4f}, {filas[-1]['throughput_pps']:.0f} paquetes/s",
              flush=True)

pd.DataFrame(filas).to_csv(os.path.join(DIR_SALIDA, "rendimiento_crudo.csv"), index=False)
