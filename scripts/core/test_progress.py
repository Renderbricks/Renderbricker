"""Test of progress.py (system Python, in .precommit): a write whose os.replace fails leaves no .tmp file behind
(16.12.2026: 124 stale job_progress .tmp files had piled up in ~/.claude), and the next write works as before.
python scripts/core/test_progress.py   -> exit 0 when every check passes"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import progress  # noqa: E402 after sys.path, as test_build_addon.py

fails = []


def ok(name, cond, detail=""):
    print(f"CHECK {name}: {detail} {'PASS' if cond else 'FAIL'}")
    if not cond:
        fails.append(name)


def tmp_files(root):
    return sorted(os.path.relpath(os.path.join(d, f), root) for d, _s, fs in os.walk(root) for f in fs
                  if f.endswith(".tmp"))


work = tempfile.mkdtemp(prefix="rb_progress_test_")
progress.FOOTER = os.path.join(work, "job_progress.tsv")
progress.PARTS = os.path.join(work, "job_progress.d")
progress.HEARTBEAT = 3600.0                                  # no heartbeat write during the test
real_replace = os.replace


def failing(target):
    def replace(src, dst):
        if os.path.normcase(os.path.abspath(dst)) == os.path.normcase(os.path.abspath(target)):
            raise PermissionError(13, "in use (test)", dst)  # as when the status line reads the file
        return real_replace(src, dst)
    return replace


p = progress.Progress("test")
for name, target in (("footer", progress.FOOTER), ("part", None)):
    if target is None:
        target = os.path.join(progress.PARTS, f"{os.getpid()}_{id(p)}.tsv")
    os.replace = failing(target)
    try:
        p.write()
    finally:
        os.replace = real_replace
    ok(f"a failed replace of the {name} leaves no .tmp", tmp_files(work) == [], str(tmp_files(work)))

p.finish()
body = ""
if os.path.isfile(progress.FOOTER):
    with open(progress.FOOTER, encoding="utf-8") as fh:
        body = fh.read()
ok("the next write works: finished", "\tfinished\t" in body and tmp_files(work) == [], body.strip()[:120])

for d, _s, fs in os.walk(work, topdown=False):
    for f in fs:
        os.remove(os.path.join(d, f))
    os.rmdir(d)
print(f"RESULT {3 - len(fails)}/3 passed")
sys.exit(1 if fails else 0)
