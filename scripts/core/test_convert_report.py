"""Quick test (system Python, .precommit): a batch run that left meshes as imported for lack of memory says so and fails.
Candidate 1.4.0 final (26.11.2026): convert_models.py reported "OK Italian_Riviera: meshes 538" while the build log
said "SKIPPED for memory: 272 meshes" - 272 of 810 meshes never converted, the batch counted as passed.
python scripts/core/test_convert_report.py   -> exit 0 when every check passes"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import convert_models  # noqa: E402
from run_suite import summarize  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(f"CHECK {name}: {detail} {'PASS' if ok else 'FAIL'}")
    if not ok:
        fails.append(name)


PART = "PART '3001.001' objects=2 {'welded': 1}\n"
VLOG = ("original mesh untouched: True\nfaces with flipped children=0\nseam gaps: pairs=1 max=0.0000\n"
        "seam gaps along edges: pairs=1 max=0.0000\n")
SKIP = ("SKIP '15573.006': not enough free memory for 15573.006 (324 faces): needs about 2 GB, 1 GB free - close "
        "other programs and apply again\nSKIPPED for memory: 272 meshes (3029.004, 2445.004, 3036.003, 3623.010, "
        "3623.011) - close other programs and run again\n")

d = summarize("Riviera", PART, VLOG, 1.0, True)
check("a clean run stays OK", d["status"] == "OK" and d.get("skipped", 0) == 0, d["line"])
d = summarize("Riviera", PART + SKIP, VLOG, 1.0, True)
check("meshes skipped for memory: FAIL", d["status"] == "FAIL", d["status"])
check("the count of skipped meshes", d.get("skipped") == 272, str(d.get("skipped")))
check("the line names them", d["line"].startswith("FAIL") and "272 meshes skipped for lack of memory" in d["line"],
      d["line"])
code = getattr(convert_models, "exit_code", None)
check("convert_models.exit_code", code is not None, "")
if code is not None:
    check("exit 0 when every model is OK", code(["OK    a: ...", "KEEP  b: result exists"]) == 0, "")
    check("exit 1 when a model failed", code(["OK    a: ...", "FAIL  b: 3 meshes skipped"]) == 1, "")
import build_addon  # noqa: E402 - the version of results' names comes from the extension manifest (UPDATES #80)
check("results carry the manifest's version", convert_models.addon_version() == build_addon.version().replace(".", "-"),
      convert_models.addon_version())
print(f"RESULT {'all passed' if not fails else 'FAILED: ' + ', '.join(fails)}")
sys.exit(1 if fails else 0)
