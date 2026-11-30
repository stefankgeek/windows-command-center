"""Contrôle réel des commandes ADMINISTRATEUR en lecture seule (niveau Information).

À lancer en administrateur via tests\\run_admin_checks.bat. Aucune commande modifiant le système
n'est exécutée : seules les commandes classées « Information » (déclaré ET détecté) sont retenues.
Rapport : exports\\admin_checks_<date>.txt et .json
"""
from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer  # noqa: E402

from src import paths  # noqa: E402
from src.catalog import load_catalog  # noqa: E402
from src.executor import CommandRunner, Shell  # noqa: E402
from src.security import RiskLevel  # noqa: E402
from src.system_info import check_availability, detect_basic, detect_powershell  # noqa: E402

LONG = {"disk.chkdsk-scan", "disk.chkdsk-scan-online", "rep.sfc-verify", "rep.dism-scanhealth"}
DENIED = re.compile(r"acc[eè]s refus|access is denied|access denied|élévation|requires elevation", re.I)
SHELLS = {"cmd": Shell.CMD, "powershell": Shell.POWERSHELL, "diskpart": Shell.DISKPART}


def run(cmd, timeout_s: int) -> dict:
    runner = CommandRunner()
    out, err, res = [], [], {}
    loop = QEventLoop()
    runner.output.connect(out.append)
    runner.error_output.connect(err.append)
    runner.finished.connect(lambda code, label: (res.update(code=code, label=label), loop.quit()))
    runner.failed.connect(lambda msg: (res.update(code=None, label=msg), loop.quit()))
    t0 = time.monotonic()
    if runner.run(cmd.command, SHELLS[cmd.type], timeout_ms=timeout_s * 1000):
        QTimer.singleShot((timeout_s + 10) * 1000, loop.quit)
        loop.exec()
    text_out, text_err = "".join(out), "".join(err)
    return {"id": cmd.id, "name": cmd.name, "command": cmd.command, "code": res.get("code"),
            "status": res.get("label", ""), "seconds": round(time.monotonic() - t0, 1),
            "denied": bool(DENIED.search(text_out + text_err)),
            "stderr": text_err.strip()[:800], "stdout_head": text_out.strip()[:400]}


def main() -> int:
    full = "--complet" in sys.argv
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    app = QCoreApplication(sys.argv)  # noqa: F841
    info = detect_powershell(detect_basic())
    if not info.is_admin:
        print("ERREUR : ce contrôle doit être lancé en administrateur (utilisez run_admin_checks.bat).")
        return 2
    catalog = load_catalog(paths.data_dir())
    selected = [c for c in catalog.all()
                if c.privilege == "admin" and c.effective_risk == RiskLevel.INFORMATION and not c.needs_input
                and not c.interactive and c.type in SHELLS and check_availability(c, info).available
                and (full or c.id not in LONG)]
    print(f"{len(selected)} commandes administrateur en lecture seule à vérifier "
          f"({'mode complet' if full else 'mode rapide, sans ' + ', '.join(sorted(LONG))})\n")
    results = []
    for i, cmd in enumerate(selected, 1):
        print(f"[{i}/{len(selected)}] {cmd.name} ...", end=" ", flush=True)
        r = run(cmd, 1800 if cmd.id in LONG else 180)
        ok = r["code"] == 0 and not r["denied"] and not r["stderr"]
        r["ok"] = ok
        results.append(r)
        print(("OK" if ok else f"À EXAMINER (code {r['code']})") + f" — {r['seconds']} s", flush=True)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = paths.exports_dir()
    jpath = out_dir / f"admin_checks_{stamp}.json"
    tpath = out_dir / f"admin_checks_{stamp}.txt"
    w = info.windows
    summary = {"date": stamp, "windows": f"{w.product_name} {w.display_version} build {w.full_build}",
               "mode": "complet" if full else "rapide", "total": len(results),
               "ok": sum(r["ok"] for r in results), "results": results}
    jpath.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = [f"Contrôle des commandes administrateur — {summary['windows']} — {stamp}",
             f"Résultat : {summary['ok']} OK / {summary['total']}", ""]
    for r in results:
        lines.append(f"{'OK ' if r['ok'] else '!! '} {r['id']:<30} code={r['code']} {r['seconds']} s  {r['status']}")
        if not r["ok"]:
            lines.append(f"      erreur : {r['stderr'][:300] or r['stdout_head'][:300]}")
    tpath.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nRésultat : {summary['ok']} OK / {summary['total']}\nRapport : {tpath}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
