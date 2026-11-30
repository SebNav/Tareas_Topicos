# Tarea 2 2026: sketch de Cauchy para estimar cuánto cambia el tráfico de una red

Tópicos en Grandes Volúmenes de Datos. Sebastián Navarrete Caro.

El informe está en `Tarea2_Topicos_informe.pdf`.

El sketch de Cauchy de Indyk resume los paquetes por IP de destino de un intervalo en k números reales. Restando los sketches de dos intervalos y tomando la mediana del valor absoluto se estima el cambio total del tráfico, ‖a − b‖₁, sin guardar una tabla con todas las IPs. Se aplica a intervalos consecutivos de una misma traza (Actividad 2.1) y a la comparación entre días distintos (Actividad 2.2).

## Contenido de la carpeta

```
├── Tarea2_Topicos_informe.pdf
├── README.md
├── reproducir.sh             corre todo y genera todas las tablas y figuras
├── Makefile                  compila los programas en bin/
├── notas/cache_diseno.md     diseño del caché: pseudocódigo, invariante y argumento
└── codigos/
    ├── CauchySketch.h        pesos (Mezclar, Entrada), sketch (Inicializar, Actualizar,
    │                         EstimarDistancia), caché (Registrar, Vaciar) y GuardarSketch
    ├── LecturaTraza.h        lectura de la traza binaria (material de la Tarea 1)
    ├── Cauchy.cpp            bin/cauchy, Algoritmo 2 (intervalos consecutivos)
    ├── Exacto.cpp            bin/exacto, referencia exacta con tabla hash
    ├── PruebaPesos.cpp       valores de referencia del enunciado
    ├── PruebaSketch.cpp      mediana de |C| y una IP contra sketch vacío
    ├── PruebaCache.cpp       caché (B = 4096) contra Actualizar por paquete, T = 10 s
    ├── verificar_exacto.py   chequeo independiente de bin/exacto con numpy
    ├── actividad2_1_corridas.py      corridas de la Actividad 2.1
    ├── actividad2_1_rendimiento.py   φ_B y throughput
    ├── actividad2_1_analisis.py      tablas y figuras de la Actividad 2.1
    ├── actividad2_2_corridas.py      corridas de la Actividad 2.2
    ├── actividad2_2_barridos.py      caracterización del tráfico de cada día
    └── actividad2_2_analisis.py      tablas y figuras de la Actividad 2.2
```

No se incluyen las trazas. Las carpetas `datos/`, `bin/` y `resultados/` se crean al reproducir.

## Requisitos

Versiones con que se generaron los resultados:

| Herramienta | Versión |
|---|---|
| g++ con C++17 y make | 11.4.0 |
| Python | 3.13.9 |
| numpy | 2.3.5 |
| pandas | 2.3.3 |
| matplotlib | 3.10.6 |

Para convertir las trazas se usa `pcap2bin` de la Tarea 1, que está en `../Tarea1/codigo_entregado/pcap2bin.cpp` dentro de este mismo repositorio.

El modo de comparación entre días de `bin/exacto` usa unos 2 GiB de RAM y `actividad2_2_barridos.py` unos 5 GiB. Cada traza binaria ocupa unos 2,5 GB en disco.

## Trazas

Se usan tres trazas de 15 minutos del MAWI Working Group Traffic Archive, punto de captura samplepoint-F, todas de las 14:00. La clave es siempre la IP de destino.

| Archivo | Día | Uso |
|---|---|---|
| [201801251400.pcap.gz](https://mawi.wide.ad.jp/mawi/samplepoint-F/2018/201801251400.pcap.gz) | jueves 25 de enero de 2018 | Actividad 2.2 |
| [201801261400.pcap.gz](https://mawi.wide.ad.jp/mawi/samplepoint-F/2018/201801261400.pcap.gz) | viernes 26 de enero de 2018 | Actividades 1, 2.1 y 2.2 |
| [201801301400.pcap.gz](https://mawi.wide.ad.jp/mawi/samplepoint-F/2018/201801301400.pcap.gz) | martes 30 de enero de 2018 | Actividad 2.2, contraste |

Las trazas se dejan en `datos/crudo/` y `reproducir.sh` las convierte a `datos/base/AAAAMMDDHHMM.bin` si todavía no existen. Para descargarlas desde esta carpeta:

```bash
mkdir -p datos/crudo
for d in 201801251400 201801261400 201801301400; do
    curl -L -C - -o datos/crudo/$d.pcap.gz https://mawi.wide.ad.jp/mawi/samplepoint-F/2018/$d.pcap.gz
done
```

## Semillas y parámetros

Las semillas σ de la matriz de pesos son 1, 2, 3, 4 y 5 en todos los experimentos. La Actividad 1 usa además σ = 42 para los valores de referencia del enunciado y σ = 7 en el ejemplo de linealidad. Los parámetros por defecto son k = 512 filas (de las que salen también k = 128 y k = 32 tomando las primeras filas) y un caché de B = 4096 pares.

| Experimento | T | k | σ | B |
|---|---|---|---|---|
| Verificación del caché | 10 s | 32, 128, 512 | 1 | 1, 256, 4096, 65536 |
| Intervalos consecutivos, día 26 | 10, 30, 60, 120 s | 32, 128, 512 | 1 a 5 | 4096 |
| φ_B y throughput | 60 s | 512 | 1 | 256, 4096, 65536 y sin caché |
| Comparación entre días | 60 s | 32, 128, 512 | 1 a 5 | 4096 |

## Cómo reproducir

Desde esta carpeta, con las trazas en `datos/crudo/` o ya convertidas en `datos/base/`:

```bash
./reproducir.sh
```

El script compila, verifica, corre los experimentos y genera tablas y figuras sin intervención manual. Cada paso está comentado dentro del archivo. En una máquina de 24 núcleos tarda unos 90 minutos más la conversión de las trazas. La medición de throughput se hace en serie, fijada a un núcleo, y conviene correrla sin otros programas pesados en la máquina. Es el paso más largo (unos 40 minutos).

Cada script es secuencial, en bloques `#%%`, y se puede correr por separado desde esta carpeta en el orden de `reproducir.sh`. Cada corrida sobrescribe sus resultados anteriores.

## Programas

`bin/cauchy` implementa el Algoritmo 2 del enunciado: divide la traza en intervalos disjuntos de largo T, mantiene el sketch del intervalo actual (detrás del caché) y el del anterior, y emite la estimación de cada comparación.

```bash
./bin/cauchy datos/base/201801261400.bin --T 60 --k 512 --sigma 1 --B 4096
```

Opciones adicionales: `--sin-cache` llama a Actualizar por cada paquete, `--max-intervalos n` se detiene tras cerrar el intervalo n, `--guardar-sketches ARCHIVO.csv` guarda el sketch de cada intervalo como una fila de un CSV (columnas `k,sigma,T_us,t0_us,q,N,cerrado,y1..yk`) y `--k-reportar 32,128,512` elige qué prefijos de filas se reportan. Por stdout entrega un CSV `q,N_q,N_prev,L32,L128,L512,r32,r128,r512`. Por stderr entrega t0, D, Q, el número de comparaciones (Q − 2), φ_B, el throughput y la memoria.

`bin/exacto` calcula N_q y L_q exactos con una tabla hash IP → cuenta por intervalo y sirve de referencia.

```bash
./bin/exacto datos/base/201801261400.bin --T 60
./bin/exacto datos/base/201801251400.bin --comparar datos/base/201801261400.bin --T 60 \
    --top 20 --out-top top.csv --out-resumen resumen.csv
```

El primer modo entrega `q,N_q,N_prev,L,r` para intervalos consecutivos. El segundo compara dos días intervalo a intervalo y en total, y lista las IPs de destino que más aportan al cambio con su protocolo, puertos y orígenes.

## Dónde quedan los resultados

| Resultado | Script | Archivo |
|---|---|---|
| Verificación de pesos, sketch y caché | `reproducir.sh` paso 3 | `resultados/actividad1/prueba_*.txt` |
| Chequeo de la referencia exacta | `verificar_exacto.py` | `resultados/exacto/verificacion_python.csv` |
| Error contra k y T, memoria | `actividad2_1_analisis.py` | `resultados/actividad2_1/tabla_resumen.csv` |
| D y comparaciones por T | `actividad2_1_analisis.py` | `resultados/actividad2_1/tabla_intervalos.csv` |
| φ_B y throughput | `actividad2_1_analisis.py` | `resultados/actividad2_1/tabla_rendimiento.csv` |
| r_q exacto y estimado por T | `actividad2_1_analisis.py` | `resultados/figuras/actividad2_1_r_consecutivos.png` |
| Error entre días por intervalo | `actividad2_2_analisis.py` | `resultados/actividad2_2/tabla_error_por_k.csv` |
| Trazas completas por linealidad | `actividad2_2_analisis.py` | `resultados/actividad2_2/tabla_trazas_completas.csv` |
| r entre días y consecutivo, L contra \|ΔN\| | `actividad2_2_analisis.py` | `resultados/actividad2_2/tabla_r_y_dN.csv`, `tabla_pregunta4.csv` |
| Semillas distintas | `actividad2_2_analisis.py` | `resultados/actividad2_2/tabla_semillas_distintas.csv` |
| IPs que más aportan y caracterización del día 30 | `actividad2_2_analisis.py`, `actividad2_2_barridos.py` | `resultados/actividad2_2/tabla_top10_*.csv`, `tabla_barrido_dns.csv`, `tabla_r_sin_dns.csv` |
| Figuras entre días | `actividad2_2_analisis.py` | `resultados/figuras/actividad2_2_*.png` |
