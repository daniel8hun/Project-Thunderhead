#!/bin/bash
# Draft trailer (30 Nov). Sources: A = 19:35 ambience test (1080p60), B = Video_Project_7 (720p30).
set -e
U=/mnt/user-data/uploads; A=$U/War_Thunder_2026_11_30_-_19_35_10_03.mp4; B=$U/Video_Project_7.mp4
FB=/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf; FL=/usr/share/fonts/truetype/dejavu/DejaVuSans-ExtraLight.ttf
P=parts; rm -f $P/*; n=0
V="-c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p -r 30 -c:a aac -b:a 192k -ar 48000 -ac 2"
clip() {  # src start dur [lower-third text]
  n=$((n+1)); local d=$3; local txt="${4:-}"; local tf=""
  if [ -n "$txt" ]; then tf=",drawtext=fontfile=$FB:text='$txt':x=(w-tw)/2:y=h*0.14:fontsize=46:fontcolor=white:shadowcolor=black@0.8:shadowx=3:shadowy=3:alpha='if(lt(t,0.3),t/0.3,if(gt(t,$d-0.4),($d-t)/0.4,1))'"; fi
  ffmpeg -v error -y -ss $2 -t $d -i $1 -vf "scale=1920:1080:flags=lanczos,fps=30,eq=contrast=1.08:saturation=1.12,fade=t=in:st=0:d=0.12,fade=t=out:st=$(echo "$d-0.12"|bc):d=0.12$tf" \
    -af "afade=t=in:d=0.1,afade=t=out:st=$(echo "$d-0.15"|bc):d=0.15" $V $P/$(printf %02d $n).mp4
}
card() {  # dur line1 [line2] - black card over a low rumble
  n=$((n+1)); local d=$1
  local l2=""; [ -n "${3:-}" ] && l2=",drawtext=fontfile=$FL:text='$3':x=(w-tw)/2:y=h/2+60:fontsize=40:fontcolor=white@0.85:alpha='min(1,t/0.5)'"
  ffmpeg -v error -y -f lavfi -i "color=black:s=1920x1080:r=30:d=$d" -f lavfi -i "anoisesrc=color=brown:amplitude=0.06:d=$d:r=48000" \
    -vf "drawtext=fontfile=$FB:text='$2':x=(w-tw)/2:y=h/2-50:fontsize=84:fontcolor=white:alpha='if(lt(t,0.4),t/0.4,if(gt(t,$d-0.4),($d-t)/0.4,1))'$l2" \
    -af "afade=t=in:d=0.3,afade=t=out:st=$(echo "$d-0.3"|bc):d=0.3" -shortest $V $P/$(printf %02d $n).mp4
}
card 2.6 "ONE TANK." "and a whole war around it"
clip $A 144.5 3.0 "ARCTIC  -  1990  -  HISTORICAL MATCHING"
clip $A 149.0 3.5 "THEY FLY OVER YOU"
clip $A 22.5 5.2
clip $B 86.0 3.0
card 2.0 "THE SKY IS NOT EMPTY."
clip $A 66.0 3.8
clip $A 77.0 2.8
clip $A 89.5 2.6 "FLARES"
clip $A 101.0 2.2 "DOGFIGHTS"
clip $A 110.0 3.0
clip $A 122.0 4.0
clip $A 140.0 3.6
clip $B 157.0 2.2
clip $B 121.0 2.6
card 4.5 "LOWPASS" "battles for Ask3lad’s Test Drive  -  offline, solo"
ls $P/*.mp4 | sed "s/^/file '/;s/$/'/" > list.txt
ffmpeg -v error -y -f concat -safe 0 -i list.txt -c copy trailer_draft.mp4
ffprobe -v error -show_entries format=duration,size -of csv=p=0 trailer_draft.mp4
