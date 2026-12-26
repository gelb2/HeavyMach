#!/usr/bin/env python3
"""Read-only macOS CUA diagnostics; never changes trust, processes, or config."""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import stat
import subprocess
import sys


def run(argv, timeout=15):
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except (OSError, subprocess.TimeoutExpired) as exc:
        return -1, "", type(exc).__name__


def app_info(app):
    result = {"path": str(app), "exists": app.is_dir()}
    if not result["exists"]:
        return result
    try:
        info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
        binary = app / "Contents/MacOS" / info["CFBundleExecutable"]
        result.update(version=info.get("CFBundleShortVersionString"), executable=str(binary),
                      sha256=hashlib.sha256(binary.read_bytes()).hexdigest())
        rc, _, _ = run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(app)])
        result["signature_valid"] = rc == 0
    except (OSError, ValueError, KeyError, plistlib.InvalidFileException) as exc:
        result["inspection_error"] = type(exc).__name__
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=int, choices=range(1, 16), default=3)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if sys.platform != "darwin":
        parser.error("macOS only")
    home = Path.home()
    codex_root = Path(os.environ.get("CODEX_HOME") or home / ".codex")
    service = codex_root / "computer-use/Codex Computer Use.app"
    bundled = Path("/Applications/ChatGPT.app/Contents/Resources/cua_node/lib/node_modules/@oai/sky/Codex Computer Use.app")
    report = {"timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
              "connection_verified": False, "read_only": True,
              "service": app_info(service), "bundled_service": app_info(bundled)}
    first, second = report["service"], report["bundled_service"]
    cli = Path("/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex")
    rc, version_output, _ = run([str(cli), "app-server", "daemon", "version"], timeout=10)
    report["daemon_version_query_ok"] = False
    if rc == 0:
        try:
            versions = json.loads(version_output)
            report["daemon"] = {k: versions[k] for k in
                ("status", "backend", "cliVersion", "managedCodexVersion", "appServerVersion") if k in versions}
            report["daemon_version_query_ok"] = True
            report["daemon_matches_cli"] = (versions["cliVersion"] == versions["appServerVersion"]
                if versions.get("cliVersion") and versions.get("appServerVersion") else None)
        except (ValueError, TypeError):
            pass
    report["service_matches_bundled"] = (first["sha256"] == second["sha256"]
        if first.get("sha256") and second.get("sha256") else None)
    rc, output, _ = run(["/bin/ps", "-axo", "pid=,ppid=,uid=,comm="])
    report["process_query_ok"] = rc == 0
    report["service_processes"] = []
    if rc == 0:
        for line in output.splitlines():
            match = re.match(r"\s*(\d+)\s+(\d+)\s+(\d+)\s+(.+)", line)
            if match and Path(match[4]).name == "SkyComputerUseService":
                report["service_processes"].append({"pid": int(match[1]),
                    "parent_pid": int(match[2]), "owned_by_current_user": int(match[3]) == os.getuid(),
                    "executable": match[4], "matches_expected_path": match[4] == first.get("executable")})
    ipc = home / "Library/Group Containers/2DC432GLL2.com.openai.sky.CUAService/IPC/computeruse.sock"
    report["socket"] = {"path": str(ipc), "exists": False}
    try:
        st = ipc.lstat()
        report["socket"].update(exists=True, is_socket=stat.S_ISSOCK(st.st_mode),
            owned_by_current_user=st.st_uid == os.getuid(), mode=oct(stat.S_IMODE(st.st_mode)))
    except FileNotFoundError:
        pass
    except OSError as exc:
        report["socket"]["inspection_error"] = type(exc).__name__
    # Emit only known error counts, not arbitrary user log content.
    predicate = 'process == "SkyComputerUseService" AND subsystem == "inc.software.app"'
    rc, output, error = run(["/usr/bin/log", "show", "--last", f"{args.minutes}m",
                            "--style", "compact", "--predicate", predicate])
    report["log_query_ok"] = rc == 0
    report["log_window_minutes"] = args.minutes
    if rc == 0:
        report["sender_authentication_rejections"] = output.count("Sender process is not authenticated")
        report["api_version_mismatches"] = output.count("API version mismatch")
    else:
        report["log_query_error"] = error if rc == -1 else f"exit {rc}"
    if report.get("daemon_matches_cli") is False:
        report["next_step"] = "Daemon differs from app CLI. Inspect supported daemon update help, preserve work, and verify CUA after an authorized update. Mismatch alone does not prove the cause."
    elif report.get("sender_authentication_rejections", 0):
        report["next_step"] = "Restore supported host authentication; do not alter trust checks. Verify with CUA afterward."
    elif not report["service_processes"] and report["process_query_ok"]:
        report["next_step"] = "Use the supplied CUA entry point to start the service."
    else:
        report["next_step"] = "Correlate with a current CUA call; process/socket presence is not a successful connection."
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        with args.output.open("x") as f:
            f.write(rendered)
    print(rendered, end="")


if __name__ == "__main__":
    main()
