"""
 Actividad 1. Codigo para verificar la referencia exacta (bin/exacto) con un calculo
 independiente en numpy, sin tablas hash.

 Recalcula N_q y L_q de los primeros intervalos con T = 10 s del dia 26, D y Q para cada T,
 el intervalo 1 con T = 60 s entre los dias 25 y 26, y el cambio entre esas trazas completas
 con sus 5 IPs de destino que mas aportan. Guarda la comparacion en
 resultados/exacto/verificacion_python.csv

 Se corre por terminal desde la carpeta Tarea 2, despues de actividad2_1_corridas.py y
 actividad2_2_corridas.py.
"""

#%% rutas y variables
import os
import numpy as np
import pandas as pd

DIR_DATOS = "datos/base"
DIR_EXACTO = "resultados/exacto"
DIR_CRUDOS_21 = "resultados/actividad2_1/crudos"    # consecutivos exactos del dia 26 por T
TRAZA = {25: "201801251400.bin", 26: "201801261400.bin", 30: "201801301400.bin"}
PERIODOS = [10, 30, 60, 120]
US = 1_000_000

# Registro de 24 B empaquetado: un dtype estructurado de numpy no agrega relleno
REGISTRO = np.dtype([("ts_us", "<u8"), ("src", "<u4"), ("dst", "<u4"),
                     ("sport", "<u2"), ("dport", "<u2"), ("len", "<u2"),
                     ("proto", "u1"), ("flags", "u1")])
assert REGISTRO.itemsize == 24

filas = []


def comparar(caso, python, cpp):
    filas.append({"caso": caso, "python": python, "cpp": cpp, "coincide": python == cpp})
    print(f"{caso:45s} python {python!s:>12s}  cpp {cpp!s:>12s}  {'OK' if python == cpp else 'DISTINTO'}")


def ruta(dia):
    return os.path.join(DIR_DATOS, TRAZA[dia])


def leer_resumen(archivo, carpeta=DIR_EXACTO):
    r = pd.read_csv(os.path.join(carpeta, archivo))
    return dict(zip(r["campo"], r["valor"]))


def cuentas(dst):
    """IPs distintas ordenadas y sus cuentas."""
    return np.unique(dst, return_counts=True)


def distancia_l1(ua, ca, ub, cb):
    """||a - b||_1 con enteros: se alinean ambos vectores sobre la union de IPs."""
    todas = np.union1d(ua, ub)
    a = np.zeros(len(todas), np.int64)
    b = np.zeros(len(todas), np.int64)
    a[np.searchsorted(todas, ua)] = ca
    b[np.searchsorted(todas, ub)] = cb
    return int(np.abs(a - b).sum()), todas, a, b


def limites(ts, T_us, q_max):
    """Indice del primer paquete de cada intervalo 1..q_max y del siguiente.
    El intervalo q cubre (t0 + (q-1)T, t0 + qT] y el primer paquete va al intervalo 1."""
    t0 = int(ts[0])
    fines = np.searchsorted(ts, [t0 + q * T_us for q in range(1, q_max + 1)], side="right")
    return np.concatenate([[0], fines])


#%% 1. intervalos 2 y 3 con T = 10 s, dia 26 (se leen los primeros 5 M registros)
reg = np.fromfile(ruta(26), dtype=REGISTRO, count=5_000_000)
ts = reg["ts_us"]
assert np.all(np.diff(ts.astype(np.int64)) >= 0), "la traza no esta ordenada por tiempo"
lim = limites(ts, 10 * US, 3)
assert lim[-1] < len(ts), "los 5 M registros no alcanzan para 3 intervalos"
intervalo = [None] + [reg["dst"][lim[q - 1]:lim[q]] for q in range(1, 4)]

csv10 = pd.read_csv(os.path.join(DIR_CRUDOS_21, "exacto_T10.csv")).set_index("q")
for q in (2, 3):
    ua, ca = cuentas(intervalo[q])
    ub, cb = cuentas(intervalo[q - 1])
    L, _, _, _ = distancia_l1(ua, ca, ub, cb)
    comparar(f"dia 26 T=10 q={q} N_q", len(intervalo[q]), int(csv10.loc[q, "N_q"]))
    comparar(f"dia 26 T=10 q={q} N_prev", len(intervalo[q - 1]), int(csv10.loc[q, "N_prev"]))
    comparar(f"dia 26 T=10 q={q} L", L, int(csv10.loc[q, "L"]))

#%% 2. D, Q y numero de comparaciones para cada T, dia 26
n = os.path.getsize(ruta(26)) // REGISTRO.itemsize
t0 = int(np.fromfile(ruta(26), dtype=REGISTRO, count=1)["ts_us"][0])
t_ultimo = int(np.fromfile(ruta(26), dtype=REGISTRO, count=1, offset=(n - 1) * 24)["ts_us"][0])
D = t_ultimo - t0
for T in PERIODOS:
    res = leer_resumen(f"exacto_T{T}_resumen.csv", DIR_CRUDOS_21)
    Q = -(-D // (T * US))                      # techo de D/T en enteros
    filas_csv = len(pd.read_csv(os.path.join(DIR_CRUDOS_21, f"exacto_T{T}.csv")))
    comparar(f"dia 26 T={T} D (us)", D, int(round(float(res["D_s"]) * US)))
    comparar(f"dia 26 T={T} Q", int(Q), int(res["Q"]))
    comparar(f"dia 26 T={T} comparaciones = Q - 2", int(Q - 2), filas_csv)

#%% 3. dias 25 y 26: intervalo 1 con T = 60 s y trazas completas
dst = {}
for dia in (25, 26):
    reg = np.fromfile(ruta(dia), dtype=REGISTRO)
    lim = limites(reg["ts_us"], 60 * US, 1)
    dst[dia] = (reg["dst"][:lim[1]].copy(), reg["dst"].copy())
    del reg

csv_dias = pd.read_csv(os.path.join(DIR_EXACTO, "comparar_25_26_T60.csv")).set_index("q")
ua, ca = cuentas(dst[25][0])
ub, cb = cuentas(dst[26][0])
L, _, _, _ = distancia_l1(ua, ca, ub, cb)
comparar("25 vs 26 T=60 q=1 N_A", len(dst[25][0]), int(csv_dias.loc[1, "N_A"]))
comparar("25 vs 26 T=60 q=1 N_B", len(dst[26][0]), int(csv_dias.loc[1, "N_B"]))
comparar("25 vs 26 T=60 q=1 L", L, int(csv_dias.loc[1, "L"]))

res = leer_resumen("resumen_comparar_25_26_T60.csv")
ua, ca = cuentas(dst[25][1])
ub, cb = cuentas(dst[26][1])
L, todas, a, b = distancia_l1(ua, ca, ub, cb)
comparar("25 vs 26 completas L", L, int(res["L_completas"]))
comparar("25 vs 26 IPs distintas dia 25", len(ua), int(res["ips_A"]))
comparar("25 vs 26 IPs distintas dia 26", len(ub), int(res["ips_B"]))
comparar("25 vs 26 IPs en ambos dias", int(np.sum((a > 0) & (b > 0))), int(res["ips_en_ambas"]))

top = pd.read_csv(os.path.join(DIR_EXACTO, "top_25_26.csv")).drop_duplicates("rango")
aporte = np.abs(a - b)
orden = np.argsort(-aporte, kind="stable")[:5]
for k, j in enumerate(orden, start=1):
    ip = int(todas[j])
    texto = f"{ip >> 24}.{(ip >> 16) & 255}.{(ip >> 8) & 255}.{ip & 255}"
    fila = top[top["rango"] == k].iloc[0]
    comparar(f"25 vs 26 top {k} IP", texto, fila["ip"])
    comparar(f"25 vs 26 top {k} aporte |a-b|", int(aporte[j]), int(fila["aporte"]))

#%% guardar
tabla = pd.DataFrame(filas)
tabla.to_csv(os.path.join(DIR_EXACTO, "verificacion_python.csv"), index=False)
print(f"\n{tabla['coincide'].sum()} de {len(tabla)} valores coinciden")
