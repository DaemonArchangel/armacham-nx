// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <array>
#include <cstddef>
#include <cstdint>
#include <cmath>
#include <limits>

namespace armacham {
enum RendererMetric : std::size_t {
  pipeline_hits,
  pipeline_pending,
  pipeline_requests,
  pipeline_builds,
  pipeline_build_us,
  shader_requests,
  shader_builds,
  shader_build_us,
  draw_skips,
  vertex_index_hash_bytes,
  vertex_upload_bytes,
  index_upload_bytes,
  texture_uploads,
  texture_upload_bytes,
  texture_hash_bytes,
  texture_pending,
  texture_resolved_hits,
  queue_submits,
  queue_submit_errors,
  gpu_samples,
  gpu_span_ns,
  gpu_query_misses,
  fence_wait_calls,
  fence_wait_us,
  fence_wait_errors,
  record_drain_us,
  upload_wait_us,
  stream_pressure_events,
  renderer_metric_count
};
inline constexpr std::array<const char*, renderer_metric_count> renderer_metric_names = {
  "pipeline_hits",
  "pipeline_pending",
  "pipeline_requests",
  "pipeline_builds",
  "pipeline_build_us",
  "shader_requests",
  "shader_builds",
  "shader_build_us",
  "draw_skips",
  "vertex_index_hash_bytes",
  "vertex_upload_bytes",
  "index_upload_bytes",
  "texture_uploads",
  "texture_upload_bytes",
  "texture_hash_bytes",
  "texture_pending",
  "texture_resolved_hits",
  "queue_submits",
  "queue_submit_errors",
  "gpu_samples",
  "gpu_span_ns",
  "gpu_query_misses",
  "fence_wait_calls",
  "fence_wait_us",
  "fence_wait_errors",
  "record_drain_us",
  "upload_wait_us",
  "stream_pressure_events",
};
using RendererWork = std::array<uint64_t, renderer_metric_count>;
inline RendererWork Delta(const RendererWork& current, const RendererWork& previous) {
  RendererWork result{};
  for (std::size_t i = 0; i < result.size(); ++i)
    result[i] = current[i] >= previous[i] ? current[i] - previous[i] : 0;
  return result;
}
// Vulkan timestamps wrap at the queue family's valid bit count.
inline uint64_t TimestampNanoseconds(uint64_t begin, uint64_t end,
                                    uint32_t bits, double period) {
  if (!bits || bits > 64 || !(period > 0) || !std::isfinite(period)) return 0;
  const uint64_t delta = bits == 64 ? end - begin :
      (end - begin) & ((uint64_t{1} << bits) - 1);
  const double ns = double(delta) * period;
  if (ns >= double(std::numeric_limits<uint64_t>::max()))
    return std::numeric_limits<uint64_t>::max();
  return static_cast<uint64_t>(ns);
}
}  // namespace armacham
