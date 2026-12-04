// SPDX-License-Identifier: GPL-3.0-or-later
#include "frame_trace.h"
#include <cassert>
#include <sstream>
int main() {
  assert(armacham::TimestampNanoseconds(250, 5, 8, 2.0) == 22);
  assert(armacham::TimestampNanoseconds(UINT64_MAX, 1, 64, 1.0) == 2);
  assert(armacham::TimestampNanoseconds(10, 20, 0, 1.0) == 0);
  assert(armacham::TimestampNanoseconds(10, 20, 65, 1.0) == 0);
  assert(armacham::TimestampNanoseconds(10, 20, 32, 0.0) == 0);
  assert(armacham::TimestampNanoseconds(10, 20, 32, 1.5) == 15);
  armacham::FrameTrace trace(3);
  trace.Reset();
  trace.Record(1, 100, 2);
  trace.Record(1, 200, 3);  // duplicate swap rejected
  trace.Record(2, 99, 4);   // backward timestamp rejected
  armacham::FrameWork work{20, 80, 10, 2, 3, 1, 80, 500, 200};
  armacham::RendererWork before{}, after{};
  before[armacham::pipeline_hits] = 5;
  after[armacham::pipeline_hits] = 8;
  after[armacham::texture_resolved_hits] = 7;
  work.renderer = armacham::Delta(after, before);
  assert(work.renderer[armacham::pipeline_hits] == 3);
  assert(armacham::Delta(before, after)[armacham::pipeline_hits] == 0);
  trace.Record(2, 33433, 4, work);
  trace.Record(3, 83433, 7);
  trace.Record(4, 100000, 8); // bounded
  assert(trace.Size() == 3);
  std::ostringstream out;
  trace.WriteCsv(out);
  assert(out.str() == "swap,elapsed_us,interval_us,vblank,packets,packet_words,draws,resolves,wait_calls,wait_timeouts,wait_us,pace_us,swap_cpu_us,pipeline_hits,pipeline_pending,pipeline_requests,pipeline_builds,pipeline_build_us,shader_requests,shader_builds,shader_build_us,draw_skips,vertex_index_hash_bytes,vertex_upload_bytes,index_upload_bytes,texture_uploads,texture_upload_bytes,texture_hash_bytes,texture_pending,texture_resolved_hits,queue_submits,queue_submit_errors,gpu_samples,gpu_span_ns,gpu_query_misses,fence_wait_calls,fence_wait_us,fence_wait_errors,record_drain_us,upload_wait_us,stream_pressure_events\n"
                      "1,0,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0\n2,33333,33333,4,20,80,10,2,3,1,80,500,200,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,7,0,0,0,0,0,0,0,0,0,0,0\n3,83333,50000,7,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0\n");
  trace.Reset();
  assert(trace.Size() == 0);
  std::ostringstream empty;
  trace.WriteCsv(empty);
  assert(empty.str() == "swap,elapsed_us,interval_us,vblank,packets,packet_words,draws,resolves,wait_calls,wait_timeouts,wait_us,pace_us,swap_cpu_us,pipeline_hits,pipeline_pending,pipeline_requests,pipeline_builds,pipeline_build_us,shader_requests,shader_builds,shader_build_us,draw_skips,vertex_index_hash_bytes,vertex_upload_bytes,index_upload_bytes,texture_uploads,texture_upload_bytes,texture_hash_bytes,texture_pending,texture_resolved_hits,queue_submits,queue_submit_errors,gpu_samples,gpu_span_ns,gpu_query_misses,fence_wait_calls,fence_wait_us,fence_wait_errors,record_drain_us,upload_wait_us,stream_pressure_events\n");
}
