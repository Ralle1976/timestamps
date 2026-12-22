"""Unit tests for ADR-001 Pillar 2 (gVisor & KVM MicroVM Isolation PoC).

See ``docs/adr/ADR-001-isolation-architecture.md``.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

TIMESTAMPS_ROOT = Path(__file__).resolve().parents[3]
POC_DIR = TIMESTAMPS_ROOT / "infra" / "microvm_poc"

FORBIDDEN_SYSCALLS = frozenset({
    "ptrace",
    "process_vm_readv",
    "process_vm_writev",
    "mount",
    "umount",
    "umount2",
    "pivot_root",
    "chroot",
    "bpf",
    "kexec_load",
    "kexec_file_load",
    "init_module",
    "finit_module",
    "delete_module",
    "reboot",
    "swapon",
    "swapoff",
    "setns",
    "unshare",
    "perf_event_open",
    "userfaultfd",
})

REQUIRED_WORKER_SYSCALLS = frozenset({
    "read",
    "write",
    "openat",
    "close",
    "epoll_wait",
    "epoll_ctl",
    "socket",
    "connect",
    "bind",
    "listen",
    "accept4",
    "futex",
    "mmap",
    "getrandom",
})


def _load_capability_module():
    module_path = POC_DIR / "check_runtime_capabilities.py"
    spec = importlib.util.spec_from_file_location("check_runtime_capabilities", module_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_poc_deliverables_exist() -> None:
    expected = (
        "docker-compose.gvisor.yml",
        "seccomp-worker.json",
        "firecracker-vm-profile.json",
        "check_runtime_capabilities.py",
        "README.md",
    )
    for name in expected:
        assert (POC_DIR / name).is_file(), f"Missing PoC artifact: {name}"


def test_gvisor_compose_overlay_compatibility_and_hardening() -> None:
    import yaml

    base_compose = yaml.safe_load((TIMESTAMPS_ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    selfhost_compose = yaml.safe_load((TIMESTAMPS_ROOT / "docker-compose.selfhost.yml").read_text(encoding="utf-8"))
    overlay = yaml.safe_load((POC_DIR / "docker-compose.gvisor.yml").read_text(encoding="utf-8"))

    assert isinstance(overlay, dict)
    services = overlay.get("services", {})
    assert {"db", "redis", "backend", "frontend"}.issubset(services.keys())
    assert set(services.keys()).issubset(set(base_compose["services"].keys()))
    assert set(services.keys()).issubset(set(selfhost_compose["services"].keys()))

    # Zero privileged containers anywhere in the overlay.
    for svc_name, svc in services.items():
        assert svc.get("privileged") is not True, f"{svc_name} must never be privileged"

    backend = services["backend"]
    assert backend["runtime"] == "runsc"
    assert backend["read_only"] is True
    assert backend["cap_drop"] == ["ALL"]
    assert not backend.get("cap_add")
    assert "no-new-privileges:true" in backend["security_opt"]

    # Every tmpfs mount must enforce noexec, nosuid, nodev.
    tmpfs_mounts = backend["tmpfs"]
    assert tmpfs_mounts, "backend must mount tmpfs for writable scratch paths"
    assert any(m.startswith("/tmp:") for m in tmpfs_mounts)
    for mount in tmpfs_mounts:
        opts = set(mount.split(":", 1)[1].split(","))
        assert {"noexec", "nosuid", "nodev"}.issubset(opts), f"Unsafe tmpfs flags in {mount}"

    # Hard CPU, RAM, and PID limits.
    assert 0 < float(backend["cpus"]) <= 2.0
    assert str(backend["mem_limit"]).lower().endswith("m")
    assert int(backend["pids_limit"]) <= 256
    deploy_limits = backend["deploy"]["resources"]["limits"]
    assert float(deploy_limits["cpus"]) == float(backend["cpus"])
    assert int(deploy_limits["pids"]) == int(backend["pids_limit"])

    # Backend must only sit on an internal: true egress-deny network.
    networks = overlay["networks"]
    backend_nets = backend["networks"]
    assert backend_nets == ["backend_isolated"]
    assert networks["backend_isolated"]["internal"] is True


def test_seccomp_worker_profile_blocks_dangerous_syscalls() -> None:
    profile = json.loads((POC_DIR / "seccomp-worker.json").read_text(encoding="utf-8"))

    assert profile["defaultAction"] == "SCMP_ACT_ERRNO"
    assert "SCMP_ARCH_X86_64" in profile["architectures"]
    assert "SCMP_ARCH_AARCH64" in profile["architectures"]

    allowed_unconditional: set[str] = set()
    allowed_any: set[str] = set()
    for rule in profile["syscalls"]:
        if rule["action"] == "SCMP_ACT_ALLOW":
            names = set(rule["names"])
            allowed_any.update(names)
            if not rule.get("args"):
                allowed_unconditional.update(names)

    leaked = allowed_any.intersection(FORBIDDEN_SYSCALLS)
    assert not leaked, f"Forbidden syscalls allowed in seccomp profile: {sorted(leaked)}"

    missing = REQUIRED_WORKER_SYSCALLS - allowed_unconditional
    assert not missing, f"Missing FastAPI/AsyncPG syscalls: {sorted(missing)}"

    # clone must only be permitted with namespace-flag masking (args filter present).
    clone_rules = [r for r in profile["syscalls"] if "clone" in r["names"]]
    assert len(clone_rules) == 1
    assert clone_rules[0].get("args"), "clone must restrict namespace creation flags"


def test_firecracker_profile_enforces_stage_b_constraints() -> None:
    fc = json.loads((POC_DIR / "firecracker-vm-profile.json").read_text(encoding="utf-8"))

    machine = fc["machine-config"]
    assert machine["vcpu_count"] == 1
    assert machine["mem_size_mib"] == 256
    assert machine["smt"] is False

    drives = fc["drives"]
    assert len(drives) >= 1
    root_drives = [d for d in drives if d.get("is_root_device") is True]
    assert len(root_drives) == 1
    assert root_drives[0]["is_read_only"] is True
    assert all(d["is_read_only"] is True for d in drives)

    boot_args = fc["boot-source"]["boot_args"].split()
    assert "ro" in boot_args
    assert "ip=off" in boot_args

    # Zero network interfaces = zero internet egress at VMM layer.
    assert fc["network-interfaces"] == []


def test_capability_probe_detects_stage_b_ready_linux_host() -> None:
    mod = _load_capability_module()

    binaries = {
        "runsc": "/usr/bin/runsc",
        "runc": "/usr/bin/runc",
        "firecracker": "/usr/local/bin/firecracker",
        "docker": "/usr/bin/docker",
        "unshare": "/usr/bin/unshare",
    }
    files = {
        "/dev/kvm": True,
        "/proc/self/ns/user": True,
    }
    sysctls = {
        "/proc/sys/kernel/unprivileged_userns_clone": "1",
        "/proc/sys/user/max_user_namespaces": "15000",
    }

    def fake_run(cmd):
        exe = os.path.basename(cmd[0])
        if exe == "docker":
            return 0, '{"runc":{"path":"runc"},"runsc":{"path":"/usr/bin/runsc"}}', ""
        if exe == "unshare":
            return 0, "", ""
        return 0, f"{exe} version 1.0.0", ""

    report = mod.collect_capabilities(
        system_name="Linux",
        machine="x86_64",
        release="6.8.0-generic",
        which_fn=binaries.get,
        exists_fn=lambda p: files.get(p, False),
        access_fn=lambda p, _mode: p == "/dev/kvm",
        read_text_fn=sysctls.get,
        run_cmd_fn=fake_run,
    )

    assert report["runtimes"]["runsc"]["available"] is True
    assert report["runtimes"]["runsc"]["docker_registered"] is True
    assert report["runtimes"]["runc"]["available"] is True
    assert report["runtimes"]["firecracker"]["available"] is True
    assert report["kernel"]["kvm"]["usable"] is True
    assert report["kernel"]["user_namespaces"]["enabled"] is True
    assert report["readiness"]["stage_a_gvisor_ready"] is True
    assert report["readiness"]["stage_b_firecracker_ready"] is True
    assert report["readiness"]["recommended_stage"] == "stage_b_firecracker"


def test_capability_probe_falls_back_to_gvisor_when_kvm_unusable() -> None:
    mod = _load_capability_module()

    binaries = {"runsc": "/usr/bin/runsc", "runc": "/usr/bin/runc", "firecracker": "/usr/bin/firecracker"}
    report = mod.collect_capabilities(
        system_name="Linux",
        machine="x86_64",
        release="6.8.0-generic",
        which_fn=binaries.get,
        exists_fn=lambda p: p in ("/dev/kvm", "/proc/self/ns/user"),
        access_fn=lambda _p, mode: mode == os.R_OK,  # Missing write bit on /dev/kvm
        read_text_fn=lambda p: "0" if "unprivileged_userns_clone" in p else "0",
        run_cmd_fn=lambda _cmd: (0, "ok 1.0", ""),
    )

    assert report["kernel"]["kvm"]["present"] is True
    assert report["kernel"]["kvm"]["usable"] is False
    assert report["kernel"]["user_namespaces"]["enabled"] is False
    assert report["readiness"]["stage_a_gvisor_ready"] is True
    assert report["readiness"]["stage_b_firecracker_ready"] is False
    assert report["readiness"]["recommended_stage"] == "stage_a_gvisor"


@pytest.mark.parametrize(
    ("which_fn", "expected"),
    [
        (lambda name: "/usr/bin/unshare" if name == "unshare" else None, (False, False, True)),
        (lambda _name: None, (None, True, False)),
    ],
    ids=["unshare-denied", "unshare-missing"],
)
def test_capability_probe_live_probe_beats_sysctls(which_fn, expected) -> None:
    # Ubuntu >= 24.04 keeps the sysctls permissive while AppArmor denies the probe;
    # without the binary there is no live answer and the sysctls decide alone.
    mod = _load_capability_module()
    probe_ok, enabled, denied = expected
    sysctls = {
        "/proc/sys/kernel/unprivileged_userns_clone": "1",
        "/proc/sys/user/max_user_namespaces": "126692",
    }

    report = mod.collect_capabilities(
        system_name="Linux",
        machine="x86_64",
        release="6.17.0-19-generic",
        which_fn=which_fn,
        exists_fn=lambda p: p == "/proc/self/ns/user",
        access_fn=lambda _p, _mode: False,
        read_text_fn=sysctls.get,
        run_cmd_fn=lambda _cmd: (1, "", "unshare: write failed /proc/self/uid_map: Operation not permitted"),
    )

    user_ns = report["kernel"]["user_namespaces"]
    assert (user_ns["unshare_probe_ok"], user_ns["enabled"]) == (probe_ok, enabled)
    assert (user_ns["reason"] is not None) is denied


def test_capability_probe_handles_non_linux_and_cli_json() -> None:
    mod = _load_capability_module()

    report = mod.collect_capabilities(
        system_name="Windows",
        machine="AMD64",
        release="10",
        which_fn=lambda _name: None,
        exists_fn=lambda _path: False,
        access_fn=lambda _path, _mode: False,
        read_text_fn=lambda _path: None,
        run_cmd_fn=lambda _cmd: (-1, "", "not found"),
    )
    assert report["readiness"]["recommended_stage"] == "unsupported_host"
    assert report["kernel"]["kvm"]["usable"] is False
    assert report["kernel"]["user_namespaces"]["supported"] is False

    proc = subprocess.run(
        [sys.executable, str(POC_DIR / "check_runtime_capabilities.py"), "--compact"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    cli_report = json.loads(proc.stdout)
    assert set(cli_report.keys()) == {"host", "runtimes", "kernel", "readiness"}
