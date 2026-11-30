#!/usr/bin/env bash
#
#  Tarea 2 2026: sketch de Cauchy. Corre todos los experimentos y genera todas
#  las tablas y figuras del informe, sin intervencion manual.
#
#  Se corre desde la carpeta Tarea2 del repositorio:
#      ./reproducir.sh
#
#  Requiere las trazas en datos/base/ en formato binario (ver README.md). Si en
#  datos/base/ no estan los .bin pero si estan los .pcap.gz en datos/crudo/, los
#  convierte con pcap2bin de la Tarea 1 (../Tarea1/codigo_entregado/pcap2bin.cpp).
#
#  Tiempo aproximado en una maquina de 24 nucleos: unos 90 minutos. La parte mas
#  larga es la medicion de throughput (unos 40 min), que corre en serie para no
#  mezclar mediciones.

set -euo pipefail

cd "$(dirname "$0")"

DIAS="201801251400 201801261400 201801301400"
PYTHON=${PYTHON:-python3}

paso() {
    echo
    echo "=================================================================="
    echo " $1"
    echo "=================================================================="
}


# 1. Compilacion de bin/cauchy, bin/exacto y las pruebas de la Actividad 1
paso "1. Compilacion"
make


# 2. Trazas. Si falta algun .bin se intenta convertir desde datos/crudo/
paso "2. Trazas"
mkdir -p datos/base
for dia in $DIAS; do
    bin="datos/base/$dia.bin"
    gz="datos/crudo/$dia.pcap.gz"
    if [ -f "$bin" ]; then
        echo "$bin ya existe"
        continue
    fi
    if [ ! -f "$gz" ]; then
        echo "falta $bin y tambien $gz. Ver README.md, seccion Trazas." >&2
        exit 1
    fi
    if [ ! -x bin/pcap2bin ]; then
        g++ -O2 -std=c++17 -o bin/pcap2bin ../Tarea1/codigo_entregado/pcap2bin.cpp
    fi
    echo "convirtiendo $gz (unos 3 min)"
    zcat "$gz" | ./bin/pcap2bin > "$bin" 2> "datos/base/$dia.log"
done


# 3. Actividad 1: verificacion de los pesos, del sketch y del cache
#    (mediana de |C|, determinismo, una IP contra un sketch vacio, linealidad,
#    cache contra Actualizar por paquete con T = 10 s)
paso "3. Actividad 1: verificaciones"
mkdir -p resultados/actividad1
./bin/prueba_pesos  | tee resultados/actividad1/prueba_pesos.txt
./bin/prueba_sketch | tee resultados/actividad1/prueba_sketch.txt
./bin/prueba_cache datos/base/201801261400.bin 2>&1 | tee resultados/actividad1/prueba_cache.txt


# 4. Actividad 2.1: intervalos consecutivos del dia 26 (T, k, semillas)
#    Corridas de bin/exacto y bin/cauchy (unos 15 min), luego la medicion de
#    phi_B y throughput en serie (unos 40 min), luego tablas y figuras.
paso "4. Actividad 2.1: corridas"
$PYTHON codigos/actividad2_1_corridas.py

paso "4. Actividad 2.1: phi_B y throughput"
$PYTHON codigos/actividad2_1_rendimiento.py

paso "4. Actividad 2.1: tablas y figuras"
$PYTHON codigos/actividad2_1_analisis.py


# 5. Actividad 2.2: comparacion entre dias (25 vs 26 y 26 vs 30)
#    Corridas con sketches guardados por intervalo (unos 20 min), caracterizacion
#    de los barridos con numpy (unos 2 min, 5 GiB de RAM), luego tablas y figuras.
paso "5. Actividad 2.2: corridas"
$PYTHON codigos/actividad2_2_corridas.py

paso "5. Actividad 2.2: barridos"
$PYTHON codigos/actividad2_2_barridos.py

paso "5. Actividad 2.2: tablas y figuras"
$PYTHON codigos/actividad2_2_analisis.py


# 6. Chequeo independiente de la referencia exacta con numpy (sin tablas hash)
paso "6. Verificacion de bin/exacto con numpy"
$PYTHON codigos/verificar_exacto.py


paso "Listo. Tablas en resultados/, figuras en resultados/figuras/"
