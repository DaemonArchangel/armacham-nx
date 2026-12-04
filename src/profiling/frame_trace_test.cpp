// SPDX-License-Identifier: GPL-3.0-or-later
#include "frame_trace.h"
#include <cassert>
#include <sstream>
int main() {
  armacham::FrameTrace trace(3);
  trace.Reset();
  trace.Record(1, 100, 2);
  trace.Record(1, 200, 3);  // duplicate swap rejected
  trace.Record(2, 99, 4);   // backward timestamp rejected
  trace.Record(2, 33433, 4);
  trace.Record(3, 83433, 7);
  trace.Record(4, 100000, 8); // bounded
  assert(trace.Size() == 3);
  std::ostringstream out;
  trace.WriteCsv(out);
  assert(out.str() == "swap,elapsed_us,interval_us,vblank\n"
                      "1,0,0,2\n2,33333,33333,4\n3,83333,50000,7\n");
  trace.Reset();
  assert(trace.Size() == 0);
  std::ostringstream empty;
  trace.WriteCsv(empty);
  assert(empty.str() == "swap,elapsed_us,interval_us,vblank\n");
}
