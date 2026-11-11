#pragma once
// Queue policy inspired by janblade/OptiScaler-F5-DLSSNR-Multipass LogAsyncRule.h
// (GPL-3.0). Explicit user preferences keep their original semantics.
#include <spdlog/async.h>
#include <spdlog/async_logger.h>
#include <optional>
#include <vector>
namespace Lemmylevni::Logging {
enum class Mode { Sync, DropOldest, Block };
inline Mode ChooseMode(std::optional<bool> choice, bool file) {
    return choice ? (*choice ? Mode::Block : Mode::Sync) : (file ? Mode::DropOldest : Mode::Sync);
}
inline std::shared_ptr<spdlog::logger> MakeLogger(const char* name,
    const std::vector<spdlog::sink_ptr>& sinks, Mode mode,
    const std::shared_ptr<spdlog::details::thread_pool>& pool) {
    std::shared_ptr<spdlog::logger> logger;
    if(mode==Mode::Sync) logger=std::make_shared<spdlog::logger>(name,sinks.begin(),sinks.end());
    else logger=std::make_shared<spdlog::async_logger>(name,sinks.begin(),sinks.end(),pool,
        mode==Mode::DropOldest?spdlog::async_overflow_policy::overrun_oldest:spdlog::async_overflow_policy::block);
    logger->flush_on(mode==Mode::DropOldest?spdlog::level::err:spdlog::level::trace);
    return logger;
}
}
