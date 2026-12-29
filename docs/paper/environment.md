# Benchmark environment record

This is a template for capturing the environment of a benchmark run. The fields are empty. Copy the file or its sections for each run, and record values at the time of the run. If a value for an earlier run cannot be recovered, write "unknown". Do not assume that a later measurement of the machine describes an earlier run.

The recorded metrics currently contain only the operating system and kernel, the architecture, and the CPU name from `/proc/cpuinfo`, plus a version string for each target. See [the paper-readiness checklist](../paper-readiness.md). The commands below are examples for Linux; some information may be unavailable inside a virtual machine or container.

## Run

| Field | Record |
|---|---|
| Run identifier and output files | |
| Date, start time, end time, and time zone | |
| Git commit | |
| Uncommitted changes, if any | |
| Specification version | |
| Seeds and vector file | |
| Number of independent repetitions | |
| Order in which targets ran | |
| Warm-up and timeout settings | |

## Hardware

| Field | Record | Example source |
|---|---|---|
| Machine or cloud instance type | | Provider metadata or `hostnamectl` |
| CPU vendor and exact model | | `lscpu`, cloud documentation |
| Virtualization or container | | `systemd-detect-virt`, container image digest |
| Sockets, physical cores, and logical CPUs | | `lscpu` |
| CPU quota or container limits | | cgroup `cpu.max` |
| CPU features used by native builds | | `lscpu` |
| Cache sizes | | `lscpu` |
| Memory capacity and container memory limit | | `free -h`, cgroup `memory.max` |
| Frequency governor and driver | | `/sys/devices/system/cpu/cpu*/cpufreq/` |
| Clock frequencies and turbo or boost setting | | `lscpu`, `cpupower frequency-info` |
| CPU pinning or affinity | | `taskset -pc <pid>` |
| Background load | | `/proc/loadavg` before and during the run |

## Operating system

| Field | Record | Example source |
|---|---|---|
| Distribution and version | | `/etc/os-release` |
| Kernel | | `uname -r` |
| Architecture | | `uname -m` |
| C library | | `ldd --version` |
| Harness Python version | | `python3 --version` |
| Environment variables affecting runtimes | | `core/langs.json` and the shell environment; copy only relevant variables |

## Targets

Add one row per target.

| Target | Compiler or runtime and exact version | SDK and library versions (including NumPy) | Build command and flags | Runtime options and environment variables | Notes |
|---|---|---|---|---|---|
| | | | | | |
