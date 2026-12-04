// SPDX-License-Identifier: GPL-3.0-or-later
// Asset-free physical Switch driver smoke test. No guest code or game assets.
#include "native_system.h"
#include "profiling/renderer_work.h"
#include <cstdio>
#include <cstdarg>
#include <cstdint>
#include <vector>
#include <switch.h>
#include <rex/ui/vulkan/provider.h>
#include <rex/logging.h>

extern "C" {
// Match the pinned SDK's windowed_app_main_switch.cpp shutdown contract.
extern u32 __nx_applet_exit_mode;
NX_NORETURN void __libnx_exit(int rc);
}

namespace {
constexpr VkDeviceSize kBytes = 64 * 1024;
constexpr uint32_t kPattern = 0xA17C4A6Du;
FILE* log_file = nullptr;

void Log(const char* fmt, ...) {
  va_list args, copy;
  va_start(args, fmt);
  va_copy(copy, args);
  std::vprintf(fmt, args);
  if (log_file) {
    std::vfprintf(log_file, fmt, copy);
    std::fflush(log_file);
  }
  va_end(copy);
  va_end(args);
  consoleUpdate(nullptr);
}

bool Check(const char* stage, VkResult result) {
  Log("%s: %d\n", stage, int(result));
  return result == VK_SUCCESS;
}

bool TestGpu() {
  auto provider = rex::ui::vulkan::VulkanProvider::Create(true, false);
  if (!provider) {
    Log("FAIL: Vulkan provider creation\n");
    return false;
  }
  const auto* device = provider->vulkan_device();
  const auto& d = device->functions();
  const auto& i = provider->vulkan_instance()->functions();
  const VkDevice vk = device->device();
  const auto physical = device->physical_device();
  const uint32_t family = device->queue_family_graphics_compute();
  VkPhysicalDeviceProperties properties{};
  i.vkGetPhysicalDeviceProperties(physical, &properties);
  Log("GPU: %s, vendor %04x, device %04x\n", properties.deviceName,
      properties.vendorID, properties.deviceID);
  Log("Queue family: %u, nominal ns/tick: %.6f\n", family,
      double(properties.limits.timestampPeriod));
  uint32_t count = 0;
  i.vkGetPhysicalDeviceQueueFamilyProperties(physical, &count, nullptr);
  std::vector<VkQueueFamilyProperties> families(count);
  if (count) i.vkGetPhysicalDeviceQueueFamilyProperties(physical, &count, families.data());
  if (family >= count) {
    Log("FAIL: invalid graphics queue family\n");
    return false;
  }
  const uint32_t bits = families[family].timestampValidBits;
  const auto proc = i.vkGetDeviceProcAddr;
  const auto fill = reinterpret_cast<PFN_vkCmdFillBuffer>(proc(vk, "vkCmdFillBuffer"));
  const auto write = reinterpret_cast<PFN_vkCmdWriteTimestamp>(proc(vk, "vkCmdWriteTimestamp"));
  const auto read = reinterpret_cast<PFN_vkGetQueryPoolResults>(proc(vk, "vkGetQueryPoolResults"));
  const auto idle = reinterpret_cast<PFN_vkDeviceWaitIdle>(proc(vk, "vkDeviceWaitIdle"));
  if (!fill || !idle) {
    Log("FAIL: required Vulkan entry points missing\n");
    return false;
  }
  VkBuffer buffer = VK_NULL_HANDLE;
  VkDeviceMemory memory = VK_NULL_HANDLE;
  VkCommandPool pool = VK_NULL_HANDLE;
  VkFence fence = VK_NULL_HANDLE;
  VkQueryPool query = VK_NULL_HANDLE;
  void* mapping = nullptr;
  bool submitted = false, completed = false;
  bool timestamp_ok = false;
  const bool success = [&]() {
    VkBufferCreateInfo bi{};
    bi.sType = VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO;
    bi.size = kBytes;
    bi.usage = VK_BUFFER_USAGE_TRANSFER_DST_BIT;
    bi.sharingMode = VK_SHARING_MODE_EXCLUSIVE;
    if (!Check("create buffer", d.vkCreateBuffer(vk, &bi, nullptr, &buffer))) return false;
    VkMemoryRequirements requirements{};
    d.vkGetBufferMemoryRequirements(vk, buffer, &requirements);
    VkPhysicalDeviceMemoryProperties mp{};
    i.vkGetPhysicalDeviceMemoryProperties(physical, &mp);
    uint32_t type = UINT32_MAX;
    for (uint32_t n = 0; n < mp.memoryTypeCount; ++n) {
      if ((requirements.memoryTypeBits & (uint32_t{1} << n)) &&
          (mp.memoryTypes[n].propertyFlags & VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT)) {
        type = n;
        if (mp.memoryTypes[n].propertyFlags & VK_MEMORY_PROPERTY_HOST_COHERENT_BIT) break;
      }
    }
    if (type == UINT32_MAX) {
      Log("FAIL: no compatible host-visible memory\n");
      return false;
    }
    VkMemoryAllocateInfo ai{};
    ai.sType = VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO;
    ai.allocationSize = requirements.size;
    ai.memoryTypeIndex = type;
    if (!Check("allocate memory", d.vkAllocateMemory(vk, &ai, nullptr, &memory)) ||
        !Check("bind buffer", d.vkBindBufferMemory(vk, buffer, memory, 0))) return false;
    VkCommandPoolCreateInfo pi{};
    pi.sType = VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO;
    pi.queueFamilyIndex = family;
    if (!Check("create command pool", d.vkCreateCommandPool(vk, &pi, nullptr, &pool))) return false;
    VkCommandBufferAllocateInfo ci{};
    ci.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO;
    ci.commandPool = pool;
    ci.level = VK_COMMAND_BUFFER_LEVEL_PRIMARY;
    ci.commandBufferCount = 1;
    VkCommandBuffer command = VK_NULL_HANDLE;
    if (!Check("allocate command", d.vkAllocateCommandBuffers(vk, &ci, &command))) return false;
    VkFenceCreateInfo fi{};
    fi.sType = VK_STRUCTURE_TYPE_FENCE_CREATE_INFO;
    if (!Check("create fence", d.vkCreateFence(vk, &fi, nullptr, &fence))) return false;
    if (bits && bits <= 64 && properties.limits.timestampPeriod > 0 && write && read) {
      VkQueryPoolCreateInfo qi{};
      qi.sType = VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO;
      qi.queryType = VK_QUERY_TYPE_TIMESTAMP;
      qi.queryCount = 2;
      VkQueryPool candidate = VK_NULL_HANDLE;
      if (Check("create timestamp pool", d.vkCreateQueryPool(vk, &qi, nullptr, &candidate)))
        query = candidate;
    }
    if (!query) Log("SKIP: GPU timestamp queries unavailable\n");
    VkCommandBufferBeginInfo begin{};
    begin.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO;
    begin.flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;
    if (!Check("begin command", d.vkBeginCommandBuffer(command, &begin))) return false;
    if (query) {
      d.vkCmdResetQueryPool(command, query, 0, 2);
      write(command, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, query, 0);
    }
    fill(command, buffer, 0, kBytes, kPattern);
    VkMemoryBarrier barrier{};
    barrier.sType = VK_STRUCTURE_TYPE_MEMORY_BARRIER;
    barrier.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT;
    barrier.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
    d.vkCmdPipelineBarrier(command, VK_PIPELINE_STAGE_TRANSFER_BIT,
        VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &barrier, 0, nullptr, 0, nullptr);
    if (query) write(command, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, query, 1);
    if (!Check("end command", d.vkEndCommandBuffer(command))) return false;
    VkSubmitInfo si{};
    si.sType = VK_STRUCTURE_TYPE_SUBMIT_INFO;
    si.commandBufferCount = 1;
    si.pCommandBuffers = &command;
    {
      auto queue = device->AcquireQueue(family, 0);
      if (!Check("queue submit", d.vkQueueSubmit(queue.queue(), 1, &si, fence))) return false;
    }
    submitted = true;
    if (!Check("fence wait", d.vkWaitForFences(vk, 1, &fence, VK_TRUE, 5000000000ull)))
      return false;
    completed = true;
    if (!Check("map memory", d.vkMapMemory(vk, memory, 0, VK_WHOLE_SIZE, 0, &mapping)))
      return false;
    if (!(mp.memoryTypes[type].propertyFlags & VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)) {
      VkMappedMemoryRange range{};
      range.sType = VK_STRUCTURE_TYPE_MAPPED_MEMORY_RANGE;
      range.memory = memory;
      range.size = VK_WHOLE_SIZE;
      if (!Check("invalidate memory", d.vkInvalidateMappedMemoryRanges(vk, 1, &range)))
        return false;
    }
    const auto* words = static_cast<const uint32_t*>(mapping);
    for (size_t n = 0; n < kBytes / sizeof(uint32_t); ++n) {
      if (words[n] != kPattern) {
        Log("FAIL: word %zu was %08x, expected %08x\n", n, words[n], kPattern);
        return false;
      }
    }
    Log("PASS: all %zu GPU-written words verified\n", size_t(kBytes / 4));
    if (query) {
      uint64_t ticks[2]{};
      timestamp_ok = Check("read timestamps", read(vk, query, 0, 2, sizeof(ticks), ticks,
                                                  sizeof(uint64_t), VK_QUERY_RESULT_64_BIT));
      if (timestamp_ok)
        Log("PASS: timestamp bits=%u begin=%llu end=%llu span=%llu ns (nominal)\n",
            bits, (unsigned long long)ticks[0], (unsigned long long)ticks[1],
            (unsigned long long)armacham::TimestampNanoseconds(
                ticks[0], ticks[1], bits, properties.limits.timestampPeriod));
    }
    return true;
  }();
  if (submitted && !completed) {
    Log("Waiting for device idle before cleanup; a wedged driver may block here\n");
    idle(vk);
  }
  if (mapping) d.vkUnmapMemory(vk, memory);
  if (query) d.vkDestroyQueryPool(vk, query, nullptr);
  if (fence) d.vkDestroyFence(vk, fence, nullptr);
  if (pool) d.vkDestroyCommandPool(vk, pool, nullptr);
  if (buffer) d.vkDestroyBuffer(vk, buffer, nullptr);
  if (memory) d.vkFreeMemory(vk, memory, nullptr);
  Log("Timestamp result: %s\n", query ? (timestamp_ok ? "PASS" : "FAIL") : "SKIP");
  return success && (!query || timestamp_ok);
}
}  // namespace

int main() {
  consoleInit(nullptr);
  log_file = std::fopen("sdmc:/switch/armacham-probe.log", "w");
  Log("Armacham-NX asset-free GPU probe\n");
  Log("Log file: %s\n", log_file ? "open" : "unavailable");
  auto graphics = fear_nx::native::CreateGraphicsSystem();
  const bool factory_ok = bool(graphics);
  Log("Graphics factory: %s\n", factory_ok ? "OK" : "FAIL");
  graphics.reset();
  const bool passed = factory_ok && TestGpu();
  Log("RESULT: %s\n", passed ? "PASS" : "FAIL");
  Log("Press + to exit.\n");
  PadState pad;
  padConfigureInput(1, HidNpadStyleSet_NpadStandard);
  padInitializeDefault(&pad);
  while (appletMainLoop()) {
    padUpdate(&pad);
    if (padGetButtonsDown(&pad) & HidNpadButton_Plus) break;
    consoleUpdate(nullptr);
  }
  Log("EXIT: main loop ended; shutting down console\n");
  consoleExit(nullptr);
  // The console is no longer available. Write the final breadcrumb to the
  // SD file only, while filesystem services are still running.
  if (log_file) {
    std::fprintf(log_file, "EXIT: console closed; requesting Horizon process exit\n");
    std::fflush(log_file);
    std::fclose(log_file);
    log_file = nullptr;
  }
  rex::FlushLogging();
  std::fflush(nullptr);
  // Returning from main can return to hbloader with SDK global threads still
  // alive; libc exit() also triggers the SDK's abnormal-exit hook. Request
  // the same application process shutdown as the normal ReXGlue entrypoint.
  __nx_applet_exit_mode = 1;
  __libnx_exit(passed ? 0 : 1);
}
