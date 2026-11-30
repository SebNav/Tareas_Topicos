//  Tarea 2 2026: verificacion del cache (Actividad 1.2).
//
//  Arma los sketches de los intervalos 1 y 2 (T = 10 s) de dos maneras en la
//  misma pasada, con Actualizar por cada paquete y con el cache de B = 4096
//  ranuras, y reporta la diferencia relativa entre los dos L estimados.
//
//  Uso:
//      ./bin/prueba_cache traza.bin

#include <cinttypes>
#include <cstdint>
#include <cstdio>
#include <cmath>

#include "CauchySketch.h"
#include "LecturaTraza.h"


int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "uso: %s traza.bin\n", argv[0]);
        return 2;
    }
    const uint64_t T_us = 10000000;          // T = 10 s
    const size_t k = 512, B = 4096;
    const uint64_t sigma = 1;
    const double TOLERANCIA = 1e-9;          // diferencia aceptada por redondeo

    Trace t = map_trace(argv[1]);
    const uint64_t t0 = t.r[0].ts_us;

    // sin_cache[q] y con_cache[q]: sketch del intervalo q + 1
    Sketch sin_cache[2] = {Sketch(k, sigma), Sketch(k, sigma)};
    Sketch con_cache[2] = {Sketch(k, sigma), Sketch(k, sigma)};
    Cache K(B);

    size_t p = 0;
    for (int q = 0; q < 2; ++q) {
        size_t paquetes = 0;
        while (p < t.n && t.r[p].ts_us <= t0 + (q + 1) * T_us) {
            sin_cache[q].actualizar(t.r[p].dst, 1.0);
            K.registrar(con_cache[q], t.r[p].dst);
            p++;
            paquetes++;
        }
        K.vaciar(con_cache[q]);              // se cierra el intervalo
        printf("intervalo %d: %zu paquetes\n", q + 1, paquetes);
    }
    unmap_trace(t);

    printf("\nVerificacion del cache, T = 10 s, k = %zu, sigma = %" PRIu64 ", B = %zu\n", k, sigma, B);
    printf("   %6s %18s %18s %12s\n", "k", "L sin cache", "L con cache", "dif rel");
    bool ok = true;
    for (size_t k_usar : {32, 128, 512}) {
        double L_sin = EstimarDistancia(sin_cache[1], sin_cache[0], k_usar);
        double L_con = EstimarDistancia(con_cache[1], con_cache[0], k_usar);
        double rel = std::fabs(L_con - L_sin) / L_sin;
        if (rel >= TOLERANCIA) ok = false;
        printf("   %6zu %18.6f %18.6f %12.2e\n", k_usar, L_sin, L_con, rel);
    }
    printf("\ndif rel = |L con cache - L sin cache| / L sin cache, tolerancia %.0e. %s\n",
           TOLERANCIA, ok ? "OK" : "FALLA");
    return ok ? 0 : 1;
}
