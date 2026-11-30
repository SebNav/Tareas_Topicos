//  Tarea 2 2026: verificacion de los pesos y del sketch (Actividad 1.2).
//
//  1. Mediana de |C[j][i]| sobre 10^6 pesos: debe ser cercana a 1.
//  2. Una sola IP con cuenta c contra un sketch vacio: EstimarDistancia debe
//     dar un valor cercano a c.
//
//  Uso:
//      ./bin/prueba_sketch

#include <cinttypes>
#include <cstdint>
#include <cstdio>
#include <cmath>
#include <vector>

#include "CauchySketch.h"


static uint32_t ip_desde_texto(const char *s) {
    unsigned a, b, c, d;
    sscanf(s, "%u.%u.%u.%u", &a, &b, &c, &d);
    return (a << 24) | (b << 16) | (c << 8) | d;
}


// 1. Mediana de |C| sobre 1000 filas x 1000 IPs consecutivas
static void prueba_mediana_pesos() {
    printf("1. Mediana de |C| sobre 10^6 pesos (1000 filas x 1000 IPs consecutivas)\n");
    uint32_t ip0 = ip_desde_texto("192.168.0.0");
    std::vector<double> abs_c;
    for (uint64_t j = 1; j <= 1000; ++j)
        for (uint32_t i = 0; i < 1000; ++i)
            abs_c.push_back(std::fabs(Entrada(42, j, ip0 + i)));
    printf("   mediana |C| = %.4f   (teorico 1)\n\n", mediana(abs_c));
}


// 2. Una IP con cuenta c contra un sketch vacio
static void prueba_una_ip() {
    printf("2. Una IP con cuenta c contra un sketch vacio (IP 202.12.82.146)\n");
    uint32_t ip = ip_desde_texto("202.12.82.146");
    const double cuentas[3] = {1, 1000, 1000000};
    const size_t ks[3] = {32, 128, 512};

    printf("   %10s %6s", "c", "sigma");
    for (size_t k : ks) printf("   L(k=%3zu)    error", k);
    printf("\n");

    for (double c : cuentas) {
        for (uint64_t sigma = 1; sigma <= 5; ++sigma) {
            Sketch con_ip(512, sigma), vacio(512, sigma);
            con_ip.actualizar(ip, c);
            printf("   %10.0f %6" PRIu64, c, sigma);
            for (size_t k : ks) {
                double L = EstimarDistancia(con_ip, vacio, k);
                printf("   %10.2f  %6.3f", L, std::fabs(L - c) / c);
            }
            printf("\n");
        }
    }
    printf("   error esperado pi/(2 sqrt k): %.3f  %.3f  %.3f\n",
           M_PI / (2 * std::sqrt(32.0)), M_PI / (2 * std::sqrt(128.0)), M_PI / (2 * std::sqrt(512.0)));
}


int main() {
    prueba_mediana_pesos();
    prueba_una_ip();
    return 0;
}
