CXX      ?= g++
CXXFLAGS ?= -O2 -march=native -std=c++17 -Wall -Wextra

.PHONY: all clean
all: bin/prueba_pesos bin/prueba_sketch bin/prueba_cache bin/cauchy bin/exacto

bin/prueba_pesos: codigos/PruebaPesos.cpp codigos/CauchySketch.h
	@mkdir -p bin
	$(CXX) $(CXXFLAGS) -o $@ codigos/PruebaPesos.cpp

bin/prueba_sketch: codigos/PruebaSketch.cpp codigos/CauchySketch.h
	@mkdir -p bin
	$(CXX) $(CXXFLAGS) -o $@ codigos/PruebaSketch.cpp

bin/prueba_cache: codigos/PruebaCache.cpp codigos/CauchySketch.h codigos/LecturaTraza.h
	@mkdir -p bin
	$(CXX) $(CXXFLAGS) -o $@ codigos/PruebaCache.cpp

bin/cauchy: codigos/Cauchy.cpp codigos/CauchySketch.h codigos/LecturaTraza.h
	@mkdir -p bin
	$(CXX) $(CXXFLAGS) -o $@ codigos/Cauchy.cpp

bin/exacto: codigos/Exacto.cpp codigos/LecturaTraza.h
	@mkdir -p bin
	$(CXX) $(CXXFLAGS) -o $@ codigos/Exacto.cpp

clean:
	rm -rf bin
