//  Tarea 2 2026: lectura de las trazas convertidas con pcap2bin.
//
//  Cada paquete es un registro de 24 bytes. El archivo se mapea con mmap de
//  solo lectura y se recorre como un arreglo de Record.
//
//  Record, map_trace, parse_ipv4 e ip_to_string se tomaron del material
//  entregado por el curso en la Tarea 1 (codigo_entregado/exact_hh.cpp).
//  En toda la tarea la clave es la IP de destino (campo dst).

#pragma once

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>

#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>


#pragma pack(push, 1)
struct Record {
    uint64_t ts_us;              // microsegundos desde epoch
    uint32_t src, dst;           // IPv4 como entero a.b.c.d = a<<24 | b<<16 | c<<8 | d
    uint16_t sport, dport, len;
    uint8_t proto, flags;
};
#pragma pack(pop)
static_assert(sizeof(Record) == 24, "el registro debe ocupar 24 bytes");


inline bool parse_ipv4(const char *s, uint32_t *out) {
    unsigned a, b, c, d;
    if (sscanf(s, "%u.%u.%u.%u", &a, &b, &c, &d) != 4) return false;
    if (a > 255 || b > 255 || c > 255 || d > 255) return false;
    *out = (a << 24) | (b << 16) | (c << 8) | d;
    return true;
}


inline std::string ip_to_string(uint32_t v) {
    char buf[16];
    snprintf(buf, sizeof buf, "%u.%u.%u.%u", v >> 24, (v >> 16) & 255, (v >> 8) & 255, v & 255);
    return std::string(buf);
}


struct Trace {
    const Record *r = nullptr;   // r[0..n-1], los paquetes en orden de llegada
    size_t n = 0;
    void *addr = nullptr;
    size_t bytes = 0;
};


// Mapea la traza completa. MAP_POPULATE carga todas las paginas antes de
// volver, asi el tiempo que se mide despues es solo el del procesamiento y no
// el de leer el disco.
inline Trace map_trace(const char *path) {
    int fd = open(path, O_RDONLY);
    if (fd < 0) { perror("open"); exit(1); }
    struct stat st;
    if (fstat(fd, &st) < 0) { perror("fstat"); exit(1); }
    if (st.st_size == 0 || st.st_size % (off_t)sizeof(Record)) {
        fprintf(stderr, "error: la traza esta vacia o su tamano no es multiplo de 24 B\n");
        exit(1);
    }
    void *p = mmap(nullptr, st.st_size, PROT_READ, MAP_PRIVATE | MAP_POPULATE, fd, 0);
    if (p == MAP_FAILED) { perror("mmap"); exit(1); }
    close(fd);                       // el mapeo sigue valido tras cerrar el descriptor
    madvise(p, st.st_size, MADV_SEQUENTIAL);
    Trace t;
    t.addr = p;
    t.bytes = st.st_size;
    t.r = (const Record *)p;
    t.n = st.st_size / sizeof(Record);
    return t;
}


inline void unmap_trace(Trace &t) {
    munmap(t.addr, t.bytes);
    t = Trace();
}
