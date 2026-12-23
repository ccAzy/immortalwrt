# ImmortalWrt for Cudy TR3000

基于 [padavanonly/immortalwrt-mt798x-mtwifi](https://github.com/padavanonly/immortalwrt-mt798x-mtwifi)（原名 `immortalwrt-mt798x-6.6`，GitHub 自动重定向）`openwrt-24.10-6.6` 分支快照的 Cudy TR3000 v1 定制固件，适用于 MT7981 (Filogic 820) 平台。

## 特性

- **内核**：Linux 6.6 LTS，含 BBRv3 补丁（`target/linux/generic/hack-6.6/602-net-tcp_bbr-bbrv3.patch`）
- **WiFi 驱动**：MTK 闭源 `mt_wifi`(mx1e) + WARP v2；双频 2.4G(WE40) / 5G(HE80)；已移植上游 `711843c` 的 **18 条安全补丁**（`package/mtk/drivers/mt_wifi/patches/025`–`042`：加密随机数、组密钥、OWE/EAPOL 内存安全、SAE/PMF/WNM/GAS/RRM 边界检查、分片拷贝长度等）
- **WiFi 默认值**：SSID 与密码**不预置**（首次启动自动生成 `ImmortalWrt` / `ImmortalWrt_5GHz`，**不隐藏**），刷完自行在「网络 → 无线」里设——隐藏 SSID 是本机手工配置，不是固件默认
- **硬件加速**：有线 HNAT / 无线 WHNAT 全锥形 NAT（`luci-app-turboacc-mtk`，需 `kmod-tls=y` 才会进固件）；已移植上游 `c377f2a` 的 **HNAT/ethernet 驱动修复**（PPE cache/init/idle、VLAN skb 归属、CoW 注入、PPD 生命周期、MT7531 双 CPU 口、新增 `9999-06`–`18` 等 16 个补丁）
- **TCP 调优**：BBRv3 + `fq_codel`，conntrack 上限 65536，socket 缓冲区 6MB（`configs/tr3000-sysctl.conf`）
- **DNS**：`stubby` 提供 DNS-over-TLS（阿里 223.5.5.5 / 223.6.6.6 + 腾讯 `dot.pub`），`dnsmasq` 8k 缓存、不缓存否定应答
- **广告过滤**：`adblock-fast` 已装但**默认关闭**（`enabled='0'`，且 5.5 万条规则不进固件）；刷完需自己挂规则源再启用，或用 `工具/restore-my-config.sh` 生成屏蔽表
- **文件共享**：ksmbd (SMB) + wsdd2 局域网发现 + dufs（Web 文件服务器）
- **主题**：Argon / Aurora / Vantage 三套 + 一键切换（系统 → 主题切换）
- **诊断工具**：`timeout`（busybox applet）、`kdig`、`tcping`、`tcpdump`、`iperf3`、`mtr`、`conntrack`

## 变体怎么选（先看这个）

工作流输入 `variant` 的三个值对应三个设备 profile。**标签里的 64M/112M/256M 不是闪存容量**，前两个都是 128MB 闪存的机器：

| variant | 设备 profile | 适用硬件 / 前提 | UBI 分区 | Release 资产前缀 |
| --- | --- | --- | --- | --- |
| `64M` | `cudy_tr3000-v1`（R47） | **128MB 闪存** + 原厂 Cudy U-Boot 分区布局 | 64 MiB（`reg = <0x5c0000 0x4000000>`） | `TR3000-64M-original-uboot-*` |
| `112M`（当前在用） | `cudy_tr3000-v1-ubootmod`（R47） | **128MB 闪存** + 已刷 OpenWrt U-Boot Mod 布局 | 112 MiB（`reg = <0x5c0000 0x7000000>`） | `TR3000-112M-ubootmod-*` |
| `256M` | `cudy_tr3000-v1-256mb`（R103） | **仅 256MB 闪存批次**，128MB 机器绝不适用 | 230 MiB（`reg = <0x5c0000 0xe600000>`） | `TR3000-256M-256mb-*` |

- `64M` 只剩约 64 MiB UBI 空间，应用装多了容易紧张；`112M` 需要机器上已有 **UBI 112 MiB（起点 `0x5c0000`）的 U-Boot 布局**——例如 [Yuzhii0718/bl-mt798x-dhcpd](https://github.com/Yuzhii0718/bl-mt798x-dhcpd) 的 `cudy_tr3000-v1` 默认配置（`MTDPARTS ...2048k(fip),114688k(ubi)`，就是 112 MiB），或 weekdaycare 三分区 U-Boot Mod 的 112M 档。**原厂 U-Boot 的机器直接刷 `112M` 会因分区表不匹配起不来**。
- 固件构建产物本身**不打包 U-Boot**。`112M` / `256M` 能否启动取决于你机器上已有的 U-Boot 布局；没有匹配的 U-Boot 时请先准备并核对，不要把 `ubootmod` 固件往原厂布局的机子上灌。配套 112M U-Boot 可用本仓库手动触发的 `构建 TR3000 U-Boot（DHCP）` 工作流（见下，来源 Yuzhii0718 上游）；256M / 三分区 U-Boot 是 weekdaycare fork 等下游的扩展，不在该工作流范围。
- 日常升级用 `*-upgrade.bin`（`squashfs-sysupgrade`），系统起不来时用 `*-recovery.bin`（`initramfs-kernel`）；下载后先核对 `SHA256SUMS.txt`。

## 预置包

| 分类 | 包 |
| --- | --- |
| 加速 | luci-app-turboacc-mtk、tc-tiny、ip-full、ethtool |
| DNS / 过滤 | stubby、getdns、adblock-fast、luci-app-adblock-fast |
| 文件 | luci-app-ksmbd、wsdd2、dufs、luci-app-dufs |
| 网络 | luci-app-ddns、luci-app-wol、luci-app-eqos-mtk、luci-app-wrtbwmon、luci-app-mtwifi-cfg |
| 工具 | htop、nano、bash、coreutils、unzip、tcping、conntrack、iperf3、mtr-json、netcat、knot-dig |
| 主题 | luci-theme-argon、luci-app-argon-config、luci-theme-aurora、luci-app-aurora-config、luci-theme-vantage、luci-app-vantage、luci-app-theme-switch |
| 系统 | zram-swap、kmod-mtd-rw、zoneinfo-asia、luci-app-ttyd |

## 默认配置

- **IP**：`192.168.6.1`（源码层已改死 `config_generate`，不是刷机脚本改的）
- **用户**：`root`，LAN 侧 192.168.6.1，WAN 走 DHCP（光猫之后）
- **DNS**：首次启动由 `96_stubby-setup` 拉起 stubby，`97_dnsmasq-tuning` 调缓存；`rc.local` 里有两阶段兜底（180 秒等不到 DoT 就退回运营商 DNS，不会断网）
- **访客网络**：`95_guest-network` 建 `192.168.7.0/24` + 客户端隔离
- **主题**：默认 Vantage（`99_luci-theme-default`）
- **opkg 签名**：默认关闭（`99_opkg-no-signature`，便于装社区包）

> 固件里**没有** OpenClash、AdGuard Home、luci-app-upnp、bandix —— 上一版 README 写错了。
> 代理客户端按需自己装（`opkg install luci-app-openclash` 或 Nikki）；广告过滤统一走 adblock-fast，不装 AdGuard Home。

### 112M 变体的代理工具怎么选

固件本身不预装代理，112M（128MB 闪存 / UBI 112MiB）足够装一套，但不要同时装多套：

- **首选 Nikki（mihomo 内核 + LuCI）**：体积和功能最均衡，规则分流 / TUN / 订阅转换都有。
- **最省资源：HomeProxy（sing-box 内核）**：内存占用最低，适合 VLESS-REALITY / Hysteria2 / TUIC 等 sing-box 系协议；需确认 opkg 源有 `luci-app-homeproxy` + `sing-box`。
- **OpenClash**：功能最全但最重（mihomo 内核 + Geo 数据 + 依赖几十 MB），112M 能装、64M 不建议；只保留一个内核，别开超大 Geo 规则集。
- **PassWall / SSR Plus**：依赖多、体积大，112M 上不如 Nikki / HomeProxy 划算。

## 快速构建

### 环境要求

Debian 11+ / Ubuntu 20.04+，AMD64，≥4GB RAM，≥25GB 磁盘。

```bash
sudo apt update -y
sudo apt install -y build-essential clang flex bison g++ gawk gcc-multilib \
  gettext git libncurses-dev libssl-dev rsync unzip zlib1g-dev file wget \
  python3 zstd ccache
```

### 编译

```bash
# 本仓库本身就是完整源码树（不再 clone 上游覆盖定制）
git clone https://github.com/ccAzy/immortalwrt.git
cd immortalwrt

# 第三方 feeds 已 pin 到固定 commit（feeds.conf.default），保证可复现
./scripts/feeds update -a && ./scripts/feeds install -a

cp defconfig/mt7981-ax3000.config .config
make defconfig
make -j$(nproc) V=s
```

固件输出：`bin/targets/mediatek/filogic/`

> ⚠️ `make defconfig` 在这套环境里**不稳定**：会把已经进固件的包或设备变体关掉。
> `build-local.sh` 与 CI 都带「自愈」步骤（跑完 `make defconfig` 后逐条检查关键包与三个变体，缺了就补回来再跑一遍）。
> **这些包不能手写进自愈列表**：`luci-i18n-*` 这类符号由 `luci.mk` 自动生成、不在 metadata 里，写进去会让自愈永不收敛。

> **优先用 `./build-local.sh`**，不要照上面那四行裸跑：手写流程没有 `scripts/heal-config.sh` 自愈，也没有执行位/CRLF 修复和产物校验。
> 在 Windows 上请用 WSL2 Ubuntu（或原生 Linux）跑 `build-local.sh`；脚本用 `nproc`、`/usr/lib/ccache` 与 `tar -I zstd`，Git Bash 下跑不通。
> CI 固定在 `ubuntu-22.04`（与本地验证环境一致；24.04 的 glibc 默认隐藏 `off64_t`，host binutils 需要额外宏）。

### 本地增量编译

```bash
./build-local.sh              # 从断点跑到出固件（每步打标记，可反复重跑）
./build-local.sh setup       # 只跑某一步
./build-local.sh clean       # 清标记（不动 build_dir）
./build-local.sh distclean   # 彻底重来
```

## CI 自动构建

GitHub Actions（`ubuntu-22.04`，超时 360 分钟）：

- **工作流自检先跑**：`scripts/check-workflow-shell.py .github/workflows/*.yml` 解析 YAML（重复 key 直接报错）、把每个 `run:` 块过 `bash -n`、并要求所有 `uses:` pin 到 40 位 commit SHA（不再用可被上游改写的 `@v5` 浮动 tag）
- **TR3000 适配回归**：`scripts/check-tr3000.py` 校验三份 DTS 的 UBI 64/112/230MiB、`filogic.mk` 三设备、defconfig 三 profile、`mt_wifi` 安全补丁 025–042、workflow variant 映射
- **variant 默认 `112M`**（当前在用；`all` 冷编译有触碰 360 分钟上限风险）；**`kmods` 默认 `needed`**：关闭 `CONFIG_ALL_KMODS`，只编固件所需 kmod（冷编译显著更快），要完整 kmod 仓库时手动选 `all`
- ccache + `dl` + `toolchain` + `build_dir` 四层缓存；`build_dir` 使用 **v2 key = 配置种子 + 源码指纹**（`git ls-tree` 哈希 target/package/files/configs/defconfig），源码变化时丢弃旧 build_dir，避免旧产物干扰；其余三层按配置种子复用
- `cache-keepalive.yml` 每周一、周四只做 restore 给缓存续期（防 GitHub 7 天闲置回收），不编译
- 冷启动 `kmods=all` 实测约 5h17m（2026-12-23）；`kmods=needed` 与缓存命中后的耗时待下次构建实测
- 产物上传 Artifact（保留 14 天）并附到 Release；`SHA256SUMS.txt` 覆盖全部固件 **和 `packages.tar.zst`**；每次成功发布后自动只保留最近 5 个 `tr3000-*` Release

## 可选：构建配套 U-Boot（手动触发）

`.github/workflows/build-uboot.yml`（Actions → `构建 TR3000 U-Boot（DHCP）` → Run workflow）：

- 源码：**`Yuzhii0718/bl-mt798x-dhcpd`**（你当前用的 U-Boot 上游），`ref` 默认固定为 commit `1d9922ed…`（2026-12-23 的 `master` HEAD），可手动指定别的分支/tag/commit；**不会跟随上游漂移**。
- `version` 可选 `SP2`（默认，对应上游最新 Release 里 cudy_tr3000-v1 的 `_SP2-...-fixed-parts` 资产）/ `2025` / `SP1`。
- 只编上游原生支持的这一组：`SOC=mt7981 BOARD=cudy_tr3000-v1 VERSION=SP2 VARIANT=default MULTI_LAYOUT=0 FIXED_MTDPARTS=1` → 默认单布局，`MTDPARTS` 的 UBI 为 **112 MiB**（`...2048k(fip),114688k(ubi)`），匹配本仓库 `112M` ubootmod 固件。
- 产物为 `fip-*.bin`（ATF+U-Boot FIP）与 `bl2-*.img`（preloader），加 `_YY.MM.DD` 日期后缀，附 `SHA256SUMS.txt`，发布到 `Uboot-时间戳` Release；**绝不自动刷写设备**。
- **上游没有 `cudy_tr3000-v1-256mb` 或 `multi_layout` 配置**，所以本工作流不构建 256M 单分区或 128M 三分区 U-Boot；需要那些请用 weekdaycare/bl-mt798x-dhcpd 等下游 fork。
- 刷 U-Boot 风险高于刷固件：确认机型是 Cudy TR3000 v1 128MB 闪存并核对 U-Boot 布局；变砖需 TTL/编程器救。

## 上游与更新巡检

- 本仓库起点是 padavanonly 的源码树 **2026-11-07 本地快照 + 定制**，设备定义 / DTS / 闭源驱动来自上游，不做自动 merge；上游 2026-12 已更名为 `padavanonly/immortalwrt-mt798x-mtwifi`。
- 2026-12-23 已**人工移植上游 11-07 之后的两个实质修复**：
  - `711843c0f6` `mtwifi: fix security vulnerabilities` → 18 个 mt_wifi 安全补丁（`09730cc`）；
  - `c377f2a926` `mediatek: fix hnat and ethernet drivers` → 27 个文件，+2768/−208（`c8e7b7a`）。上游 parent 与本快照在 `9999-02-mtk_enhance.patch` 的上下文不同，该文件的 −16 行改动按同语义适配，其余 26 个文件原样应用。
  - 上游同期 merge（`c7b9308` 等）带入的其它新设备（netcore n30 pro / nradio / cmcc xr30 等）与 TR3000 无关，未引入。
- `.github/workflows/watch-upstream.yml` 每月 1 日 02:00 UTC 比对上游 `openwrt-24.10-6.6` HEAD 与 `configs/upstream-watch` 基线：**有前进就让任务失败发通知**，Job Summary 附 compare 链接；只报告，不自动 merge、不改文件。评估并同步（或决定跳过）后，手动把 `configs/upstream-watch` 的首个 SHA 更新为新基线。
- `configs/upstream-watch` 的基线 `c377f2a9…` 是 2026-12-23 观察到的上游 HEAD；上述两个提交已移植，所以当前巡检应与上游一致。以后上游再前进会触发失败通知，同步后更新该 SHA。

## 刷机

1. 先按上面「变体怎么选」确认你的闪存和 U-Boot 布局，只下载对应前缀的升级包（如 `TR3000-112M-ubootmod-upgrade.bin`）。
2. 核对 `SHA256SUMS.txt`（`sha256sum -c` 或手动比对）。
3. LuCI 系统 → 备份/升级，或 `sysupgrade -n <文件>`；首次启动后访问 `http://192.168.6.1`。

## 致谢

- [OpenWrt](https://openwrt.org)
- [ImmortalWrt](https://github.com/immortalwrt)
- [padavanonly/immortalwrt-mt798x-mtwifi](https://github.com/padavanonly/immortalwrt-mt798x-mtwifi)（原 `immortalwrt-mt798x-6.6`）
- U-Boot 来源：[Yuzhii0718/bl-mt798x-dhcpd](https://github.com/Yuzhii0718/bl-mt798x-dhcpd)（hanwckf's u-boot by Yuzhii 的 mt798x DHCP 改版，GPL-2.0）；256M/三分区扩展参考 [weekdaycare/bl-mt798x-dhcpd](https://github.com/weekdaycare/bl-mt798x-dhcpd)
- [kenzok8/openwrt-packages](https://github.com/kenzok8/openwrt-packages)
- 主题：[sbwml/luci-theme-argon](https://github.com/sbwml/luci-theme-argon)、[eamonxg/luci-theme-aurora](https://github.com/eamonxg/luci-theme-aurora)、[anothaDev/luci-theme-vantage](https://github.com/anothaDev/luci-theme-vantage)

## License

GPL-2.0-only，见 [LICENSES/GPL-2.0](LICENSES/GPL-2.0)。
