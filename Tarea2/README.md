# Tarea 2 2026: sketch de Cauchy para estimar cuánto cambia el tráfico de una red

Tópicos en Grandes Volúmenes de Datos. Sebastián Navarrete Caro.

El informe está en `Tarea2_Topicos_informe.pdf`.
La presentación está en `Tarea2_Topicos_presentacion.pdf`.

## Contenido de la carpeta

```
├── Tarea2_Topicos_informe.pdf
├── reproducir.sh             corre todo y genera todas las tablas y figuras
├── Makefile                  compila los programas en bin/
├── notas/cache_diseno.md     diseño del caché: pseudocódigo, invariante y argumento
└── codigos/
    ├── CauchySketch.h        pesos, sketch y caché
    ├── LecturaTraza.h        lectura de la traza binaria
    ├── Cauchy.cpp            bin/cauchy: sketch en intervalos consecutivos (Algoritmo 2)
    ├── Exacto.cpp            bin/exacto: referencia exacta con tabla hash
    ├── Prueba*.cpp           verificación de pesos, sketch y caché (Actividad 1)
    ├── verificar_exacto.py   chequeo de bin/exacto con numpy
    ├── actividad2_1_*.py     corridas, rendimiento y análisis de la Actividad 2.1
    └── actividad2_2_*.py     corridas, barridos y análisis de la Actividad 2.2
```

No se incluyen las trazas. Las carpetas `datos/`, `bin/` y `resultados/` se crean al reproducir.

## Trazas y semillas

- MAWI Working Group Traffic Archive, samplepoint-F, 14:00 (15 minutos). Clave: IP de destino.
  - https://mawi.wide.ad.jp/mawi/samplepoint-F/2018/201801251400.pcap.gz (día 25, Actividad 2.2)
  - https://mawi.wide.ad.jp/mawi/samplepoint-F/2018/201801261400.pcap.gz (día 26, Actividades 1, 2.1 y 2.2)
  - https://mawi.wide.ad.jp/mawi/samplepoint-F/2018/201801301400.pcap.gz (día 30, Actividad 2.2)
- Semillas σ = 1, 2, 3, 4 y 5 en todos los experimentos. σ = 42 solo en la comparación con los valores de referencia del enunciado.
- k = 512 (k = 32 y 128 son sus primeras filas), B = 4096, T = 10, 30, 60 y 120 s en la Actividad 2.1 y T = 60 s en la 2.2.

## Requisitos

- g++ 11.4 con C++17 y make
- Python 3.13 con numpy 2.3, pandas 2.3 y matplotlib 3.10
- `pcap2bin` de la Tarea 1 (`../Tarea1/codigo_entregado/pcap2bin.cpp`), que `reproducir.sh` compila solo

## Cómo reproducir

Todos los comandos se ejecutan desde la carpeta Tarea2.

**1. Descargar las trazas** en `datos/crudo/`.

```bash
mkdir -p datos/crudo
for d in 201801251400 201801261400 201801301400; do
    curl -L -C - -o datos/crudo/$d.pcap.gz https://mawi.wide.ad.jp/mawi/samplepoint-F/2018/$d.pcap.gz
done
```

**2. Correr todo.** Compila, convierte las trazas a `datos/base/`, corre las verificaciones y los experimentos, y genera tablas y figuras.

```bash
./reproducir.sh
```

Tarda unos 90 minutos en una máquina de 24 núcleos, más la conversión de las trazas. El paso más largo es la medición de throughput (unos 40 min).

## De dónde sale cada tabla y figura del informe

| Informe | Script | Archivo generado |
|---|---|---|
| Tabla 1 (verificación) | `reproducir.sh`, paso 3 | `resultados/actividad1/prueba_*.txt` |
| Tabla 2 (error y memoria) | `actividad2_1_analisis.py` | `resultados/actividad2_1/tabla_resumen.csv` |
| Tabla 3 (φ_B y throughput) | `actividad2_1_analisis.py` | `resultados/actividad2_1/tabla_rendimiento.csv` |
| Figura 1 (r_q por T) | `actividad2_1_analisis.py` | `resultados/figuras/actividad2_1_r_consecutivos.png` |
| Tabla 4 (trazas completas) | `actividad2_2_analisis.py` | `resultados/actividad2_2/tabla_trazas_completas.csv` |
| Tabla 5 (perfil de cada día) | `actividad2_2_analisis.py`, `actividad2_2_barridos.py` | `resultados/actividad2_2/tabla_perfil_dias.csv`, `tabla_barridos_por_dia.csv` |
| Figura 2, Anexo (L entre días) | `actividad2_2_analisis.py` | `resultados/figuras/actividad2_2_L_entre_dias.png` |
| Figura 3, Anexo (semillas distintas) | `actividad2_2_analisis.py` | `resultados/figuras/actividad2_2_semillas_distintas.png` |
| Tabla 6, Anexo (r y \|ΔN\|) | `actividad2_2_analisis.py` | `resultados/actividad2_2/tabla_r_y_dN.csv` |
| Tabla 7, Anexo (top 10 IPs) | `actividad2_2_analisis.py` | `resultados/actividad2_2/tabla_top10_*.csv` |
| Barrido DNS del día 30 | `actividad2_2_barridos.py` | `resultados/actividad2_2/tabla_barrido_dns.csv` |

## Uso directo de los programas

```bash
./bin/cauchy datos/base/201801261400.bin --T 60 --k 512 --sigma 1 --B 4096
./bin/exacto datos/base/201801261400.bin --T 60
./bin/exacto datos/base/201801251400.bin --comparar datos/base/201801261400.bin --T 60
```

`bin/cauchy` imprime por stdout un CSV `q,N_q,N_prev,L32,L128,L512,r32,r128,r512` y por stderr D, Q, φ_B, throughput y memoria. `bin/exacto` entrega `q,N_q,N_prev,L,r` exactos; con `--comparar` compara dos días intervalo a intervalo.
