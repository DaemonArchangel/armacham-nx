// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <cstddef>
#include <cstdint>
#include <ostream>
#include <vector>
#include "renderer_work.h"

namespace armacham {
struct FrameWork {
  uint64_t packets = 0, packet_words = 0, draws = 0, resolves = 0;
  uint64_t wait_calls = 0, wait_timeouts = 0, wait_us = 0;
  uint64_t pace_us = 0, swap_cpu_us = 0;
  RendererWork renderer{};
};
class FrameTrace {
 public:
  explicit FrameTrace(std::size_t capacity = 18000) : capacity_(capacity) {}
  void Reset() {
    samples_.clear();
    samples_.reserve(capacity_);
  }
  void Record(uint64_t swap, uint64_t timestamp_us, uint64_t vblank, FrameWork work = {}) {
    if (samples_.size() >= capacity_) return;
    if (!samples_.empty() &&
        (timestamp_us < samples_.back().timestamp_us ||
         swap <= samples_.back().swap)) return;
    samples_.push_back({swap, timestamp_us, vblank, work});
  }
  std::size_t Size() const { return samples_.size(); }
  void WriteCsv(std::ostream& out) const {
    out << "swap,elapsed_us,interval_us,vblank,packets,packet_words,draws,resolves,"
           "wait_calls,wait_timeouts,wait_us,pace_us,swap_cpu_us";
    for (const auto* name : renderer_metric_names) out << ',' << name;
    out << '\n';
    if (samples_.empty()) return;
    const auto start = samples_.front().timestamp_us;
    auto previous = start;
    for (const auto& sample : samples_) {
      out << sample.swap << ',' << sample.timestamp_us - start << ','
          << sample.timestamp_us - previous << ',' << sample.vblank
          << ',' << sample.work.packets << ',' << sample.work.packet_words
          << ',' << sample.work.draws << ',' << sample.work.resolves
          << ',' << sample.work.wait_calls << ',' << sample.work.wait_timeouts
          << ',' << sample.work.wait_us << ',' << sample.work.pace_us
          << ',' << sample.work.swap_cpu_us;
      for (auto value : sample.work.renderer) out << ',' << value;
      out << '\n';
      previous = sample.timestamp_us;
    }
  }
 private:
  struct Sample { uint64_t swap, timestamp_us, vblank; FrameWork work; };
  std::size_t capacity_;
  std::vector<Sample> samples_;
};
}  // namespace armacham
