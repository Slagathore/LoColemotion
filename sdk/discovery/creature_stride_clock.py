"""Bind the unchanged fourteen-second panel to its separately compiled controller."""

from pathlib import Path

from audit_gpu_batch_execution import same_bits
from creature_archive_location import archive_location
from creature_batch import require
from creature_gait_schedule import HERE, read
import creature_stride_duration as original
from creature_stride_duration import Batch, Cell, PROBES, STEPS, coverage, validate_bindings
import creature_stride_sweep as base

STUDY = "stride_duration_v2"
PLAN = "creature_stride_duration_design_v2.json"
PLAN_SHA = "d84f0d16c5c7b551da441d8328477ab7cf52711d2f7f402e3927252691c675fd"
ROUTE = "creature_stride_duration_route_v2.json"
FILES = {f"creature_stride_duration_b{i}_v2.json": i for i in original.BODIES}
LAYOUT = dict(zip((ROUTE, *FILES), (original.ROUTE, *original.FILES), strict=True))
GATES = [*original.GATES, ("stride-clock", "test_creature_stride_clock", 24)]
# These suites deliberately bind the twelve-second discovery image.
EARLIER = (
    ("creature-controller", "test_creature_batch", 14),
    ("gait-action", "test_creature_gait_action", 11),
    ("support-feedback", "test_creature_support_feedback", 27),
    ("preventive-stroke", "test_creature_stroke_action", 20),
    ("stride-action", "test_creature_stride_action", 23),
    ("stride-images", "test_creature_stride_images", 16),
    ("stride-repeat", "test_creature_stride_repeat", 17),
)


def design():
    require(base.digest(HERE / PLAN) == PLAN_SHA, "Changed continuation plan")
    return read(PLAN)


def scoring_file(file):
    # Preserve exactly the old role layout and evaluator. Receipts, campaigns,
    # source and images always use the new identities.
    require(file in LAYOUT, "Unassigned continuation role")
    return LAYOUT[file]


def panel(file):
    return original.panel(scoring_file(file))


def dependencies():
    sources = [HERE.parent.parent / row["path"] for row in design()["sources"]]
    names = [PLAN, ROUTE, *FILES, "creature_stride_clock.py", "test_creature_stride_clock.py"]
    return list(dict.fromkeys([*original.dependencies(), *sources, *(HERE / name for name in names)]))


def image(name):
    require(name in ("duration", "original"), "Undeclared continuation image")
    item = design()["images"][name]
    archive = archive_location(HERE.parent.parent.parent / "SporeSpore_Evidence")
    file = archive / item["path"]
    require(file.resolve(strict=True) == file and file.is_relative_to(archive)
            and file.stat().st_size == item["byte_length"] and base.digest(file) == item["sha256"],
            "Wrong continuation image")
    return file


def gate_images(c, suites):
    from creature_native import gates
    plan = design()
    earlier = plan["images"]["original"]["sha256"]
    require(base.stride_study(c) and c["study"] == STUDY and c["design_sha256"] == base.DESIGN_SHA
            and earlier == base.design()["core_sha256"]
            and plan["images"]["duration"]["sha256"] == c["core_sha256"] == plan["core_sha256"]
            and len({earlier, c["baseline_core_sha256"], c["core_sha256"], plan["prior_core_sha256"],
                     plan["ordinary_core_sha256"]}) == 5, "Continuation image roles")
    inherited = original.declaration(scoring_file(c["campaign_id"] + ".json"))
    require(c["baseline_core_sha256"] == inherited["baseline_core_sha256"]
            and suites == gates(inherited) + [GATES[-1]] and set(EARLIER).issubset(suites)
            and len(set(n for n, _, _ in suites)) == len(suites)
            and c["safety_controls"] == [dict(name=n, module=m, count=k) for n, m, k in suites],
            "Continuation gate manifest")
    return {n: (inherited["gate_images"][n] if (n, m, k) in (*base.BASELINE_TESTS, *base.FIXTURE_TESTS, *EARLIER)
                else c["core_sha256"]) for n, m, k in suites}


def declaration(file):
    from creature_native import gates
    plan = design()
    c = original.declaration(scoring_file(file))
    c.update(study=STUDY, campaign_id=file[:-5], purpose=plan["question"], predecessor=plan["predecessor"],
             core_sha256=plan["core_sha256"], stride_duration=dict(plan=PLAN, sha256=PLAN_SHA),
             decision=dict(unit=plan["unit"], stop=plan["stop"], design=PLAN),
             covered_code_path_risks=plan["risks"], not_covered=plan["excluded"])
    c["production_entrypoints"].append("sdk/discovery/creature_stride_clock.py")
    c["safety_controls"] = [dict(name=n, module=m, count=k) for n, m, k in gates(c)]
    c["gate_images"] = gate_images(c, gates(c))
    return c


def validate(c):
    file = c["campaign_id"] + ".json"
    old = scoring_file(file)
    original.validate(original.declaration(old))
    plan = design()
    fixed = original.design()
    versions = {"schema_version", "files", "sources", "predecessor", "core_sha256", "risks", "stop", "why"}
    require(same_bits(c, declaration(file)) and plan["files"] == [ROUTE, *FILES]
            and all(same_bits(plan[key], fixed[key]) for key in fixed.keys() - versions)
            and plan["predecessor"]["path"] == "sdk/discovery/creature_stride_duration_refusal_v1.json"
            and plan["predecessor"] in plan["sources"]
            and plan["images"]["original"]["sha256"] == fixed["core_sha256"],
            "Continuation changed the duration comparison")
    for source in plan["sources"]:
        path = HERE.parent.parent / source["path"]
        if source["path"] == "sdk/core/src/stride_discovery.rs":
            base.validate_pre_reach(path, source)
        else:
            require(path.stat().st_size == source["byte_length"] and base.digest(path) == source["sha256"],
                    "Changed continuation source")
    failed = read(Path(plan["predecessor"]["path"]).name)
    require(failed["images"] == plan["images"] and failed["replay"]["replayed"] == 9600
            and failed["replay"]["extended_scalar_batch"] == 480 and failed["replay"]["rejected_1680"] == 2
            and failed["withheld"] == 72 and failed["graded"] == 0 and failed["observed_starts"] == 6,
            "Unverified duration repair")


def expand(c):
    validate(c)
    cells, speeds, _ = panel(c["campaign_id"] + ".json")
    c.update(cells=cells, initial_lateral_velocities_m_s=speeds)


def expanded(file):
    c = declaration(file)
    expand(c)
    c["naconmax"] = len(c["cells"])*c["naconmax_per_world"]
    return c
