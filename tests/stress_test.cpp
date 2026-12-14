// Stress test: drives the real plugin through its VST2 entry point, as the MPC does (see gc_stress.h for what it
// checks). Build and run: python tools/run_tests.py
#include "../src/Bugz.cpp"
#include "gc_stress.h"

int main(int argc, char** argv) { return gc::stress::run(argc, argv); }
