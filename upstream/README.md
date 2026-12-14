# Official sing-box core (SagerNet upstream)

本目录是 **SagerNet 官方原版 sing-box 内核**（官方 release，非面板、非第三方打包）的记录与安装脚本，另附一份从零可跑的最小配置模板。

## 当前所用版本

| 项 | 值 |
|---|---|
| 版本 | `1.14.9` |
| 发布 | 2026-12-11T00:53:01Z |
| Revision | `45705f2fd5aaece9b64ee55802b5ec04e658c6a0` |
| 构建 | `go1.26.11 linux/arm64`，`CGO: enabled` |
| Tags | with_gvisor, with_quic, with_dhcp, with_wireguard, with_utls, with_acme, with_clash_api, with_tailscale, with_ccm, with_ocm, with_cloudflared, with_naive_outbound, with_usbip, with_openvpn, with_openconnect, with_musl |
| 选用包 | `sing-box-1.14.9-linux-arm64-musl.tar.gz`（Alpine 3.18 容器 / iSH 用 musl） |

sha256（取自 GitHub Release asset digest）：

```
798cc2578d0dc756e7f0326dad9c9ec50dcfe9257cbfcda3c2cb09899e66ed06  sing-box-1.14.9-linux-arm64-musl.tar.gz
fdbb1ee74dd3ae585a57fb906525231be74bf1d3e44de768d3e63e6e5a4cd22b  sing-box-1.14.9-linux-arm64-glibc.tar.gz
4b5430e10694163a03abe0781213a4e1d9120394c21b65edcd6337d1b3a0d505  sing-box-1.14.9-linux-arm64.tar.gz
```

## 拉取与替换

```sh
# musl（Alpine 容器 / iSH）
./fetch-sing-box.sh 1.14.9 /tmp/sb musl

# glibc（Debian / Ubuntu 宿主）
./fetch-sing-box.sh 1.14.9 /tmp/sb glibc
```

替换运行中的内核（旧版保留，可回滚）：

```sh
cd /config/data/sing-box
cp -p sing-box "sing-box.bak-$(./sing-box version | head -1 | awk '{print $3}')"
cp /tmp/sb/sing-box-1.14.9-linux-arm64-musl/sing-box ./sing-box.new
chmod +x sing-box.new && mv -f sing-box.new sing-box
pkill -f 'sing[-]box run'      # 由 watchdog 20s 内拉起，或手动 exec
```

## 官方最小配置

`config.official.example.json` 为官方 1.14 格式，整份可校验、可运行：

- `mixed` 入站 `20122`（HTTP + SOCKS）
- `tun` 入站 gvisor 栈（HAOS 容器需 `NET_ADMIN` 与 `/dev/net/tun`）
- DNS：`udp` 直连解析国内；`https`/`udp` 经 `auto` 出站解析国外；`fakeip` 独立成一条 server
- `route.default_domain_resolver = {dns-direct, ipv4_only}`
- `urltest` 自动选点，`final: auto`

```sh
sing-box check -c config.official.example.json -D .
sing-box run   -c config.official.example.json -D .
```

## 1.14 破坏性变更（实测）

- 顶层 `dns.fakeip` 已移除 → 用 `dns.servers[]` 的 `{"type":"fakeip"}`。
- `dns.strategy` 弃用 → `route.default_domain_resolver.strategy`。
- `route.rule_set[].download_detour` 自 1.14 弃用（1.16 移除）→ `http_client` / `route.default_http_client`。
- 旧配置直接跑 1.14：`FATAL decode config ... legacy DNS fakeip options ... removed in sing-box 1.14.0`。

迁移实录：`../docs/migration-1.13-to-1.14.md`

## 回滚到 1.13.12

```sh
cd /config/data/sing-box
cp -p config.json.bak-pre114-20261214 config.json
cp -p sing-box.bak-1.13.12-20261214 sing-box
pkill -f 'sing[-]box run'
```
