#!/bin/sh
# usage: sheet.sh in.mp4 out.jpg times...
in=$1; out=$2; shift 2; i=0; args=""
for t in "$@"; do ffmpeg -v error -ss $t -i $in -frames:v 1 -vf scale=360:-1 -y /tmp/_f$i.png; args="$args -i /tmp/_f$i.png"; i=$((i+1)); done
ffmpeg -v error $args -filter_complex "hstack=inputs=$i" -y $out
