// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <cstddef>
#include <cstdint>
#include <ostream>
#include <vector>

namespace armacham {
class FrameTrace {
 public:
  explicit FrameTrace(std::size_t capacity = 18000) : capacity_(capacity) {}
  void Reset() {
    samples_.clear();
    samples_.reserve(capacity_);
  }
  void Record(uint64_t swap, uint64_t timestamp_us, uint64_t vblank) {
    if (samples_.size() >= capacity_) return;
    if (!samples_.empty() &&
        (timestamp_us < samples_.back().timestamp_us ||
         swap <= samples_.back().swap)) return;
    samples_.push_back({swap, timestamp_us, vblank});
  }
  std::size_t Size() const { return samples_.size(); }
  void WriteCsv(std::ostream& out) const {
    out << "swap,elapsed_us,interval_us,vblank\n";
    if (samples_.empty()) return;
    const auto start = samples_.front().timestamp_us;
    auto previous = start;
    for (const auto& sample : samples_) {
      out << sample.swap << ',' << sample.timestamp_us - start << ','
          << sample.timestamp_us - previous << ',' << sample.vblank << '\n';
      previous = sample.timestamp_us;
    }
  }
 private:
  struct Sample { uint64_t swap, timestamp_us, vblank; };
  std::size_t capacity_;
  std::vector<Sample> samples_;
};
}  // namespace armacham
