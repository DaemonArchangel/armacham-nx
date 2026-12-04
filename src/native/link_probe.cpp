// SPDX-License-Identifier: GPL-3.0-or-later
// Asset-free link test. Do not initialize the guest or the GPU.
#include "native_system.h"
#include <cstdio>

int main() {
  // Retain the real native graphics factory and virtual implementation in
  // the executable, rather than linking an empty main that GC can discard.
  auto graphics = fear_nx::native::CreateGraphicsSystem();
  std::printf("Armacham link probe: factory %s\n", graphics ? "OK" : "FAIL");
  return graphics ? 0 : 1;
}
