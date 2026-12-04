#include "pch.h"
#include "ll_xell.h"

#include <magic_enum.hpp>
#include <utility>
#include <wrl/client.h>
#include <proxies/XeLL_Proxy.h>
#include <nvapi/fakenvapi/log.h>

void XeLL::xell_sleep(uint32_t frame_id)
{
    if (retirement_pending.load() || !xell_context || !o_xellSleep)
        return;
    // Don't call XeLL when trying to disable XeLL with XeFG active, or when another output does the sleeping
    if (!markers_only && (!forced_mode || is_enabled()))
    {
        LOG_TRACE_LOWLATENCY("Sleeping with frame_id: {}", frame_id);
        o_xellSleep(xell_context, frame_id);
    }
}

void XeLL::add_marker(uint32_t frame_id, xell_latency_marker_type_t marker)
{
    if (retirement_pending.load() || !xell_context || !o_xellAddMarkerData)
        return;
    if (markers_only || !forced_mode || is_enabled())
        o_xellAddMarkerData(xell_context, frame_id, marker);
}

bool XeLL::ResolveDevice(IUnknown* source, ID3D12Device** selected)
{
    *selected = nullptr;
    if (!source) return false;
    // ReShade 6.7+ returns an owned original via this IID (OptiScaler upstream 14f8e39a, GPL-3.0).
    // 1.1.9 (janblade #408, e9fb8c73): XeLL only times frames and draws nothing ReShade has to see, so its context is
    // made on the real device behind ReShade's proxy in every load order. With ReShade loaded by OptiScaler, a context
    // on ReShade's proxy device crashed in D3D12 on the first Reflex markers after a resize (FF7 Rebirth, address -1 in
    // D3D12Core from xellAddMarkerData).
    static constexpr GUID unwrappedObject = {
        0x7f2c9a11, 0x3b4e, 0x4d6a, { 0x81, 0x2f, 0x5e, 0x9c, 0xd3, 0x7a, 0x1b, 0x42 }
    };
    Microsoft::WRL::ComPtr<IUnknown> originalDevice;
    if (source->QueryInterface(unwrappedObject, reinterpret_cast<void**>(originalDevice.GetAddressOf())) != S_OK)
        originalDevice.Reset();

    auto device = originalDevice != nullptr ? originalDevice.Get() : source;
    Microsoft::WRL::ComPtr<ID3D12Device> selectedDevice;
    HRESULT hr = device->QueryInterface(__uuidof(ID3D12Device),
                                         reinterpret_cast<void**>(selectedDevice.GetAddressOf()));
    if (hr != S_OK || selectedDevice.Get() == nullptr)
        return false;
    *selected = selectedDevice.Detach();
    return true;
}

bool XeLL::MatchesDevice(IUnknown* device)
{
    Microsoft::WRL::ComPtr<ID3D12Device> current;
    {
        std::scoped_lock lock(checked_mutex);
        if (retirement_pending.load() || !xell_context || !dx12_device)
            return false;
        dx12_device->AddRef();
        current.Attach(dx12_device);
    }
    Microsoft::WRL::ComPtr<ID3D12Device> requested;
    if (!ResolveDevice(device, requested.GetAddressOf()))
        return false;
    // Different interface pointers can name the same COM device. Compare its
    // canonical identity after the same layer selection used during init.
    Microsoft::WRL::ComPtr<IUnknown> currentIdentity, requestedIdentity;
    return current->QueryInterface(__uuidof(IUnknown),
               reinterpret_cast<void**>(currentIdentity.GetAddressOf())) == S_OK &&
           requested->QueryInterface(__uuidof(IUnknown),
               reinterpret_cast<void**>(requestedIdentity.GetAddressOf())) == S_OK &&
           currentIdentity.Get() != nullptr && currentIdentity.Get() == requestedIdentity.Get();
}

bool XeLL::init(IUnknown* pDevice)
{
    if (xell_context != nullptr)
        return MatchesDevice(pDevice);

    if (!pDevice)
    {
        LOG_ERROR("Invalid pointer");
        return false;
    }
    if (!o_xellD3D12CreateContext)
        return false;
    Microsoft::WRL::ComPtr<ID3D12Device> selectedDevice;
    if (!ResolveDevice(pDevice, selectedDevice.GetAddressOf()))
        return false;

    // Created as OptiScaler's own, it goes straight to the real XeLL. Opti's XeFG gets it too.
    auto result = InputXeLL::D3D12CreateLocalContext(selectedDevice.Get(),
                                                  (InputXeLL::xell_input_handle_t*) &xell_context) ==
                      XELL_RESULT_SUCCESS && xell_context != nullptr;

    if (!result)
    {
        // Failed creation does not transfer ownership of a valid context.
        xell_context = nullptr;
    }
    else
    {
        dx12_device = selectedDevice.Detach();
        retirement_pending = false;
    }

    return result;
}

void XeLL::deinit()
{
    TryDeinit();
}

bool XeLL::TryDeinit()
{
    // Stop new SDK work before attempting retirement. The manager must retain
    // this owner until the exact context's destruction has been acknowledged.
    retirement_pending = true;
    InvalidateCheckedMode();
    xell_context_handle_t context;
    {
        std::scoped_lock lock(checked_mutex);
        if (checked_busy)
            return false;
        checked_busy = true;
        context = xell_context;
    }

    const auto result = context == nullptr ? XELL_RESULT_SUCCESS
                        : o_xellDestroyContext ? o_xellDestroyContext(context)
                                               : XELL_RESULT_ERROR_NOT_IMPLEMENTED;
    ID3D12Device* device = nullptr;
    {
        std::scoped_lock lock(checked_mutex);
        checked_busy = false;
        if (result != XELL_RESULT_SUCCESS)
            return false;

        xell_context = nullptr;
        device = std::exchange(dx12_device, nullptr);
        simulation_start_last_id = 0;
        sleep_last_id = 0;
    }

    // The context's queried device stays owned through every rejected attempt.
    if (device != nullptr)
        device->Release();

    LOG_INFO("XeLL deinitialized");
    return true;
}

void* XeLL::get_tech_context() { return retirement_pending.load() ? nullptr : xell_context; }

void XeLL::get_sleep_status(SleepParams* sleep_params)
{
    if (retirement_pending.load() || !xell_context || !o_xellGetSleepMode)
    {
        *sleep_params = {};
        return;
    }
    xell_sleep_params_t xell_sleep_params {};
    auto result = o_xellGetSleepMode(xell_context, &xell_sleep_params) == XELL_RESULT_SUCCESS;

    sleep_params->low_latency_enabled = xell_sleep_params.bLowLatencyMode;
    sleep_params->fullscreen_vrr = true;
    sleep_params->control_panel_vsync_override = false;
}

void XeLL::set_sleep_mode(SleepMode* mode)
{
    if (mode) TryApplySleepMode(*mode);
}

void XeLL::InvalidateCheckedMode()
{
    std::scoped_lock lock(checked_mutex);
    ++checked_epoch;
    checked_mode_epoch = 0;
    checked_last_sleep.reset();
    checked_evidence.Reset(checked_epoch);
    last_low_latency_mode = last_minimum_interval_us = last_low_latency_boost = UINT32_MAX;
}

bool XeLL::HasAcceptedInterval(uint32_t interval)
{
    std::scoped_lock lock(checked_mutex);
    return !retirement_pending.load() && !checked_busy && xell_context && checked_mode_epoch==checked_epoch &&
           last_minimum_interval_us==interval;
}

XeLL::CheckedResult XeLL::TryApplySleepMode(const SleepMode& mode)
{
    xell_sleep_params_t params {};
    uint64_t epoch;
    xell_context_handle_t context;
    {
        std::scoped_lock lock(checked_mutex);
        if (retirement_pending.load() || checked_busy || !xell_context || !o_xellSetSleepMode) return {};
        low_latency_enabled = mode.low_latency_enabled;
        params.bLowLatencyMode = forced_mode || is_enabled();
        params.minimumIntervalUs = mode.minimum_interval_us;
        params.bLowLatencyBoost = mode.low_latency_boost;
        if (Config::Instance()->ForceXeLL.value_or_default()) params.minimumIntervalUs /= 2;
        if (checked_mode_epoch == checked_epoch && params.bLowLatencyMode == last_low_latency_mode &&
            params.minimumIntervalUs == last_minimum_interval_us && params.bLowLatencyBoost == last_low_latency_boost)
            return { XELL_RESULT_SUCCESS, false, true };
        epoch = checked_epoch;
        context = xell_context;
        checked_busy = true;
        checked_mode_epoch = 0;
    }
    const auto result = o_xellSetSleepMode(context, &params);
    bool currentEpoch=false;
    {
        std::scoped_lock lock(checked_mutex);
        checked_busy = false;
        currentEpoch=epoch == checked_epoch && context == xell_context;
        if (currentEpoch && result == XELL_RESULT_SUCCESS)
        {
            checked_mode_epoch = epoch;
            last_low_latency_mode = params.bLowLatencyMode;
            last_minimum_interval_us = params.minimumIntervalUs;
            last_low_latency_boost = params.bLowLatencyBoost;
        }
    }
    return { result, true, currentEpoch };
}

XeLL::CheckedResult XeLL::TrySleep(uint32_t frameId)
{
    TvCadence::Attempt attempt;
    xell_context_handle_t context;
    {
        std::scoped_lock lock(checked_mutex);
        if (retirement_pending.load() || checked_busy || markers_only || !xell_context || !o_xellSleep ||
            checked_mode_epoch != checked_epoch || (forced_mode && !is_enabled()) ||
            (checked_last_sleep && frameId <= *checked_last_sleep)) return {};
        checked_evidence.Reset(checked_epoch); // only current, exact game tuple is diagnosed
        attempt = checked_evidence.ReserveSleep(checked_epoch, frameId);
        checked_last_sleep = frameId; // a failed call still consumes this ID's sole attempt
        checked_busy = true;
        context = xell_context;
    }
    const auto result = o_xellSleep(context, frameId);
    bool currentEpoch=false;
    {
        std::scoped_lock lock(checked_mutex);
        checked_busy = false;
        currentEpoch=attempt.epoch==checked_epoch && context==xell_context;
        checked_evidence.CommitSleep(attempt, result == XELL_RESULT_SUCCESS);
    }
    return { result, true, currentEpoch };
}

XeLL::CheckedResult XeLL::TryMarker(IUnknown* device, const MarkerParams& marker)
{
    const auto phase = static_cast<unsigned>(marker.marker_type);
    if (!device || marker.frame_id > UINT32_MAX || phase >= 6) return {};
    TvCadence::Attempt attempt;
    uint64_t epoch=0;
    xell_context_handle_t context;
    {
        std::scoped_lock lock(checked_mutex);
        epoch=checked_epoch;
        if (retirement_pending.load() || checked_busy || !xell_context || !o_xellAddMarkerData) return {};
        attempt = checked_evidence.ReserveMarker(checked_epoch, static_cast<uint32_t>(marker.frame_id), phase);
        checked_busy = true;
        context = xell_context;
    }
    // Preserve the game's marker even when its order cannot earn accepted evidence.
    static constexpr xell_latency_marker_type_t phases[] = { XELL_SIMULATION_START, XELL_SIMULATION_END,
        XELL_RENDERSUBMIT_START, XELL_RENDERSUBMIT_END, XELL_PRESENT_START, XELL_PRESENT_END };
    const auto result = o_xellAddMarkerData(context, static_cast<uint32_t>(marker.frame_id), phases[phase]);
    bool currentEpoch=false;
    {
        std::scoped_lock lock(checked_mutex);
        checked_busy = false;
        currentEpoch=epoch==checked_epoch && context==xell_context;
        checked_evidence.CommitMarker(attempt, result == XELL_RESULT_SUCCESS);
    }
    return { result, true, currentEpoch };
}

TvCadence::Quality XeLL::CheckedQuality(uint32_t frameId)
{
    std::scoped_lock lock(checked_mutex);
    return checked_evidence.Quality(checked_epoch, frameId);
}

void XeLL::set_marker(IUnknown* pDevice, const MarkerParams& marker_params)
{
    if (!pDevice)
    {
        LOG_ERROR("Invalid pointer");
        return;
    }

    // The pinned XeLL API uses uint32_t frame IDs
    auto frame_id = (uint32_t) marker_params.frame_id;

    switch (marker_params.marker_type)
    {
    case MarkerType::SIMULATION_START:
        simulation_start_last_id = marker_params.frame_id;

        // Call sleep just before simulation start if sleep isn't getting called
        if (sleep_last_id + 10 < simulation_start_last_id)
            xell_sleep(frame_id);

        add_marker(frame_id, XELL_SIMULATION_START);
        break;
    case MarkerType::SIMULATION_END:
        add_marker(frame_id, XELL_SIMULATION_END);
        break;
    case MarkerType::RENDERSUBMIT_START:
        add_marker(frame_id, XELL_RENDERSUBMIT_START);
        break;
    case MarkerType::RENDERSUBMIT_END:
        add_marker(frame_id, XELL_RENDERSUBMIT_END);
        break;
    case MarkerType::PRESENT_START:
        add_marker(frame_id, XELL_PRESENT_START);
        break;
    case MarkerType::PRESENT_END:
        add_marker(frame_id, XELL_PRESENT_END);
        break;
    // case MarkerType::INPUT_SAMPLE:
    //     add_marker(marker_params.frame_id, XELL_INPUT_SAMPLE);
    // break;
    default:
        break;
    }
}

void XeLL::set_async_marker(IUnknown* pCommandQueue, const MarkerParams& marker_params)
{
    // The command queue isn't needed, XeLL inputs without an app queue send these too

    // The pinned XeLL API uses uint32_t frame IDs
    auto frame_id = (uint32_t) marker_params.frame_id;

    switch (marker_params.marker_type)
    {
    case MarkerType::OUT_OF_BAND_RENDERSUBMIT_START:
        add_marker(frame_id, (xell_latency_marker_type_t) 80860000);
        break;
    case MarkerType::OUT_OF_BAND_RENDERSUBMIT_END:
        add_marker(frame_id, (xell_latency_marker_type_t) 80860001);
        break;
    default:
        break;
    }
}

void XeLL::sleep(std::optional<uint32_t> frame_id)
{
    if (frame_id.has_value())
    {
        sleep_last_id = frame_id.value();
    }
    else
    {
        // This can either be better than sleeping in XELL_SIMULATION_START
        // or be a total mess if +1 is not correct
        sleep_last_id = simulation_start_last_id + 1;
    }

    xell_sleep((uint32_t) sleep_last_id);
}

xell_result_t XeLL::xellGetFramesReports(xell_frame_report_t* outdata) const
{
    if (retirement_pending.load() || !xell_context || !o_xellGetFramesReports)
        return XELL_RESULT_ERROR_UNKNOWN;

    return o_xellGetFramesReports(xell_context, outdata);
}
