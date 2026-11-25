#pragma once
#include <cstdint>
#include <optional>

// A producer's per-output observation, never an inference from batch size or
// repeated frame IDs. The scope lives on the actual provider Present stack.
namespace ProducerFrameRole
{
enum class Provider { XeFG, Dlssg };
struct Source
{
    std::uint64_t identity=0, generation=0;
    explicit operator bool() const { return identity && generation; }
    bool operator==(const Source&) const = default;
};
class Scope
{
    inline static thread_local Scope* current_=nullptr;
    Scope* previous_;
    Provider provider_;
    Source source_;
    bool interpolated_, consumed_=false;
    static std::optional<bool> TakeScope(Scope* scope,Provider provider,Source source)
    {
        if(!scope || scope->consumed_ || scope->provider_!=provider || !source || scope->source_!=source)
            return {};
        scope->consumed_=true;
        return scope->interpolated_;
    }
  public:
    class Boundary;
    Scope(Provider provider,Source source,bool interpolated)
        :previous_(current_),provider_(provider),source_(source),interpolated_(interpolated) {current_=this;}
    ~Scope(){current_=previous_;}
    Scope(const Scope&)=delete;
    Scope& operator=(const Scope&)=delete;
    static std::optional<bool> Take(Provider provider,Source source)
    {
        // Never search an enclosing scope: a foreign nested call must not steal
        // the still-pending role of its caller. A local deferral consumes none.
        return TakeScope(current_,provider,source);
    }
};

// Preserve the exact enclosing producer while masking it from all callbacks
// during LocalPresent (overlay, COM lookup, deferred work and safety checks).
// Only actual native forwarding can consume the retained receipt. Its owner
// remains on the same thread's outer call stack for this entire boundary.
class Scope::Boundary
{
    Scope* observed_;
    Scope mask_;
  public:
    Boundary():observed_(current_),mask_(Provider::XeFG,{},false){}
    Boundary(const Boundary&)=delete;
    Boundary& operator=(const Boundary&)=delete;
    template<class ReadSource>
    std::optional<bool> ReadAndTake(Provider provider,ReadSource&& read)
    {
        const auto source=read();
        return TakeScope(observed_,provider,source);
    }
};
}
