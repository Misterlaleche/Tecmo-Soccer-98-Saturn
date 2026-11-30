#!/usr/bin/env python3
"""Measure an existing video; never start an emulator or alter source evidence.

Black-frame measurements are descriptive. The contact sheet and selected
frames must be inspected to label BIOS transitions, bootstrap and native I/O.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import subprocess

import numpy as np
from PIL import Image, ImageDraw


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''): h.update(block)
    return h.hexdigest()


def probe(path):
    result=subprocess.run(['ffprobe','-v','error','-select_streams','v:0',
        '-show_entries','stream=width,height,avg_frame_rate,nb_frames:frame=best_effort_timestamp_time,pkt_duration_time',
        '-of','json',str(path)],capture_output=True,text=True,check=True)
    metadata=json.loads(result.stdout)
    if len(metadata.get('streams',[]))!=1 or not metadata.get('frames'):
        raise ValueError('Exactly one decoded video stream and frame timeline required')
    stream=metadata['streams'][0]
    times=[float(f['best_effort_timestamp_time']) for f in metadata['frames']]
    if any(b<=a for a,b in zip(times,times[1:])):
        raise ValueError('Frame presentation times are not strictly increasing')
    fps_n,fps_d=map(int,stream['avg_frame_rate'].split('/'))
    duration=float(metadata['frames'][-1].get('pkt_duration_time') or fps_d/fps_n)
    return stream,times,times[-1]+duration


def intervals(rows,key,times,end):
    found=[]; start=None
    for i,row in enumerate(rows+[{}]):
        if row.get(key) and start is None: start=i
        elif not row.get(key) and start is not None:
            until=times[i] if i<len(times) else end
            found.append(dict(first_frame=start,last_frame=i-1,frames=i-start,
                              start_seconds=times[start],end_exclusive_seconds=until,
                              seconds=until-times[start]))
            start=None
    return found


def review(video,out,start,end,step,extra):
    before=digest(video)
    stream,times,video_end=probe(video)
    width,height=stream['width'],stream['height']
    out.mkdir(parents=True,exist_ok=True)
    selected=set(extra)
    next_time=start
    for i,t in enumerate(times):
        if t>=next_time and t<=end:
            selected.add(i); next_time=t+step
    selected=sorted(i for i in selected if 0<=i<len(times))
    process=subprocess.Popen(['ffmpeg','-v','error','-threads','1','-filter_threads','1','-i',str(video),'-map','0:v:0',
        '-vsync','0','-f','rawvideo','-pix_fmt','rgb24','pipe:1'],stdout=subprocess.PIPE,
        stderr=subprocess.PIPE)
    rows=[]; thumbs=[]; previous=None
    for i,t in enumerate(times):
        data=process.stdout.read(width*height*3)
        if len(data)!=width*height*3:
            raise ValueError(f'Truncated decode at frame{i}; expected{len(times)} frames')
        pixels=np.frombuffer(data,dtype=np.uint8).reshape(height,width,3)
        maximum=pixels.max(axis=2)
        nonblack=int(np.count_nonzero(maximum>12))
        bright=int(np.count_nonzero(maximum>80))
        gold=int(np.count_nonzero((pixels[:,:,0]>150)&(pixels[:,:,1]>70)
                 &(pixels[:,:,2]<100)&(pixels[:,:,0]>pixels[:,:,2]+40)))
        frame_hash=hashlib.sha256(data).hexdigest()
        rows.append(dict(frame=i,seconds=t,max_channel=int(maximum.max()),
            nonblack_pixels=nonblack,bright_pixels=bright,gold_pixels=gold,
            strict_black=nonblack==0,near_black=nonblack<=25,
            identical_to_previous=frame_hash==previous,decoded_rgb_sha256=frame_hash))
        previous=frame_hash
        if i in selected:
            image=Image.fromarray(pixels)
            name=f'frame_{i:05d}.png';image.save(out/name)
            thumb=image.resize((320,240),Image.Resampling.NEAREST)
            caption=Image.new('RGB',(320,262),'#101722');caption.paste(thumb,(0,0))
            ImageDraw.Draw(caption).text((6,244),f'{i} / {t:.6f}s / lit{nonblack}',fill='white')
            thumbs.append(caption)
    extra_data=process.stdout.read(1)
    stderr=process.stderr.read().decode('utf8','replace');returncode=process.wait()
    if extra_data or returncode: raise ValueError('Decode length/exit differs: '+stderr)
    if digest(video)!=before: raise ValueError('Input video changed during read-only review')
    with (out/'frame_metrics.csv').open('w',newline='') as stream_out:
        writer=csv.DictWriter(stream_out,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    if thumbs:
        contact=Image.new('RGB',(4*320,((len(thumbs)+3)//4)*262),'#101722')
        for i,thumb in enumerate(thumbs): contact.paste(thumb,((i%4)*320,(i//4)*262))
        contact.save(out/'contact.png')
    summary=dict(schema=1,video=str(video.resolve()),video_sha256=before,
        input_unchanged=True,decoded_frames=len(rows),width=width,height=height,
        frame_rate=stream['avg_frame_rate'],end_exclusive_seconds=video_end,
        thresholds={'strict_black':'all RGB components<=12','near_black':'at most25 pixels with any RGB component>12'},
        strict_black_intervals=intervals(rows,'strict_black',times,video_end),
        near_black_intervals=intervals(rows,'near_black',times,video_end),
        selected_frames=selected,visual_acceptance=None,
        scope='Measurements from the actual frozen video. Scene identity, loading labels and whether a black interval is BIOS/SGL/CD must be reviewed separately; no emulator launched.')
    (out/'video_metrics.json').write_text(json.dumps(summary,indent=2)+'\n')
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--start',type=float,default=0)
    parser.add_argument('--end',type=float,default=35)
    parser.add_argument('--step',type=float,default=1)
    parser.add_argument('--frames',default='')
    args=parser.parse_args()
    if args.step<=0 or args.end<args.start: parser.error('Invalid contact interval')
    extra=[int(x) for x in args.frames.split(',') if x]
    result=review(args.video,args.out,args.start,args.end,args.step,extra)
    print(json.dumps({k:result[k] for k in ('video_sha256','decoded_frames','near_black_intervals')},indent=2))


if __name__=='__main__': main()
