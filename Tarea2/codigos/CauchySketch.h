//  Tarea 2 2026: sketch de Cauchy con cache de tamano fijo.
//
//  El archivo tiene cuatro bloques:
//    1. Pesos: Mezclar (splitmix64) y Entrada, el peso C[j][i].
//    2. Sketch: Inicializar, Actualizar y EstimarDistancia.
//    3. Cache 
//    4. Guardar el sketch de un intervalo en disco.


#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>


// ==========================================================================
// 1. Pesos
// ==========================================================================

// Implementacion del pseudocodigo de splitmix64 del enunciado .
static inline uint64_t Mezclar(uint64_t z) {
    z = z + 0x9E3779B97F4A7C15ULL;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}


// Peso C[j][i]. Tres llamadas a Mezclar:
//   s: la semilla mezclada, para que sigma = 1, 2, 3 den filas distintas
//   g: una semilla propia de la fila j
//   h: el hash de la IP i dentro de la fila j
// Luego h se convierte en un numero uniforme u y u en un peso Cauchy.
static inline double Entrada(uint64_t sigma, uint64_t j, uint32_t ip) {

    uint64_t s = Mezclar(sigma);
    uint64_t g = Mezclar(s ^ j);
    uint64_t h = Mezclar(g ^ (uint64_t)ip);

    // De hash a uniforme. u entre (0, 1), nunca 0 ni 1.
    // implementacion de lo descrito en el enunciado
    // 2^12 = 4096
    double u = ((double)(h / 4096) + 0.5) * std::pow(2.0, -52);

    // De uniforme a Cauchy: transformada inversa F^-1(u) = tan(pi (u - 1/2)).
    return std::tan(M_PI * (u - 0.5));
}


// ==========================================================================
// 2. Sketch 
// ==========================================================================

//  Sketch(y, k, sigma): el vector y de k reales y los parametros con que se construyo. 
//  Dos sketches solo se pueden comparar si tienen los mismos valores de k y de sigma.

struct Sketch {
    size_t k;                           // numero de filas
    uint64_t sigma;                     // semilla de la matriz C
    std::vector<double> y;              // y[0..k-1], la fila j del enunciado es y[j-1]
    std::vector<uint64_t> semilla_fila; // g de cada fila, se calcula una sola vez

    // Inicializar(k, sigma): y parte en ceros. 
    //Se precalcula la semilla g de cada fila, que depende solo de sigma y de j, asi no se recalcula por paquete.
    Sketch(size_t k_, uint64_t sigma_) : k(k_), sigma(sigma_), y(k_, 0.0), semilla_fila(k_) {
        uint64_t s = Mezclar(sigma);
        for (size_t f = 0; f < k; ++f) {
            uint64_t j = f + 1;   // filas desde 1, como el enunciado y sus valores de referencia
            semilla_fila[f] = Mezclar(s ^ j);
        }
    }

    // Peso C[j][i] usando la semilla de fila ya calculada. 
    // Son los mismos pasos que la funcion Entrada (hash, uniforme, Cauchy), pero sin recalcular s y g
    double peso(size_t f, uint32_t ip) const {
        uint64_t h = Mezclar(semilla_fila[f] ^ (uint64_t)ip);
        double u = ((double)(h / 4096) + 0.5) * std::pow(2.0, -52);
        return std::tan(M_PI * (u - 0.5));
    }

    // Actualizar(S, i, c): suma c veces la columna de la IP i.
    void actualizar(uint32_t ip, double c) {
        for (size_t f = 0; f < k; ++f)
            y[f] += c * peso(f, ip);
    }

    // Deja y en ceros sin recalcular las semillas (al cerrar un intervalo).
    void limpiar() {
        std::fill(y.begin(), y.end(), 0.0);
    }

    // Suma otro sketch (linealidad: sketch(a) + sketch(b) = sketch(a + b)).
    void sumar(const Sketch &o) {
        exigir_compatible(o);
        for (size_t f = 0; f < k; ++f)
            y[f] += o.y[f];
    }
    // Para poder aplicar la propiedad de linealidad ambos sketch DEBEN tener los mismos parametros de sigma y k,
    // de lo contrario se imprime un mensaje de error y se termina el programa.
    void exigir_compatible(const Sketch &o) const {
        if (k != o.k || sigma != o.sigma) {
            fprintf(stderr, "error: sketches con distinto k o distinta sigma\n");
            exit(1);
        }
    }
};


// Mediana de una lista de valores. Con k par se promedian los dos centrales.
static inline double mediana(std::vector<double> z) {
    std::sort(z.begin(), z.end());
    size_t n = z.size();
    if (n % 2 == 1) return z[n / 2];
    return (z[n / 2 - 1] + z[n / 2]) / 2.0;
}


// EstimarDistancia(Sa, Sb): mediana de |ya[j] - yb[j]|.
// k_usar permite usar solo las k' primeras filas del sketch: 
static inline double EstimarDistancia(const Sketch &a, const Sketch &b, size_t k_usar = 0) {
    a.exigir_compatible(b);
    if (k_usar == 0 || k_usar > a.k) k_usar = a.k;

    std::vector<double> d(k_usar);
    for (size_t f = 0; f < k_usar; ++f)
        d[f] = std::fabs(a.y[f] - b.y[f]);
    return mediana(d);
}


// ==========================================================================
// 3. Cache de tamano fijo
// ==========================================================================

//  Tabla de B ranuras, cada una con un par (IP, contador). La IP i solo puede
//  ocupar la ranura Mezclar(i) mod B. Las reglas de Registrar y el invariante
//  que asegura que el sketch final es exacto estan en el informe .

struct Ranura {
    uint32_t ip = 0;
    uint32_t contador = 0;    // 0 = ranura vacia
};


struct Cache {
    // El contador es de 32 bits. Si una IP llegara a este valor se descarga ante de desbordar
    static constexpr uint32_t CONTADOR_MAXIMO = UINT32_MAX;

    std::vector<Ranura> ranuras;  // B ranuras

    // variables para phi_B = llamadas a Actualizar / paquetes
    uint64_t paquetes = 0;                   // llamadas a Registrar
    uint64_t llamadas_en_registrar = 0;      // Actualizar hechos al descargar en Registrar
    uint64_t llamadas_en_vaciar = 0;         // Actualizar hechos en Vaciar

    // InicializarCache(B): B ranuras vacias.
    explicit Cache(size_t B) : ranuras(B) {}

    size_t indice_ranura(uint32_t ip) const {
        return Mezclar((uint64_t)ip) % ranuras.size();
    }

    // Manda al sketch lo acumulado en la ranura r.
    void descargar(Sketch &S, const Ranura &r) {
        S.actualizar(r.ip, (double)r.contador);
    }

    // Registrar(S, K, i): registra un paquete de la IP i.
    void registrar(Sketch &S, uint32_t ip) {
        paquetes++;
        Ranura &r = ranuras[indice_ranura(ip)];

        if (r.contador == 0) {                                   // vacia: insercion
            r.ip = ip;
            r.contador = 1;
        } else if (r.ip == ip && r.contador < CONTADOR_MAXIMO) {   // misma IP: acumulacion
            r.contador++;
        } else {                                               // otra IP (o contador lleno): descarga
            descargar(S, r);
            llamadas_en_registrar++;
            r.ip = ip;
            r.contador = 1;
        }
    }

    // Vaciar(S, K): descarga en S todo lo que queda y deja el cache vacio.
    void vaciar(Sketch &S) {
        for (Ranura &r : ranuras) {
            if (r.contador == 0) continue;
            descargar(S, r);
            llamadas_en_vaciar++;
            r.contador = 0;
        }
    }

    uint64_t llamadas_actualizar() const {
        return llamadas_en_registrar + llamadas_en_vaciar;
    }

    size_t memoria_bytes() const {
        return ranuras.size() * sizeof(Ranura);
    }
};


// ==========================================================================
// 4. Guardar el sketch de un intervalo (Para la Actividad 2.2)
// ==========================================================================

//  Con --guardar-sketches ARCHIVO.csv, bin/cauchy escribe una fila por
//  intervalo con el sketch al cerrarlo. El ultimo intervalo no se cierra: se
//  escribe al final, despues de Vaciar, con cerrado = 0. Lo lee
//  actividad2_2_analisis.py para comparar los dias.
//
//  Columnas: k, sigma, T_us, t0_us, q, N, cerrado, y1, ..., yk
//  Los y se escriben con 17 cifras (%.17g), asi al leerlos se recupera
//  exactamente el mismo double.

inline bool GuardarSketch(FILE *archivo, const Sketch &S, uint64_t T_us, uint64_t t0_us,
                          uint64_t q, uint64_t N, bool cerrado) {
    if (ftell(archivo) == 0) {               // archivo vacio: primero los nombres de columna
        fprintf(archivo, "k,sigma,T_us,t0_us,q,N,cerrado");
        for (size_t f = 0; f < S.k; ++f) fprintf(archivo, ",y%zu", f + 1);
        fprintf(archivo, "\n");
    }
    fprintf(archivo, "%zu,%llu,%llu,%llu,%llu,%llu,%d", S.k, (unsigned long long)S.sigma,
            (unsigned long long)T_us, (unsigned long long)t0_us, (unsigned long long)q,
            (unsigned long long)N, cerrado ? 1 : 0);
    for (size_t f = 0; f < S.k; ++f) fprintf(archivo, ",%.17g", S.y[f]);
    fprintf(archivo, "\n");
    return !ferror(archivo);
}
