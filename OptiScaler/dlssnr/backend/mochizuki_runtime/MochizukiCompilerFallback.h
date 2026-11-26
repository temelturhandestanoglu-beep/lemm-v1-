#pragma once
#include "nr_pipeline_binary.hpp"
#include "nr_runtime.hpp"

namespace mzcompiler
{
// Only the explicitly selected base FP8 networks have equivalent native shader
// assets. Never turn INT4/experimental/optimized or a shared/deferred build into
// a different network to recover a compiler failure.
inline bool DriverRetrySupported(const nr::RuntimeConfig& config)
{
    return (config.network == 0 || config.network == 1) && !config.rdna3 && !config.share &&
           !config.act_arena && !config.deferred && !config.plan_only
#if NR_INT4
           && config.int4_mixed == 0
#endif
        ;
}

template <class Build, class Cancelled, class Report>
auto BuildWithCompilerFallback(const nr::RuntimeConfig& config, bool acoActive, Build&& build,
                               Cancelled&& cancelled, Report&& report) -> decltype(build())
{
    try
    {
        return build();
    }
    catch (const nr::binary::Error& error)
    {
        if (!acoActive || !DriverRetrySupported(config) || cancelled())
            throw;
        // The failed constructor has fully unwound before this catch. The same
        // closure receives the same config, weights, extent, pass count and
        // controls; only the compiler changes. A second failure propagates.
        report(error.what());
        const nr::binary::DriverCompilerScope driverCompiler;
        return build();
    }
}
} // namespace mzcompiler
