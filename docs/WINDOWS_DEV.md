# Windows development guide (WSL2 / Docker)

New Windows checkouts keep Linux scripts and source files in LF format via
`.gitattributes`. The `results/` tree is exempt from line-ending conversion
so that byte counts and SHA-256 digests survive a checkout. For an older
CRLF checkout, use a fresh clone in WSL or a clean worktree. Preserve local
edits before replacing files. Avoid running `dos2unix` on run evidence.

This guide covers working on and running the PQ KEM TLS benchmark platform
from a Windows machine. The benchmark is a **Linux x86_64** workload:

- **Native Windows is not a supported runtime.** The CLI refuses benchmark
  commands on Windows with exit code 3 and prints WSL2/Docker instructions.
  No benchmark data is ever produced natively on Windows.
- **WSL2 is the primary Windows development path.** Everything (build, tests,
  benchmark runs, analysis) executes inside an Ubuntu 24.04 WSL2 distribution.
- **Docker is the alternative** when you have Docker available (see
  [`docker/README.md`](../docker/README.md)); the supplied Dockerfile is
  unverified in this delivery.
- **WSL2 and Docker data are development-validation only.** They are tagged
  `data_class: "development-validation"`, `formal_data: false` and **can never
  be promoted to formal data.** Formal measurements require Linux x86_64 bare
  metal or a standalone Linux VM — see the last section of this page.

For the full build reference see [`BUILD.md`](BUILD.md); for metrics see
[`METHODOLOGY.md`](METHODOLOGY.md); for the CLI see [`README.md`](../README.md).

---

## 1. Prerequisites

- Windows 11 (or Windows 10 2004+) with virtualization enabled and WSL2
  installed: <https://learn.microsoft.com/windows/wsl/install>.
- Ubuntu 24.04 on WSL2 (the validated target). Install with:

  ```powershell
  wsl --install -d Ubuntu-24.04
  wsl --set-version Ubuntu-24.04 2
  wsl --status
  ```

- A checkout of this repository on a Windows drive, for example
  `D:\work\pq-kem-tls-bench`. The repository path used for the delivered
  validation run contained non-ASCII characters
  (`D:\肥鱼工作区\pq-kem-tls-bench`, WSL:
  `/mnt/d/肥鱼工作区/pq-kem-tls-bench`); the wrappers' WSL path conversion was
  exercised on that path (dry-run), and the benchmark run itself executed in
  WSL2. Paths without spaces/non-ASCII are the least surprising; the
  PowerShell wrappers quote paths correctly either way.
- Inside WSL2, Ubuntu build dependencies are installed by
  `scripts/windows/bootstrap_wsl.ps1` (or manually — see [`BUILD.md`](BUILD.md)
  §2.1). `sudo` may prompt for your WSL password; the bootstrap needs it once
  for `apt-get`.
- Optional: Docker Desktop with WSL2 backend (or Docker Engine in WSL2) for
  the container path.

Disk/time: allow ~1–2 GB in the WSL2 filesystem for sources/build trees and a
few minutes for the first toolchain build (the toolchain build runs in
`$HOME/pqbench`, i.e. the fast WSL ext4 filesystem, not on `/mnt/d`).

---

## 2. PowerShell wrappers (`scripts/windows/`)

All wrappers are ASCII-only PowerShell 5.1+ scripts. They:

1. check that WSL2 and the selected distro are available (kernel must look
   like WSL2; WSL1 is rejected);
2. convert the Windows repository path to its WSL path with `wslpath`;
3. run the real command inside WSL2 with the repository as working directory;
4. print the data-class warning and propagate the exit code.

They **never** run a benchmark natively on Windows.

| Script | Purpose |
|---|---|
| `bootstrap_wsl.ps1` | Install Ubuntu deps, build pinned toolchain + harnesses, optionally validate/smoke |
| `build_wsl.ps1` | Rebuild toolchain and/or harnesses only |
| `validate_wsl.ps1` | `./pqbench validate` (optionally `--smoke`) |
| `run_wsl.ps1` | `./pqbench run` wrapper for development-validation runs; refuses formal mode |
| `_wsl_common.ps1` | Shared helpers (WSL checks, path conversion, bash quoting, banners) |

### 2.1 Execution policy

On a default Windows installation, running local `.ps1` files may be blocked
(`... 因为在此系统上禁止运行脚本` / "running scripts is disabled on this
system"). Either allow local scripts for the current user once:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

or invoke the scripts with a per-process bypass (no system change):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\bootstrap_wsl.ps1
# PowerShell 7:
pwsh -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\bootstrap_wsl.ps1
```

### 2.2 First-time bootstrap

From the repository root in PowerShell:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\bootstrap_wsl.ps1 -Validate -Smoke
```

What it does:

1. verifies WSL2 + `Ubuntu-24.04` and prints the OS name;
2. `sudo apt-get install` of the build prerequisites (`build-essential`,
   `cmake`, `ninja-build`, `pkg-config`, `git`, `curl`, `wget`,
   `ca-certificates`, `perl`, `python3`, `python3-yaml`, `python3-numpy`,
   `python3-matplotlib`, `iproute2`, `iputils-ping`, `util-linux`, `jq`,
   `time`, `linux-tools-common`, `linux-tools-generic`);
3. `bash scripts/build_toolchain.sh` — builds OpenSSL 3.2.0-alpha2, liboqs
   0.7.2 and oqs-provider 0.4.0 into `/opt/pqbench` from pinned,
   SHA-256-verified sources;
4. `bash scripts/build_bench.sh` — builds `kem_bench`, `tls_bench` and
   `libmemcount.so` into `build/bench/bin/`;
5. `./pqbench validate --smoke` — validates toolchain/provider/binaries/
   groups/environment and runs quick handshakes.

Useful options:

| Option | Effect |
|---|---|
| `-Distro NAME` | WSL2 distro (default `Ubuntu-24.04`) |
| `-SkipDeps` | Assume apt prerequisites are installed |
| `-SkipToolchain` | Do not build the pinned toolchain (use an existing `/opt/pqbench`) |
| `-SkipHarness` | Do not build the harnesses |
| `-Validate` | Run `pqbench validate` at the end |
| `-Smoke` | With `-Validate`, also run quick smoke handshakes |
| `-DryRun` | Print the exact WSL commands without executing them |

> The wrappers' WSL detection, path conversion, command construction
> (`-DryRun`) and formal-mode guards were exercised on Windows. The underlying
> bash scripts (`build_toolchain.sh`, `build_bench.sh`) and the pinned
> toolchain were validated directly inside WSL2 Ubuntu 24.04 (see
> [`M1_BUILD_REPORT.md`](M1_BUILD_REPORT.md)); a full first-time
> `bootstrap_wsl.ps1` run on a clean machine is the intended path but is not
> separately evidenced in this delivery.

### 2.3 Rebuild later

```powershell
# both toolchain and harnesses
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\build_wsl.ps1

# harnesses only (toolchain already installed)
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\build_wsl.ps1 -SkipToolchain

# toolchain only
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\build_wsl.ps1 -SkipHarness
```

### 2.4 Validate

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\validate_wsl.ps1 -Smoke
```

Arguments after the named parameters are forwarded to `pqbench validate`
(use `--` before them if PowerShell tries to bind them as wrapper parameters).

### 2.5 Run a benchmark (development-validation)

```powershell
# Full matrix, development-validation data (can take several minutes)
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\run_wsl.ps1 -Mode validation

# Focused example: specific groups/scenarios, skip KEM + memory probes
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\run_wsl.ps1 `
  -Mode validation -Groups x25519,kyber768,p384_kyber768 -Scenarios rtt_0ms -SkipKem -SkipMemory

# Pass extra pqbench run options through:
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\run_wsl.ps1 `
  -Mode validation -SkipMemory -SkipLongRun --iterations 30 --warmup 3

# Choose the run directory (Windows absolute path is converted to its WSL path)
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\run_wsl.ps1 `
  -Mode validation -OutputDir D:\runs\my-run

# Dry-run: print the exact WSL command without running
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\run_wsl.ps1 -DryRun
```

Wrapper parameters: `-Mode` (`validation` default, or `auto`), `-Profile`,
`-Groups`, `-Scenarios`, `-Algorithms`, `-OutputDir`, `-SkipKem`, `-SkipTls`,
`-SkipMemory`, `-SkipPerf`, `-NoDiscover`, `-DryRun`, plus remaining arguments
forwarded to `pqbench run` (e.g. `--iterations`, `--warmup`, `--skip-long-run`,
`--strict`, `--require-rtt`).

**Formal mode is refused by the wrapper.** `-Mode formal` exits 2 with an
explanation; `--mode formal` / `--allow-dev-environment` passed through are
also rejected. WSL2 cannot produce formal data, and the wrapper does not let
`--allow-dev-environment` mask a "formal" run as development-validation.

### 2.6 Where results go

Run directories are written under `results/<run-id>/` in the repository
(default run id `<UTC timestamp>-wsl2-validation`), which is the same folder
you see from Windows at `D:\...\pq-kem-tls-bench\results\<run-id>\`:

- `report.md` — human-readable summary with the data-class warning;
- `summary.json`, `summary.csv`, `slowdowns.csv` — machine-readable results;
- `raw/`, `logs/`, `metadata.json`, `manifest.json`, `figures/*.png`.

Verify a completed run from WSL2:

```powershell
wsl -d Ubuntu-24.04 -- bash -lc "cd /mnt/d/path/to/pq-kem-tls-bench && python3 scripts/verify_run.py results/<run-id>"
```

(The independent verifier recomputes medians/slowdowns from raw JSONL and
checks data classification, TLS invariants and failure handling; see
[`SCHEMA.md`](SCHEMA.md).)

---

## 3. Manual WSL2 route (without the PowerShell wrappers)

If you prefer a normal WSL shell, or the wrappers cannot run on your policy:

```powershell
wsl -d Ubuntu-24.04
```

```bash
sudo apt-get update
sudo apt-get install -y build-essential cmake ninja-build pkg-config git wget \
  curl ca-certificates perl python3 python3-yaml python3-numpy \
  python3-matplotlib iproute2 iputils-ping util-linux procps jq time
cd /mnt/d/path/to/pq-kem-tls-bench
sudo install -d -o "$USER" -g "$(id -gn)" /opt/pqbench    # once, if needed
bash scripts/build_toolchain.sh
bash scripts/build_bench.sh
bash scripts/build_toolchain.sh --check
bash scripts/build_bench.sh --check
./pqbench validate --smoke
./pqbench run --mode validation
```

Notes for `/mnt/d` checkouts:

- If `./pqbench` or `*.sh` are not executable on the DrvFs mount, run
  `bash scripts/build_toolchain.sh ...` and `python3 pqbench ...` (or
  `PYTHONPATH=python python3 -m pqbench ...`), or `chmod +x` them. The
  benchmark harness binaries under `build/bench/bin/` are executed by the
  orchestrator and must be executable; rebuild inside WSL if needed.
- Keep toolchain sources/builds in `$HOME/pqbench` (default) rather than on
  `/mnt/d` — ext4 is much faster for compilation.
- Use a WSL2 shell with UTF-8 locale; non-ASCII repository paths work
  (validated), but ASCII paths avoid tooling surprises.

### 3.1 WSL2 environment specifics

- **Data class:** WSL2 is detected from `/proc/version`/`/proc/sys/kernel/
  osrelease` (`microsoft`/`WSL`) and classified `wsl2`; all runs are
  development-validation. `--mode formal` exits 3; `--allow-dev-environment`
  only downgrades to development-validation with a warning.
- **CPU affinity:** default client/server CPUs are 2 and 6. The orchestrator
  checks they are online/allowed, records sibling lists and actual affinity;
  if unavailable it warns and falls back to unpinned (or errors with
  `--strict-affinity`). A WSL2 VM with fewer than 7 vCPUs cannot pin CPU 6 —
  adjust `tls.cpu_affinity` in `config/bench.yaml` or accept the unpinned
  fallback (recorded in metadata).
- **50 ms RTT scenario:** needs root or `CAP_NET_ADMIN` for netns + `tc
  netem`. In WSL2, run the benchmark with `sudo -E ./pqbench run ...` (or
  `sudo -E bash scripts/build_toolchain.sh ...` if needed) to enable it.
  Verified in WSL2: isolated netns `pqb-srv`/`pqb-cli`, 25 ms one-way delay
  each side, ping actual ≈ 50–55 ms. Without privileges the scenario is
  marked `skipped` with a reason (or exit 6 if required); actual RTT is always
  measured, never assumed.
- **`perf`:** unavailable in WSL2 (kernel-tools mismatch + no PMU event
  source). Recorded as `perf.available: false`; no cycles/instructions are
  invented. This is graceful degradation, not a failure.
- **Virtualization:** WSL2 is a VM; timing data is affected by vCPU
  scheduling, host load and virtualization. That is why it is
  development-validation only.
- **Windows clocks/power:** for stable development measurements, plug in AC,
  use a consistent power plan/CPU load, and do not run heavy Windows tasks
  during a run. Recorded CPU/governor/turbo state is "unavailable" in WSL2
  where it cannot be read; nothing is faked.

---

## 4. Docker alternative

If Docker is available (Docker Desktop with WSL2 backend or Docker Engine in
WSL2), use the container path instead of building the host WSL2 toolchain:

```bash
docker build -f docker/Dockerfile -t pqbench:dev .
docker run --rm pqbench:dev validate --smoke
mkdir -p results
docker run --rm -v "$PWD/results:/opt/pqbench-repo/results" pqbench:dev run --mode validation
```

Important differences from the WSL2 path:

- Container runs are `environment_class: "container"` →
  development-validation only; `--mode formal` is refused (exit 3).
- `rtt_50ms` needs `--cap-add NET_ADMIN` (or `--privileged`, not recommended);
  otherwise it is skipped/exit 6.
- `perf` is unavailable (and not installed in the image).
- The runtime user is UID/GID 1000 by default; rebuild with
  `--build-arg PQB_UID=$(id -u) --build-arg PQB_GID=$(id -g)` for writable
  bind mounts, or use a named volume.
- **The Dockerfile is supplied but unverified** in this delivery (Docker was
  not available on the development host). See [`docker/README.md`](../docker/README.md).

On Windows with Docker Desktop, run the same commands from PowerShell or a
WSL2 shell; keep the repository on the WSL2 filesystem or a drive share for
reasonable bind-mount performance.

---

## 5. Data classification: why WSL2/Docker data is not formal

Formal data requires a **Linux x86_64 bare-metal host or a standalone Linux
VM** with no WSL/container indicators, and `--mode formal` on such a host.
The environment classifier records the classification, evidence and
`formal_data` flag in `metadata.json`, the run manifest, `summary.json`, the
auto-generated `report.md` and any figures/README links.

- WSL2 → `environment_class: "wsl2"` → `data_class: "development-validation"`,
  `formal_data: false`.
- Docker/container → `environment_class: "container"` → same.
- Native Windows → benchmarks refuse to run (exit 3); no data.
- Attempting `--mode formal` there exits 3. `--allow-dev-environment` is
  explicitly a downgrade to development-validation with a loud warning; it
  does not produce formal data and the PowerShell wrapper refuses it.
- **Do not promote WSL2/Docker numbers to formal results**, do not relabel
  `development-validation` run directories, and do not copy absolute timings
  between data classes. Slowdown ratios are only comparable within the same
  profile/run/scenario.

To obtain formal data (not part of this delivery — no formal run was
performed):

1. Provision Linux x86_64 bare metal or a standalone VM (not WSL, not a
   container).
2. Install prerequisites (see [`BUILD.md`](BUILD.md) §2) and build the pinned
   toolchain + harnesses **on that host** (liboqs is CPU-tuned with
   `-march=native`).
3. Run `./pqbench validate --smoke`, then
   `./pqbench run --mode formal` as root (for `rtt_50ms`) or with
   `CAP_NET_ADMIN`; confirm `metadata.json` reports
   `data_class: "formal"`, `formal_data: true`, and that the environment
   evidence shows no WSL/container/hypervisor caveat.
4. Keep the run directory intact and validate it with
   `python3 scripts/verify_run.py results/<run-id>`.

---

## 6. Troubleshooting (Windows-specific)

| Symptom | Cause / fix |
|---|---|
| `... 因为在此系统上禁止运行脚本` / "running scripts is disabled" | Execution policy. Use `powershell -ExecutionPolicy Bypass -File .\scripts\windows\<script>.ps1`, or `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`. |
| `WSL2 distro 'Ubuntu-24.04' is not installed or failed to start` | Install/start it: `wsl --install -d Ubuntu-24.04`; check `wsl -l -v`; pass `-Distro <name>` if yours is named differently. |
| `Distro ... does not look like WSL2` | You are on WSL1. Convert: `wsl --set-version <distro> 2` (requires virtualization). |
| `wsl.exe was not found` | Install WSL2: `wsl --install`, reboot if prompted. |
| `sudo: a terminal is required` / apt hangs | Run the bootstrap from an interactive PowerShell/WSL terminal so sudo can prompt, or install the packages manually inside WSL (`wsl -d Ubuntu-24.04`). |
| `./pqbench: Permission denied` on `/mnt/d` | DrvFs exec bit: use `python3 pqbench ...` / `PYTHONPATH=python python3 -m pqbench ...`, or `chmod +x pqbench scripts/*.sh`. |
| GPU/desktop issues, slow build | Build the toolchain in `$HOME/pqbench` (default), not on `/mnt/d`; ensure enough WSL memory/CPU (`%USERPROFILE%\.wslconfig`). |
| `rtt_50ms` skipped / exit 6 | Need root/CAP_NET_ADMIN in WSL2: `sudo -E ./pqbench run ...`; see [`BUILD.md`](BUILD.md) §12.7. |
| `perf.available: false` | Expected on WSL2/containers; see [`BUILD.md`](BUILD.md) §12.6. |
| Docker build fails | Dockerfile is unverified in this delivery; check network access for apt + pinned tarballs and that Docker daemon is running. See [`docker/README.md`](../docker/README.md). |
| Formal mode refused | Expected on WSL2/Docker; use `--mode validation` or run on eligible Linux hardware. |

For Linux-side build/run errors (OpenSSL `lib64`/SONAME, provider loading,
netem, perf, affinity, Python modules) see the troubleshooting section of
[`BUILD.md`](BUILD.md) §12.
