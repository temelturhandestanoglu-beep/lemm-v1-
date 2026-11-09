#!/bin/bash
# usage: mkpatch13.sh <git-rev> <out.patch>   (pristine 1.1 -> repo rev, files in p131files.txt)
set -e
S=/tmp/claude-0/-home-claude/42861130-ea4f-5890-9f5a-15201ee58d82/scratchpad
P=/home/claude/kaynak11src/x/Lemmylevni-1.1-Tam-Kaynak
R=/home/claude/lemm-v1-
T=$(mktemp -d -p $S); out=$2; : > $out
while read -r f; do
  mkdir -p "$T/a/$(dirname $f)" "$T/b/$(dirname $f)"
  if [ -e "$P/$f" ]; then cp "$P/$f" "$T/a/$f"; fi
  git -C $R show "$1:$f" > "$T/b/$f"
  [ "$(git -C $R ls-tree "$1" -- "$f" | cut -c1-6)" = 100755 ] && chmod +x "$T/b/$f"
  ( cd $T; if [ -e "a/$f" ]; then git diff --no-index --src-prefix= --dst-prefix= "a/$f" "b/$f" || true;
    else git diff --no-index --src-prefix= --dst-prefix= /dev/null "b/$f" | sed "s#^diff --git b/$f b/$f#diff --git a/$f b/$f#" || true; fi ) >> $out
done < $S/p131files.txt
rm -rf $T
