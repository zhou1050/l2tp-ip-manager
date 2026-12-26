# L2TP IP Manager

在 Linux + systemd 上部署和管理 L2TP、SOCKS5。以 root 在服务器的 Bash 终端执行以下命令。

## 选择部署方式

| 服务 | 用途 | 云防火墙 |
| --- | --- | --- |
| SOCKS5 | 客户端填写代理 IP、端口、账号密码 | 放行所选 TCP 端口 |
| L2TP | 客户端建立拨号连接 | 放行所选 UDP 端口，关闭客户端 IPsec |

当前发布版为 [v2026.12.15-ppp-auto](https://github.com/zhou1050/l2tp-ip-manager/releases/tag/v2026.12.15-ppp-auto)。首次部署选择下面对应的一条命令。

## 部署 SOCKS5

下面创建账号 aaa、密码 123，监听 TCP 11088。请按需修改参数。

~~~bash
set +o history; unset HISTFILE; (f=$(mktemp) && trap 'rm -f -- "$f"' EXIT && curl -fsSL https://github.com/zhou1050/l2tp-ip-manager/releases/latest/download/sh.sh -o "$f" && bash "$f" sk5 user=aaa passwd=123 port=11088)
~~~

客户端填写服务器公网 IPv4、11088 和账号密码。服务由 systemd 守护，开机自动启动、异常退出后自动重启。

已下载脚本时，创建或更新账号可直接执行：

~~~bash
set +o history; unset HISTFILE; bash sh.sh sk5 user=aaa passwd=123 port=11088
~~~

每个账号使用独立端口，省略 port 时默认 1080。重复指定同一账号会更新密码和端口。Dante 使用 nologin 系统账号认证，其他系统账号重名时停止。当前支持 IPv4 TCP CONNECT，出口使用默认网卡。优先使用发行版软件包，缺包时校验官方 Dante 1.4.4 源码并本机编译。

检查服务和日志：

~~~bash
systemctl status l2tp-sk5-aaa.service --no-pager
journalctl -u l2tp-sk5-aaa.service -n 50 --no-pager
~~~

## 部署 L2TP

首次部署可直接指定全部参数，以下命令临时下载最新发布版脚本并安装：

~~~bash
set +o history; unset HISTFILE; (f=$(mktemp) && trap 'rm -f -- "$f"' EXIT && curl -fsSL https://github.com/zhou1050/l2tp-ip-manager/releases/latest/download/sh.sh -o "$f" && bash "$f" install --port 9000 --username aaa --password '123' --count 1 --max-connections 10 --ip-range 192.168.18)
~~~

命令退出时自动删除临时下载文件，当前目录不会新增 sh.sh。安装器会将脚本复制到 /usr/local/libexec/l2tp-ppp-manager.sh，供开机恢复 PPP 使用。服务配置、账号和备份也会保留。


上例创建一个账号 aaa，密码为示例值 123，监听 UDP 9000，每账号最多同时连接 10 条，地址池为 192.168.18.0/24。请按需修改账号和密码。--count 是创建账号数量；改为 10 时创建 aaa1 至 aaa10。--max-connections 是每账号同时连接上限。

需要 9000–9200 端口区间时，安装完成后执行：

~~~bash
set +o history; unset HISTFILE; (f=$(mktemp) && trap 'rm -f -- "$f"' EXIT && curl -fsSL https://github.com/zhou1050/l2tp-ip-manager/releases/latest/download/sh.sh -o "$f" && bash "$f" ports 9000-9200)
~~~

云防火墙需放行所选 UDP 端口或完整区间。已有安装再次执行 install 会重建本脚本的 L2TP 账号。交互安装可去掉 install 后面的参数，再按提示填写。

客户端使用服务器公网 IPv4 和配置的 UDP 端口。云平台映射公网地址到私网网卡时，脚本使用默认出口私网地址监听及 SNAT；最终公网出口由云平台映射决定。私网模式只选择一个本机入口。

Debian 缺少 PPP 模块时，脚本按运行内核完整版本和已安装内核包版本下载匹配模块；下载失败则安装严格同版本头文件及对应系列源码，本机编译并动态加载，检查 /dev/ppp 后继续安装。预编译包覆盖 Debian 12 的 6.1.0-54-cloud-amd64 和 Debian 13 的 6.12.121+deb13-cloud-amd64。软件源缺少匹配构建文件、模块签名或宿主机限制仍可能导致停止。通用自动编译当前仅针对 Debian。

## 已安装 L2TP 的更新与管理

### 内核变化与低资源服务器

L2TP 入口启动前会由 l2tp-ppp.service 检查 PPP，已安装的模块可用时直接继续。Debian 缺少驱动时优先下载严格匹配的预编译包，缺包才使用同版本源码和头文件单任务、低优先级编译。服务启动最多等待 15 分钟。内核升级后的自动修复需要软件源仍提供匹配包及可用网络。

Debian 13 指定云内核的编译及模块加载在 512 MiB 内存、1 CPU、无交换空间的限制下通过测试。该结果仅覆盖所测内核；资源更少、磁盘不足或其他内核版本仍可能失败。脚本不会自动创建交换空间或切换内核。Ubuntu/其他发行版的通用编译尚未覆盖。新内核不保证都存在预编译包。

检查启动准备状态：

~~~bash
systemctl status l2tp-ppp.service --no-pager
journalctl -u l2tp-ppp.service -n 60 --no-pager
~~~

已有安装下载新版后，运行下列命令应用启动检查，保留账号密码，现有拨号需重新连接：

~~~bash
set +o history; unset HISTFILE; (f=$(mktemp) && trap 'rm -f -- "$f"' EXIT && curl -fsSL https://github.com/zhou1050/l2tp-ip-manager/releases/latest/download/sh.sh -o "$f" && bash "$f" egress)
~~~

### 可选 TCP MSS 上限

默认关闭。安装 L2TP 后，使用最新发布版脚本开启：

交互操作可运行 bash sh.sh menu，选择 **20 TCP MSS 设置**，输入 1100 开启或 off 关闭，直接回车取消。菜单显示当前设置。

~~~bash
set +o history; unset HISTFILE; bash sh.sh mss 1100
~~~

对经过 PPP 接口双向转发的 TCP SYN（含 SYN-ACK），将 MSS 1101–65535 改为 1100，原本不超过 1100 的保持原值。现有 TCP 连接需重新建立后生效。规则通过 systemd 开机恢复，L2TP 卸载时清理。

关闭：

~~~bash
set +o history; unset HISTFILE; bash sh.sh mss off
~~~

### 增加拨号端口区间

已安装 L2TP 后，使用当前仓库脚本执行：

~~~bash
set +o history; unset HISTFILE; (f=$(mktemp) && trap 'rm -f -- "$f"' EXIT && curl -fsSL https://github.com/zhou1050/l2tp-ip-manager/releases/latest/download/sh.sh -o "$f" && bash "$f" ports 9000-9200)
~~~

区间起点必须等于当前 L2TP 监听端口。命令将区间流量转到该服务，保留账号和并发上限，并通过 systemd 开机加载。云防火墙需放行完整 UDP 区间。再次执行可调整区间；单端口可写 9000-9000。多个入口仍分别映射到各自地址。卸载 L2TP 时清理区间规则。

RouterOS 多条连接共用同一公网出口时，可为各条连接启用 Random Source Port。服务器端口区间与账号同时在线上限分别配置。

安装成功后自动设置 PPP 模块开机加载。云内核额外安装的模块与内核版本配套，升级内核后仍需确认驱动可用。诊断会提示检查随机源端口；连接跟踪的 Reply Src. Port 只说明回复方向映射，应结合回复字节计数判断是否实际收到数据。

上传或下载新版脚本后，保留账号密码更新入口出口映射：

~~~bash
set +o history; unset HISTFILE; bash sh.sh egress
~~~

映射更新会断开现有拨号，需要重连。install 会重建本脚本的 L2TP 账号。进入菜单、查看诊断和日志：

~~~bash
bash sh.sh menu
bash sh.sh check
bash sh.sh log
~~~

SOCKS5 使用独立账号和服务，L2TP 的 account、limit、uninstall 仅管理 L2TP。

## 命令历史与验证范围

部署命令统一附带 set +o history; unset HISTFILE，关闭当前 Bash 会话后续的历史记录及退出保存。整行命令可能在执行前已进入历史；需要避免其中的密码被记录时，先单独执行这两个设置并按回车，再执行部署命令。已有历史、进程参数、系统日志及终端记录仍可能被其他有权限的人查看。SOCKS5 用户名密码认证和纯 L2TP 均无传输加密。详见 [命令历史说明](使用说明.md#bash-命令历史隐私)。

Debian 12/13、Ubuntu 22.04/24.04 已完成实际 SOCKS5 访问、错误认证拒绝、进程自动恢复以及 L2TP 共存测试。CentOS 完整部署、云平台公网映射和整机重启需现场验证。L2TP 转发无需专门开启 BBR。详见 [测试报告](TEST_REPORT.md) 和 [完整使用说明](使用说明.md)。

## 账号固定出口

允许拨入任意入口：例如 hka1 绑定 .60，拨入 .60 或 .61 都从 .60 出口。未绑定账号跟随拨入 IP。

```bash
# 给已存在的 hka1、hka2 依次绑定 .60、.61
bash sh.sh account batch-bind --prefix hka --start 1 --count 2 --ip-start 118.107.221.60

# 批量新建并按文件分配出口，文件每行一个已配置的本机公网 IP
bash sh.sh account batch-add --prefix line --start 1 --count 60 --ip-file /root/ips.txt

bash sh.sh account bind --username hka1 --ip 118.107.221.60
bash sh.sh account bind --username hka1 --clear-ip
bash sh.sh account list
```

从 `2026.10.26-admin3` 起，菜单 **19 批量绑定出口 IP → 3 多个 IP 循环分配** 可直接输入账号前缀、起始序号、数量和 IP 列表，不必逐个绑定或创建临时文件。例如 245 个已存在的账号：

```bash
bash sh.sh account batch-bind --prefix hka --start 1 --count 245 \
  --ip-cycle 118.107.221.61,118.107.221.67,118.107.221.73,118.107.221.74,118.107.221.60
```

按输入顺序循环：hka1/hka6/... 使用 .61，hka2/hka7/... 使用 .67；245 个账号对应每个 IP 49 个账号。循环从所选起始账号重新开始。所有账号和 IP 先校验，缺失则整批不写入；绑定保留原密码。数量应填写实际已创建的账号数，绑定操作不会自动新增账号。菜单 19 还支持同一 IP、连续 IP、逐行 IP 文件和取消绑定。

绑定在下一次拨号生效；可添加 `--disconnect` 断开当前受管连接。IP 必须存在于本机入口映射；批量校验失败不部分写入。每个入口使用独立地址池，会话上线前配置独立 SNAT，下线清理。

## 管理

```bash
bash sh.sh account add --username line1
bash sh.sh account mod --username line1
bash sh.sh account del --username line1
bash sh.sh account batch-mod --prefix line --count 60
bash sh.sh account batch-disable --prefix line --count 60
bash sh.sh account batch-enable --prefix line --count 60
bash sh.sh limit 2
bash sh.sh log
bash sh.sh check
bash sh.sh uninstall
```

密码交互输入不回显；自动化可用 `--password-file`。导出默认不含密码，显式 `--with-passwords` 才生成可恢复的密码文件。卸载先备份，仅清理受管服务和规则；可用 `--keep-accounts` 保留账号。

## 系统与测试

复测目标：Debian 12、Debian 13、Ubuntu 22.04 LTS、Ubuntu 24.04 LTS。自动化包含发行版软件包安装、systemd 实例启动、真实 PPP 拨号、跨入口固定出口、同账号并发拒绝、下线清理和卸载保留账号。详见 [测试报告](TEST_REPORT.md) 与 [完整使用说明](使用说明.md)。

容器测试覆盖公网 IPv4 和单默认出口的私网 IPv4 监听、拨号及 SNAT。云平台公网映射和防火墙仍需现场验证。运行需要 systemd 和 PPP 驱动。多默认出口或策略路由需要单独整合。纯 L2TP 不包含 IPsec 流量加密。

在专用测试机上重跑：

```bash
sudo modprobe ppp_async
# /dev/ppp 不存在时加载 ppp_generic 并按系统要求创建节点
python3 -m unittest discover -s . -p 'test_*.py' -v
docker build -f tests/Dockerfile --build-arg BASE=debian:12-slim -t codex-l2tp-test:debian12 .
python3 tests/docker_smoke.py debian12 --output reports/debian12.json
```

集成测试需要 Docker 和 PPP 设备。服务端测试容器使用 privileged 与私有 cgroup 命名空间以启动 systemd；不挂载宿主机目录，也不使用宿主机网络。测试结束清理自己创建的容器和网络。
