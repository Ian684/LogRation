#include "verilated.h"
#include "verilated_cov.h"

#ifdef LOGRATION_TB_TOP
#include "Vtb_top.h"
using Bench = Vtb_top;
#else
#include "Vtb_engine.h"
using Bench = Vtb_engine;
#endif

int main(int argc, char** argv) {
    VerilatedContext context;
    context.commandArgs(argc, argv);
    Bench bench{&context};
    while (!context.gotFinish()) {
        bench.eval();
        if (!bench.eventsPending()) break;
        context.time(bench.nextTimeSlot());
    }
    bench.final();
    context.coveragep()->write();
    return context.gotFinish() ? 0 : 1;
}
