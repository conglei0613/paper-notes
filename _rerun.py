"""干净重跑：清派生文件、保留 notes.jsonl（唯一的人工产物），记录运行日志。"""
import io
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = Path(__file__).resolve().parent
PY = sys.executable
SN = HERE / "scripts" / "sn.py"
WORK = HERE / "work"
NOTES = WORK / "02_notes" / "notes.jsonl"
PARSED = WORK / "00_parse" / "s41467-025-56812-y.parsed.json"
PDF = Path(r"C:\Users\Lenovo\Desktop\s41467-025-56812-y.pdf")

for d in ("01_outline", "03_render", "04_verify", "05_figures"):
    shutil.rmtree(WORK / d, ignore_errors=True)
for f in ("result.json", "state.json"):
    (WORK / f).unlink(missing_ok=True)

steps = [
    ("outline", ["outline", "--parsed", str(PARSED), "--work", str(WORK)]),
    ("plan", ["plan", "--work", str(WORK)]),
    ("verify", ["verify", "--work", str(WORK), "--notes", str(NOTES)]),
    ("render", ["render", "--work", str(WORK), "--notes", str(NOTES)]),
    ("qc", ["qc", "--work", str(WORK), "--notes", str(NOTES), "--pdf", str(PDF)]),
    ("report", ["report", "--work", str(WORK), "--notes", str(NOTES),
                "--case-id", "product-arena-06-6d8cf72b"]),
]

log = ["# paper-notes v1.0.0 — 干净重跑（全 14 页）",
       "# host: Windows, Python 3.13.9, PyMuPDF 2.1；解析器：文献提取skill（column-band-v1）", ""]
t0 = time.time()
for name, args in steps:
    ts = time.time()
    env = {**__import__("os").environ, "PYTHONIOENCODING": "utf-8"}
    proc = subprocess.run([PY, str(SN)] + args, capture_output=True, env=env)
    raw = proc.stdout or b""
    out = raw.decode("utf-8", "replace")
    dur = time.time() - ts
    log += [f"$ python scripts/sn.py {' '.join(args[0:1] + args[1:])}"
            f"   # exit={proc.returncode}  {dur:.2f}s", out.strip(), ""]
    print(f"[{name}] exit={proc.returncode} {dur:.2f}s")
    if proc.returncode not in (0,):
        err = (proc.stderr or b"").decode("utf-8", "replace")
        print(err[-800:])
total = time.time() - t0
log.append(f"total wall time: {total:.2f} s")
(WORK / "RUN_LOG.txt").write_text("\n".join(log), encoding="utf-8")
print(f"total {total:.2f}s -> {WORK / 'RUN_LOG.txt'}")
