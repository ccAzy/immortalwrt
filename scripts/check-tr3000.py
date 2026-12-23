#!/usr/bin/env python3
"""TR3000 硬件适配回归门禁（防同步上游/误改把 128M/256M 适配改坏）。

检查项：
  1. 三份 DTS 的 &ubi reg（64MiB / 112MiB / 230MiB 分区起点 0x5c0000）；
  2. filogic.mk 三个 cudy_tr3000 设备的 DTS 名与 IMAGE_SIZE；
  3. defconfig 里三个设备 profile 仍为 =y；
  4. mt_wifi 安全补丁 025–042 全部存在且非空；
  5. build-firmware.yml 的 variant → 设备映射未被改错。

用法: python3 scripts/check-tr3000.py
退出码: 0 通过 / 1 有违规
"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8", errors="replace")


bad = []

# 1. DTS UBI 分区
dts_expect = {
    "target/linux/mediatek/dts/mt7981b-cudy-tr3000-v1.dts": "0x4000000",
    "target/linux/mediatek/dts/mt7981b-cudy-tr3000-v1-ubootmod.dts": "0x7000000",
    "target/linux/mediatek/dts/mt7981b-cudy-tr3000-v1-256mb.dts": "0xe600000",
}
for rel, size in dts_expect.items():
    p = ROOT / rel
    if not p.is_file():
        bad.append(f"缺少 DTS: {rel}")
        continue
    txt = read(rel)
    m = re.search(r"&ubi\s*\{[^}]*?reg\s*=\s*<\s*0x5c0000\s+(0x[0-9a-fA-F]+)\s*>\s*;", txt, re.S)
    if not m:
        bad.append(f"{rel}: 找不到 &ubi reg = <0x5c0000 ...>")
    elif m.group(1).lower() != size:
        bad.append(f"{rel}: UBI 大小 {m.group(1)} != 期望 {size}")

# 2. filogic.mk 设备定义
mk = read("target/linux/mediatek/image/filogic.mk")
dev_expect = {
    "cudy_tr3000-v1": ("mt7981b-cudy-tr3000-v1", "65536k"),
    "cudy_tr3000-v1-ubootmod": ("mt7981b-cudy-tr3000-v1-ubootmod", "114688k"),
    "cudy_tr3000-v1-256mb": ("mt7981b-cudy-tr3000-v1-256mb", "235520k"),
}
for dev, (dts, size) in dev_expect.items():
    m = re.search(rf"^define Device/{re.escape(dev)}\n(.*?)^endef", mk, re.M | re.S)
    if not m:
        bad.append(f"filogic.mk 缺少 Device/{dev}")
        continue
    block = m.group(1)
    dm = re.search(r"^\s*DEVICE_DTS\s*:=\s*(\S+)", block, re.M)
    sm = re.search(r"^\s*IMAGE_SIZE\s*:=\s*(\S+)", block, re.M)
    if not dm or dm.group(1) != dts:
        bad.append(f"Device/{dev}: DEVICE_DTS 期望 {dts}，实得 {dm.group(1) if dm else '缺失'}")
    if not sm or sm.group(1) != size:
        bad.append(f"Device/{dev}: IMAGE_SIZE 期望 {size}，实得 {sm.group(1) if sm else '缺失'}")
    if f"TARGET_DEVICES += {dev}" not in mk:
        bad.append(f"filogic.mk 缺少 TARGET_DEVICES += {dev}")

# 3. defconfig 三个 profile
defconfig = read("defconfig/mt7981-ax3000.config")
for dev in dev_expect:
    sym = f"CONFIG_TARGET_DEVICE_mediatek_filogic_DEVICE_{dev}=y"
    if sym not in defconfig.splitlines():
        bad.append(f"defconfig 缺少 {sym}")

# 4. mt_wifi 安全补丁 025–042
sec_patches = [
    "025-security-fix-cryptographic-random.patch",
    "026-security-fix-group-key-generation.patch",
    "027-security-fix-owe-memory-safety.patch",
    "028-security-fix-eapol-memory-safety.patch",
    "029-security-reject-unset-personal-pmk.patch",
    "030-security-bind-sae-key-to-peer.patch",
    "031-security-limit-wps-enrollment.patch",
    "032-security-check-ap-controlled-port.patch",
    "033-security-normalize-pmf-action-category.patch",
    "034-security-gate-iapp-update.patch",
    "035-security-wnm-event-and-element-bounds.patch",
    "036-security-gas-request-and-event-bounds.patch",
    "037-security-rrm-neighbor-bounds.patch",
    "038-security-ft-kdp-event-bounds.patch",
    "039-security-channel-switch-element-bounds.patch",
    "040-security-fragment-copy-lengths.patch",
    "041-security-sae-transient-state.patch",
    "042-security-discard-failed-rsn-negotiation.patch",
]
pdir = ROOT / "package/mtk/drivers/mt_wifi/patches"
for name in sec_patches:
    p = pdir / name
    if not p.is_file() or p.stat().st_size == 0:
        bad.append(f"缺少或为空的 mt_wifi 安全补丁: {name}")

# 5. workflow variant 映射
wf = read(".github/workflows/build-firmware.yml")
variant_expect = {
    "112M": "cudy_tr3000-v1-ubootmod",
    "64M": "cudy_tr3000-v1",
    "256M": "cudy_tr3000-v1-256mb",
}
for variant, dev in variant_expect.items():
    pat = rf"^\s*{re.escape(variant)}\s*\)\s*\n\s*DEVS=\"[^\"]*\b{re.escape(dev)}\b[^\"]*\""
    if not re.search(pat, wf, re.M):
        bad.append(f"build-firmware.yml: variant {variant} 未映射到 {dev}")

if bad:
    print(f"[FAIL] TR3000 适配回归发现 {len(bad)} 处问题：", file=sys.stderr)
    for item in bad:
        print("  - " + item, file=sys.stderr)
    sys.exit(1)
print(
    "[OK] TR3000 适配回归通过：DTS UBI 64/112/230MiB、filogic.mk 三设备、"
    "defconfig 三 profile、mt_wifi 安全补丁 025–042、variant 映射均正常"
)
