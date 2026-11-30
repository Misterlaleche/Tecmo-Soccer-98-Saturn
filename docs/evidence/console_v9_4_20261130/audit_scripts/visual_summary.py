"""Combine complete results after each package MP4 passes its own receipt checks."""
from check_visible import out, root, stages, pins, digest
from decimal import Decimal
import json

rows=[];comp={}; nchecked=0
for profile,baseline in [('cd','ae'),('saroo','af')]:
    reference=root/f'reviews/visual_{baseline}/visual_metrics.json'
    old=json.loads(reference.read_text())['videos']
    comp[profile]={'v93_baseline':baseline,'baseline_metrics_sha256':digest(reference),'videos':{},'deltas':{}}
    tab=comp[profile]
    for stage in stages:
        key=f'{profile}_{stage}_video'; item=json.loads((out/key/'result.json').read_text())
        assert item['input_bin_sha256']==pins[profile] and item['decoded_frames']>0
        tab['videos'][stage]=item
        nchecked+=item['decoded_frames']
        ref=old[f'{baseline}_{stage}_video']
        if stage=='view':continue
        pairs=[('LOADING',item['loader'][0],ref['loader_template_intervals'][0])] if stage=='cold' and item['loader'] else []
        if stage=='cold':
            s=ref['loader_template_intervals'][0]['last_frame']+1
            prev=next(r for r in ref['near_black_intervals'] if r['first_frame']==s)
        else:
            prev=max(ref['near_black_intervals'],key=lambda x:x['frames'])
        if item['target_interval'] is not None:
            pairs.append(({'cold':'Posterior a LOADING','select':'Menú → selección','match':'VIEW → partido'}[stage],item['target_interval'],prev))
        for label,actual,before in pairs:
            delta=Decimal(actual['seconds'])-Decimal(str(before['seconds']))
            tab['deltas'][label]=dict(baseline_frames=before['frames'],baseline_seconds=before['seconds'],candidate_frames=actual['frames'],candidate_seconds=actual['seconds'],candidate_minus_baseline_frames=actual['frames']-before['frames'],candidate_minus_baseline_seconds=str(delta),baseline_video_sha256=ref['video_sha256'])
            rows.append('| {} | {} | {}–{} | {}–{} | {} | {} | {} | {:+.6f} |'.format(profile.upper(),label,actual['first_frame'],actual['last_frame'],actual['start_seconds'],actual['end_exclusive_seconds'],actual['frames'],actual['seconds'],before['seconds'],delta))
    # Includes the first logo onset, which also accounts for time while LOADING is visible.
    delta=tab['videos']['cold']['target_interval']; oldcold=old[f'{baseline}_cold_video']
    oldnear=next(r for r in oldcold['near_black_intervals'] if r['first_frame']==oldcold['loader_template_intervals'][0]['last_frame']+1)
    tab['logo_onset']={'first_above_near_black_frame':delta['last_frame']+1,
        'seconds':delta['end_exclusive_seconds'],'baseline_seconds':oldnear['end_exclusive_seconds'],
        'candidate_minus_baseline_seconds':str(Decimal(delta['end_exclusive_seconds'])-Decimal(str(oldnear['end_exclusive_seconds'])))}
report=dict(schema=1,frames_checked=nchecked,profiles=comp)
(out/'visible_durations.json').write_text(json.dumps(report,indent=2)+'\n')
def facts(p):
    item=comp[p]
    cold=item['videos']['cold']
    later=sum(x['frames'] for s in ('select','view','match') for x in item['videos'][s]['loader'])
    stripe=cold['stripe_frames']
    route=item['videos']['match']['teams_from_final_mca']
    logo=item['logo_onset']
    return f"* {p.upper()} — inicio de la primera imagen de Tecmo en el cuadro {logo['first_above_near_black_frame']}, PTS {logo['seconds']} s. Diferencia frente a la grabación anterior {logo['candidate_minus_baseline_seconds']} s. Detecciones de la franja derecha en el arranque: {len(stripe)}. Cuadros con el rótulo LOADING en los tres vídeos posteriores: {later}. Equipos registrados en el MCA final del vídeo del partido: {route}."
doc=['# Duraciones visibles de las imágenes finales','',
     f'Se analizaron los {nchecked} cuadros de los ocho MP4. El límite derecho de cada intervalo de PTS es exclusivo. Una diferencia negativa indica menor duración que en el vídeo de v9.3 del mismo perfil.','',
     '| Perfil | Pantalla o transición | Cuadros inclusivos | PTS de inicio y fin (s) | Cuadros | Actual (s) | v9.3 (s) | Diferencia (s) |',
     '|---|---|---|---|---:|---:|---:|---:|',*rows,'',facts('cd'),facts('saroo'),'',
     'Se usó la definición de v9.3 para casi negro, hasta 25 píxeles de los 640 × 480 con algún canal RGB superior a 12. El título de LOADING se comparó por cuadro con el área central del fotograma AE 718. La franja derecha se comprobó con la misma máscara y umbrales que la grabación diagnóstica que la detectó en el cuadro 686 de AE. El JSON conserva también los intervalos de negro estricto, los tiempos de cada último cuadro y las identidades de las imágenes, MP4, recibos y estados.','',
     'Los vídeos de cada revisión tienen sus propios estados de origen, equipos y recepción de la entrada. La tabla compara duraciones observadas en el emulador. Las mediciones por petición y las comprobaciones byte a byte del recurso MOTION se consignan por separado.']
(out/'visible_durations.md').write_text('\n'.join(doc)+'\n')
