#!/usr/bin/env python3
"""Bind AF's completed visual analysis to its own immutable recordings."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import runpy

ROOT = Path('/workspace/scratch/925ea4057de6/reviews/visual_af')
REPO = Path('/workspace/scratch/2f91e6fc1137/tecmo-v9')
BUILD = Path('/tmp/tecmo-v93-runs/build_af_reuse')
EXPECTED_BIN = 'a0f4113cb75a5980f7d590414344a3d4b89c9f17aafa15ac5d3d566bace590ce'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    assert sha(BUILD / 'game.bin') == EXPECTED_BIN
    metrics = json.loads((ROOT / 'visual_metrics.json').read_text())
    assert metrics['script_sha256'] == sha(ROOT / 'analyze_visual_af.py')
    assert sum(v['frame_count'] for v in metrics['videos'].values()) == 4367
    probe = json.loads((ROOT / 'scoreboard_probe.json').read_text())
    selected = [r for r in probe['rows'] if r['frame'] >= 615]
    assert len(selected) == 78 and selected[-1]['frame'] == 692
    assert all(r['best_vertical_offset_pixels'] == 0 for r in selected)
    alignment = dict(
        schema=1, reviewed=True,
        reviewer='ChatGPT independent visual reviewer /root/loading_review',
        build='AF SAROO', video=probe['video'], video_sha256=probe['video_sha256'],
        source_measurement_script=str(ROOT / 'analyze_visual_af.py'),
        source_measurement_script_sha256=sha(ROOT / 'analyze_visual_af.py'),
        method_derived_from=str(REPO / 'docs/evidence/console_v9_2_20261130/measure_scoreboard_alignment.py'),
        analyzed_full_frame_roi_xywh=[58, 30, 90, 32], search_vertical_offsets=[-8, 8],
        reference='Last decoded frame; fixed Brazil badge in scoreboard',
        first_frame=615, last_frame=692, first_seconds=615 * 1001 / 60000,
        last_seconds=692 * 1001 / 60000, frames_checked=78,
        best_offset_histogram=dict(Counter(str(r['best_vertical_offset_pixels']) for r in selected)),
        maximum_best_rgb_difference=max(r['mean_absolute_rgb_difference'] for r in selected),
        minimum_gap_to_second_best=min(r['next_best_difference'] - r['mean_absolute_rgb_difference'] for r in selected),
        rows=selected,
        selection_reason='The BRA badge is complete at frame 615 after the partial scoreboard at 614. Its screen position stays fixed while the stadium background and camera still settle.',
        limitations=[
            'Only the Brazil badge in the normalized 640x480 software recording, over 78 frames.',
            'This is not a physical sync measurement or validation of a complete match.',
            'The camera and background continue moving in part of this interval; the selected HUD badge is the measured object.'])
    (ROOT / 'scoreboard_alignment.json').write_text(json.dumps(alignment, indent=2) + '\n')

    historical_dir = REPO / 'docs/evidence/console_v9_2_20261130/visual_w_match'
    historical_metrics = json.loads((historical_dir / 'video_metrics.json').read_text())
    historical_near = historical_metrics['near_black_intervals'][0]
    current_near = metrics['videos']['af_match_video']['near_black_intervals'][0]
    assert historical_near['frames'] == 534 and current_near['frames'] == 380
    bios = json.loads((ROOT / 'bios_visual_review.json').read_text())['af_bios']
    chain = runpy.run_path(str(REPO / 'native_cd_r03/original_boot/diagnostics/final_review/verify_chain.py'))
    bios_run = Path('/tmp/tecmo-v93-runs/af_bios')
    assert bios['reviewer'] and bios['reviewed'] is True
    assert bios['visual_endpoint'] == 'Saturn CD player'
    assert bios['game_title_visible_at_start'] is True
    assert bios['bios_cdplayer_visible_at_end'] is True
    assert bios['video_sha256'] == metrics['videos']['af_bios']['video_sha256']
    for role in ('initial_title', 'final_bios'):
        frame = bios['frames'][role]
        chain['checked_file'](chain['contained'](bios_run, frame['path']), frame['sha256'])

    all_inputs = []
    for tag, record in metrics['videos'].items():
        video = Path(record['video'])
        receipt_path = video.parent / 'run.json'
        receipt = json.loads(receipt_path.read_text())
        assert sha(video) == record['video_sha256'] == receipt['mp4']['sha256']
        assert sha(receipt_path) == record['receipt_sha256']
        assert receipt['input_images_before_run'] == receipt['input_images_after_run']
        assert receipt['cue_sha256'] == sha(BUILD / 'game.cue')
        for row in receipt['input_images_before_run']:
            input_path = Path(row['path'])
            assert input_path.parent.resolve() == BUILD.resolve()
            assert sha(input_path) == row['sha256']
        assert record['compared_all_decoded_rgb_hashes_with_existing_metrics']
        all_inputs.append(dict(
            run=tag, receipt_sha256=record['receipt_sha256'], video_sha256=record['video_sha256'],
            video_and_receipt_unchanged=True, frozen_cue_and_input_images_match=True))

    cold_rows = list(csv.DictReader((ROOT / 'af_cold_video/frame_metrics.csv').open()))
    assert cold_rows[686]['decoded_rgb_sha256'] == '6cd31624e48f7ee6732472bfbed605b552c96919cb40d31fcd8687cfa58669c2'
    assert metrics['videos']['af_cold_video']['loader_template_intervals'][0]['frames'] == 190
    for tag in ('af_select_video', 'af_view_video', 'af_match_video', 'af_bios'):
        assert not metrics['videos'][tag]['loader_template_intervals']

    summary = dict(
        schema=1, build='AF SAROO', reviewed=True,
        reviewer='ChatGPT independent visual reviewer /root/loading_review',
        bin_sha256=EXPECTED_BIN, freeze_manifest_sha256=sha(BUILD / 'freeze_manifest.json'),
        no_emulator_launched=True, no_build_launched=True,
        capture_receipts_and_original_media_modified=False,
        all_decoded_frames_checked=4367, source_identities=all_inputs,
        bootstrap=dict(
            first_full_loading_frame=707, first_full_loading_seconds=11.828483,
            last_loading_frame=896, first_frame_after_removal=897, removal_seconds=14.998317,
            loading_visible_frames=190, loading_visible_seconds=3.169834,
            first_tecmo_frame=1222, first_tecmo_seconds=20.4204,
            post_loader_near_black=dict(
                first_frame=897, last_frame=1221, frames=325, seconds=5.422083,
                strict_black_frames=323, one_pixel_exceptions=[967, 968]),
            complete_first_loader_visually_reviewed=True, progress_bar_advances=True,
            prior_white_strip=dict(
                frame=686, seconds=11.478133, approximate_seconds=1001 / 60000,
                decoded_rgb_sha256=cold_rows[686]['decoded_rgb_sha256'],
                identical_to_documented_v9_2_rgb_hash=True,
                scope='One-frame right white strip before the loader, already documented in v9.2; cause not established')),
        native_loading=dict(
            observed_in_visual_samples=False,
            all_frame_boot_loader_template_matches_outside_cold=0,
            scanned_native_transition_frames=707 + 946 + 693,
            template_scope='Detects this bootstrap design at its known position. Visual contact sheets and exact black-frame runs supplement it; no claim to OCR every possible loading design.'),
        transitions={tag: {
            'strict_black_intervals': metrics['videos'][tag]['strict_black_intervals'],
            'near_black_intervals': metrics['videos'][tag]['near_black_intervals']}
            for tag in ('af_select_video', 'af_view_video', 'af_match_video')},
        match=dict(
            teams='Brazil–USA', grass_and_stripes_visible=True, center_line_and_circle_visible=True,
            empty_black_ground_regions_seen_in_reviewed_frames=False,
            opening_camera_motion_retained=True,
            scoreboard_alignment_file=str(ROOT / 'scoreboard_alignment.json'),
            scoreboard_offset_histogram={'0': 78}, scope='Opening presentation and kickoff only'),
        historical_comparison=dict(
            reference='v9.2 W SAROO',
            reference_metrics_path=str(historical_dir / 'video_metrics.json'),
            reference_metrics_sha256=sha(historical_dir / 'video_metrics.json'),
            reference_review_path=str(historical_dir / 'observations.md'),
            reference_video_sha256=historical_metrics['video_sha256'], historical_video_redecoded=False,
            reference_teams='Brazil–Korea, as documented by the historical visual review',
            candidate_teams='Brazil–USA, visually inspected in AF',
            definition='Near-black: at most 25 pixels with any RGB component above 12',
            reference_frames=534, candidate_frames=380, observed_difference_frames=154,
            reference_seconds=8.9089, candidate_seconds=6.339667,
            observed_difference_seconds=round(8.9089 - 6.339667, 6),
            observed_reduction_percent=(534 - 380) / 534 * 100,
            controlled_same_inputs_experiment=False,
            limitations=[
                'Different opponents, captures, source states and executions; this is not a controlled route, input or clock comparison.',
                'Do not attribute the entire difference to one optimization or infer physical Saturn or SAROO times.',
                'The v9.2 V CD/MODE reference used for AE has 532 near-black frames; it is a separate profile and capture.']),
        cross_profile_observation=dict(
            ae_near_black_frames=380, af_near_black_frames=380,
            scope='The recorded opening transitions have the same measured near-black duration. Different opponents and independent runs prevent interpreting this as controlled CD/MODE versus SAROO performance parity.'),
        bios_review_file=str(ROOT / 'bios_visual_review.json'),
        bios_terminal_review='Initial Tecmo World Cup98 title and final Saturn CD player inspected; no native continuity claimed after reset',
        limitations=[
            'Normalized Mednafen framebuffer, not physical video synchronization or a physical SAROO test.',
            'No proof of every frame of every route, full match duration, all stadiums, or unrecorded controls.'])
    (ROOT / 'visual_review.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps({
        'videos': len(all_inputs), 'decoded_frames': 4367, 'scoreboard_frames': len(selected),
        'review': str(ROOT / 'visual_review.json'), 'bios_fields_and_contained_frames_checked': True}))


if __name__ == '__main__':
    main()
