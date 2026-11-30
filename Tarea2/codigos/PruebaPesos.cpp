//  Tarea 2 2026: comprobacion de Mezclar y Entrada con los valores de  referencia del enunciado 
//
//  Uso:
//      ./bin/prueba_pesos

#include <cinttypes>
#include <cstdint>
#include <cstdio>
#include <cmath>

#include "CauchySketch.h"


static bool parse_ipv4(const char *s, uint32_t *out) {
    unsigned a, b, c, d;
    if (sscanf(s, "%u.%u.%u.%u", &a, &b, &c, &d) != 4) return false;
    if (a > 255 || b > 255 || c > 255 || d > 255) return false;
    *out = (a << 24) | (b << 16) | (c << 8) | d;
    return true;
}


int main() {
    int fallas = 0;

    // 1) Mezclar(0)
    uint64_t esperado = 0xE220A8397B1DCDAFULL;
    uint64_t obtenido = Mezclar(0);
    bool ok = (obtenido == esperado);
    if (!ok) fallas++;
    printf("Mezclar(0)\n");
    printf("  obtenido : 0x%016" PRIX64 "\n", obtenido);
    printf("  esperado : 0x%016" PRIX64 "   %s\n\n", esperado, ok ? "OK" : "FALLA");

    // 2) Entrada(42, j, 192.168.0.1) para j = 1, 2, 3
    uint32_t ip = 0;
    if (!parse_ipv4("192.168.0.1", &ip)) { fprintf(stderr, "IP invalida\n"); return 1; }
    printf("IP 192.168.0.1 = 0x%08X\n", ip);

    const uint64_t sigma = 42;
    const double referencia[3] = {-0.889927650, -2.088573016, -26.926917514};
    const double tolerancia = 1e-9;      // el enunciado da 9 decimales

    for (uint64_t j = 1; j <= 3; ++j) {
        double c = Entrada(sigma, j, ip);
        double ref = referencia[j - 1];
        ok = std::fabs(c - ref) < tolerancia;
        if (!ok) fallas++;
        printf("Entrada(42, %" PRIu64 ", ip) = %15.9f   referencia %15.9f   %s\n",
               j, c, ref, ok ? "OK" : "FALLA");
    }

    // 3) Determinismo: mismo (sigma, j, i) debe dar exactamente el mismo valor
    double primera = Entrada(sigma, 1, ip);
    bool igual = true;
    for (int r = 0; r < 1000; ++r)
        if (Entrada(sigma, 1, ip) != primera) igual = false;
    if (!igual) fallas++;
    printf("\nDeterminismo (1000 repeticiones): %s\n", igual ? "OK" : "FALLA");

    return fallas == 0 ? 0 : 1;
}
