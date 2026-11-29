#!/usr/bin/env python3
"""Compile unchanged init callees for stack metadata; never replace live objects."""
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess

HERE = Path(__file__).resolve().parent
BOOT = HERE.parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    spec = importlib.util.spec_from_file_location("measurement", HERE / "measure_boot_transfer.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    build = HERE / "build/stack"; build.mkdir(exist_ok=True)
    report = json.loads((BOOT / "build_report.json").read_text())
    commands, identical, sizes = [], [], {}
    sources = ["input/twc_stv_bridge.c", "input/twc_native_input.c", "input/twc_pad.c",
               "backup/twc_native_backup.c", "common/twc_be.c"]
    paths = [HERE / "build/kernel.su"]
    for source in sources:
        old_cmd = next(c for c in report["commands"] if "-c" in c and str(BOOT / source) in c)
        old_obj = Path(old_cmd[old_cmd.index("-o") + 1])
        new_obj = build / old_obj.name
        cmd = [str(new_obj) if a == str(old_obj) else a for a in old_cmd]
        cmd.insert(cmd.index("-c"), "-fstack-usage")
        commands.append(cmd)
        run = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
        if run.returncode or "warning:" in run.stderr.lower():
            raise RuntimeError(run.stdout + run.stderr)
        old_data, old_sections = module.sections(old_obj)
        new_data, new_sections = module.sections(new_obj)
        checked = []
        for name, section in old_sections.items():
            if section[2] & 2 and section[1] != 8:
                other = new_sections[name]
                same = old_data[section[4]:section[4] + section[5]] == new_data[other[4]:other[4] + other[5]]
                assert same
                checked.append(name)
        identical.append({"source": source, "code_data_sections_identical": checked,
                          "old_object_sha256": sha(old_obj), "stack_object_sha256": sha(new_obj)})
        paths.append(new_obj.with_suffix(".su"))
    for path in paths:
        for line in path.read_text().splitlines():
            where, count, kind = line.split("\t")
            function = where.rsplit(":", 1)[1]
            if kind != "static":
                raise AssertionError("Unbounded stack usage: " + line)
            sizes[function] = int(count)
    graph = {
        "twc_kernel_boot": ["twc_bridge_init", "twc_backup_init", "stop"],
        "twc_bridge_init": ["twc_pad_init", "twc_input_init"],
        "twc_input_init": ["twc_state_publish"],
        "twc_state_publish": ["validate"],
        "validate": ["twc_read_be32"],
        "twc_backup_init": ["twc_backup_reset_stats"],
        "twc_backup_reset_stats": ["twc_backup_base"],
    }

    def maximum(name, parents=()):
        assert name not in parents, "Recursive init call graph"
        assert name in sizes, name
        children = graph.get(name, [])
        if not children:
            return sizes[name], [name]
        child_size, child_path = max((maximum(c, parents + (name,)) for c in children), key=lambda x:x[0])
        return sizes[name] + child_size, [name] + child_path

    max_bytes, path = maximum("twc_kernel_boot")
    stack_top, report_end, transfer_start = 0x002fef00, 0x002fe100, 0x002ff000
    stack_low = stack_top - max_bytes
    assert report_end < stack_low <= stack_top < transfer_start
    used = set(graph) | {c for children in graph.values() for c in children}
    result = {
        "schema": 1, "passed": True, "compiler_stack_bytes": {n:sizes[n] for n in sorted(used)},
        "source_call_graph": graph, "conservative_maximum_bytes": max_bytes,
        "maximum_path": path, "tail_calls_counted_as_nested": True,
        "stack_top": hex(stack_top), "conservative_low_address": hex(stack_low),
        "loader_report_end": hex(report_end), "transfer_start": hex(transfer_start),
        "headroom_before_report_bytes": stack_low - report_end,
        "interrupt_contract": "Existing quiesce and unchanged transition keep SR I=15, SCU masked and slave/DMA stopped until original entry; init helpers do not enable interrupts.",
        "return_contract": "Resident stub and final boot-body jump do not return. Original game owns subsequent stack and may clear/reuse the temporary page.",
        "original_callee_code_sections_identical": identical,
        "commands": commands, "runtime_or_hardware_execution": False,
    }
    (HERE / "stack_verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k:result[k] for k in ["passed", "conservative_maximum_bytes", "maximum_path", "conservative_low_address", "headroom_before_report_bytes"]}, indent=2))


if __name__ == "__main__":
    main()
