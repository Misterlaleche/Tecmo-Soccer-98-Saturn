"""Serial scan of exact final MP4s using the v9.3 AE/AF metrics and original MP4 PTS."""
from pathlib import Path
from fractions import Fraction
from decimal import Decimal
import csv
import hashlib
import json
import os
import runpy
import subprocess as sp
import sys
import numpy as np
from PIL import Image, ImageDraw

out = Path(__file__).parent
runs = Path('/tmp/tecmo-v94-runs')
repo = Path('/workspace/scratch/2f91e6fc1137/tecmo-v9')
root = Path('/workspace/scratch/925ea4057de6')
reference_path = root/'reviews/visual_ae/ae_cold_video/frame_00718.png'
template = np.asarray(Image.open(reference_path).convert('RGB'),dtype=np.int16)[170:245,160:480]
pins = dict(cd='d878419782d9e7825c4d7cfcb44c3ff43be9a65bc13e7e98d2452d3a20f97d92',saroo='8d55d7501aeff13e4cad70b66389bf4ef2cda864f4c82fd7fdb9b9aba6e5e5d4')
stages = ['cold','select','view','match']

def digest(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def timebase(path):
    # MP4/H264: one sample per access unit. Demux packet times without decoding a second time.
    args = ['ffprobe','-v','error','-threads','1','-select_streams','v:0','-show_entries','stream=codec_name,width,height,nb_frames,duration_ts,time_base:packet=pts,duration','-of','json',str(path)]
    data=json.loads(sp.check_output(args))
    stream,=data['streams']
    assert [stream['codec_name'],stream['width'],stream['height']]==['h264',640,480],stream
    pts=sorted(int(p['pts']) for p in data['packets'])
    assert len(pts)==len(set(pts))==int(stream['nb_frames'])
    end=pts[0]+int(stream['duration_ts'])
    assert end>pts[-1]
    return stream,pts+[end]

def intervals(mask,pts,tb):
    def as_seconds(t):
        return Decimal(f'{float(t*tb):.6f}')
    spans=[]; start=None
    for i,yes in enumerate(mask+[False]):
        if yes and start is None: start=i
        elif not yes and start is not None:
            begin,finish=as_seconds(pts[start]),as_seconds(pts[i])
            spans.append(dict(first_frame=start,last_frame=i-1,frames=i-start,first_pts=pts[start],last_pts=pts[i-1],end_exclusive_pts=pts[i],
                    start_seconds=str(begin),last_frame_seconds=str(as_seconds(pts[i-1])),end_exclusive_seconds=str(finish),
                    seconds=str(finish-begin),exact_duration_seconds=str((pts[i]-pts[start])*tb)))
            start=None
    return spans

def scan(profile,stage):
    run=runs/f'{profile}_{stage}_video'; receipt_file=run/'run.json'
    video=run/'capture.mp4'
    receipt=json.loads(receipt_file.read_text())
    assert receipt['exit_code']==0 and receipt['inputs_unchanged_during_run'] and receipt['mp4']['sha256']==digest(video)
    assert receipt['input_images_before_run']==receipt['input_images_after_run'] and receipt['input_images_before_run'][0]['sha256']==pins[profile]
    for item in receipt['input_images_before_run']: assert digest(Path(item['path']))==item['sha256']
    assert digest(runs/f'build_{profile}_raw/game.cue')==receipt['cue_sha256']
    if stage!='cold':
        assert receipt['capture_finalized'] and receipt['resume_verified'] and receipt['original_autosave_unchanged'] and receipt['input_injection']['validated']
    native=runpy.run_path(str(repo/'native_cd_r03/original_boot/diagnostics/final_review/verify_chain.py'))
    state,=receipt['autosaves']; state_path=Path(state['path'])
    assert digest(state_path)==state['sha256']
    mem,_=native['mca_memories'](state_path)
    teams=[int.from_bytes(native['memory'](mem,k,2),'big') for k in (0x06076552,0x06076554)]
    del mem,_
    stream,pts=timebase(video); tb=Fraction(stream['time_base'])
    cmd=['ffmpeg','-nostdin','-v','error','-threads','1','-filter_threads','1','-filter_complex_threads','1','-i',str(video),'-map','0:v:0','-an','-sn','-fps_mode','passthrough','-pix_fmt','rgb24','-threads','1','-f','rawvideo','pipe:1']
    generic_dir=out.parent/'analysis_video'/run.name
    generic_metric=generic_dir/'video_metrics.json'
    generic=json.loads(generic_metric.read_text())
    assert generic['video_sha256']==receipt['mp4']['sha256'] and generic['input_unchanged'] and generic['decoded_frames']==len(pts)-1
    generic_csv=generic_dir/'frame_metrics.csv'
    with generic_csv.open(newline='') as csv_stream:
        originals=list(csv.DictReader(csv_stream))
    assert len(originals)==len(pts)-1
    cold=stage=='cold'
    if not cold:
        # Same RGB conversion before ROI crop; the generic scan already inspected
        # the full 640x480 frame. Only the loader-title test needs a second pass.
        where=cmd.index('-pix_fmt')
        cmd[where:where]=['-vf','format=rgb24,crop=320:75:160:170:exact=1']
    p=sp.Popen(cmd,stdout=sp.PIPE)
    assert p.stdout is not None
    d=out/run.name;d.mkdir(exist_ok=True)
    strict=[];near=[];loader=[];stripes=[];minmae=999.0
    picks={}; h,w=(480,640) if cold else (75,320); framecopy=bytearray(h*w*3)
    frame=np.frombuffer(framecopy,np.uint8).reshape((h,w,3)); maxima=np.empty((h,w),np.uint8)
    gold_first=None; sampling=set()
    with (d/'frames.csv').open('w',newline='') as csvfile:
        writer=csv.writer(csvfile)
        writer.writerow(['frame','pts','lit_pixels','loader_roi_mae','right_stripe'])
        for idx in range(len(pts)-1):
            n=p.stdout.readinto(framecopy); assert n==len(framecopy),(run,idx,n)
            previous=originals[idx]
            assert int(previous['frame'])==idx and abs(float(previous['seconds'])-float(pts[idx]*tb))<0.0000006
            lit=int(previous['nonblack_pixels'])
            if cold:
                np.maximum(frame[:,:,0],frame[:,:,1],out=maxima)
                np.maximum(maxima,frame[:,:,2],out=maxima)
                assert lit==int(np.count_nonzero(maxima>12))
            roi=frame[170:245,160:480] if cold else frame
            mae=float(np.abs(roi.astype(np.int16)-template).mean())
            yes=mae<=2.0
            strict.append(lit==0);near.append(lit<=25);loader.append(yes);minmae=min(minmae,mae)
            stripe=False
            if cold and int(maxima[:,:570].max())<16 and int(maxima[16:464,582:].max())>200:
                band=frame[16:464,582:]
                stripe=bool(np.mean((band[:,:,0]>200)&(band[:,:,1]>200)&(band[:,:,2]>200))>.94)
            if stripe: stripes.append(idx)
            writer.writerow([idx,pts[idx],lit,format(mae,'.6f'),int(stripe)])
            if yes and (idx==0 or not loader[idx-1]):
                gold_first=idx; sampling.add(idx)
            if idx and loader[idx-1] and not yes: sampling.add(idx)
            if idx and near[idx-1] and not near[idx] and (stage!='cold' or gold_first is not None):
                sampling.update([idx,idx+15,idx+35])
            if idx==0 or idx==len(pts)-2: sampling.add(idx)
            if cold and idx in sampling:
                picks[idx]=Image.fromarray(frame).resize((256,192),Image.Resampling.NEAREST)
    assert not p.stdout.read(1) and p.wait()==0
    st,nb,ld=[intervals(mask,pts,tb) for mask in (strict,near,loader)]
    highlighted=None
    if stage=='cold' and ld:
        highlighted=next((x for x in nb if x['first_frame']==ld[0]['last_frame']+1),None)
    elif stage in ('select','match'): highlighted=max(nb,key=lambda x:x['frames'],default=None)
    if stage=='cold' and highlighted:
        keys=[0,ld[0]['first_frame'],ld[0]['last_frame']+1,highlighted['last_frame']+1,highlighted['last_frame']+16,highlighted['last_frame']+36,len(pts)-2]
    elif highlighted:
        keys=[0,highlighted['last_frame']+1,highlighted['last_frame']+16,highlighted['last_frame']+36,len(pts)-2]
    else: keys=sorted(picks)
    keys=list(dict.fromkeys(i for i in keys if i in picks))
    if keys:
        im=Image.new('RGB',(3*256,((len(keys)+2)//3)*216),'#161820');draw=ImageDraw.Draw(im)
        for j,i in enumerate(keys):
            x=(j%3)*256;y=(j//3)*216
            im.paste(picks[i],(x,y));draw.text((x+4,y+194),f'{i}   {float(pts[i]*tb):.6f}s',fill='white')
        im.save(d/'boundaries.png')
    result=dict(profile=profile,stage=stage,input_bin_sha256=pins[profile],mp4_sha256=receipt['mp4']['sha256'],input_bin_verified=True,
                receipt_sha256=digest(receipt_file),final_mca_sha256=state['sha256'],source_mca_sha256=receipt.get('source_autosave_sha256'),
                teams_from_final_mca=teams,mp4_stream=stream,decoded_frames=len(pts)-1,strict_black=st,near_black=nb,
                loader=ld,min_loader_mae=minmae,stripe_frames=stripes,target_interval=highlighted,
                per_frame_csv_sha256=digest(d/'frames.csv'),generic_csv_sha256=digest(generic_csv),generic_metrics_sha256=digest(generic_metric),
                stripe_test_scope=('all decoded cold frames' if cold else 'pre-loader stripe test applies to cold video'),template_sha256=digest(reference_path),
                method='Full decoded RGB24, inclusive zero-based frame numbers. Near-black <=25 pixels with any channel >12. Strict black has zero such pixels. Loader title ROI x160..479 y170..244 has mean absolute RGB error <=2 against complete AE loader. Stripe requires >94% RGB-white (>200 every channel) at x582..639 y16..463 and max channel <16 on x0..569. Sorted integer H264/MP4 sample PTS paired with original presentation frames via passthrough. Durations use exclusive next PTS. Each SHA and final MCA refer to the current capture.')
    (d/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(profile,stage,'frames',len(pts)-1,'loader',[(x['first_frame'],x['last_frame'],x['seconds']) for x in ld], 'target',highlighted,'right stripe',stripes,'teams',teams,flush=True)

if __name__=='__main__':
    scan(sys.argv[1],sys.argv[2])
