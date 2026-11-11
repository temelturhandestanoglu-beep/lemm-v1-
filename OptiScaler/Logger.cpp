#include "pch.h"
#include "Logger.h"
#include "LogAsyncPolicy.h"
#include <map>
#include "Config.h"
#include <iostream>

#include "spdlog/async.h"
#include "spdlog/sinks/basic_file_sink.h"
#include "spdlog/sinks/stdout_color_sinks.h"
#include "spdlog/sinks/callback_sink.h"
#include <include/spdlog_sink/debug_sink.h>

#include "Util.h"

// Process-lifetime ownership: menu changes never join a log worker, and DLL detach
// never waits under the loader lock. Async mode pins this module because worker code
// and sink callbacks must remain mapped until process termination.
struct LogLifetime {
    std::shared_ptr<spdlog::details::thread_pool> automatic, explicitAsync;
    std::atomic<std::shared_ptr<spdlog::details::thread_pool>> publishedAutomatic;
    std::vector<std::shared_ptr<spdlog::logger>> loggers;
    std::map<std::filesystem::path, spdlog::sink_ptr> files;
};
static LogLifetime& LogState() { static auto* state=new LogLifetime; return *state; }

static bool InitializeConsole()
{
    // Allocate a console for this app
    if (!AllocConsole())
        return false;

    FILE* pFile;

    // Redirect STDIN if the console has an input handle
    if (GetStdHandle(STD_INPUT_HANDLE) != INVALID_HANDLE_VALUE)
    {
        if (freopen_s(&pFile, "CONIN$", "r", stdin) != 0)
            return false;
    }

    // Redirect STDOUT if the console has an output handle
    if (GetStdHandle(STD_OUTPUT_HANDLE) != INVALID_HANDLE_VALUE)
    {
        if (freopen_s(&pFile, "CONOUT$", "w", stdout) != 0)
            return false;
    }

    // Redirect STDERR if the console has an error handle
    if (GetStdHandle(STD_ERROR_HANDLE) != INVALID_HANDLE_VALUE)
    {
        if (freopen_s(&pFile, "CONOUT$", "w", stderr) != 0)
            return false;
    }

    // Clear the error state for each of the C++ standard streams
    std::cin.clear();
    std::cout.clear();
    std::cerr.clear();
    std::wcin.clear();
    std::wcout.clear();
    std::wcerr.clear();

    // Make C++ standard streams point to console as well.
    std::ios::sync_with_stdio();

    WaitForEnter();

    return true;
}

void WaitForEnter()
{
    if (Config::Instance()->DebugWait.value_or_default())
    {
        std::cout << "Devam etmek icin Enter tusuna basin..." << std::endl;
        std::cin.get();
    }
}

void PrepareLogger()
{
    try
    {

        if (Config::Instance()->LogToConsole.value_or_default() || Config::Instance()->LogToFile.value_or_default() ||
            Config::Instance()->LogToNGX.value_or_default() || Config::Instance()->LogToDebug.value_or_default())
        {
            if (Config::Instance()->OpenConsole.value_or_default())
                InitializeConsole();

            std::shared_ptr<spdlog::logger> shared_logger = nullptr;

            using namespace Lemmylevni::Logging;
            auto& lifetime=LogState();
            auto mode=ChooseMode(Config::Instance()->LogAsync,
                                 Config::Instance()->LogToFile.value_or_default());
            // Automatic mode must not move the game's NGX callback to another thread.
            if(!Config::Instance()->LogAsync.has_value() && Config::Instance()->LogToNGX.value_or_default())
                mode=Mode::Sync;
            std::shared_ptr<spdlog::details::thread_pool> pool;
            if(mode!=Mode::Sync) {
                HMODULE pinned=nullptr;
                if(!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
                                      reinterpret_cast<LPCWSTR>(&PrepareLogger), &pinned))
                    throw spdlog::spdlog_ex("Cannot retain asynchronous logger module");
                auto& stored=mode==Mode::DropOldest?lifetime.automatic:lifetime.explicitAsync;
                if(!stored) stored=std::make_shared<spdlog::details::thread_pool>(
                    mode==Mode::DropOldest?32768:8192,
                    mode==Mode::DropOldest?1:std::clamp(Config::Instance()->LogAsyncThreads.value_or_default(),1,16));
                pool=stored;
                if(mode==Mode::DropOldest) lifetime.publishedAutomatic.store(stored);
            }

            std::vector<spdlog::sink_ptr> sinks;

            if (Config::Instance()->LogToDebug.value_or_default())
            {
                auto debug_sink = std::make_shared<spdlog::sinks::debug_sink_mt>();
                debug_sink->set_level(spdlog::level::level_enum::trace);

#ifdef LOG_ASYNC
                debug_sink->set_pattern("%H:%M:%S.%f\t%L\t%v");
#else
                debug_sink->set_pattern("[%H:%M:%S.%f] [%L] %v");
                // file_sink->set_pattern("[%H:%M:%S.%f] [thread %t] [%L] %v");
#endif // LOG_ASYNC

                sinks.push_back(debug_sink);
            }

            if (Config::Instance()->LogToConsole.value_or_default())
            {
                auto console_sink = std::make_shared<spdlog::sinks::stdout_color_sink_mt>();
                console_sink->set_level(spdlog::level::level_enum::info);
                console_sink->set_pattern("[%H:%M:%S.%f] [%L] %v");

                sinks.push_back(console_sink);
            }

            if (Config::Instance()->LogToFile.value_or_default())
            {
                auto logPath = std::filesystem::path(Config::Instance()->LogFileName.value_or_default());

                // if just a filename is provided, log to the executable directory
                if (!logPath.has_parent_path() && !logPath.is_absolute())
                {
                    // if LogFileName is just a filename, use it with the executable directory
                    if (logPath.has_filename())
                        logPath = Util::ExePath().parent_path() / Config::Instance()->LogFileName.value_or_default();
                    else
                        logPath = Util::ExePath().parent_path() / L"OptiScaler.log";
                }
                else
                {
                    // if LogFileName is just a directory
                    if (std::filesystem::is_directory(logPath))
                        logPath = logPath / L"OptiScaler.log";

                    // if the parent folder doesn't exist, log to the executable directory instead
                    if (!std::filesystem::is_directory(logPath.parent_path()))
                        logPath = Util::ExePath().parent_path() / L"OptiScaler.log";
                }

                // Reuse the file sink across menu reconfiguration; never truncate a file
                // while an older queued logger still holds it.
                auto& cached=lifetime.files[logPath];
                if(!cached) {
                    // Configure before publication. set_pattern locks the sink;
                    // repeating it on a reused sink would wait for worker disk I/O.
                    auto created=std::make_shared<spdlog::sinks::basic_file_sink_mt>(logPath, true);
                    created->set_level(spdlog::level::level_enum::trace);
#ifdef LOG_ASYNC
                    created->set_pattern("%H:%M:%S.%f\t%L\t%v");
#else
                    created->set_pattern("[%H:%M:%S.%f] [%L] %v");
#endif
                    cached=std::move(created);
                }
                auto file_sink=cached;

                sinks.push_back(file_sink);
                if(mode==Mode::DropOldest) {
                    // Runs on the log worker, never the game's producer. Flush at
                    // most once a second while messages arrive, and on errors.
                    sinks.push_back(std::make_shared<spdlog::sinks::callback_sink_mt>(
                        [file_sink,last=std::chrono::steady_clock::now()](const spdlog::details::log_msg&) mutable {
                            const auto now=std::chrono::steady_clock::now();
                            if(now-last>=std::chrono::seconds(1)){file_sink->flush();last=now;}
                        }));
                }
            }

            auto callback_sink = std::make_shared<spdlog::sinks::callback_sink_mt>(
                [](const spdlog::details::log_msg& msg)
                {
                    if (Config::Instance()->LogToNGX.value_or_default() &&
                        State::Instance().NVNGX_Logger.LoggingCallback != nullptr &&
                        State::Instance().NVNGX_Logger.MinimumLoggingLevel != NVSDK_NGX_LOGGING_LEVEL_OFF &&
                        (State::Instance().NVNGX_Logger.MinimumLoggingLevel == NVSDK_NGX_LOGGING_LEVEL_VERBOSE ||
                         msg.level >= spdlog::level::info))
                    {
                        auto message = (char*) msg.payload.data();
                        State::Instance().NVNGX_Logger.LoggingCallback(message, NVSDK_NGX_LOGGING_LEVEL_ON,
                                                                       NVSDK_NGX_Feature_SuperSampling);
                    }
                });

            callback_sink->set_level(spdlog::level::level_enum::trace);
            callback_sink->set_pattern("[%H:%M:%S.%f] [%L] %v");

            sinks.push_back(callback_sink);

            shared_logger=MakeLogger("multi_sink_logger",sinks,mode,pool);
            shared_logger->set_level((spdlog::level::level_enum) Config::Instance()->LogLevel.value_or_default());
            lifetime.loggers.push_back(shared_logger);
            spdlog::set_default_logger(shared_logger);
            shared_logger->info("LMV-LOG mode={} queue={} dropped={} (CPU logging; not GPU timing)",
                mode==Mode::DropOldest?"auto-drop-oldest":mode==Mode::Block?"explicit-block":"sync",
                mode==Mode::DropOldest?32768:mode==Mode::Block?8192:0,pool?pool->overrun_counter():0);
        }
    }
    catch (const spdlog::spdlog_ex& ex)
    {
        std::cerr << ex.what() << std::endl;

        auto logger = spdlog::stdout_color_mt("xess");
        logger->set_pattern("[%H:%M:%S.%f] [%L] %v");
        logger->set_level((spdlog::level::level_enum) 2);
        spdlog::set_default_logger(logger);
    }
}

void CloseLogger()
{
    // Called from DllMain. Do not flush, join, invoke callbacks or destroy sinks
    // here. The process owns the retained loggers and pools until exit.
    // Abrupt exit can lose buffered log lines; diagnostic code must allow this.
}

std::size_t DroppedLogMessages()
{
    const auto pool=LogState().publishedAutomatic.load();
    return pool?pool->overrun_counter():0;
}
