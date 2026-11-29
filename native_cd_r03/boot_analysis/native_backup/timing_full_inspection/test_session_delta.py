#!/usr/bin/env python3
"""Host-only tests for repeated P1 sessions; no emulator or game-state writes."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import unittest

try:
    import verify_session_delta as verifier
except ModuleNotFoundError as exc:
    if exc.name != "verify_session_delta":
        raise
    verifier = None


def observed(clock=35934, frames=35834):
    """Hand-authored run53-shaped data; identities are synthetic test tokens."""
    return {
        "state_sha256": "a" * 64, "state_matches_receipt": True,
        "clean_exit_unchanged_inputs": True, "executed_disc_sha256": "d" * 64,
        "live_kernel_sha256": "e" * 64, "live_kernel_matches": True,
        "resume_requested": True, "resume_verified": True,
        "source_autosave_sha256": "f" * 64,
        "report": {"phase": 5, "error": 0, "reset_calls": 1,
                   "fs_init_calls": 1, "completed_reads": 179},
        "frame": {"frames": frames, "clock_counter": clock, "last_error": 0,
                  "pad_samples": frames, "pad_busy": 0, "pad_unsupported": 0},
        "input": {"magic": 0x54494e31, "poll_sequence": frames,
                  "credited_sequence": frames, "last_error": 0,
                  "coins0": 1, "coins1": 0, "coins_processed": 1,
                  "credits_awarded": 1, "starts0": 1, "starts1": 0,
                  "continues0": 0, "continues1": 0,
                  "dropped_notifications": 0, "credit_limit": 24,
                  "credits": 0, "remainder": 0},
        "stats": {"starts": 0, "continues": 0,
                  "maximum_player_duration": 18375, "minimum_player_duration": 18375,
                  "accumulated_player_duration": 18375, "session_duration": 18381},
        "elapsed_total": 18381, "backup_error": 0, "stats_id": "1a01",
        "timestamps": {"player1": 7575, "player2": 0, "session": 7575},
        "slot": 0, "dirty": 0, "selected_players": 1,
    }


def inspection(sample):
    return {"passed": True, "integrity_passed": True, "observed": sample,
            "checks": [{"name": "supplied EPR matches the audited source and build", "passed": True}],
            "expectations": [{"name": "original engine is active", "passed": True}]}


def advance(before, clock, frames):
    after = copy.deepcopy(before)
    after.update(state_sha256="b" * 64, source_autosave_sha256=before["state_sha256"])
    after["frame"].update(clock_counter=clock, frames=frames, pad_samples=frames)
    after["input"].update(poll_sequence=frames, credited_sequence=frames)
    after["report"]["completed_reads"] += 2
    return after


def start_pair():
    before = observed()
    after = advance(before, 36500, 36400)
    after["input"].update(coins0=2, coins_processed=2, credits_awarded=2, starts0=2)
    after["timestamps"].update(player1=36020, session=36020)
    return before, after


def close_pair():
    before = observed(clock=54000, frames=53900)
    before["input"].update(coins0=2, coins_processed=2, credits_awarded=2, starts0=2)
    before["timestamps"].update(player1=36020, session=36020)
    after = advance(before, 55000, 54900)
    # Second player interval 18400; session interval 18406. First is 18375/18381.
    after["stats"].update(maximum_player_duration=18400, minimum_player_duration=18375,
                           accumulated_player_duration=36775, session_duration=36787)
    after["elapsed_total"] = 36787
    return before, after


class SessionDeltaTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(verifier, "Repeated-session verifier has not been implemented")

    def evaluate(self, mode, pair):
        return verifier.compare_inspections(mode, *(inspection(x) for x in pair))

    def assert_rejected(self, mode, pair):
        result = self.evaluate(mode, pair)
        self.assertFalse(result["passed"], "unexpected acceptance in " + mode + " mode")
        self.assertTrue(any(not c["passed"] for c in result["checks"]), result)

    def test_second_start_retains_nonzero_history(self):
        result = self.evaluate("start", start_pair())
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["deltas"]["input"]["starts0"], 1)
        self.assertEqual(result["deltas"]["input"]["credits"], 0)

    def test_unchanged_attract_is_not_another_start(self):
        before = observed()
        self.assert_rejected("start", (before, advance(before, 36500, 36400)))

    def test_held_coin_without_credit_release_is_not_accepted(self):
        before, after = start_pair()
        after["input"].update(coins0=1, coins_processed=1, credits_awarded=1, credits=0)
        self.assert_rejected("start", (before, after))

    def test_start_requires_new_bounded_begin_timestamps(self):
        for stamps in ({"player1": 7575, "session": 7575},
                       {"player1": 36501, "session": 36501},
                       {"player1": 36020, "session": 36021}):
            with self.subTest(stamps=stamps):
                before, after = start_pair()
                after["timestamps"].update(stamps)
                self.assert_rejected("start", (before, after))

    def test_start_does_not_reset_or_close_previous_statistics(self):
        for field, value in (("accumulated_player_duration", 0), ("session_duration", 18382)):
            with self.subTest(field=field):
                before, after = start_pair()
                after["stats"][field] = value
                self.assert_rejected("start", (before, after))

    def test_start_allows_small_clock_wrap_and_begin_at_zero(self):
        before, after = start_pair()
        before["frame"]["clock_counter"] = 0xfffffff0
        after["frame"]["clock_counter"] = 32
        after["timestamps"].update(player1=0, session=0)
        self.assertTrue(self.evaluate("start", (before, after))["passed"])

    def test_no_p2_or_continue_activity_is_invented_as_p1_repeat(self):
        for mode, factory in (("start", start_pair), ("close", close_pair)):
            for field in ("starts1", "continues0", "continues1", "coins1", "dropped_notifications"):
                with self.subTest(mode=mode, field=field):
                    before, after = factory()
                    after["input"][field] += 1
                    self.assert_rejected(mode, (before, after))

    def test_start_requires_prior_session_and_balanced_ledger(self):
        before, after = start_pair()
        before["input"].update(starts0=0, coins0=0, coins_processed=0, credits_awarded=0)
        after["input"].update(starts0=1, coins0=1, coins_processed=1, credits_awarded=1)
        self.assert_rejected("start", (before, after))
        before, after = start_pair()
        after["input"]["credits"] = 1
        self.assert_rejected("start", (before, after))

    def test_close_accumulates_nonzero_history_and_updates_minimum_maximum(self):
        result = self.evaluate("close", close_pair())
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["inferences"]["player1"]["duration_delta"], 18400)
        self.assertEqual(result["inferences"]["player1"]["inferred_sampled_clock"], 54420)
        self.assertEqual(result["inferences"]["session"]["duration_delta"], 18406)
        self.assertEqual(result["inferences"]["session"]["inferred_sampled_clock"], 54426)
        self.assertEqual(result["inferences"]["player1"]["ticks_before_final_capture"], 580)

    def test_shorter_second_interval_changes_minimum_not_maximum(self):
        before, after = close_pair()
        after["stats"].update(maximum_player_duration=18375, minimum_player_duration=18000,
                               accumulated_player_duration=36375, session_duration=36387)
        after["elapsed_total"] = 36387
        self.assertTrue(self.evaluate("close", (before, after))["passed"])

    def test_no_actual_close_and_partial_close_are_rejected(self):
        before, after = close_pair()
        after["stats"] = copy.deepcopy(before["stats"])
        after["elapsed_total"] = before["elapsed_total"]
        self.assert_rejected("close", (before, after))
        before, after = close_pair()
        after["stats"]["session_duration"] = before["stats"]["session_duration"]
        after["elapsed_total"] = before["elapsed_total"]
        self.assert_rejected("close", (before, after))

    def test_close_rejects_bad_minimum_maximum_global_or_begin(self):
        for field, value in (("maximum_player_duration", 18375),
                             ("minimum_player_duration", 18400), ("starts", 2)):
            with self.subTest(field=field):
                before, after = close_pair()
                after["stats"][field] = value
                self.assert_rejected("close", (before, after))
        before, after = close_pair()
        after["elapsed_total"] += 1
        self.assert_rejected("close", (before, after))
        before, after = close_pair()
        after["timestamps"]["player1"] += 1
        self.assert_rejected("close", (before, after))

    def test_close_excludes_new_coin_or_new_start(self):
        for field in ("coins0", "coins_processed", "credits_awarded", "starts0"):
            with self.subTest(field=field):
                before, after = close_pair()
                after["input"][field] += 1
                self.assert_rejected("close", (before, after))

    def test_two_possible_closes_are_rejected_even_if_total_fits_capture(self):
        before, after = close_pair()
        before["frame"]["clock_counter"] = 45000  # min interval 8980; twice fits 18400.
        self.assert_rejected("close", (before, after))

    def test_clock_wrap_is_valid_without_accumulator_wrap(self):
        before, after = close_pair()
        before["timestamps"].update(player1=0xfffff000, session=0xfffff000)
        after["timestamps"] = copy.deepcopy(before["timestamps"])
        before["frame"]["clock_counter"] = 0xfffffff0
        after["frame"]["clock_counter"] = 0x30
        after["stats"].update(maximum_player_duration=18375, minimum_player_duration=4112,
                               accumulated_player_duration=22487, session_duration=22499)
        after["elapsed_total"] = 22499
        result = self.evaluate("close", (before, after))
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["inferences"]["player1"]["inferred_sampled_clock"], 0x10)

    def test_saturation_half_range_and_past_capture_are_ambiguous(self):
        before, after = close_pair()
        after["stats"]["accumulated_player_duration"] = 0xffffffff
        self.assert_rejected("close", (before, after))
        before, after = close_pair()
        after["frame"]["clock_counter"] = (before["frame"]["clock_counter"] + 0x80000000) & 0xffffffff
        self.assert_rejected("close", (before, after))
        before, after = close_pair()
        after["frame"]["clock_counter"] = 54400
        self.assert_rejected("close", (before, after))

    def test_wrong_parent_missing_resume_or_identity_is_rejected(self):
        for field, value in (("source_autosave_sha256", "c" * 64), ("resume_verified", False),
                             ("resume_requested", False), ("state_matches_receipt", False),
                             ("live_kernel_matches", False), ("live_kernel_sha256", "c" * 64),
                             ("executed_disc_sha256", "c" * 64)):
            with self.subTest(field=field):
                before, after = start_pair()
                after[field] = value
                self.assert_rejected("start", (before, after))

    def test_source_integrity_failure_is_not_hidden_by_valid_deltas(self):
        before, after = (inspection(x) for x in start_pair())
        before["checks"][0]["passed"] = False
        # Even inconsistent aggregate passed flags must not hide a failed source check.
        self.assertFalse(verifier.compare_inspections("start", before, after)["passed"])

    def test_saturated_input_counters_cannot_prove_transaction_counts(self):
        for mode, factory, old_value in (("start", start_pair, 0xfffffffe),
                                         ("close", close_pair, 0xffffffff)):
            with self.subTest(mode=mode):
                before, after = factory()
                for field in ("coins0", "coins_processed", "credits_awarded", "starts0"):
                    before["input"][field] = old_value
                    after["input"][field] = 0xffffffff
                self.assert_rejected(mode, (before, after))

    def test_close_cannot_attribute_shared_player_statistics_to_p2(self):
        before, after = close_pair()
        after["selected_players"] = 2
        self.assert_rejected("close", (before, after))
        before, after = close_pair()
        for sample in (before, after):
            sample["timestamps"]["player2"] = sample["timestamps"]["player1"]
        self.assert_rejected("close", (before, after))
        # Zero P1 begin is valid service behavior, but identical zero P2 stamp
        # makes the shared interval arithmetically ambiguous for this verifier.
        before, after = close_pair()
        before["frame"]["clock_counter"] = 18000
        after["frame"]["clock_counter"] = 19000
        for sample in (before, after):
            sample["timestamps"].update(player1=0, session=0)
        self.assert_rejected("close", (before, after))

    def test_close_rejects_session_begin_after_player_begin(self):
        before, after = close_pair()
        for sample in (before, after):
            sample["timestamps"]["session"] = 50000
        after["stats"]["session_duration"] = 22807
        after["elapsed_total"] = 22807
        self.assert_rejected("close", (before, after))

    def test_no_reset_terminal_error_or_skipped_credit_poll_is_accepted(self):
        for group, field, value in (("report", "reset_calls", 2), ("report", "phase", 255),
                                    ("report", "error", 1), ("input", "last_error", 0x6102),
                                    ("input", "credited_sequence", 123), ("frame", "frames", 1)):
            with self.subTest(group=group, field=field):
                before, after = start_pair()
                after[group][field] = value
                self.assert_rejected("start", (before, after))

    def test_exact_bios_addition_is_not_generic_unsigned_saturation(self):
        for old, delta, want in ((0xfffffff0, 0x20, 0xffffffff),
                                 (0x70000000, 0x90000001, 1), (18375, 18400, 36775)):
            with self.subTest(old=old, delta=delta):
                self.assertEqual(verifier.bios_add(old, delta), want)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(SessionDeltaTests))
    report = {"schema": 1, "passed": result.wasSuccessful(), "tests_run": result.testsRun,
              "failures": [{"test": str(case), "detail": detail} for case, detail in result.failures],
              "errors": [{"test": str(case), "detail": detail} for case, detail in result.errors],
              "scope": "Synthetic host-only snapshot and arithmetic cases; no emulator or completed runtime session is claimed.",
              "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
                                  (Path(__file__), Path(__file__).with_name("verify_session_delta.py")) if p.is_file()}}
    if args.output:
        args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ("passed", "tests_run")}))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
