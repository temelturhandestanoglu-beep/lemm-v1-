#pragma once
#include <mutex>
#include <utility>
namespace AmdPreSr {
// A borrowed COM reference covers the whole caller scope, including early returns.
template<class T> class QueueReference {
    T* value_=nullptr;
public:
    explicit QueueReference(T* retained=nullptr):value_(retained){}
    ~QueueReference(){if(value_)value_->Release();}
    QueueReference(const QueueReference&)=delete;
    QueueReference& operator=(const QueueReference&)=delete;
    QueueReference(QueueReference&& other) noexcept:value_(std::exchange(other.value_,nullptr)){}
    T* Get() const {return value_;}
};
template<class T> class RetainedQueue {
    mutable std::mutex mutex_;
    T* value_=nullptr;
public:
    ~RetainedQueue(){Clear();}
    void Clear(){Set(nullptr);}
    void Set(T* value){
        std::lock_guard lock(mutex_);
        if(value_==value)return;
        if(value)value->AddRef();
        auto* previous=std::exchange(value_,value);
        if(previous)previous->Release();
    }
    bool Holds(T* value) const {
        std::lock_guard lock(mutex_);
        return value_==value;
    }
    QueueReference<T> Borrow() const {
        std::lock_guard lock(mutex_);
        if(value_)value_->AddRef();
        return QueueReference<T>(value_);
    }
};
}
