//  Tarea 2 2026: referencia exacta con tablas hash IP de destino -> cuenta.
//
//  Dos modos:
//    bin/exacto traza.bin --T 60                         intervalos consecutivos
//    bin/exacto A.bin --comparar B.bin --T 60 [--top N]  comparacion entre dias
//
//  El archivo tiene cuatro bloques:
//    1. Funciones auxiliares (distancia L1, memoria, resumen).
//    2. Modo 1: intervalos consecutivos.
//    3. Modo 2: comparacion entre dos dias.
//    4. Programa principal.

#include <algorithm>
#include <array>
#include <cinttypes>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <functional>
#include <queue>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

#include "LecturaTraza.h"


// ==========================================================================
// 1. Funciones auxiliares
// ==========================================================================

typedef std::unordered_map<uint32_t, uint64_t> Tabla;   // IP de destino -> paquetes


static uint64_t dif_abs(uint64_t x, uint64_t y) {
    return (x > y) ? x - y : y - x;
}


// L = ||a - b||_1 entre dos tablas.
static uint64_t distancia_l1(const Tabla &a, const Tabla &b) {
    uint64_t L = 0;
    for (const auto &[ip, ca] : a) {
        auto it = b.find(ip);
        uint64_t cb = (it == b.end()) ? 0 : it->second;
        L += dif_abs(ca, cb);
    }
    for (const auto &[ip, cb] : b)
        if (a.find(ip) == a.end()) L += cb;
    return L;
}


// Q = ceil(D / T).
static uint64_t numero_intervalos(uint64_t D, uint64_t T) {
    if (D == 0) return 1;
    return (D + T - 1) / T;
}


// Memoria estimada de una tabla hash: un nodo por IP mas un puntero por bucket (como en la Tarea 1).

static size_t redondear(size_t x, size_t m) {
    return (x + m - 1) / m * m;
}

template <class Mapa>
static double bytes_tabla(const Mapa &m) {
    size_t nodo = redondear(sizeof(void *) + sizeof(typename Mapa::value_type), alignof(void *));
    return (double)m.size() * nodo + (double)m.bucket_count() * sizeof(void *);
}

static double MiB(double bytes) {
    return bytes / (1024.0 * 1024.0);
}

static std::string nombre_protocolo(int p) {
    if (p == 1)  return "ICMP";
    if (p == 6)  return "TCP";
    if (p == 17) return "UDP";
    if (p == 47) return "GRE";
    return std::to_string(p);    // otro protocolo: su numero
}

// Resumen en CSV campo,valor con los mismos numeros que van por stderr.
struct Resumen {
    std::vector<std::pair<std::string, std::string>> filas;

    void agregar(const std::string &campo, const std::string &valor) {
        filas.push_back({campo, valor});
    }
    void agregar(const std::string &campo, uint64_t v) {
        agregar(campo, std::to_string(v));
    }
    void agregar(const std::string &campo, double v) {
        char buf[64];
        snprintf(buf, sizeof buf, "%.9g", v);
        agregar(campo, std::string(buf));
    }
    void escribir(const char *ruta) const {
        if (!ruta) return;
        FILE *f = fopen(ruta, "w");
        if (!f) { perror("fopen out-resumen"); exit(1); }
        fprintf(f, "campo,valor\n");
        for (const auto &[c, v] : filas) fprintf(f, "%s,%s\n", c.c_str(), v.c_str());
        fclose(f);
    }
};


// ==========================================================================
// 2. Modo 1: intervalos consecutivos
// ==========================================================================

// Algoritmo 2 del enunciado con dos tablas hash en vez de dos sketches.

static void modo_consecutivos(const Trace &t, uint64_t T, const char *ruta,
                              const char *out_resumen) {
    const uint64_t t0 = t.r[0].ts_us;

    Tabla actual, anterior;               // cuentas del intervalo q y del q - 1
    uint64_t N_actual = 0, N_anterior = 0;
    uint64_t q = 1;

    uint64_t comparaciones = 0, vacios = 0;
    double suma_ips = 0;
    double mem_dos = 0;                   // maximo de las dos tablas, en bytes

    // Estadisticas del intervalo q, al cerrarlo y al final.
    auto medir = [&]() {
        suma_ips += (double)actual.size();
        mem_dos = std::max(mem_dos, bytes_tabla(actual) + bytes_tabla(anterior));
    };

    printf("q,N_q,N_prev,L,r\n");
    for (size_t i = 0; i < t.n; ++i) {
        const Record &p = t.r[i];

        while (p.ts_us > t0 + q * T) {        // se cierra el intervalo q
            medir();
            if (N_actual == 0) vacios++;
            if (q >= 2) {
                uint64_t L = distancia_l1(actual, anterior);
                uint64_t suma = N_actual + N_anterior;
                printf("%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",", q, N_actual, N_anterior, L);
                if (suma > 0) printf("%.9f\n", (double)L / (double)suma);
                else          printf("\n");   // r no definido
                comparaciones++;
            }
            std::swap(actual, anterior);
            N_anterior = N_actual;
            actual.clear();
            N_actual = 0;
            q++;
        }

        actual[p.dst]++;
        N_actual++;
    }
    medir();   // ultimo intervalo: abierto, no se compara

    const uint64_t t_ultimo = t.r[t.n - 1].ts_us;
    const uint64_t D = t_ultimo - t0;
    const uint64_t Q = numero_intervalos(D, T);
    const uint64_t esperadas = (Q >= 2) ? Q - 2 : 0;
    const bool ok_Q = (q == Q) && (comparaciones == esperadas);

    fprintf(stderr, "== referencia exacta, intervalos consecutivos ==\n");
    fprintf(stderr, "traza              : %s\n", ruta);
    fprintf(stderr, "paquetes           : %zu\n", t.n);
    fprintf(stderr, "t0                 : %" PRIu64 " us\n", t0);
    fprintf(stderr, "t_ultimo           : %" PRIu64 " us\n", t_ultimo);
    fprintf(stderr, "D = t_ultimo - t0  : %.6f s\n", D / 1e6);
    fprintf(stderr, "T                  : %.6g s\n", T / 1e6);
    fprintf(stderr, "Q = ceil(D/T)      : %" PRIu64 "  (ultimo intervalo con paquetes: %" PRIu64 ")\n", Q, q);
    fprintf(stderr, "comparaciones      : %" PRIu64 "  (Q - 2 = %" PRIu64 ")  %s\n",
            comparaciones, esperadas, ok_Q ? "OK" : "NO COINCIDE");
    fprintf(stderr, "intervalos vacios  : %" PRIu64 "\n", vacios);
    fprintf(stderr, "IPs distintas      : media %.0f por intervalo\n", suma_ips / (double)q);
    fprintf(stderr, "memoria tabla hash : %.1f MiB las dos tablas (max)\n", MiB(mem_dos));
    fprintf(stderr, "  estimacion       : nodo %zu B + bucket %zu B por entrada de la tabla\n",
            redondear(sizeof(void *) + sizeof(Tabla::value_type), alignof(void *)), sizeof(void *));

    Resumen R;
    R.agregar("paquetes", (uint64_t)t.n);
    R.agregar("D_s", D / 1e6);
    R.agregar("Q", Q);
    R.agregar("comparaciones", comparaciones);
    R.agregar("ips_media", suma_ips / (double)q);
    R.agregar("mem_dos_tablas_MiB", MiB(mem_dos));
    R.escribir(out_resumen);
}


// ==========================================================================
// 3. Modo 2: comparacion entre dos dias
// ==========================================================================

// Lee una traza intervalo por intervalo, con la misma regla del Algoritmo 2.
struct Lector {
    const Trace &t;
    uint64_t T, t0;
    size_t i = 0;       // proximo paquete por leer
    uint64_t q = 0;     // ultimo intervalo leido

    Lector(const Trace &t_, uint64_t T_) : t(t_), T(T_), t0(t_.r[0].ts_us) {}

    bool quedan_paquetes() const { return i < t.n; }

    // Lee el intervalo q + 1 completo en 'cuentas' y retorna su N.
    uint64_t leer_siguiente(Tabla &cuentas) {
        q++;
        cuentas.clear();
        uint64_t N = 0;
        while (i < t.n && t.r[i].ts_us <= t0 + q * T) {
            cuentas[t.r[i].dst]++;
            N++;
            i++;
        }
        return N;
    }

    // El intervalo q esta cerrado si quedan paquetes.
    bool cerrado() const { return i < t.n; }
};


// Cuentas de una IP en cada traza completa.
struct CuentasDias {
    uint32_t a = 0, b = 0;    // traza A y traza B
};

typedef std::unordered_map<uint32_t, CuentasDias> TablaDias;


// Suma las cuentas de un intervalo a la tabla de la traza completa.
static void acumular(TablaDias &total, const Tabla &intervalo, bool es_a) {
    for (const auto &[ip, c] : intervalo) {
        CuentasDias &e = total[ip];
        (es_a ? e.a : e.b) += (uint32_t)c;
    }
}


// Perfil del trafico que recibe una IP de destino (--top).
struct Perfil {
    uint64_t paquetes = 0, bytes = 0;
    std::array<uint64_t, 256> proto{};
    std::vector<uint32_t> dport, sport;          // un contador por puerto
    std::unordered_set<uint32_t> origenes;       // IPs de origen distintas

    Perfil() : dport(65536, 0), sport(65536, 0) {}

    void agregar(const Record &r) {
        paquetes++;
        bytes += r.len;
        proto[r.proto]++;
        dport[r.dport]++;
        sport[r.sport]++;
        origenes.insert(r.src);
    }
};

// Indice del valor mas frecuente.
template <class V>
static size_t mas_frecuente(const V &c) {
    return (size_t)(std::max_element(c.begin(), c.end()) - c.begin());
}

static size_t distintos(const std::vector<uint32_t> &c) {
    return (size_t)std::count_if(c.begin(), c.end(), [](uint32_t v) { return v > 0; });
}

// Segunda pasada: perfiles de las IPs de 'top' en una traza.
static std::vector<Perfil> perfilar(const Trace &t, const std::vector<uint32_t> &top) {
    std::unordered_map<uint32_t, size_t> indice;
    for (size_t k = 0; k < top.size(); ++k) indice[top[k]] = k;
    std::vector<Perfil> perfiles(top.size());
    for (size_t i = 0; i < t.n; ++i) {
        auto it = indice.find(t.r[i].dst);
        if (it != indice.end()) perfiles[it->second].agregar(t.r[i]);
    }
    return perfiles;
}

// Las n claves de un mapa con mayor valor, de mayor a menor (monticulo de tamano n).
typedef std::pair<uint64_t, uint32_t> ValorIP;      // (valor, IP)

template <class Mapa, class FuncionValor>
static std::vector<ValorIP> mayores(const Mapa &m, size_t n, FuncionValor valor) {
    std::priority_queue<ValorIP, std::vector<ValorIP>, std::greater<ValorIP>> monticulo;
    for (const auto &[ip, e] : m) {
        ValorIP x = {valor(e), ip};
        if (monticulo.size() < n) monticulo.push(x);
        else if (x > monticulo.top()) { monticulo.pop(); monticulo.push(x); }
    }
    std::vector<ValorIP> lista;
    while (!monticulo.empty()) { lista.push_back(monticulo.top()); monticulo.pop(); }
    std::reverse(lista.begin(), lista.end());
    return lista;
}

// Campos del perfil para el CSV, desde proto hasta len_medio, sin coma final.
static std::string campos_perfil(const Perfil &p) {
    size_t pr = mas_frecuente(p.proto), dp = mas_frecuente(p.dport), sp = mas_frecuente(p.sport);
    double n = (double)p.paquetes;
    char buf[200];
    snprintf(buf, sizeof buf, "%s,%.4f,%zu,%.4f,%zu,%zu,%.4f,%.1f",
             nombre_protocolo((int)pr).c_str(), p.proto[pr] / n, dp, p.dport[dp] / n,
             distintos(p.dport), sp, p.sport[sp] / n, p.bytes / n);
    return std::string(buf);
}


// --top N: las N IPs con mayor |a_i - b_i| y su perfil en cada dia.
static void contribuyentes_principales(const Trace &ta, const Trace &tb, const TablaDias &total,
                                       size_t n, const std::string &na, const std::string &nb,
                                       uint64_t L_total, const char *out_top, Resumen &R) {
    std::vector<ValorIP> mejores = mayores(total, n, [](const CuentasDias &e) {
        return dif_abs(e.a, e.b);
    });
    std::vector<uint32_t> top;
    for (const auto &x : mejores) top.push_back(x.second);
    std::vector<Perfil> pa = perfilar(ta, top);
    std::vector<Perfil> pb = perfilar(tb, top);

    FILE *f = fopen(out_top, "w");
    if (!f) { perror("fopen out-top"); exit(1); }
    fprintf(f, "rango,ip,cuenta_A,cuenta_B,aporte,frac_L,dia,paquetes,proto,frac_proto,"
               "dport,frac_dport,dports_distintos,sport,frac_sport,len_medio,"
               "src_distintas\n");
    fprintf(stderr, "\n== %zu IPs de destino que mas aportan a L (trazas completas) ==\n", top.size());
    fprintf(stderr, "rango  ip               %12s %12s %12s  %%L\n", na.c_str(), nb.c_str(), "|a-b|");

    uint64_t suma_aportes = 0;
    for (size_t k = 0; k < top.size(); ++k) {
        const CuentasDias &e = total.at(top[k]);
        uint64_t a = e.a, b = e.b, aporte = mejores[k].first;
        suma_aportes += aporte;
        double frac = (double)aporte / (double)L_total;
        std::string ip = ip_to_string(top[k]);
        fprintf(stderr, "%5zu  %-15s %12" PRIu64 " %12" PRIu64 " %12" PRIu64 "  %5.2f\n",
                k + 1, ip.c_str(), a, b, aporte, 100.0 * frac);

        // La segunda pasada debe contar lo mismo que la tabla.
        if (pa[k].paquetes != a || pb[k].paquetes != b) {
            fprintf(stderr, "error: la segunda pasada no coincide para %s\n", ip.c_str());
            exit(1);
        }
        const Perfil *perfiles[2] = {&pa[k], &pb[k]};
        const std::string *dias[2] = {&na, &nb};
        for (int d = 0; d < 2; ++d) {
            const Perfil &p = *perfiles[d];
            fprintf(f, "%zu,%s,%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%.6f,%s,%" PRIu64 ",",
                    k + 1, ip.c_str(), a, b, aporte, frac, dias[d]->c_str(), p.paquetes);
            if (p.paquetes == 0) fprintf(f, ",,,,,,,,\n");      // 9 campos vacios
            else fprintf(f, "%s,%zu\n", campos_perfil(p).c_str(), p.origenes.size());
        }
    }
    fclose(f);
    fprintf(stderr, "las %zu IPs suman %.2f%% de L, caracterizacion en %s\n",
            top.size(), 100.0 * suma_aportes / (double)L_total, out_top);
    R.agregar("top_frac_L", (double)suma_aportes / (double)L_total);
}


// Recorre las dos trazas a la vez, cada una con su propio t0.
static void modo_comparar(const Trace &ta, const Trace &tb, uint64_t T,
                          const char *ruta_a, const char *ruta_b, size_t top_n,
                          const char *out_top, const char *out_resumen) {
    Lector A(ta, T), B(tb, T);
    Tabla xa, xb;                 // cuentas del intervalo q en cada traza
    TablaDias total;              // IP -> cuentas de cada traza completa

    uint64_t comparados = 0, q = 0;

    printf("q,N_A,N_B,L,r\n");
    while (A.quedan_paquetes() || B.quedan_paquetes()) {
        q++;
        bool hay_a = A.quedan_paquetes(), hay_b = B.quedan_paquetes();
        uint64_t Na = 0, Nb = 0;
        if (hay_a) Na = A.leer_siguiente(xa); else xa.clear();
        if (hay_b) Nb = B.leer_siguiente(xb); else xb.clear();
        bool cerrado_a = hay_a && A.cerrado();
        bool cerrado_b = hay_b && B.cerrado();

        if (cerrado_a && cerrado_b) {     // q cerrado en ambas trazas: se compara
            uint64_t L = distancia_l1(xa, xb);
            printf("%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",", q, Na, Nb, L);
            if (Na + Nb > 0) printf("%.9f\n", (double)L / (double)(Na + Nb));
            else             printf("\n");
            comparados++;
        }

        acumular(total, xa, true);
        acumular(total, xb, false);
    }
    fflush(stdout);
    xa = Tabla();                 // libera las tablas de intervalo
    xb = Tabla();

    // Cambio entre las trazas completas.
    uint64_t L_total = 0;
    uint64_t ips_a = 0, ips_b = 0, ips_ambas = 0, compartidos = 0;
    for (const auto &[ip, e] : total) {
        L_total += dif_abs(e.a, e.b);
        if (e.a > 0) ips_a++;
        if (e.b > 0) ips_b++;
        if (e.a > 0 && e.b > 0) ips_ambas++;
        compartidos += std::min(e.a, e.b);   // suma de min(a_i, b_i)
    }
    const uint64_t Na_total = ta.n, Nb_total = tb.n;

    const uint64_t Da = ta.r[ta.n - 1].ts_us - A.t0, Db = tb.r[tb.n - 1].ts_us - B.t0;
    const uint64_t Qa = numero_intervalos(Da, T), Qb = numero_intervalos(Db, T);
    const uint64_t esperados = std::min(Qa, Qb) - 1;
    const bool ok_Q = (A.q == Qa) && (B.q == Qb) && (comparados == esperados);
    const double mem_total = bytes_tabla(total);

    auto r = [](uint64_t L, uint64_t Na, uint64_t Nb) {
        return (Na + Nb > 0) ? (double)L / (double)(Na + Nb) : NAN;
    };
    std::string na = "A", nb = "B";

    fprintf(stderr, "== referencia exacta, comparacion entre dos trazas ==\n");
    fprintf(stderr, "A                  : %s (%zu paquetes)\n", ruta_a, ta.n);
    fprintf(stderr, "B                  : %s (%zu paquetes)\n", ruta_b, tb.n);
    fprintf(stderr, "T                  : %.6g s\n", T / 1e6);
    fprintf(stderr, "t0 A, D A, Q A     : %" PRIu64 " us, %.6f s, %" PRIu64 "\n", A.t0, Da / 1e6, Qa);
    fprintf(stderr, "t0 B, D B, Q B     : %" PRIu64 " us, %.6f s, %" PRIu64 "\n", B.t0, Db / 1e6, Qb);
    fprintf(stderr, "intervalos comunes : %" PRIu64 "  (min(Q_A, Q_B) - 1 = %" PRIu64 ")  %s\n",
            comparados, esperados, ok_Q ? "OK" : "NO COINCIDE");
    fprintf(stderr, "trazas completas   : L = %" PRIu64 ", N_A = %" PRIu64 ", N_B = %" PRIu64 ", r = %.6f\n",
            L_total, Na_total, Nb_total, r(L_total, Na_total, Nb_total));
    fprintf(stderr, "IPs distintas      : A %" PRIu64 ", B %" PRIu64 ", union %zu, en ambas %" PRIu64 "\n",
            ips_a, ips_b, total.size(), ips_ambas);
    fprintf(stderr, "paquetes en comun  : suma de min(a_i, b_i) = %" PRIu64 " = (N_A + N_B - L) / 2\n", compartidos);
    fprintf(stderr, "memoria tablas     : %.1f MiB tabla de trazas completas (nodo %zu B + bucket 8 B)\n",
            MiB(mem_total), redondear(sizeof(void *) + sizeof(TablaDias::value_type), alignof(void *)));

    Resumen R;
    R.agregar("L_completas", L_total);
    R.agregar("N_A_completas", Na_total);
    R.agregar("N_B_completas", Nb_total);
    R.agregar("r_completas", r(L_total, Na_total, Nb_total));
    R.agregar("ips_A", ips_a);
    R.agregar("ips_B", ips_b);
    R.agregar("ips_en_ambas", ips_ambas);
    R.agregar("paquetes_en_comun", compartidos);

    if (top_n > 0)
        contribuyentes_principales(ta, tb, total, top_n, na, nb, L_total, out_top, R);

    R.escribir(out_resumen);
}


// ==========================================================================
// 4. Programa principal
// ==========================================================================

static void uso(const char *p) {
    fprintf(stderr,
        "uso: %s traza.bin --T SEGUNDOS [--out-resumen ARCH]\n"
        "     %s trazaA.bin --comparar trazaB.bin --T SEGUNDOS\n"
        "            [--top N --out-top ARCH] [--out-resumen ARCH]\n"
        "  --T SEGUNDOS        largo de cada intervalo\n"
        "  --comparar TRAZA    compara intervalo a intervalo con otra traza\n"
        "  --top N             IPs que mas aportan a L de las trazas completas\n"
        "  --out-top ARCH      CSV con la caracterizacion de esas IPs\n"
        "  --out-resumen ARCH  CSV campo,valor con el resumen que va por stderr\n", p, p);
}

int main(int argc, char **argv) {
    if (argc < 2 || argv[1][0] == '-') { uso(argv[0]); return 2; }
    const char *ruta = argv[1];
    const char *ruta_b = nullptr, *out_top = nullptr, *out_resumen = nullptr;
    double T_s = 0;
    size_t top_n = 0;

    for (int j = 2; j < argc; ++j) {
        std::string a = argv[j];
        auto next = [&]() -> const char * {
            if (j + 1 >= argc) { fprintf(stderr, "falta valor para %s\n", a.c_str()); exit(2); }
            return argv[++j];
        };
        if      (a == "--T")           T_s = atof(next());
        else if (a == "--comparar")    ruta_b = next();
        else if (a == "--top")         top_n = (size_t)atol(next());
        else if (a == "--out-top")     out_top = next();
        else if (a == "--out-resumen") out_resumen = next();
        else { fprintf(stderr, "opcion no reconocida: %s\n", argv[j]); uso(argv[0]); return 2; }
    }
    const uint64_t T = (uint64_t)std::llround(T_s * 1e6);    // en microsegundos

    Trace t = map_trace(ruta);
    if (!ruta_b) {
        modo_consecutivos(t, T, ruta, out_resumen);
    } else {
        Trace tb = map_trace(ruta_b);
        modo_comparar(t, tb, T, ruta, ruta_b, top_n, out_top, out_resumen);
        unmap_trace(tb);
    }
    unmap_trace(t);
    return 0;
}
