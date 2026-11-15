#pragma once
namespace HookSafety {
// Publish readiness only after begin, thread update, attachment and commit succeed.
// A failed begin never opens a transaction; a failed update/attach is aborted.
template<class Begin, class Update, class Attach, class Commit, class Abort>
auto CheckedTransaction(Begin begin, Update update, Attach attach, Commit commit, Abort abort)
{
    auto result = begin();
    if (result != 0) return result;
    result = update();
    if (result != 0) { abort(); return result; }
    result = attach();
    if (result != 0) { abort(); return result; }
    return commit();
}
}
