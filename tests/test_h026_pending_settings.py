#!/usr/bin/env python3
"""Execute production CustomOptional pending/current separation on Linux."""
import argparse
import json
from pathlib import Path
import subprocess

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--repo', type=Path, required=True)
p.add_argument('--out', type=Path, required=True)
a = p.parse_args()
out = a.out.resolve()
out.mkdir(parents=True, exist_ok=True)
config = (a.repo / 'OptiScaler/Config.h').read_text()
production = config[config.index('enum HasDefaultValue'):config.index('constexpr inline int UnboundKey')]
case = r'''
#include <optional>
#include <concepts>
#include <string>
#include <utility>
#include <cassert>
PRODUCTION
int main() {
 for (bool running : {false,true}) {
  CustomOptional<bool> value(false);
  value=running;
  value.queue_for_restart(!running);
  assert(value.value_or_default()==running);
  assert(value.value_as_chosen()==!running);
  assert(value.value_for_config().value_or(false)==!running);
  value.queue_for_restart(running);
  assert(value.value_or_default()==running);
  assert(value.value_as_chosen()==running);
 }
 CustomOptional<bool> startup(false);
 startup.set_from_config(false);
 startup.set_volatile_value(true);
 startup.queue_for_restart(false);
 assert(startup.value_or_default());
 assert(!startup.value_as_chosen().value());
 CustomOptional<std::string> route("auto");
 route="present";
 route.queue_for_restart("dlssg");
 assert(route.value_or_default()=="present");
 assert(route.value_for_config()=="dlssg");
}
'''.replace('PRODUCTION', production)
source = out / 'pending.cpp'
source.write_text(case)
records = []
for name, command in [('compile', ['g++','-std=c++20','-Wall','-Wextra','-Werror',str(source),'-o',str(out/'pending')]),
                      ('run', [str(out/'pending')])]:
    result = subprocess.run(command, capture_output=True, text=True)
    (out/(name+'.log')).write_text(result.stdout+result.stderr)
    records.append({'name':name,'command':command,'exit_code':result.returncode})
    (out/'results.json').write_text(json.dumps({'commands':records,'windows_gpu_execution':False},indent=2))
    print(name, result.returncode, flush=True)
    if result.returncode:
        raise SystemExit(result.returncode)
