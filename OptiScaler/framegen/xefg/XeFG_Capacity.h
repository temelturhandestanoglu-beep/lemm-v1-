#pragma once
#include <algorithm>
class XeFGCapacity {
    int maximum_=1, effective_=1;
public:
    static unsigned Presented(bool queryOK,bool generated,unsigned count) {return queryOK && generated?std::max(1u,count):1u;}
    void Initialized(int queried,int initialized,bool confirmed) {
        maximum_=confirmed?std::max(1,std::min(queried,initialized)):1;effective_=1;
    }
    int Maximum() const {return maximum_;}
    int Target(int requested) const {return std::clamp(requested,1,maximum_);}
    int Effective() const {return effective_;}
    void Applied(int count,bool success) {if(success) effective_=Target(count);}
};
