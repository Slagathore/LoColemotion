"""Verify prospective inputs against both prior numerical reconstructions."""
import hashlib
import re

from creature_batch import require
from creature_command_packet import encode
from creature_command_sources import checked, verification
from run_creature_host_caps import ROOT, load


def archive_tables(plan):
    def read(field, schema):
        record = load(checked(ROOT, plan[field]))
        require(record["schema_version"] == schema and record["all_attempts_retained"]
                and record["world_build_count"] == record["solver_steps"] == 0
                and record["source_commit"] == plan["repeat_source"]
                and record["summary"]["agreement"] and record["summary"]["result"]["priority"]
                and not record["physical_acceptance_authority"], "Input projection is not independently bound")
        a,b = map(verification, record["retained"][-2:])
        prior = record["retained"][-2]
        require(b["agreement"] and b["recomputed"] == [prior["archive_relative_path"],prior["receipt"]["sha256"]]
                and b["source_commit"] == record["source_commit"]
                and encode(a["decision"]) == encode(b["decision"]) == encode(record["summary"]["result"])
                and len(b["measured"]) == 112 and encode(a["measured"]) == encode(b["measured"]),
                "Changed reconstruction")
        selected = {r["key"][1]:r for r in b["measured"] if r["key"][0] == 1}
        require(len(selected) == 96 and all(len(x["motors"]) == 8 for x in selected.values()),
                "Missing signed input")
        return selected
    caps = read("budgets","locolemotion_creature_signed_host_budgets_result_v2")
    cpu = read("inward","locolemotion_creature_cpu_inward_words_result_v1")
    require(set(caps) == set(cpu), "Motor projections use different bodies")
    return caps,cpu


def reference_projection(tables, packet):
    """Use the recorded per-motor solutions and a direct byte splice, without the XML builder."""
    case = packet["assignment"]["cell_id"]
    match = re.fullmatch(r"amplitude_(2|4)_1_([0-7])_([01])", case)
    require(match is not None, "Not a registered transfer exposure")
    b,a,s = map(int,match.groups())
    caps,cpu = tables
    roles = ("fixed27","repeat","baseline","scheduler","hold_low","rise_low","hold_mid","rise_mid")
    power = caps[case]
    stock = caps[f"amplitude_{b}_0_{a}_{s}"]
    fixed = cpu[case]
    original = packet["xml"].encode()
    raw = hashlib.sha256(original).hexdigest()
    require(packet["model_xml_sha256"] == raw == power["xml_sha256"] == fixed["xml_sha256"]
            and power["compiler_sha256"] == fixed["compiler_sha256"]
            and packet["arm"] == roles[a] and power["axes"][0] == packet["lateral_velocity_m_s"]
            and packet["lateral_velocity_m_s"] == (.0045 if s else -.0045)
            and power["axes"][1] == power["axes"][2], "Changed signed inputs")
    motors = []
    data = packet["morphology"]["morphology_spec"]["actuators"]
    applied = original
    locations = list(re.finditer(rb'<velocity\s+[^>]*?\bforcerange="([^"]+)"[^>]*>', original))
    require(len(locations) == len(data) == 8, "Unregistered XML")
    for k in range(7,-1,-1):
        c,t,f = power["motors"][k],stock["motors"][k],fixed["motors"][k]
        ratio = [.75,.75,1.,1.][k%4]
        require(c["k"] == t["k"] == f["k"] == k and c["id"] == f["id"] == t["id"] == data[k]["actuator_id"]
                and c["factor"] == f["factor"] == ratio == packet["assignment"]["motor_effectiveness"][k]
                and c["original"] == data[k]["maximum_impulse_nms"] == t["original"] == f["original_impulse"]
                and c["limit"] == ratio*c["original"] and c["mu_gain"] == f["gain"] == ratio*10
                and c["mu_force"] == float.fromhex(f["prior"]), "Actuator assignment")
        new = float.fromhex(f["candidate"])
        u,v = locations[k].span(1)
        require(list(map(float,original[u:v].split())) == [-c["mu_force"], c["mu_force"]], "Original XML bounds")
        applied = applied[:u] + ("%.17g %.17g" % (-new,new)).encode() + applied[v:]
        motors.insert(0,dict(id=f["id"],factor=ratio,desired_impulse=c["limit"],cpu_force=new,cpu_words=f["words"],
                             cpu_gain=f["gain"],rapier_stock=t["rapier"]["nearest"],
                             rapier_nearest=c["rapier"]["nearest"],rapier_force=c["rapier"]["selected"],
                             proposed_rapier_damping=c["proposed_damping_word"],
                             rapier_damping=0x41200000,jolt_impulse=c["jolt"]["selected"],jolt_gain=None))
    ratios = [m["factor"] for m in motors]
    require(hashlib.sha256(applied).hexdigest() == fixed["proposed_sha256"]
            and packet["godot_caps"] == [m["jolt_impulse"] for m in motors]
            and encode(packet["assignment"]["motor_effectiveness"]) == encode(ratios),
            "Changed projected XML, signs or caps")
    expected = dict(schema_version="locolemotion_signed_envelope_v1", cell_id=case,
                    body=b, condition=1, index=a, start=s, speed=power["axes"][0], initial_z_bits=power["axes"][1],
                    original_xml=raw,cpu_xml_sha256=fixed["proposed_sha256"],cpu_xml=applied.decode(),
                    motors=motors,measured_impulse=False,gain_equivalence=False,world_build_count=0,
                    solver_steps=0,physical_acceptance_authority=False,training_data_authority=False,
                    release_authority=False)
    return expected


def audit_projection(tables, packet):
    expected = reference_projection(tables, packet)
    require(encode(packet["envelope"]) == encode(expected), "Native motor input projection disagrees")
    return expected
