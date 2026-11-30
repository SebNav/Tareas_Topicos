//  Tarea 2 2026: cambio de trafico entre intervalos consecutivos (Algoritmo 2).
//
//  Divide la traza en intervalos de largo T y, para cada intervalo cerrado
//  q >= 2, estima L_q = ||x_q - x_(q-1)||_1 y r_q = L_q / (N_q + N_(q-1)).
//  En memoria hay solo dos sketches (actual y anterior) y un cache de B pares.
//
//  Uso:
//      ./bin/cauchy traza.bin [--T 60] [--k 512] [--sigma 1] [--B 4096]
//                   [--sin-cache] [--max-intervalos n]
//                   [--guardar-sketches ARCHIVO.csv] [--k-reportar 32,128,512]
//
//  Salida por stdout (CSV), una fila por comparacion: q,N_q,N_prev,L32,...,r512.
//  Por stderr, un resumen: t0, D, Q, comparaciones, phi_B, throughput y memoria.

#include <chrono>
#include <cinttypes>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <filesystem>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

#include "CauchySketch.h"
#include "LecturaTraza.h"


// ==========================================================================
// Funciones auxiliares
// ==========================================================================

static void uso(const char *prog) {
    fprintf(stderr,
            "uso: %s traza.bin [--T segundos] [--k filas] [--sigma semilla] [--B ranuras]\n"
            "          [--sin-cache] [--max-intervalos n] [--guardar-sketches ARCHIVO.csv]\n"
            "          [--k-reportar 32,128,512]\n"
            "valores por defecto: T = 60, k = 512, sigma = 1, B = 4096, k-reportar = 32,128,512\n", prog);
    exit(2);
}


// Lee una lista separada por comas, por ejemplo "32,128,512".
static std::vector<size_t> leer_lista(const char *s) {
    std::vector<size_t> valores;
    std::stringstream ss(s);
    std::string item;
    while (std::getline(ss, item, ','))
        valores.push_back(strtoul(item.c_str(), nullptr, 10));
    return valores;
}


// Imprime una fila del CSV con las estimaciones del intervalo q para k' filas.
static void emitir(uint64_t q, uint64_t NA, uint64_t NP, const Sketch &A, const Sketch &P,
                   const std::vector<size_t> &k_reportar) {
    std::vector<double> L;
    for (size_t k_usar : k_reportar)
        L.push_back(EstimarDistancia(A, P, k_usar));

    printf("%" PRIu64 ",%" PRIu64 ",%" PRIu64, q, NA, NP);
    for (double l : L)
        printf(",%.6f", l);
    for (double l : L) {
        if (NA + NP > 0) printf(",%.9f", l / (double)(NA + NP));
        else             printf(",nan");              // r no esta definido
    }
    printf("\n");
}



int main(int argc, char **argv) {
    if (argc < 2) uso(argv[0]);
    const char *path = argv[1];

    // Argumentos

    double T_seg = 60;
    size_t k = 512;
    uint64_t sigma = 1;
    size_t B = 4096;
    bool usar_cache = true;
    uint64_t max_intervalos = 0;           // 0 = toda la traza
    std::string archivo_sketches;          // vacio = no se guardan
    std::vector<size_t> k_reportar = {32, 128, 512};

    for (int j = 2; j < argc; ++j) {
        std::string a = argv[j];
        auto next = [&]() -> const char * {
            if (j + 1 >= argc) { fprintf(stderr, "falta valor para %s\n", a.c_str()); exit(2); }
            return argv[++j];
        };
        if      (a == "--T")                T_seg = atof(next());
        else if (a == "--k")                k = strtoul(next(), nullptr, 10);
        else if (a == "--sigma")            sigma = strtoull(next(), nullptr, 10);
        else if (a == "--B")                B = strtoul(next(), nullptr, 10);
        else if (a == "--sin-cache")        usar_cache = false;
        else if (a == "--max-intervalos")   max_intervalos = strtoull(next(), nullptr, 10);
        else if (a == "--guardar-sketches") archivo_sketches = next();
        else if (a == "--k-reportar")       k_reportar = leer_lista(next());
        else { fprintf(stderr, "opcion no reconocida: %s\n", argv[j]); uso(argv[0]); }
    }

    const uint64_t T_us = (uint64_t)std::llround(T_seg * 1e6);   // segundos a microsegundos

    const bool guardar = !archivo_sketches.empty();
    FILE *f_sketches = nullptr;
    if (guardar) {
        std::filesystem::path carpeta = std::filesystem::path(archivo_sketches).parent_path();
        if (!carpeta.empty()) std::filesystem::create_directories(carpeta);
        f_sketches = fopen(archivo_sketches.c_str(), "w");
        if (!f_sketches) { perror(archivo_sketches.c_str()); return 1; }
    }

    // ---- Lectura de la traza (fuera del tiempo medido) ----
    auto inicio_carga = std::chrono::steady_clock::now();
    Trace t = map_trace(path);
    double seg_carga = std::chrono::duration<double>(std::chrono::steady_clock::now() - inicio_carga).count();

    //  Implementacion del Algoritmo 2 del enunciado: 
    //  cambio de trafico entre intervalos un intervalo se cierra al llegar el primer paquete que cae despues de el.
    printf("q,N_q,N_prev");
    for (size_t k_usar : k_reportar) printf(",L%zu", k_usar);
    for (size_t k_usar : k_reportar) printf(",r%zu", k_usar);
    printf("\n");

    auto inicio = std::chrono::steady_clock::now();

    const uint64_t t0 = t.r[0].ts_us;                   // inicio de la traza
    Sketch A(k, sigma), P(k, sigma);                    // sketch actual y anterior
    Cache K(B);                                         // cache del sketch actual
    uint64_t NA = 0, NP = 0, q = 1;                     // paquetes de A y P, intervalo actual

    uint64_t comparaciones = 0;
    uint64_t paquetes = 0;
    uint64_t llamadas_sin_cache = 0;     // con --sin-cache, un Actualizar por paquete
    uint64_t t_ultimo = t0;
    bool cortado = false;                // se detuvo por --max-intervalos

    for (size_t p = 0; p < t.n; ++p) {                  // cada paquete de la traza
        const Record &paq = t.r[p];

        while (paq.ts_us > t0 + q * T_us) {             // paquete fuera del intervalo q: se cierra
            if (usar_cache) K.vaciar(A);                // pasa al sketch lo que queda en el cache

            if (q >= 2) {                               // compara con el intervalo anterior
                emitir(q, NA, NP, A, P, k_reportar);
                comparaciones++;
            }

            if (guardar) {                              // fila del CSV de sketches (Actividad 2.2)
                if (!GuardarSketch(f_sketches, A, T_us, t0, q, NA, true)) return 1;
            }

            if (q == max_intervalos) {                  // se procesaron los intervalos pedidos
                cortado = true;
                break;
            }

            std::swap(A, P);                            // el actual pasa a ser el anterior
            NP = NA;
            A.limpiar();                                // el nuevo actual parte en ceros
            NA = 0;
            q++;
        }
        if (cortado) break;

        t_ultimo = paq.ts_us;

        if (usar_cache) {                               // suma el paquete al intervalo actual
            K.registrar(A, paq.dst);
        } else {
            A.actualizar(paq.dst, 1.0);
            llamadas_sin_cache++;
        }
        NA++;
        paquetes++;
    }

    // El ultimo intervalo no se cierra ni se compara, pero se vacia para que
    // phi_B cuente todas las llamadas a Actualizar y para guardarlo (Actividad 2.2).
    if (!cortado) {
        if (usar_cache) K.vaciar(A);
        if (guardar) {
            if (!GuardarSketch(f_sketches, A, T_us, t0, q, NA, false)) return 1;
        }
    }
    fflush(stdout);
    if (guardar && fclose(f_sketches) != 0) { perror(archivo_sketches.c_str()); return 1; }

    double seg = std::chrono::duration<double>(std::chrono::steady_clock::now() - inicio).count();
    unmap_trace(t);

    // ---- Resumen por stderr (lo lee actividad2_1_corridas.py) ----
    const uint64_t D_us = t_ultimo - t0;
    const uint64_t Q = (D_us == 0) ? 1 : (D_us + T_us - 1) / T_us;      // ceil(D / T)
    const int64_t esperadas = (Q >= 2) ? (int64_t)Q - 2 : 0;

    uint64_t llamadas = usar_cache ? K.llamadas_actualizar() : llamadas_sin_cache;
    double phi = paquetes > 0 ? (double)llamadas / paquetes : 0.0;

    size_t mem_sketches = 2 * k * sizeof(double);
    size_t mem_cache = usar_cache ? K.memoria_bytes() : 0;
    size_t mem_semillas = 2 * k * sizeof(uint64_t);

    fprintf(stderr, "traza               : %s\n", path);
    if (usar_cache)
        fprintf(stderr, "parametros          : T = %g s, k = %zu, sigma = %" PRIu64 ", B = %zu\n", T_seg, k, sigma, B);
    else
        fprintf(stderr, "parametros          : T = %g s, k = %zu, sigma = %" PRIu64 ", sin cache\n", T_seg, k, sigma);
    fprintf(stderr, "t0                  : %" PRIu64 " us\n", t0);
    fprintf(stderr, "t_ultimo            : %" PRIu64 " us\n", t_ultimo);
    fprintf(stderr, "D                   : %.6f s\n", D_us / 1e6);
    if (cortado) {
        fprintf(stderr, "intervalos          : %" PRIu64 " (cortado por --max-intervalos, todos cerrados)\n", q);
        fprintf(stderr, "comparaciones       : %" PRIu64 " (Q - 2 no aplica)\n", comparaciones);
    } else {
        bool ok = (q == Q) && ((int64_t)comparaciones == esperadas);
        fprintf(stderr, "Q = ceil(D/T)       : %" PRIu64 " (intervalos abiertos por el algoritmo: %" PRIu64 ")\n", Q, q);
        fprintf(stderr, "comparaciones       : %" PRIu64 " (Q - 2 = %" PRId64 ")   %s\n",
                comparaciones, esperadas, ok ? "OK" : "FALLA");
    }
    fprintf(stderr, "paquetes            : %" PRIu64 "\n", paquetes);
    if (usar_cache)
        fprintf(stderr, "llamadas Actualizar : %" PRIu64 " (descargas en Registrar %" PRIu64 ", en Vaciar %" PRIu64 ")\n",
                llamadas, K.llamadas_en_registrar, K.llamadas_en_vaciar);
    else
        fprintf(stderr, "llamadas Actualizar : %" PRIu64 " (una por paquete)\n", llamadas);
    fprintf(stderr, "phi_B               : %.6f\n", phi);
    fprintf(stderr, "tiempo              : %.3f s de procesamiento (carga de la traza %.3f s, no incluida)\n", seg, seg_carga);
    fprintf(stderr, "throughput          : %.0f paquetes/s\n", seg > 0 ? paquetes / seg : 0.0);
    fprintf(stderr, "memoria             : sketches 2k doubles = %zu B, cache = %zu B, total = %zu B (%.1f KiB)\n",
            mem_sketches, mem_cache, mem_sketches + mem_cache, (mem_sketches + mem_cache) / 1024.0);
    fprintf(stderr, "                      (aparte, semillas de fila precalculadas: %zu B)\n", mem_semillas);
    return 0;
}
