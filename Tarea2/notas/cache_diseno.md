# Diseño del caché de tamaño fijo (Sección 3.7)

Código: `codigos/CauchySketch.h`, parte 3. Verificación: `codigos/PruebaCache.cpp` (`bin/prueba_cache`).

## Estructura

Tabla de acceso directo con B ranuras. Cada ranura guarda un par (IP, cuenta) de 4 + 4 bytes. La IP i solo puede ocupar la ranura h(i) = Mezclar(i) mod B, con la misma función splitmix64 del sketch. Una ranura con cuenta 0 está vacía. Como cada IP tiene una única ranura posible, una IP nunca aparece dos veces en el caché.

Reglas cuando llega un paquete de la IP i y se mira la ranura r = h(i):

1. Inserción. Si r está vacía, se guarda (i, 1).
2. Acumulación. Si r ya tiene a i, su cuenta sube en 1.
3. Descarga. Si r tiene otra IP j con cuenta c, se llama Actualizar(S, j, c) y r pasa a guardar (i, 1).

Vaciar recorre las B ranuras, llama Actualizar(S, j, c) en cada ranura ocupada y la deja vacía.

## Pseudocódigo

```
función InicializarCaché(B)
    para r ← 0 hasta B − 1 hacer
        K.ip[r] ← 0
        K.cuenta[r] ← 0                            ▷ todas vacías
    fin para
    retornar K

procedimiento Registrar(S, K, i)
    r ← Mezclar(i) mod B
    si K.cuenta[r] = 0 entonces                    ▷ inserción
        K.ip[r] ← i
        K.cuenta[r] ← 1
    si no, si K.ip[r] = i entonces                 ▷ acumulación
        K.cuenta[r] ← K.cuenta[r] + 1
    si no                                          ▷ descarga de la IP que estaba
        Actualizar(S, K.ip[r], K.cuenta[r])
        K.ip[r] ← i
        K.cuenta[r] ← 1
    fin si
fin procedimiento

procedimiento Vaciar(S, K)
    para r ← 0 hasta B − 1 hacer
        si K.cuenta[r] > 0 entonces
            Actualizar(S, K.ip[r], K.cuenta[r])
            K.cuenta[r] ← 0
        fin si
    fin para
fin procedimiento
```

En el código la cuenta es un entero de 32 bits y la acumulación exige además que la cuenta sea menor que 2³² − 1. Si se llegara a ese tope, la ranura se descarga como en la regla 3 (con j = i), lo que preserva el invariante. En estas trazas nunca ocurre, porque un intervalo tiene a lo más unos 14 millones de paquetes.

## Invariante

Sea x el vector de cuentas por IP de los paquetes registrados desde que el sketch S y el caché K partieron vacíos. Sea v el vector con lo guardado en el caché: v_j es la cuenta de la ranura que tiene a j, y 0 si j no está en el caché. Entonces siempre se cumple

    y_S + C·v = C·x

donde C es la matriz de pesos Cauchy (columna C·e_j = pesos de la IP j).

## Argumento de que Registrar y Vaciar lo preservan

Al inicio y_S = 0, v = 0 y x = 0, y la igualdad vale.

Registrar(S, K, i) suma 1 a x_i, o sea suma C·e_i al lado derecho. Se revisa cada regla.

1. Inserción. v_i pasa de 0 a 1 (i no estaba en ninguna otra ranura, porque solo puede estar en h(i)). y_S no cambia. El lado izquierdo sube en C·e_i.
2. Acumulación. v_i sube en 1 y y_S no cambia. El lado izquierdo sube en C·e_i.
3. Descarga de j con cuenta c. Actualizar suma c·C·e_j a y_S. En v se quita c·e_j y se agrega e_i. El cambio neto del lado izquierdo es c·C·e_j − c·C·e_j + C·e_i = C·e_i.

En los tres casos ambos lados suben en C·e_i y la igualdad se mantiene.

Vaciar(S, K) no registra paquetes, así que x no cambia. Cada Actualizar(S, j, c) suma c·C·e_j a y_S y la ranura queda vacía, lo que quita c·e_j de v. El lado izquierdo no cambia.

Exactitud. Al terminar Vaciar el caché queda vacío, v = 0, y el invariante da y_S = C·x. Es exactamente el sketch que se obtiene llamando a Actualizar(S, i, 1) una vez por paquete, porque esa forma también produce C·x. Ningún paquete se pierde ni se cuenta dos veces: cada paquete aporta una unidad a una sola cuenta y esa cuenta llega una sola vez al sketch. La única diferencia está en el punto flotante. Con caché se suma c·C_ji en un solo producto y en otro orden, sin caché se suman c copias de C_ji. Por eso los resultados coinciden salvo redondeo.

## Costos y memoria

1. Registrar: un hash, una comparación y a lo más una llamada a Actualizar. Cuesta O(1) en el peor caso, no solo en el caso esperado, sin contar Actualizar.
2. Vaciar: recorre las B ranuras. Cuesta O(B) más una llamada a Actualizar por ranura ocupada (a lo más B).
3. Memoria: B ranuras de 8 bytes, es decir 8·B bytes, fija e independiente del tráfico. Con B = 256, 4096 y 65536 son 2 KiB, 32 KiB y 512 KiB. Como referencia, los dos sketches con k = 512 ocupan 2·512·8 = 8 KiB.
4. Configurable: `bin/cauchy ... --B 4096`.

El caché no guarda las cuentas de todas las IPs del intervalo. Cuando dos IPs compiten por la misma ranura, la que estaba se manda al sketch y su lugar queda para la nueva.

## Uso dentro del Algoritmo 2 (`codigos/Cauchy.cpp`)

1. Al cerrar un intervalo se llama Vaciar(A, K) antes de EstimarDistancia (línea 7). Así el sketch A ya tiene todos los paquetes del intervalo.
2. El sketch anterior P no necesita caché, porque se vació al cerrarse.
3. El último intervalo, que queda abierto, no se compara. Igual se llama Vaciar sobre él al terminar la traza, para que φ_B cuente todas las llamadas a Actualizar y para poder guardar su sketch (Actividad 2.2).
4. φ_B = (descargas en Registrar + descargas en Vaciar) / paquetes. `bin/cauchy` informa ambas partes por stderr.

## Verificación (Actividad 1.2)

`bin/prueba_cache datos/base/201801261400.bin` toma los intervalos q = 1 y q = 2 con T = 10 s y arma cada sketch de dos maneras en la misma pasada: con Actualizar(S, i, 1) por paquete y con el caché de B = 4096 ranuras. Compara L̂ con los prefijos de 32, 128 y 512 filas.

Resultados (sigma = 1, k = 512, intervalos de 1 165 608 y 1 253 367 paquetes): sin caché, L̂ = 857 251,87 (k = 32), 867 308,50 (k = 128) y 877 546,80 (k = 512). La diferencia relativa con caché es 3,9·10⁻¹² (k = 32), 3,6·10⁻¹² (k = 128) y 2,9·10⁻¹³ (k = 512), es decir solo redondeo (tolerancia de la prueba 10⁻⁹).

## Por qué acceso directo

Es el diseño más simple que cumple los requisitos de la Sección 3.7: Registrar cuesta O(1) en el peor caso, Vaciar O(B) y la memoria es fija, de 8B bytes. No se comparó con estructuras más elaboradas (asociativa por conjuntos, con reemplazo LRU o de la menor cuenta).

Nota para el equipo sobre el throughput: con caché el tiempo no baja exactamente en el factor φ_B. En el intervalo 1 con T = 60 s, `bin/cauchy` midió 603 mil paquetes/s con B = 4096 (φ_B = 0,20) y 175 a 180 mil paquetes/s sin caché, una mejora de unas 3,4 veces y no de 1/φ_B ≈ 5. La causa es del procesador y no del caché. Sin caché, la IP más frecuente llega muchas veces seguida y se repiten exactamente los mismos 512 argumentos de tan, que el predictor de saltos aprende. Con caché casi todas las llamadas son de IPs distintas. Una medición exploratoria fuera del repositorio dio 3,2 µs por Actualizar con la misma IP repetida y 7,9 µs con IPs distintas. Si se cita en el informe, primero hay que agregar esa medición al repositorio.
