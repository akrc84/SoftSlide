"""Run a CI command with a readable log.

    python tools/ci_log.py NAME COMMAND [ARGS...]

- Streams the output, folding it into collapsible GitHub log groups, one per python-for-android recipe
  ("Building kivy for arm64-v8a") or Gradle task phase, so the huge build log can be scanned step by step.
- Saves the full output to build-logs/NAME.log (CI uploads that folder when a build fails).
- On failure, writes the likely error lines and the end of the log to the run's summary page
  ($GITHUB_STEP_SUMMARY), so the cause is visible without scrolling through tens of thousands of lines.
- Redacts secrets: the values of environment variables whose names look secret (passwords, keystore, tokens)
  are replaced with *** everywhere. Buildozer prints the whole environment when a build fails, and GitHub only
  masks secrets in the live log, not in artifacts or files; the repo is public.
Exits with the command's exit code.
"""
import os
import re
import subprocess
import sys
from collections import deque

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
GROUP = re.compile(r"\[INFO\]:\s+((?:Prebuilding|Building|Postbuilding|Unpacking|Downloading) \S+(?: for \S+)?)"
                   r"|^# (Install platform|Check application requirements|Compile platform|Build the application.*|"
                   r"Package the application|Run .*gradlew.*)$|^> (Task :\S+)")
ERROR = re.compile(r"\bERROR\b|\berror:|Error:|Command failed|FAILED|FAILURE|\* What went wrong|Traceback|"
                   r"Exception|No such file|not found|not a supported wheel|cannot find|undefined reference|Duplicate class|"
                   r"Caused by|Could not resolve|Conflict", re.I)
NOISE = re.compile(r"Werror|strerror|-Wno-error|error\.h|errors?\.(c|o|py)|checking for|_error_|ErrorReturnCode_1: $"
                   r"|deprecat|warning:|performance hint|Declare '|Use an 'int' return type|allow an error code"
                   r"|not resolved: config\.pxi", re.I)  # known-harmless lines that also appear in good builds


SECRET_NAME = re.compile(r"PASSW|SECRET|TOKEN|KEYSTORE|KEYALIAS|API_KEY|PRIVATE", re.I)


def secret_values():
    """Values to scrub from every line, longest first (so a value containing another is fully hidden)."""
    values = {v for k, v in os.environ.items() if SECRET_NAME.search(k) and len(v) >= 3}
    return sorted(values, key=len, reverse=True)


def redact(line, secrets):
    for value in secrets:
        if value in line:
            line = line.replace(value, "***")
    return line


def main():
    if len(sys.argv) < 3:
        sys.exit("usage: ci_log.py NAME COMMAND [ARGS...]")
    name, cmd = sys.argv[1], sys.argv[2:]
    secrets = secret_values()
    on_ci = os.environ.get("GITHUB_ACTIONS") == "true"
    os.makedirs("build-logs", exist_ok=True)
    tail, errors, grouped, title = deque(maxlen=80), deque(maxlen=25), False, None  # the cause is usually near the end
    with open(os.path.join("build-logs", f"{name}.log"), "w", encoding="utf-8") as log:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=1,
                                text=True, encoding="utf-8", errors="replace")
        for raw in proc.stdout:
            line = redact(raw.rstrip("\n"), secrets)  # before anything is printed or written
            plain = ANSI.sub("", line)
            log.write(plain + "\n")
            match = GROUP.search(plain) if on_ci else None
            if match and next(g for g in match.groups() if g) != title:
                title = next(g for g in match.groups() if g)
                if grouped:
                    print("::endgroup::")
                print(f"::group::{title}")
                grouped = True
            print(line, flush=True)
            tail.append(plain)
            if ERROR.search(plain) and not NOISE.search(plain) and (not errors or errors[-1] != plain[:400]):
                errors.append(plain[:400])
        code = proc.wait()
    if grouped:
        print("::endgroup::")
    if code != 0:
        report = [f"## ❌ {name} failed (exit code {code})", "",
                  f"Full log: the `build-logs` artifact of this run, file `{name}.log`.", "",
                  "### Likely error lines (last 25)", "```", *(errors or ["(none matched)"]), "```", "",
                  "### Last 80 lines", "```", *tail, "```"]
        print("\n".join(["", "=" * 30, *report[4:]]))
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a", encoding="utf-8") as f:
                f.write("\n".join(report) + "\n")
    sys.exit(code)


if __name__ == "__main__":
    main()
