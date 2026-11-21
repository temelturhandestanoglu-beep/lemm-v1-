#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <Windows.h>
#include <d3d12.h>
#include <d3d12sdklayers.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <vector>

using Microsoft::WRL::ComPtr;

static void Check(HRESULT result, const char* operation)
{
    if (FAILED(result)) {
        std::ostringstream text;
        text << operation << " HRESULT=0x" << std::hex << static_cast<unsigned long>(result);
        throw std::runtime_error(text.str());
    }
}

template<class T>
static void List(std::ostream& out, const T* values, UINT count,
                 const unsigned char* begin, SIZE_T bytes)
{
    const auto first = reinterpret_cast<std::uintptr_t>(begin);
    const auto address = reinterpret_cast<std::uintptr_t>(values);
    if (count && (!values || address < first || address - first > bytes ||
                  count > (bytes - (address - first)) / sizeof(T)))
        throw std::runtime_error("GetStorageFilter returned an out-of-buffer list");
    out << '[';
    for (UINT i = 0; i < count; ++i) {
        if (i) out << ',';
        out << static_cast<unsigned>(values[i]);
    }
    out << ']';
}

static void Description(std::ostream& out, const D3D12_INFO_QUEUE_FILTER_DESC& value,
                        const unsigned char* begin, SIZE_T bytes)
{
    out << "{\"categoryCount\":" << value.NumCategories << ",\"categories\":";
    List(out, value.pCategoryList, value.NumCategories, begin, bytes);
    out << ",\"severityCount\":" << value.NumSeverities << ",\"severities\":";
    List(out, value.pSeverityList, value.NumSeverities, begin, bytes);
    out << ",\"idCount\":" << value.NumIDs << ",\"ids\":";
    List(out, value.pIDList, value.NumIDs, begin, bytes);
    out << '}';
}

static void Dump(ID3D12InfoQueue1* info, const char* stage)
{
    SIZE_T bytes = 0;
    Check(info->GetStorageFilter(nullptr, &bytes), "GetStorageFilter size");
    if (bytes < sizeof(D3D12_INFO_QUEUE_FILTER) || bytes > 1024 * 1024)
        throw std::runtime_error("GetStorageFilter returned an invalid size");
    const SIZE_T capacity = bytes;
    std::vector<std::max_align_t> storage((bytes + sizeof(std::max_align_t) - 1) / sizeof(std::max_align_t));
    auto* filter = reinterpret_cast<D3D12_INFO_QUEUE_FILTER*>(storage.data());
    Check(info->GetStorageFilter(filter, &bytes), "GetStorageFilter readback");
    if (bytes < sizeof(*filter) || bytes > capacity)
        throw std::runtime_error("GetStorageFilter changed beyond allocated capacity");
    const auto* begin = reinterpret_cast<const unsigned char*>(storage.data());
    std::ostringstream row;
    row << "{\"event\":\"storage_filter\",\"stage\":\"" << stage
        << "\",\"bytes\":" << bytes << ",\"stackSize\":" << info->GetStorageFilterStackSize()
        << ",\"allow\":";
    Description(row, filter->AllowList, begin, bytes);
    row << ",\"deny\":";
    Description(row, filter->DenyList, begin, bytes);
    row << '}';
    std::cout << row.str() << std::endl;
}

static void CALLBACK Callback(D3D12_MESSAGE_CATEGORY, D3D12_MESSAGE_SEVERITY,
                              D3D12_MESSAGE_ID, LPCSTR, void*) {}

int main()
{
    try {
        std::cout << "{\"event\":\"scope\",\"realWindows\":true,\"warp\":true,"
                     "\"productCodeExecuted\":false,\"gpuLifetimeTest\":false,"
                     "\"privateHost\":false,\"actualGame\":false,\"physicalGpu\":false}" << std::endl;
        ComPtr<ID3D12Debug> debug;
        Check(D3D12GetDebugInterface(IID_PPV_ARGS(&debug)), "D3D12 debug interface");
        debug->EnableDebugLayer();
        ComPtr<IDXGIFactory4> factory;
        Check(CreateDXGIFactory2(DXGI_CREATE_FACTORY_DEBUG, IID_PPV_ARGS(&factory)), "DXGI factory");
        ComPtr<IDXGIAdapter1> adapter;
        Check(factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter)), "WARP adapter");
        DXGI_ADAPTER_DESC1 adapterInfo{};
        Check(adapter->GetDesc1(&adapterInfo), "WARP description");
        if (!(adapterInfo.Flags & DXGI_ADAPTER_FLAG_SOFTWARE))
            throw std::runtime_error("EnumWarpAdapter did not return a software adapter");
        ComPtr<ID3D12Device> device;
        Check(D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device)), "D3D12 device");
        ComPtr<ID3D12InfoQueue1> info;
        Check(device.As(&info), "ID3D12InfoQueue1");
        std::cout << "{\"event\":\"enum_values\",\"CORRUPTION\":" << D3D12_MESSAGE_SEVERITY_CORRUPTION
                  << ",\"ERROR\":" << D3D12_MESSAGE_SEVERITY_ERROR
                  << ",\"D3D12_MESSAGE_CALLBACK_IGNORE_FILTERS\":" << D3D12_MESSAGE_CALLBACK_IGNORE_FILTERS
                  << ",\"adapterFlags\":" << adapterInfo.Flags << '}' << std::endl;
        D3D12_MESSAGE_SEVERITY severities[] = {D3D12_MESSAGE_SEVERITY_CORRUPTION, D3D12_MESSAGE_SEVERITY_ERROR};
        D3D12_INFO_QUEUE_FILTER requested{};
        requested.AllowList.NumSeverities = 2;
        requested.AllowList.pSeverityList = severities;
        Dump(info.Get(), "fresh");
        Check(info->AddStorageFilterEntries(&requested), "AddStorageFilterEntries before clear");
        Dump(info.Get(), "after_add");
        info->ClearStorageFilter();
        Dump(info.Get(), "after_clear");
        Check(info->AddStorageFilterEntries(&requested), "AddStorageFilterEntries after clear");
        Dump(info.Get(), "after_clear_add");
        DWORD cookie = 0;
        Check(info->RegisterMessageCallback(Callback, D3D12_MESSAGE_CALLBACK_IGNORE_FILTERS, nullptr, &cookie),
              "RegisterMessageCallback IGNORE_FILTERS");
        Check(info->UnregisterMessageCallback(cookie), "UnregisterMessageCallback");
        std::cout << "{\"event\":\"completed\",\"filterSnapshots\":4,\"callbackRegistrationSucceeded\":true,"
                     "\"productAcceptance\":false}" << std::endl;
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "filter diagnostic failed: " << error.what() << '\n';
        return 1;
    }
}
