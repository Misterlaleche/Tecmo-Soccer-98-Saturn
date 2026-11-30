#!/usr/bin/env python3
"""Bind the completed visual review to exact files; no capture or receipt edits."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import runpy

ROOT = Path('/workspace/scratch/925ea4057de6/reviews/visual_ae')
REPO = Path('/workspace/scratch/2f91e6fc1137/tecmo-v9')
BUILD = Path('/tmp/tecmo-v93-runs/build_ae_reuse')
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    metrics = json.loads((ROOT / 'visual_metrics.json').read_text())
    probe = json.loads((ROOT / 'scoreboard_probe.json').read_text())
    selected = [r for r in probe['rows'] if r['frame'] >= 605]
    assert len(selected) == 71 and all(r['best_vertical_offset_pixels'] == 0 for r in selected)
    alignment = dict(schema=1, reviewed=True, reviewer='ChatGPT independent visual reviewer /root/loading_review',
        build='AE CD/MODE', video=probe['video'], video_sha256=probe['video_sha256'],
        source_measurement_script=str(ROOT / 'analyze_visual_ae.py'),
        source_measurement_script_sha256=sha(ROOT / 'analyze_visual_ae.py'),
        method_derived_from=str(REPO / 'docs/evidence/console_v9_2_20261130/measure_scoreboard_alignment.py'),
        analyzed_full_frame_roi_xywh=[58, 30, 90, 32], search_vertical_offsets=[-8, 8],
        reference='Last decoded frame; fixed Brazil badge in scoreboard',
        first_frame=605, last_frame=675, first_seconds=605 * 1001 / 60000,
        last_seconds=675 * 1001 / 60000, frames_checked=71,
        best_offset_histogram=dict(Counter(str(r['best_vertical_offset_pixels']) for r in selected)),
        maximum_best_rgb_difference=max(r['mean_absolute_rgb_difference'] for r in selected),
        minimum_gap_to_second_best=min(r['next_best_difference'] - r['mean_absolute_rgb_difference'] for r in selected),
        rows=selected,
        selection_reason='The BRA badge is complete at605 after the partial scoreboard at604. Its screen position stays fixed while the stadium background/camera still settles.',
        limitations=['Only the Brazil badge in the normalized640x480 software recording, over71frames.',
                     'This is not a physical sync measurement or validation of a complete match.',
                     'The camera/background continues moving in part of this interval; the selected HUD badge is the measured object.'])
    (ROOT / 'scoreboard_alignment.json').write_text(json.dumps(alignment, indent=2)+'\n')
    historical_dir = REPO / 'docs/evidence/console_v9_2_20261130/visual_v_match'
    historical_metrics = json.loads((historical_dir / 'video_metrics.json').read_text())
    historical_near = historical_metrics['near_black_intervals'][0]
    current_near = metrics['videos']['ae_match_video']['near_black_intervals'][0]
    assert historical_near['frames'] == 532 and current_near['frames'] == 380
    bios = json.loads((ROOT / 'bios_visual_review.json').read_text())['ae_bios']
    chain = runpy.run_path(str(REPO / 'native_cd_r03/original_boot/diagnostics/final_review/verify_chain.py'))
    bios_run = Path('/tmp/tecmo-v93-runs/ae_bios')
    for frame in bios['frames'].values():
        chain['checked_file'](chain['contained'](bios_run, frame['path']), frame['sha256'])
    all_inputs = []
    for tag, record in metrics['videos'].items():
        video = Path(record['video']); receipt_path = video.parent / 'run.json'
        receipt = json.loads(receipt_path.read_text())
        assert sha(video) == record['video_sha256'] == receipt['mp4']['sha256']
        assert sha(receipt_path) == record['receipt_sha256']
        assert receipt['input_images_before_run'] == receipt['input_images_after_run']
        assert receipt['cue_sha256'] == sha(BUILD / 'game.cue')
        for row in receipt['input_images_before_run']:
            assert sha(Path(row['path'])) == row['sha256']
        all_inputs.append(dict(run=tag, receipt_sha256=record['receipt_sha256'],
                              video_sha256=record['video_sha256'], video_and_receipt_unchanged=True,
                              frozen_cue_and_input_images_match=True))
    cold_rows = list(csv.DictReader((ROOT / 'ae_cold_video/frame_metrics.csv').open()))
    assert cold_rows[686]['decoded_rgb_sha256'] == '6cd31624e48f7ee6732472bfbed605b552c96919cb40d31fcd8687cfa58669c2'
    summary = dict(schema=1, build='AE CD/MODE', reviewed=True,
        reviewer='ChatGPT independent visual reviewer /root/loading_review',
        bin_sha256=sha(BUILD / 'game.bin'), freeze_manifest_sha256=sha(BUILD / 'freeze_manifest.json'),
        no_emulator_launched=True, no_build_launched=True,
        capture_receipts_and_original_media_modified=False,
        all_decoded_frames_checked=4348, source_identities=all_inputs,
        bootstrap=dict(first_full_loading_frame=707, first_full_loading_seconds=11.828483,
            last_loading_frame=896, first_frame_after_removal=897, removal_seconds=14.998317,
            loading_visible_frames=190, loading_visible_seconds=3.169834,
            first_tecmo_frame=1222, first_tecmo_seconds=20.4204,
            post_loader_near_black=dict(first_frame=897, last_frame=1221, frames=325, seconds=5.422083,
                strict_black_frames=323, one_pixel_exceptions=[967, 968]),
            complete_first_loader_visually_reviewed=True, progress_bar_advances=True,
            prior_white_strip=dict(frame=686, seconds=11.478133, approximate_seconds=1001/60000,
                decoded_rgb_sha256=cold_rows[686]['decoded_rgb_sha256'],
                identical_to_documented_v9_2_rgb_hash=True,
                scope='One-frame right white strip before the loader, already documented in v9.2; cause not established')),
        native_loading=dict(observed_in_visual_samples=False,
            all_frame_boot_loader_template_matches_outside_cold=0,
            scanned_native_transition_frames=708+944+676,
            template_scope='Detects this bootstrap design at its known position. Visual contact sheets and exact black-frame runs supplement it; no claim to OCR every possible loading design.'),
        transitions={tag: {'strict_black_intervals': metrics['videos'][tag]['strict_black_intervals'],
                          'near_black_intervals': metrics['videos'][tag]['near_black_intervals']}
                     for tag in ('ae_select_video', 'ae_view_video', 'ae_match_video')},
        match=dict(teams='Brazil–Korea', grass_and_stripes_visible=True, center_line_and_circle_visible=True,
            empty_black_ground_regions_seen_in_reviewed_frames=False,
            opening_camera_motion_retained=True, scoreboard_alignment_file=str(ROOT / 'scoreboard_alignment.json'),
            scoreboard_offset_histogram={'0': 71}, scope='Opening presentation and kickoff only'),
        historical_comparison=dict(reference='v9.2 V CD/MODE',
            reference_metrics_path=str(historical_dir / 'video_metrics.json'),
            reference_metrics_sha256=sha(historical_dir / 'video_metrics.json'),
            reference_review_path=str(historical_dir / 'observations.md'),
            reference_video_sha256=historical_metrics['video_sha256'], historical_video_redecoded=False,
            reference_teams='Brazil–Korea, as documented by the historical visual review',
            candidate_teams='Brazil–Korea, visually inspected in AE',
            definition='Near-black: at most25pixels with any RGB component above12',
            reference_frames=532, candidate_frames=380, observed_difference_frames=152,
            reference_seconds=8.875533, candidate_seconds=6.339667,
            observed_difference_seconds=round(8.875533-6.339667, 6),
            observed_reduction_percent=(532-380)/532*100,
            controlled_same_inputs_experiment=False,
            limitations=['Different captures, source states and executions. Identical displayed matchup does not establish a controlled route/input/clock comparison.',
                'Do not attribute the entire difference to one optimization or infer physical Saturn times.',
                'The separate analysis_video/baseline_match_video summary is another historical capture (533 strict/534 near-black); it is not this v9.2V reference.']),
        bios_review_file=str(ROOT / 'bios_visual_review.json'),
        bios_terminal_review='Initial Tecmo World Cup98 title and final Saturn CD player inspected; no native continuity claimed after reset',
        limitations=['Normalized Mednafen framebuffer, not physical video synchronization.',
                     'No proof of every frame of every route, full match duration, all stadiums, or SAROO from these AE clips.'])
    (ROOT / 'visual_review.json').write_text(json.dumps(summary, indent=2)+'\n')
    print(json.dumps({'videos': len(all_inputs), 'decoded_frames':4348,
                      'scoreboard_frames':len(selected), 'review':str(ROOT / 'visual_review.json')}))


if __name__ == '__main__':
    main()
