#include "../OptiScaler/misc/CheckedHookTransaction.h"
#include <cassert>
#include <iostream>
#include <vector>
int main() {
 for(int failed=0;failed<=4;++failed) {
  std::vector<int> calls;
  const auto stage=[&](int n){calls.push_back(n);return failed==n?100+n:0;};
  const int result=HookSafety::CheckedTransaction([&]{return stage(1);},[&]{return stage(2);},[&]{return stage(3);},[&]{return stage(4);},[&]{calls.push_back(5);});
  const std::vector<std::vector<int>> expected{{1,2,3,4},{1},{1,2,5},{1,2,3,5},{1,2,3,4}};
  assert(calls==expected[failed]);assert(result==(failed?100+failed:0));
 }
 std::cout<<"checked hook transaction: success, begin/update/attach/commit failure PASS\n";
}
