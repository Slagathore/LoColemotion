"""M1 family separation and a one-use private commitment. No simulation or training."""

import hashlib
import itertools
import json
from pathlib import Path
import secrets
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PROTOCOL = HERE / "creature_challenge_protocol_v1.json"
HISTORY = HERE / "creature_challenge_exposures_v1.json"
SOURCE = HERE / "creature_challenge.py"
CONTROLS = HERE / "test_creature_challenge.py"
RECEIPT = HERE / "creature_challenge_reservation_v1.json"
ARCHIVE = ROOT.parent / "SporeSpore_Evidence"
ATTEMPT = "sdk2-m1-family-reservation-v1"
AXES = ("torso_length_scale", "torso_width_scale", "upper_length_fraction", "hip_span_scale", "foot_radius_scale")
MASS = "front_limb_mass_scale"
BOUNDS = ((.90,1.10), (.90,1.10), (.48,.55), (.90,1.10), (.90,1.10))
SPLITS = {"development":40, "training":60, "calibration":70, "confirmation":80, "final":100}
SCOPE = dict(subsystem="adaptation", engine_scope="3e", authority_mode="prospective_development",
             question_class="development")
FIXTURES = ("10000","44444","44454","99998","99999","45678")
RANGES = dict(disposable_fixtures=["00000-00999",*FIXTURES], explorer_inclusive=[0,16383], shell_inclusive=[1,2048], corners=True, reference_axis_star=True)


def require(predicate, label):
    if not predicate:
        raise ValueError(label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode("utf-8")


def read(f):
    return json.loads(f.read_bytes())


def pin(f):
    return dict(path=f.relative_to(ROOT).as_posix(), sha256=digest(f.read_bytes()), byte_length=f.stat().st_size)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode().strip()


def coordinate(values):
    require(len(values) == len(AXES) and all(type(x) in (float, int) and lo <= x <= hi
            for x, (lo, hi) in zip(values, BOUNDS, strict=True)), "M1 geometry")
    return tuple((x-lo)/(hi-lo) for x, (lo, hi) in zip(values, BOUNDS, strict=True))


def family(values):
    return "".join(str(min(9, int(x*10))) for x in coordinate(values))


def split(key):
    require(type(key) is str and len(key) == 5 and key.isascii() and key.isdigit(), "M1 family")
    v = int(digest(("m1-family-v1/"+key).encode())[:16], 16) % 100
    return next(k for k, end in SPLITS.items() if v < end)


def exclusion(values):
    # Also block neighboring cells if a historical point was near the edge.
    options = [[str(i) for i in range(10) if (i+.26)/10-.050000000001 <= x <= (i+.74)/10+.050000000001]
               for x in coordinate(values)]
    return {"".join(indices) for indices in itertools.product(*options)} | {family(values)}


def geometries(obj):
    if isinstance(obj, list):
        for v in obj:
            yield from geometries(v)
    if isinstance(obj, dict):
        if all(k in obj for k in AXES):
            values = tuple(obj[k] for k in AXES)
            if all(type(x) in (int, float) and lo <= x <= hi for x, (lo, hi) in zip(values, BOUNDS, strict=True)):
                yield values
        for v in obj.values():
            if isinstance(v, (dict, list)):
                yield from geometries(v)


def shell(index):
    # Same five geometry coordinates as the historical shell, ignoring mass.
    result = []
    for base, c, lo, hi in [(2,1,.9,1.1), (3,1,.9,1.1), (5,18/35,.50,.55),
                             (7,1,.9,1.1), (11,1,.975,1.1)]:
        n, inv, unit = index, 0., 1./base
        while n:
            inv += (n % base)*unit
            n //= base
            unit /= base
        t = 2*inv-1
        result.append(c + .25*(1+(index-1)%4)*t*((c-lo) if t < 0 else (hi-c)))
    return tuple(result)


def explorer(seed):
    if seed == 169:
        return shell(169)
    return tuple(lo+(hi-lo)*(int(digest(f"explorer-v1:{seed}:{key}".encode())[:8],16)/4294967295)
                 for (lo,hi),key in zip(BOUNDS, AXES, strict=True))


def excluded(points):
    """Conservative geometry exclusions only. Never inspect historical outcomes."""
    banned = set(FIXTURES) | {f'{i:05d}' for i in range(1000)}
    for v in itertools.chain(points, itertools.product(*BOUNDS),
                              map(explorer, range(16384)), map(shell, range(1,2049))):
        banned.update(exclusion(v))
    for ref in exclusion((1.,1.,18/35,1.,1.)):
        for axis in range(5):
            banned.update(ref[:axis]+str(i)+ref[axis+1:] for i in range(10))
    return banned


def historical_exposure(commit):
    require(len(commit) == 40 and git("rev-parse", commit+"^{commit}") == commit, "Exposure commit")
    names = git("grep", "-lz", "-e", AXES[0], commit, "--", "*.json").split("\0")
    files, seen = [], set()
    for obj in filter(None, names):
        require(obj.startswith(commit+":"), "Public exposure object")
        content = subprocess.check_output(["git", "cat-file", "blob", obj], cwd=ROOT)
        points = set(geometries(json.loads(content)))
        if points:
            files.append(dict(path=obj.partition(":")[2], blob_sha256=digest(content), distinct_geometries=len(points)))
            seen.update(points)
    banned = excluded(seen)
    require(seen and banned, "Empty exposure inventory")
    generators = ["sdk/explorer/showcase_model.py", "scripts/lab/gait/physical_quadruped_proportion_spec_v2.gd",
                  "scripts/lab/gait/qsdk_r05e_exact_finite_morphology_spec.gd"]
    refs = {f:digest(subprocess.check_output(["git","show",commit+":"+f], cwd=ROOT)) for f in generators}
    return dict(schema_version="locolemotion_m1_public_exposure_inventory_v1", ledger_scope=SCOPE,
        source_commit=commit, files=files, public_geometry_axes=sorted(map(list,seen)), public_distinct=len(seen),
        procedural_ranges=RANGES, generator_sources=refs, excluded_count=len(banned),
        exclusion_sha256=digest(encoded(sorted(banned))),
        limits="Bound public JSON plus conservative procedural exclusions. Additional histories require reconciliation before evaluation.",
        full_historical_clearance=False, challenge_execution_authority=False)


def bans(history):
    result = excluded(history["public_geometry_axes"])
    require(history["procedural_ranges"] == RANGES and history["excluded_count"] == len(result)
            and history["exclusion_sha256"] == digest(encoded(sorted(result)))
            and history["challenge_execution_authority"] is False, "Exposure inventory drift")
    return result


def validate(plan):
    require(plan["ledger_scope"] == SCOPE and plan["family"]["split_upper_exclusive"] == SPLITS
            and plan["family"]["bins"] == 10 and plan["family"]["inner_fraction"] == [.26,.74]
            and plan["family"]["minimum_normalized_linf"] == .05
            and tuple(tuple(plan["axes"][k]) for k in AXES) == BOUNDS and plan["axes"][MASS] == [.9,1.1],
            "M1 split contract")
    require(plan["budget"]["bodies"] == 100 and plan["generator"]["mass_strata"] == 10
            and plan["generator"]["bodies_per_stratum"] == 10
            and plan["engines"] == ["mujoco_cpu","rapier_parry","godot_jolt"]
            and plan["arms"] == ["tier1","tier2_memory_off","tier3_memory_on"]
            and plan["extra_arms"] == ["fixed_27","memory_reset","shuffled_history"]
            and plan["starts_m_s"] == [-.005,-.0025,0,.0025,.005]
            and plan["conditions"] == dict(nominal=[1.]*8, left_075=[.75,.75,1,1,.75,.75,1,1])
            and plan["budget"]["primary_trials"] == plan["budget"]["extra_trials"] == 9000
            and plan["budget"]["simulated_seconds_all"] == 18000*plan["budget"]["seconds_per_trial"] == 216000
            and plan["primary_arm"] == "tier3_memory_on", "M1 trial denominator or arms")
    evaluation = plan["evaluator"]
    require(evaluation["post_budget_planar_error_max_m_s"] == .10 and evaluation["command_m_s"] == [.20,0]
            and evaluation["maximum_joint_limit_violations"] == 0 and evaluation["minimum_height_m"] == .25
            and evaluation["maximum_tilt_rad"] == .6 and evaluation["minimum_ground_contact_steps"] == 1
            and evaluation["minimum_nonzero_force_steps"] == 1 and evaluation["maximum_torso_contact_steps"] == 0
            and evaluation["maximum_safe_no_actuation_steps"] == 0, "Challenge safety or tracking drift")
    require(all(plan[key] is False for key in ("physical_acceptance_authority","release_authority",
            "equivalence_authority","training_data_authority","challenge_execution_authority")),
            "Reservation cannot grant evaluation or training authority")


def eligible_keys(role, banned):
    require(role in SPLITS, "Unknown split")
    for i in range(100000):
        key = f"{i:05d}"
        if key not in banned and split(key) == role:
            yield key


def make_geometry(key, entropy):
    # Adjacent interiors are at least .052 apart on one normalized axis.
    split(key)
    result = {}
    for digit, (lo, hi), name in zip(key, BOUNDS, AXES, strict=True):
        v = int(digest(entropy + b"/coordinate/" + key.encode() + b"/" + name.encode())[:12], 16)
        u = (int(digit) + .26 + .48*(v+.5)/2**48)/10
        result[name] = lo + u*(hi-lo)
    return result


def admit(descriptor, role, banned):
    values = tuple(descriptor[a] for a in AXES)
    key = family(values)
    require(key not in banned and split(key) == role and type(descriptor[MASS]) in (float, int)
            and .9 <= descriptor[MASS] <= 1.1
            and all(.25999999999 <= 10*u-int(i) <= .74000000001
                    for u, i in zip(coordinate(values), key, strict=True)), "Crossed split or unsafe family")
    return key


def commitment(entropy, banned):
    """Return commitments and counts only. Never emit a hidden descriptor."""
    require(type(entropy) is bytes and len(entropy) == 32, "Reservation entropy size")
    pool = eligible_keys("final", banned)
    keys = sorted(pool, key=lambda v: digest(entropy+b"/rank/"+v.encode()))[:100]
    require(len(keys) == len(set(keys)) == 100, "Final family capacity")
    rows = []
    for i, k in enumerate(keys):
        label = digest(entropy+b"/label/"+k.encode())
        v = int(digest(entropy+b"/mass/"+k.encode())[:12], 16)
        row = dict(schema_version="sporespore_bounded_quadruped_descriptor_v1",
                   morphology_id="m1_"+label[:24], **make_geometry(k, entropy))
        row[MASS] = .90 + .02*(i//10 + (v+.5)/2**48)
        require(admit(row, "final", banned) == k, "Sealed split invalid")
        rows.append(row)
    rows.sort(key=lambda d: d["morphology_id"])
    require(len({x["morphology_id"] for x in rows}) == 100, "Sealed IDs not unique")
    return dict(seed_commitment=digest(entropy), ordered_cohort_commitment=digest(encoded(rows)),
                family_count=100, stratum_counts=[10]*10, emitted_descriptors=0)


def mass_pilot_families(banned):
    """A public, deterministic development draw independent of hidden material."""
    salt = b"m1-mass-development-v1"
    cells = {}
    for key in eligible_keys("development", banned):
        octant = tuple(d >= "5" for d in key[:3])
        candidate = (digest(salt+b"/rank/"+key.encode()), key)
        if octant not in cells or candidate < cells[octant]:
            cells[octant] = candidate
    require(len(cells) == 8, "Development geometry capacity")
    return [make_geometry(cells[k][1], salt) for k in sorted(cells)]


def tally_fixture(rows, bodies, starts, engines):
    """One arm and condition only. A rehearsal has zero evaluation authority."""
    require(len(bodies) == len(set(bodies)) == 100 and len(starts) == len(set(starts)) == 5
            and len(engines) == len(set(engines)) == 3, "Challenge rehearsal axes")
    keys = set(itertools.product(bodies, starts, engines))
    table = {}
    for b,s,e,v in rows:
        require((b,s,e) in keys and (b,s,e) not in table
                and v in ("passed","failed","unsupported","invalid","refused"), "Crossed or duplicate challenge trial")
        table[b,s,e] = v
    good = {e:{b for b in bodies if all(table.get((b,s,e)) == "passed" for s in starts)} for e in engines}
    return dict(denominator=100, missing=len(keys)-len(table),
        by_disposition={v:list(table.values()).count(v) for v in ("passed","failed","unsupported","invalid","refused")},
        per_engine={e:len(good[e]) for e in engines}, intersection=len(set.intersection(*good.values())),
        complete=len(keys) == len(table) and set(table.values()) <= {"passed","failed"},
        challenge_execution_authority=False, release_authority=False)


def authority():
    require(Path(git("rev-parse","--show-toplevel")).resolve() == ROOT
            and git("remote","get-url","origin") == "https://github.com/Slagathore/LoColemotion.git"
            and git("config","core.hooksPath") == ".githooks" and git("branch","--show-current") == "main"
            and not git("status","--short"), "Reservation requires clean authoritative main")
    commit = git("rev-parse","HEAD")
    require(commit == git("rev-parse","origin/main") == git("ls-remote","origin","refs/heads/main").split()[0],
            "Live revision mismatch")
    return commit


def protect_seed(data, *, reopening=False):
    """DPAPI is user scoped. Do not use flags that widen account access."""
    import ctypes as C
    from ctypes import wintypes as W
    require(sys.platform == "win32" and type(data) is bytes
            and (len(data) > 32 if reopening else len(data) == 32), "Sealed storage input")

    class Blob(C.Structure):
        _fields_ = [("cbData", W.DWORD), ("pbData", C.POINTER(C.c_ubyte))]

    api = C.WinDLL("crypt32", use_last_error=True)
    call = api.CryptUnprotectData if reopening else api.CryptProtectData
    call.argtypes = [C.POINTER(Blob), C.c_void_p, C.POINTER(Blob), C.c_void_p, C.c_void_p,
                     W.DWORD, C.POINTER(Blob)]
    call.restype = W.BOOL
    free = C.WinDLL("kernel32", use_last_error=True).LocalFree
    free.argtypes = [C.c_void_p]
    free.restype = C.c_void_p
    payload = (C.c_ubyte*len(data)).from_buffer_copy(data)
    arg, out = Blob(len(data), payload), Blob()
    try:
        if not call(C.byref(arg), None, None, None, None, 1, C.byref(out)):
            raise C.WinError(C.get_last_error())
        require(out.cbData == 32 if reopening else out.cbData > 32, "Unexpected storage length")
        return C.string_at(out.pbData, out.cbData)
    finally:
        C.memset(payload, 0, len(payload))
        if out.pbData:
            C.memset(out.pbData, 0, out.cbData)
            free(out.pbData)


def recount(seed, banned, proof):
    """Second implementation, used once inside the owner before sealing."""
    def rank(s):
        return hashlib.sha256(seed+b"/"+s.encode()).digest()
    population = []
    for k in range(99999,-1,-1):
        key = str(k).zfill(5)
        prefix = hashlib.sha256(b"m1-family-v1/"+key.encode()).digest()[:8]
        if key not in banned and int.from_bytes(prefix,"big") % 100 >= 80:
            population.append((rank("rank/"+key),key))
    rows = []
    for pos, (_,key) in enumerate(sorted(population)[:100]):
        item = {"schema_version":"sporespore_bounded_quadruped_descriptor_v1",
                "morphology_id":"m1_"+rank("label/"+key).hex()[:24]}
        for i, name in enumerate(AXES):
            lo, hi = BOUNDS[i]
            v = int.from_bytes(rank("coordinate/"+key+"/"+name)[:6],"big")
            item[name] = lo + ((int(key[i])+.26+.48*(v+.5)/(1<<48))/10)*(hi-lo)
        v = int.from_bytes(rank("mass/"+key)[:6],"big")
        item[MASS] = .90 + .02*(pos//10+(v+.5)/(1<<48))
        rows.append(item)
    rows.sort(key=lambda row: row["morphology_id"])
    require(len(rows) == 100 and digest(encoded(rows)) == proof["ordered_cohort_commitment"]
            and digest(seed) == proof["seed_commitment"], "Independent commitment mismatch")
    return dict(cohort_digest_matches=True, verified_families=len(rows), exported_rows=0)


def reserve():
    commit = authority()
    validate(read(PROTOCOL))
    history = read(HISTORY)
    require(history == historical_exposure(history["source_commit"]), "Public exposure inventory mismatch")
    require(not RECEIPT.exists() and ARCHIVE.is_dir() and not (ARCHIVE / ATTEMPT).exists(),
            "Reservation absent storage or consumed")
    files = (PROTOCOL, HISTORY, SOURCE, CONTROLS)
    pins = [pin(f) for f in files]
    import ctypes as C
    from ctypes import wintypes as W
    from run_contact_sequence_native_v2 import jobs
    create = jobs.api("CreateMutexW", [C.c_void_p, W.BOOL, W.LPCWSTR], W.HANDLE)
    release = jobs.api("ReleaseMutex", [W.HANDLE])
    handle = jobs.checked(create(None, False, r"Global\SporeSpore.Locomotion.PhysicalConformance.Serial.v1"))
    acquired = False
    try:
        require(jobs.wait(handle, 0) == 0, "Concurrent project operation")
        acquired = True
        folder = ARCHIVE / ATTEMPT
        folder.mkdir()

        def write(name, data):
            with (folder/name).open("xb") as stream:
                stream.write(data)

        declaration = dict(schema_version="locolemotion_m1_challenge_reservation_v1",
            source_commit=commit, ledger_scope=SCOPE, source_pins=pins, archive_relative_path=ATTEMPT,
            world_build_count=0, solver_steps=0, trained=False, evaluated=False,
            challenge_execution_authority=False, training_data_authority=False, release_authority=False)
        write("declaration.json", encoded(declaration))
        try:
            test = subprocess.run([sys.executable,"-B","-m","unittest","-v",CONTROLS.stem],
                                  cwd=ROOT, capture_output=True, timeout=180)
            write("stdout.log",test.stdout)
            write("stderr.log",test.stderr)
            require(test.returncode == 0 and b"Ran 19 tests" in test.stderr and test.stderr.rstrip().endswith(b"OK"),
                    "Split controls refused")
            require(authority() == commit and [pin(f) for f in files] == pins, "Reservation drift")
            gate = dict(controls=19, declaration_sha256=digest((folder/"declaration.json").read_bytes()),
                        stdout_sha256=digest(test.stdout), stderr_sha256=digest(test.stderr), ok=True)
            write("gate-receipt.json", encoded(gate))
            claim = dict(attempt_id=ATTEMPT, source_commit=commit, gate_sha256=digest(encoded(gate)))
            write("consumed.json", encoded(claim))
            entropy = secrets.token_bytes(32)
            sealed = protect_seed(entropy)
            write("private-seed.dpapi", sealed)
            forbidden = bans(history)
            proof = commitment(entropy, forbidden)
            review = recount(protect_seed((folder/"private-seed.dpapi").read_bytes(), reopening=True),
                             forbidden, proof)
            write("independent-audit.json", encoded(review))
            require(authority() == commit and [pin(f) for f in files] == pins, "Sealing drift")
            receipt = dict(declaration, ok=True, controls=19, gate_sha256=claim["gate_sha256"],
               consumed_sha256=digest(encoded(claim)), reservation=proof, storage_commitment=digest(sealed),
               independent_audit_sha256=digest(encoded(review)),
               status="reserved_no_evaluation", full_historical_clearance=False)
        except BaseException as exc:
            write("receipt.json", encoded(dict(declaration, ok=False, failure=type(exc).__name__)))
            raise
        write("receipt.json", encoded(receipt))
        print(json.dumps(dict(reserved=True, bodies=100, trials=0, receipt_sha256=digest(encoded(receipt)))))
    finally:
        if acquired:
            release(handle)
        jobs.close(handle)


def verify_reservation():
    """Check public pins and archived commitments without unsealing."""
    record = read(RECEIPT)
    folder = ARCHIVE / ATTEMPT
    raw = (folder / "receipt.json").read_bytes()
    info = json.loads(raw)
    require(record["receipt_sha256"] == digest(raw) and record["receipt"] == info and info["ok"] is True
            and info["reservation"]["family_count"] == 100 and info["reservation"]["emitted_descriptors"] == 0
            and info["source_pins"] == [pin(f) for f in (PROTOCOL, HISTORY, SOURCE, CONTROLS)]
            and not info["evaluated"] and not info["challenge_execution_authority"], "Missing or changed reservation")
    declaration = read(folder/"declaration.json")
    gate = read(folder/"gate-receipt.json")
    claim = read(folder/"consumed.json")
    require(all(info[k] == v for k,v in declaration.items()) and info["source_commit"] == claim["source_commit"]
            and info["ledger_scope"] == SCOPE and info["archive_relative_path"] == claim["attempt_id"] == ATTEMPT
            and info["status"] == "reserved_no_evaluation" and not info["trained"]
            and info["world_build_count"] == info["solver_steps"] == 0 and not info["release_authority"]
            and not info["training_data_authority"] and not info["full_historical_clearance"]
            and info["reservation"]["stratum_counts"] == [10]*10
            and gate["ok"] is True and gate["controls"] == info["controls"] == 19
            and gate["declaration_sha256"] == digest((folder/"declaration.json").read_bytes())
            and info["gate_sha256"] == claim["gate_sha256"] == digest((folder/"gate-receipt.json").read_bytes())
            and info["consumed_sha256"] == digest((folder/"consumed.json").read_bytes())
            and gate["stdout_sha256"] == digest((folder/"stdout.log").read_bytes())
            and gate["stderr_sha256"] == digest((folder/"stderr.log").read_bytes())
            and info["independent_audit_sha256"] == digest((folder/"independent-audit.json").read_bytes())
            and read(folder/"independent-audit.json") == dict(cohort_digest_matches=True,verified_families=100,exported_rows=0)
            and info["storage_commitment"] == digest((folder/"private-seed.dpapi").read_bytes()),
            "Reservation gate, closure or sealed storage drift")
    validate(read(PROTOCOL))
    return bans(read(HISTORY))


if __name__ == "__main__":
    require(sys.argv[1:] == ["--reserve"], "Use --reserve only after the prospective freeze")
    reserve()
