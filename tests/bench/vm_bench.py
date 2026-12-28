#!/usr/bin/env python3
"""Benchmarks Ajar against Ubuntu in identical virtual PCs.

Every system runs in the same QEMU/KVM machine: 4 CPUs, 8 GB memory, UEFI,
one 80 GB virtio disk (raw file on the same storage), the same virtual
graphics card, and a user logged in automatically through the system's own
login screen. Each system gets one warm-up start (first-start jobs like
snap seeding and Firefox's first profile) and then N timed starts.

Measured per system (the median of the timed starts where it applies):
  boot_desktop_s   power on -> the desktop runs for the logged-in user (wall clock)
  boot_kernel_s / boot_userspace_s / boot_graphical_s   from systemd-analyze
  mem_used_mib     memory in use 2 minutes after the desktop appears (free: used)
  processes        number of processes then
  disk_used_gib    space the installed system takes on its disk
  firefox_cold_s / firefox_warm_s   Firefox headless page render, first and second time after a start
  zip_mips         7-Zip's own benchmark (all CPUs), total rating
  py_nbody_s / py_fannkuch_s   the same Python script with the system's own Python
  disk_write_mbs / disk_read_mbs   1 GiB written and read with direct I/O
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "vm"))
from qemu_vm import VM  # noqa: E402
from phase2_test import SSH, SSH_PORT, sh  # noqa: E402
import phase4_test as p4  # noqa: E402

DESKTOP_PROC = {"ajar-kde": "plasmashell", "ajar-gnome": "gnome-shell", "ubuntu-gnome": "gnome-shell"}


def start(name, work, disk):
    vars_copy = work / f"OVMF_VARS-{name}.fd"
    if not vars_copy.exists():
        sh(f"cp /usr/share/OVMF/OVMF_VARS_4M.fd {vars_copy}")
    return VM(name, work, [
        "-drive", "if=pflash,format=raw,unit=0,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd",
        "-drive", f"if=pflash,format=raw,unit=1,file={vars_copy}",
        "-drive", f"file={disk},if=none,id=d0,format=raw,cache=none,aio=native,discard=unmap",
        "-device", "virtio-blk-pci,drive=d0",
        "-netdev", f"user,id=n0,hostfwd=tcp:127.0.0.1:{SSH_PORT}-:22",
        "-device", "virtio-net-pci,netdev=n0",
        "-device", "virtio-tablet-pci",
    ], memory_gb=8, cpus=4, no_reboot=False)


# ------------------------------------------------------------------ disks
def ajar_disk(image, target, work, key, name):
    d = p4.make_disk(image, target, work, key)
    out = work / f"{name}.raw"
    d.rename(out)
    return out


def ubuntu_disk(work, key, cloud_img):
    """Ubuntu 26.04 from its official cloud image, made into a desktop with
    Ubuntu's own 'ubuntu-desktop-minimal' set (GNOME, Firefox) on first start."""
    raw = work / "ubuntu-gnome.raw"
    sh(f"qemu-img convert -O raw {cloud_img} {raw} && truncate -s 80G {raw}")
    pub = (key.parent / (key.name + ".pub")).read_text().strip()
    user_data = f"""#cloud-config
users:
  - name: tester
    gecos: Ajar Tester
    groups: [sudo, adm]
    shell: /bin/bash
    sudo: ALL=(ALL) NOPASSWD:ALL
    lock_passwd: false
    ssh_authorized_keys: [{json.dumps(pub)}]
chpasswd:
  expire: false
  users:
    - {{name: tester, password: {p4.TEST_PASSWORD}, type: text}}
ssh_pwauth: false
package_update: true
packages: [ubuntu-desktop-minimal, 7zip, fio]
write_files:
  - path: /etc/gdm3/custom.conf
    content: |
      [daemon]
      AutomaticLoginEnable=true
      AutomaticLogin=tester
  - path: /etc/netplan/90-desktop.yaml
    permissions: '0600'
    content: |
      network:
        version: 2
        renderer: NetworkManager
runcmd:
  - systemctl set-default graphical.target
  - systemctl disable systemd-networkd-wait-online.service || true
  - rm -f /etc/netplan/50-cloud-init.yaml
  - touch /etc/cloud/cloud-init.disabled
power_state:
  mode: poweroff
  timeout: 120
"""
    (work / "user-data").write_text(user_data)
    (work / "meta-data").write_text("instance-id: ajar-bench-ubuntu\nlocal-hostname: ubuntu\n")
    seed = work / "seed.iso"
    sh(f"cloud-localds {seed} {work / 'user-data'} {work / 'meta-data'}")
    vars_copy = work / "OVMF_VARS-ubuntu-setup.fd"
    sh(f"cp /usr/share/OVMF/OVMF_VARS_4M.fd {vars_copy}")
    vm = VM("ubuntu-setup", work, [
        "-drive", "if=pflash,format=raw,unit=0,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd",
        "-drive", f"if=pflash,format=raw,unit=1,file={vars_copy}",
        "-drive", f"file={raw},if=none,id=d0,format=raw,cache=unsafe,discard=unmap",
        "-device", "virtio-blk-pci,drive=d0",
        "-drive", f"file={seed},media=cdrom,readonly=on",
        "-netdev", "user,id=n0", "-device", "virtio-net-pci,netdev=n0",
    ], memory_gb=8, cpus=4, no_reboot=True)
    vm.wait_exit(5400)          # cloud-init installs the desktop, then powers off
    sh(f"cp {vars_copy} {work / 'OVMF_VARS-ubuntu-gnome.fd'}")
    return raw


# ------------------------------------------------------------- measuring
def wait_desktop(ssh: SSH, proc: str, t0: float, timeout=900):
    end = time.time() + timeout
    while time.time() < end:
        ok, _ = p4.desktop_up(ssh, proc)
        if ok:
            return round(time.time() - t0, 1)
        time.sleep(1)
    return None


def analyze(ssh):
    for _ in range(90):
        rc, st = ssh("systemctl is-system-running", quiet=True)
        if st.strip().splitlines()[-1:] and st.strip().splitlines()[-1] in ("running", "degraded"):
            break
        time.sleep(4)
    rc, out = ssh("systemd-analyze 2>&1", quiet=True)

    def sec(label):
        m = re.search(r"([\d.]+(?:min|s|ms))(?:\s|\))[^+=]*\(" + label + r"\)", out) or \
            re.search(r"([\dmin.\s]+s) \(" + label + r"\)", out)
        return to_s(m.group(1)) if m else None
    g = re.search(r"graphical\.target reached after ([\dmin.\s]+?s) in userspace", out)
    return {"boot_kernel_s": sec("kernel"), "boot_userspace_s": sec("userspace"),
            "boot_graphical_s": to_s(g.group(1)) if g else None, "systemd_analyze": out.strip()[-300:]}


def to_s(txt):
    txt = txt.strip()
    total = 0.0
    for num, unit in re.findall(r"([\d.]+)\s*(min|ms|s)", txt):
        total += float(num) * {"min": 60, "s": 1, "ms": 0.001}[unit]
    return round(total, 2)


def one_boot(name, work, disk, key, timed=True):
    ssh = SSH(key, "tester")
    t0 = time.time()
    vm = start(name, work, disk)
    try:
        if not ssh.wait_up(900):
            raise RuntimeError(f"{name}: no SSH")
        desktop_s = wait_desktop(ssh, DESKTOP_PROC[name], t0)
        res = {"boot_desktop_s": desktop_s}
        res.update(analyze(ssh))
        time.sleep(120)
        rc, out = ssh("free -b | awk '/^Mem:/{print $3, $7}'; ps -e --no-headers | wc -l; "
                      "if [ -d /sysroot/ostree ]; then df -B1 --output=used /sysroot | tail -1; else df -B1 --output=used / | tail -1; fi", quiet=True)
        vals = out.split()
        try:
            res["mem_used_mib"] = round(int(vals[0]) / 2**20)
            res["mem_available_mib"] = round(int(vals[1]) / 2**20)
            res["processes"] = int(vals[2])
            res["disk_used_gib"] = round(int(vals[3]) / 2**30, 2)
        except (IndexError, ValueError):
            res["raw"] = out
        ff = "TIMEFORMAT=%R; { time firefox --headless --screenshot /tmp/ff.png file:///etc/os-release >/dev/null 2>&1; } 2>&1 | tail -1"
        rc, c = ssh(ff, timeout=300, quiet=True)
        rc, w = ssh(ff, timeout=300, quiet=True)
        res["firefox_cold_s"], res["firefox_warm_s"] = num(c), num(w)
        return vm, ssh, res
    except Exception:
        vm.kill()
        raise


def num(s):
    m = re.findall(r"[\d.]+", s or "")
    return float(m[-1]) if m else None


def heavy(ssh):
    res = {}
    rc, out = ssh("Z=$(command -v 7zz || command -v 7z); $Z b 2>&1 | tail -4", timeout=900, quiet=True)
    m = re.search(r"Tot:\s+\d+\s+\d+\s+(\d+)", out)
    res["zip_mips"] = int(m.group(1)) if m else None
    res["zip_raw"] = out[-300:]
    ssh.put(HERE / "pybench.py", "/tmp/pybench.py")
    rc, out = ssh("python3 /tmp/pybench.py", timeout=600, quiet=True)
    try:
        j = json.loads(out.strip().splitlines()[-1])
        res.update({"python": j["python"], "py_nbody_s": j["nbody_s"], "py_fannkuch_s": j["fannkuch_s"]})
    except (ValueError, IndexError):
        res["py_raw"] = out[-300:]
    # Disk: the same fio job everywhere (1 GiB file in the home folder, direct I/O,
    # 1 MiB blocks for MB/s, 4 KiB random blocks at queue depth 32 for IOPS).
    fio = ("cd $HOME && fio --name=b --filename=fiotest --size=1G --direct=1 --ioengine=libaio "
           "--output-format=json --group_reporting ")
    jobs = {"seq_write": "--rw=write --bs=1M --iodepth=8", "seq_read": "--rw=read --bs=1M --iodepth=8",
            "rand_read": "--rw=randread --bs=4k --iodepth=32 --runtime=20 --time_based",
            "rand_write": "--rw=randwrite --bs=4k --iodepth=32 --runtime=20 --time_based"}
    # Ajar's /usr is read-only; a temporary overlay (gone at the next start)
    # lets us add fio for this measurement only.
    ssh("command -v fio || { sudo bootc usr-overlay; sudo dnf5 -y -q install fio; }", timeout=600, quiet=True)
    for k, opts in jobs.items():
        rc, out = ssh(fio + opts + " 2>/dev/null", timeout=600, quiet=True)
        try:
            j = json.loads(out[out.find("{"):])["jobs"][0]
            side = j["read"] if "read" in k else j["write"]
            if k.startswith("seq"):
                res[f"disk_{k}_mbs"] = round(side["bw_bytes"] / 1e6)
            else:
                res[f"disk_{k}_iops"] = round(side["iops"])
        except (ValueError, KeyError, IndexError):
            res[f"disk_{k}_raw"] = out[-200:]
    ssh("rm -f $HOME/fiotest", quiet=True)
    rc, v = ssh("Z=$(command -v 7zz || command -v 7z); $Z | head -3 | grep -i 7-zip; "
                "systemd-analyze blame --no-pager | head -6", quiet=True)
    res["versions_and_slowest_start_jobs"] = v.strip()
    rc, osr = ssh("grep PRETTY_NAME /etc/os-release; uname -r", quiet=True)
    res["os"] = osr.strip()
    return res


def bench(name, work, disk, key, boots, setup=None):
    # warm-up start (first-start jobs), not counted
    vm, ssh, _ = one_boot(name, work, disk, key)
    if setup:
        setup(ssh)
    ssh("sudo systemctl poweroff", timeout=20, quiet=True)
    vm.wait_exit(300)
    runs = []
    for i in range(boots):
        vm, ssh, r = one_boot(name, work, disk, key)
        if i == boots - 1:
            r.update(heavy(ssh))
            vm.qmp.screenshot(work.parent / "out" / f"{name}-desktop.png")
        runs.append(r)
        ssh("sudo systemctl poweroff", timeout=20, quiet=True)
        try:
            vm.wait_exit(300)
        except Exception:  # noqa: BLE001
            vm.kill()
    summary = {}
    for k in runs[0]:
        vals = [r.get(k) for r in runs if isinstance(r.get(k), (int, float))]
        summary[k] = statistics.median(vals) if vals else runs[-1].get(k)
    summary["runs"] = runs
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--ubuntu-img", required=True)
    ap.add_argument("--boots", type=int, default=3)
    ap.add_argument("--only", default="ajar-kde,ajar-gnome,ubuntu-gnome")
    a = ap.parse_args()
    a.work.mkdir(parents=True, exist_ok=True)
    a.out.mkdir(parents=True, exist_ok=True)
    key = a.work / "id_test"
    if not key.exists():
        sh(f"ssh-keygen -q -t ed25519 -N '' -f {key}")
    results = {}
    resf = a.out / "vm-results.json"

    def save():
        resf.write_text(json.dumps(results, indent=1))

    for name in a.only.split(","):
        try:
            if name.startswith("ajar"):
                did = name.split("-")[1]
                d = p4.catalog()[did]
                ref = f"ghcr.io/theraghavraman/{d['image']}:latest"
                sh(f"sudo podman pull -q {ref}")
                disk = ajar_disk(ref, ref, a.work, key, name)
                sh(f"sudo podman rmi -f {ref}", check=False)
                # first start: make the test user, with automatic login, as root
                vm = start(name, a.work, disk)
                root = SSH(key, "root")
                if not root.wait_up(900):
                    raise RuntimeError("no SSH")
                p4.setup_user(root, d)
                root("rm -f /etc/ajar/test-mode; systemctl poweroff", timeout=20, quiet=True)
                vm.wait_exit(300)
            else:
                disk = ubuntu_disk(a.work, key, a.ubuntu_img)
            results[name] = bench(name, a.work, disk, key, a.boots)
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            results[name] = {"error": f"{type(e).__name__}: {e}"}
        save()
        sh(f"rm -f {a.work}/*.raw", check=False)
    # the test machine itself, without a VM, for scale
    host = {}
    out = subprocess.run("Z=$(command -v 7zz || command -v 7z); $Z b 2>&1 | tail -4", shell=True,
                         capture_output=True, text=True).stdout
    m = re.search(r"Tot:\s+\d+\s+\d+\s+(\d+)", out)
    host["zip_mips"] = int(m.group(1)) if m else None
    results["host-runner"] = host
    save()
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
