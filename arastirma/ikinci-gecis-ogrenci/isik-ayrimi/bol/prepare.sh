#!/bin/bash
set -eu
: "${BASE:?470134b9 source root}"
: "${BRANCH:?2432a554 research subdirectory}"
mkdir -p bol/orig
export IL_PP="$BASE/third_party/mochizuki/windows/shaders/renodx-fast/il_pp.comp"
export STYLE_INCLUDE="$BASE/third_party/mochizuki/windows/shaders/rdna4/include"
cp "$BASE/third_party/mochizuki/windows/shaders/renodx-fast/"{il.comp,pair_boost.glsl} bol/orig/
cp "$BRANCH/bolgesel/bolgesel.patch" bol/orig/
cp "$BRANCH/shader/sade.patch" bol/orig/
cp bol/orig/il.comp bol/ortak.comp
patch -o bol/sade.comp bol/orig/il.comp <bol/orig/sade.patch
patch -o bol/bolgesel.comp bol/orig/il.comp < <(sed '/^--- a.*nr_renodx/,$d' bol/orig/bolgesel.patch)
sh bol/vk/build.sh
python bol/fastvk/slot/build.py
