"""
 Actividad 2.2. Codigo para caracterizar los barridos (un paquete a cada uno de millones de
 destinos) de los dias 25, 26 y 30 y explicar el cambio del dia 30.

 Lee las trazas con numpy y calcula los origenes que dominan los destinos de un solo paquete,
 el r consecutivo exacto con y sin el barrido DNS, el perfil de ese barrido, los principales
 origenes UDP/53 de cada dia y las IPs de destino en comun entre dias, guardando la info en
 resultados/actividad2_2/ (tabla_destinos_por_dia.csv, tabla_barridos_por_dia.csv,
 tabla_r_sin_dns.csv, tabla_barrido_dns.csv, tabla_udp53_por_dia.csv y tabla_ips_en_comun.csv)

 Se corre por terminal desde la carpeta Tarea 2.
"""

#%% rutas y variables
import os

import numpy as np
import pandas as pd

DIR_DATOS = "datos/base"
DIR_EXACTO = "resultados/exacto"
DIR_SALIDA = "resultados/actividad2_2"
TRAZA = {25: "201801251400.bin", 26: "201801261400.bin", 30: "201801301400.bin"}
T_US = 60 * 10**6
FRAC_COLA_BARRIDO = 0.05    # un origen es barrido si envia al menos 5 % de la cola

# Registro de 24 B empaquetado (LecturaTraza.h): un dtype estructurado no agrega relleno
REGISTRO = np.dtype([("ts_us", "<u8"), ("src", "<u4"), ("dst", "<u4"),
                     ("sport", "<u2"), ("dport", "<u2"), ("len", "<u2"),
                     ("proto", "u1"), ("flags", "u1")])
assert REGISTRO.itemsize == 24
UDP = 17

pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 30)


def ip_a_entero(texto):
    a, b, c, d = (int(x) for x in texto.split("."))
    return (a << 24) | (b << 16) | (c << 8) | d


def entero_a_ip(v):
    v = int(v)
    return f"{v >> 24}.{(v >> 16) & 255}.{(v >> 8) & 255}.{v & 255}"


def cuentas_union(dst_a, dst_b):
    """IPs de destino de la union de dos grupos de paquetes y la cuenta de cada una en a y en b.
    ||x_a - x_b||_1 es la suma de |xa - xb|."""
    ua, ca = np.unique(dst_a, return_counts=True)
    ub, cb = np.unique(dst_b, return_counts=True)
    u = np.union1d(ua, ub)
    xa = np.zeros(len(u), dtype=np.int64)
    xb = np.zeros(len(u), dtype=np.int64)
    xa[np.searchsorted(u, ua)] = ca
    xb[np.searchsorted(u, ub)] = cb
    return u, xa, xb



#%% origenes de barrido de cada dia
# La cola son los destinos que reciben un solo paquete en todo el dia. Un barrido manda un
# paquete a cada uno de millones de destinos, asi que domina la cola: se marcan los origenes
# que envian al menos 5 % de ella, con el protocolo, puerto y largo de esos paquetes.
NOMBRE_PROTO = {1: "ICMP", 6: "TCP", 17: "UDP"}
filas_barrido, filas_destinos = [], []
destinos_dia = {}       # IPs de destino distintas de cada dia y sus cuentas
for dia, archivo in TRAZA.items():
    rec = np.memmap(os.path.join(DIR_DATOS, archivo), dtype=REGISTRO, mode="r")
    dst = np.asarray(rec["dst"])
    destinos, inversa, cuentas = np.unique(dst, return_inverse=True, return_counts=True)
    destinos_dia[dia] = (destinos, cuentas)
    en_cola = cuentas[inversa] == 1
    n_cola = int((cuentas == 1).sum())
    filas_destinos.append({"dia": dia, "paquetes": len(dst), "IPs_destino": len(destinos),
                           "destinos_1_paquete": n_cola})
    cola = rec[en_cola]
    origenes, por_origen = np.unique(cola["src"], return_counts=True)
    for s in origenes[por_origen >= FRAC_COLA_BARRIDO * n_cola]:
        sel = cola[cola["src"] == s]
        proto = int(np.bincount(sel["proto"]).argmax())
        filas_barrido.append({"dia": dia, "src": entero_a_ip(s),
                              "proto": NOMBRE_PROTO.get(proto, str(proto)),
                              "dport": int(np.bincount(sel["dport"]).argmax()),
                              "len_medio": round(float(sel["len"].mean()), 1),
                              "paquetes": len(sel)})
    del rec, dst, inversa, en_cola, cola
pd.DataFrame(filas_destinos).to_csv(os.path.join(DIR_SALIDA, "tabla_destinos_por_dia.csv"), index=False)
barridos = pd.DataFrame(filas_barrido)
print("origenes de barrido (>= 5 % de los destinos de un solo paquete):")
print(barridos.to_string(index=False))


#%% por dia: barridos, r consecutivo con y sin el barrido DNS y origenes UDP/53
filas_origen, filas_r, filas_udp53 = [], [], []
exacto_consec = {d: pd.read_csv(os.path.join(DIR_EXACTO, f"consecutivos_{d}_T60.csv")) for d in TRAZA}
dns = None

for dia, archivo in TRAZA.items():
    rec = np.memmap(os.path.join(DIR_DATOS, archivo), dtype=REGISTRO, mode="r")
    ts = np.asarray(rec["ts_us"])
    src = np.asarray(rec["src"])
    dst = np.asarray(rec["dst"])
    print(f"\ndia {dia}: {len(ts)} paquetes")

    # Intervalo q = ceil((t - t0) / T), y el primer paquete (t = t0) va al intervalo 1
    t0 = ts[0]
    q = (ts - t0 + T_US - 1) // T_US
    q[q == 0] = 1
    Q = int(q[-1])
    # la traza viene ordenada por tiempo, asi que cada intervalo es un tramo contiguo
    inicio = np.searchsorted(q, np.arange(1, Q + 1), side="left")
    fin = np.searchsorted(q, np.arange(1, Q + 1), side="right")

    del_dia = barridos[barridos.dia == dia]
    origenes = {s: ip_a_entero(s) for s in del_dia.src}
    # el barrido DNS (UDP al puerto 53) solo aparece el dia 30; los otros dias no quita nada
    dns_del_dia = [ip_a_entero(s) for s in del_dia[(del_dia.proto == "UDP") & (del_dia.dport == 53)].src]
    es_dns = np.isin(src, dns_del_dia)

    # Cada origen de barrido: total del dia
    for s, v in origenes.items():
        info = del_dia[del_dia.src == s].iloc[0]
        sel = src == v
        filas_origen.append({"dia": dia, "origen": s, "proto": info.proto, "dport": int(info.dport),
                             "len_medio": info.len_medio, "paquetes": int(sel.sum()),
                             "destinos_distintos": len(np.unique(dst[sel])),
                             "frac_paquetes_dia_%": round(100 * sel.sum() / len(ts), 2)})

    # r consecutivo de los intervalos cerrados (q = 2 .. Q-1), con y sin el barrido DNS
    for j in range(1, Q - 1):
        act, ant = slice(inicio[j], fin[j]), slice(inicio[j - 1], fin[j - 1])
        fila = {"dia": dia, "q": j + 1, "N_q": int(fin[j] - inicio[j])}
        for nombre, quitar in [("todo", None), ("sin_dns", es_dns)]:
            if quitar is None:
                a, b = dst[act], dst[ant]
            else:
                a, b = dst[act][~quitar[act]], dst[ant][~quitar[ant]]
            _, xa, xb = cuentas_union(a, b)
            L = int(np.abs(xa - xb).sum())
            fila[f"L_{nombre}"] = L
            fila[f"r_{nombre}"] = L / (len(a) + len(b))
        filas_r.append(fila)
    ex = exacto_consec[dia]
    calc = [f["L_todo"] for f in filas_r if f["dia"] == dia]
    assert calc == list(ex.L), f"L consecutivo de numpy distinto de bin/exacto en el dia {dia}"
    print(f"L consecutivo con numpy = bin/exacto en los {len(calc)} intervalos del dia {dia}")

    # Origenes UDP con puerto de destino 53 con mas destinos distintos (consultas DNS)
    udp53 = (rec["proto"] == UDP) & (rec["dport"] == 53)
    s53, d53 = src[udp53], dst[udp53]
    pares = np.unique((s53.astype(np.uint64) << 32) | d53)        # pares (origen, destino)
    origen_par, destinos = np.unique(pares >> 32, return_counts=True)
    for o in np.argsort(destinos)[::-1][:3]:
        filas_udp53.append({"dia": dia, "paquetes_udp53_dia": int(udp53.sum()),
                            "origen": entero_a_ip(origen_par[o]), "destinos_distintos": int(destinos[o]),
                            "paquetes": int((s53 == origen_par[o]).sum())})

    # Perfil del barrido DNS (solo el dia 30)
    for v in dns_del_dia:
        sel = src == v
        proto, dport = np.asarray(rec["proto"][sel]), np.asarray(rec["dport"][sel])
        dns = {"origen": entero_a_ip(v), "paquetes": int(sel.sum()),
               "destinos_distintos": len(np.unique(dst[sel])),
               "frac_UDP_dport53": round(float(((proto == UDP) & (dport == 53)).mean()), 4),
               "frac_paquetes_del_dia_%": round(100 * sel.sum() / len(ts), 2)}
    del rec, ts, src, dst, q


#%% tablas
por_origen = pd.DataFrame(filas_origen)
por_origen.to_csv(os.path.join(DIR_SALIDA, "tabla_barridos_por_dia.csv"), index=False)
print("\n== origenes de barrido: paquetes y destinos distintos en el dia ==")
print(por_origen.to_string(index=False))

r_por_q = pd.DataFrame(filas_r)
resumen_r = r_por_q.groupby("dia")[["r_todo", "r_sin_dns"]].mean().round(4).reset_index()
resumen_r.to_csv(os.path.join(DIR_SALIDA, "tabla_r_sin_dns.csv"), index=False)
print("\n== r consecutivo medio, con todo el trafico y sin el barrido DNS ==")
print(resumen_r.to_string(index=False))

udp53 = pd.DataFrame(filas_udp53)
udp53.to_csv(os.path.join(DIR_SALIDA, "tabla_udp53_por_dia.csv"), index=False)
print("\n== origenes UDP/53 con mas destinos distintos, por dia ==")
print(udp53.to_string(index=False))

if dns is not None:
    tabla_dns = pd.DataFrame([dns]).T.reset_index()
    tabla_dns.columns = ["campo", "valor"]
    tabla_dns.to_csv(os.path.join(DIR_SALIDA, "tabla_barrido_dns.csv"), index=False)
    print("\n== barrido DNS del dia 30 ==")
    print(tabla_dns.to_string(index=False))


#%% IPs de destino en comun entre dias (efecto de la anonimizacion por traza)
filas = []
for a, b in [(25, 26), (26, 30)]:
    (ua, ca), (ub, cb) = destinos_dia[a], destinos_dia[b]
    _, ia, ib = np.intersect1d(ua, ub, assume_unique=True, return_indices=True)
    fila = {"par": f"{a}-{b}", "IPs_A": len(ua), "IPs_B": len(ub), "IPs_en_ambas": len(ia),
            "frac_1_paquete_en_ambos_%": round(100 * float(((ca[ia] == 1) & (cb[ib] == 1)).mean()), 1)}
    filas.append(fila)
comunes = pd.DataFrame(filas)
comunes.to_csv(os.path.join(DIR_SALIDA, "tabla_ips_en_comun.csv"), index=False)
print("\n== IPs de destino en comun entre dias ==")
print(comunes.to_string(index=False))
