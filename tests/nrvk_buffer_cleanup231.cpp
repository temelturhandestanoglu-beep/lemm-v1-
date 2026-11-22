// The entire production nrvk.hpp is included unchanged by the Python runner.
// Only the Vulkan boundary is replaced: it owns simulated handles and records
// invalid releases, retained objects, call ordering, and allocation arguments.
#include "nrvk_under_test.hpp"
#include <array>
#include <iostream>
#include <type_traits>

namespace {
struct InjectedAllocationFailure : std::bad_alloc {
    const char* what() const noexcept override { return "registry allocation injection"; }
};
bool fail_next_allocation = false;
}

void* operator new(std::size_t n) {
    if (fail_next_allocation) {
        fail_next_allocation = false;
        throw InjectedAllocationFailure{};
    }
    if (void* p = std::malloc(n ? n : 1)) return p;
    throw std::bad_alloc{};
}
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }

namespace {
template <typename T> T handle(uintptr_t n) {
    if constexpr (std::is_pointer_v<T>) return reinterpret_cast<T>(n);
    else return static_cast<T>(n);
}
const VkDevice device = handle<VkDevice>(0x1110);
const VkBuffer buffer_handle = handle<VkBuffer>(0x2220);
const VkDeviceMemory memory_handle = handle<VkDeviceMemory>(0x3330);
const VkBuffer unrelated_buffer = handle<VkBuffer>(0x4440);
constexpr VkDeviceSize requested_bytes = 37;
constexpr VkDeviceSize allocation_bytes = (VkDeviceSize(4) << 20) + 128;
constexpr VkDeviceAddress returned_address = 0x123456789abcdef0ULL;
enum class Failure { None, CreateHost, CreateDevice, NoType, AllocateHost,
                     AllocateDevice, Bind, Registry, Map, MapHost };
enum class Event { Create, Requirements, Allocate, Bind, Address, Map, Unmap, Destroy, Free };
struct State {
    Failure failure = Failure::None;
    bool host = false, bda = false;
    bool buffer_live = false, memory_live = false, memory_mapped = false;
    bool destroy_saw_registered = false;
    int invalid_calls = 0;
    VkBufferUsageFlags usage = 0;
    VkDeviceSize buffer_bytes = 0, alloc_bytes = 0, map_bytes = 0;
    uint32_t memory_type = ~0u;
    VkMemoryAllocateFlags allocation_flags = 0;
    std::array<Event, 32> events{};
    size_t event_count = 0;
    std::array<unsigned char, 128> data{};
    void record(Event e) { events[event_count++] = e; }
    void valid(bool b) { if (!b) ++invalid_calls; }
} state;

void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}
void expect_events(std::initializer_list<Event> expected) {
    require(state.event_count == expected.size(), "unexpected Vulkan call count");
    size_t i = 0;
    for (Event e : expected) require(state.events[i++] == e, "incorrect Vulkan cleanup order");
}
nrvk::Context context(bool capability = true) {
    nrvk::Context ctx;
    ctx.device = device;
    ctx.buffer_device_address = capability;
    ctx.mem.memoryTypeCount = 4;
    ctx.mem.memoryTypes[0] = {VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT |
                            VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT |
                            VK_MEMORY_PROPERTY_HOST_COHERENT_BIT, 5};
    ctx.mem.memoryTypes[1] = {VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT, 7};
    ctx.mem.memoryTypes[2] = {VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT |
                            VK_MEMORY_PROPERTY_HOST_COHERENT_BIT, 9};
    ctx.mem.memoryTypes[3] = {VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT, 11};
    return ctx;
}
void reset(Failure failure, bool host, bool bda = false) {
    state = {};
    state.failure = failure;
    state.host = host;
    state.bda = bda;
    state.data.fill(0xa5);
    fail_next_allocation = false;
    nrvk::buffer_sizes().clear();
    nrvk::buffer_sizes()[unrelated_buffer] = 91;
    (void)nrvk::buffer_sizes_lock();
}
void expect_no_retained_resources() {
    require(!state.buffer_live, "created VkBuffer leaked after failed construction");
    require(!state.memory_live, "allocated VkDeviceMemory leaked after failed construction");
    require(!state.memory_mapped, "host mapping retained after cleanup");
    require(state.invalid_calls == 0, "invalid Vulkan call: failed output used or ownership/order broken");
    require(!state.destroy_saw_registered, "buffer destroyed while diagnostic registration remained");
    require(nrvk::buffer_sizes().count(buffer_handle) == 0, "stale diagnostic buffer_sizes registration");
    require(nrvk::buffer_sizes().size() == 1 && nrvk::buffer_sizes().at(unrelated_buffer) == 91,
            "unrelated diagnostic registration was changed");
}
void run_failure(Failure failure, bool host, const char* expected, bool expect_host,
                 bool bda = false) {
    reset(failure, host, bda);
    auto ctx = context();
    bool caught = false, host_error = false, registry_error = false;
    std::string message;
    try { (void)ctx.buffer(requested_bytes, host, bda); }
    catch (const InjectedAllocationFailure& e) { caught = registry_error = true; message = e.what(); }
    catch (const nrvk::HostMemoryError& e) { caught = host_error = true; message = e.what(); }
    catch (const std::runtime_error& e) { caught = true; message = e.what(); }
    require(caught, "construction error did not propagate");
    require(message == expected, "original exception message changed");
    require(host_error == expect_host, "HostMemoryError classification changed");
    require(registry_error == (failure == Failure::Registry), "original exception type was lost");
    require(!fail_next_allocation, "registry failure injection was not reached");
    expect_no_retained_resources();
    using E = Event;
    if (failure == Failure::CreateHost || failure == Failure::CreateDevice)
        expect_events({E::Create});
    else if (failure == Failure::NoType)
        expect_events({E::Create, E::Requirements, E::Destroy});
    else if (failure == Failure::AllocateHost || failure == Failure::AllocateDevice)
        expect_events({E::Create, E::Requirements, E::Allocate, E::Destroy});
    else if (failure == Failure::Bind || failure == Failure::Registry)
        expect_events({E::Create, E::Requirements, E::Allocate, E::Bind, E::Destroy, E::Free});
    else if (bda)
        expect_events({E::Create, E::Requirements, E::Allocate, E::Bind, E::Address,
                       E::Map, E::Destroy, E::Free});
    else
        expect_events({E::Create, E::Requirements, E::Allocate, E::Bind, E::Map, E::Destroy, E::Free});
}
void run_success(bool host, bool requested_address, bool capability) {
    const bool address = requested_address && capability;
    reset(Failure::None, host, address);
    auto ctx = context(capability);
    nrvk::Buffer b = ctx.buffer(requested_bytes, host, requested_address);
    require(b.handle == buffer_handle && b.memory == memory_handle, "successful ownership changed");
    require(b.bytes == 37 && state.buffer_bytes == 37, "requested byte size changed");
    require(state.alloc_bytes == allocation_bytes, "memory requirements allocation size changed");
    require(state.memory_type == (host ? 0u : 1u), "memory type selection changed");
    require(state.usage == (VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_TRANSFER_SRC_BIT |
            VK_BUFFER_USAGE_TRANSFER_DST_BIT | (address ? VK_BUFFER_USAGE_SHADER_DEVICE_ADDRESS_BIT : 0)),
            "buffer usage changed");
    require(state.allocation_flags == (address ? VK_MEMORY_ALLOCATE_DEVICE_ADDRESS_BIT : 0),
            "device address allocation flag changed");
    require(b.address == (address ? returned_address : 0), "device address result changed");
    require(nrvk::buffer_sizes().at(b.handle) == 37, "successful buffer was not registered");
    require(state.invalid_calls == 0 && state.buffer_live && state.memory_live,
            "successful buffer was prematurely released");
    require((b.mapped == state.data.data()) == host && state.memory_mapped == host,
            "host visibility or returned mapped address changed");
    if (host) require(state.map_bytes == 37, "host mapping range changed");
    for (size_t i = 0; i < state.data.size(); ++i)
        require(state.data[i] == (host && i < 37 ? 0 : 0xa5), "host initialization exceeded/wrong byte range");
    ctx.destroy(b);
    expect_no_retained_resources();
    require(!b.handle && !b.memory && !b.mapped && !b.bytes && !b.address, "destroy did not clear Buffer");
    require(state.events[state.event_count - 2] == Event::Destroy &&
            state.events[state.event_count - 1] == Event::Free, "destroy/free order changed");
    if (host) require(state.events[state.event_count - 3] == Event::Unmap, "successful mapping not unmapped");
}
}

extern "C" {
VKAPI_ATTR VkResult VKAPI_CALL vkCreateBuffer(VkDevice d, const VkBufferCreateInfo* info,
    const VkAllocationCallbacks* allocator, VkBuffer* out) {
    state.record(Event::Create);
    state.valid(d == device && !allocator && info->sType == VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO &&
                !info->pNext && !info->flags && info->sharingMode == VK_SHARING_MODE_EXCLUSIVE);
    state.buffer_bytes = info->size;
    state.usage = info->usage;
    if (state.failure == Failure::CreateHost || state.failure == Failure::CreateDevice) {
        *out = unrelated_buffer; // Error output is poison; it conveys no ownership.
        return state.failure == Failure::CreateHost ? VK_ERROR_OUT_OF_HOST_MEMORY : VK_ERROR_OUT_OF_DEVICE_MEMORY;
    }
    *out = buffer_handle;
    state.buffer_live = true;
    return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL vkGetBufferMemoryRequirements(VkDevice d, VkBuffer b, VkMemoryRequirements* req) {
    state.record(Event::Requirements);
    state.valid(d == device && b == buffer_handle && state.buffer_live);
    *req = {allocation_bytes, 64, state.failure == Failure::NoType ? (state.host ? 2u : 1u) : 15u};
}
VKAPI_ATTR VkResult VKAPI_CALL vkAllocateMemory(VkDevice d, const VkMemoryAllocateInfo* info,
    const VkAllocationCallbacks* allocator, VkDeviceMemory* out) {
    state.record(Event::Allocate);
    state.valid(d == device && !allocator && info->sType == VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO);
    state.alloc_bytes = info->allocationSize;
    state.memory_type = info->memoryTypeIndex;
    if (info->pNext) {
        const auto* flags = static_cast<const VkMemoryAllocateFlagsInfo*>(info->pNext);
        state.valid(flags->sType == VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_FLAGS_INFO && !flags->pNext);
        state.allocation_flags = flags->flags;
    }
    if (state.failure == Failure::AllocateHost || state.failure == Failure::AllocateDevice) {
        *out = handle<VkDeviceMemory>(0xbad0);
        return state.failure == Failure::AllocateHost ? VK_ERROR_OUT_OF_HOST_MEMORY : VK_ERROR_OUT_OF_DEVICE_MEMORY;
    }
    *out = memory_handle;
    state.memory_live = true;
    return VK_SUCCESS;
}
VKAPI_ATTR VkResult VKAPI_CALL vkBindBufferMemory(VkDevice d, VkBuffer b, VkDeviceMemory m, VkDeviceSize offset) {
    state.record(Event::Bind);
    state.valid(d == device && b == buffer_handle && m == memory_handle && !offset &&
                state.buffer_live && state.memory_live);
    if (state.failure == Failure::Bind) return VK_ERROR_OUT_OF_DEVICE_MEMORY;
    if (state.failure == Failure::Registry) fail_next_allocation = true;
    return VK_SUCCESS;
}
VKAPI_ATTR VkDeviceAddress VKAPI_CALL vkGetBufferDeviceAddress(VkDevice d, const VkBufferDeviceAddressInfo* info) {
    state.record(Event::Address);
    state.valid(d == device && info->buffer == buffer_handle && state.bda && state.buffer_live && state.memory_live);
    return returned_address;
}
VKAPI_ATTR VkResult VKAPI_CALL vkMapMemory(VkDevice d, VkDeviceMemory m, VkDeviceSize offset,
    VkDeviceSize bytes, VkMemoryMapFlags flags, void** out) {
    state.record(Event::Map);
    state.valid(d == device && m == memory_handle && !offset && !flags && state.host && state.memory_live);
    state.map_bytes = bytes;
    if (state.failure == Failure::Map || state.failure == Failure::MapHost) {
        *out = reinterpret_cast<void*>(0xbad1); // Failed mapping must never be unmapped or dereferenced.
        return state.failure == Failure::Map ? VK_ERROR_MEMORY_MAP_FAILED : VK_ERROR_OUT_OF_HOST_MEMORY;
    }
    state.memory_mapped = true;
    *out = state.data.data();
    return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL vkUnmapMemory(VkDevice d, VkDeviceMemory m) {
    state.record(Event::Unmap);
    state.valid(d == device && m == memory_handle && state.memory_live && state.memory_mapped);
    state.memory_mapped = false;
}
VKAPI_ATTR void VKAPI_CALL vkDestroyBuffer(VkDevice d, VkBuffer b, const VkAllocationCallbacks* allocator) {
    if (!b) return;
    state.record(Event::Destroy);
    state.valid(d == device && b == buffer_handle && !allocator && state.buffer_live);
    state.destroy_saw_registered = nrvk::buffer_sizes().count(b) != 0;
    if (b == buffer_handle) state.buffer_live = false;
}
VKAPI_ATTR void VKAPI_CALL vkFreeMemory(VkDevice d, VkDeviceMemory m, const VkAllocationCallbacks* allocator) {
    if (!m) return;
    state.record(Event::Free);
    state.valid(d == device && m == memory_handle && !allocator && state.memory_live && !state.buffer_live);
    if (m == memory_handle) { state.memory_live = false; state.memory_mapped = false; }
}
}

int main(int argc, char** argv) {
    try {
        require(argc == 2, "one case name required");
        const std::string c = argv[1];
        if (c == "create-host") run_failure(Failure::CreateHost, false,
            "vkCreateBuffer(device, &info, nullptr, &b.handle): VkResult=-1", true);
        else if (c == "create-device") run_failure(Failure::CreateDevice, false,
            "vkCreateBuffer(device, &info, nullptr, &b.handle): VkResult=-2", false);
        else if (c == "no-device-type") run_failure(Failure::NoType, false,
            "no device-local, non-host-visible memory type", false);
        else if (c == "no-host-type") run_failure(Failure::NoType, true, "no host-visible memory type", false);
        else if (c == "allocate-host") run_failure(Failure::AllocateHost, true,
            "vkAllocateMemory (buffer of 4 MB, type 0, heap 5, host visible): VkResult=-1", true);
        else if (c == "allocate-device") run_failure(Failure::AllocateDevice, false,
            "vkAllocateMemory (buffer of 4 MB, type 1, heap 7, device local, device address): VkResult=-2", false, true);
        else if (c == "bind") run_failure(Failure::Bind, false,
            "vkBindBufferMemory(device, b.handle, b.memory, 0): VkResult=-2", false);
        else if (c == "registry") run_failure(Failure::Registry, false, "registry allocation injection", false);
        else if (c == "map") run_failure(Failure::Map, true,
            "vkMapMemory(device, b.memory, 0, bytes, 0, &b.mapped): VkResult=-5", true);
        else if (c == "map-host") run_failure(Failure::MapHost, true,
            "vkMapMemory(device, b.memory, 0, bytes, 0, &b.mapped): VkResult=-1", true, true);
        else if (c == "success-device") run_success(false, false, true);
        else if (c == "success-host") run_success(true, false, true);
        else if (c == "success-address") run_success(false, true, true);
        else if (c == "success-host-address") run_success(true, true, true);
        else if (c == "success-disabled-address") run_success(false, true, false);
        else if (c == "failure-retry") {
            for (unsigned i = 0; i < 64; ++i)
                run_failure(Failure::Map, true,
                    "vkMapMemory(device, b.memory, 0, bytes, 0, &b.mapped): VkResult=-5", true);
            run_success(true, true, true);
        }
        else throw std::runtime_error("unknown case");
        std::cout << "PASS " << c << '\n';
        return 0;
    } catch (const std::exception& e) {
        fail_next_allocation = false;
        std::cerr << "FAIL " << (argc > 1 ? argv[1] : "case") << ": " << e.what() << '\n';
        return 1;
    }
}
