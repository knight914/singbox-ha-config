# singbox-ha-config

Home Assistant 上那套 **sing-box 分流代理**的可复现实录：官方上游内核 + GUI.for.SingBox 面板，含策略组、DNS/fakeip、TUN、守护与自动选点脚本、本地规则集。

**已脱敏**：节点服务器地址、端口、UUID、TLS server_name、ws path/Host、Clash API secret 全部替换为占位符，结构与分组逻辑完整保留。规则集与脚本可直接用。

## 目录

```
ha/
  config.json                          迁移到 1.14 的脱敏运行配置（当前形态）
  docs/config.example-1.13.legacy-dns.json  迁移前 1.13 旧 DNS 写法（对照用）
  rules/stream.json  stream.src        流媒体规则集（本地，binary 格式 + 源文本）
  rules/game.json    game.src          游戏平台规则集（Steam/PS/Epic/Xbox/Nintendo）
  scripts/watchdog.sh                  内核守护：进程不在就拉起、日志 >50MB 截断
  scripts/autopick.py                  按真实页面耗时自动换节点
upstream/
  README.md                            官方内核版本 / sha256 / 安装与回滚
  config.official.example.json         官方 1.14 格式的最小可跑配置
  fetch-sing-box.sh                    从 SagerNet release 拉内核 + sha256 校验
docs/
  migration-1.13-to-1.14.md            1.13.12 → 1.14.9 破坏性变更与迁移实录
```

## 架构

```
HAOS 容器 app_678b1402_turbo4（GUI.for.SingBox 面板，image xyyyhtl/haos-turbo3-aarch64）
  ├─ /config/data/sing-box/sing-box            官方内核 1.14.9（linux/arm64 musl）
  ├─ /config/data/sing-box/config.json         分流配置（本仓库 ha/config.json 脱敏版）
  ├─ /config/data/sing-box/rs/*.json           本地规则集
  └─ inbounds: mixed 0.0.0.0:20122 / tun（gvisor）
     clash_api: 127.0.0.1:20123（secret 见配置）

容器 singbox-watchdog（docker:cli）
  └─ 每 20s：内核不在就 docker exec -d 拉起；日志超 50MB 截断

容器 singbox-autopick（alpine + python3，host 网络）
  └─ 每 150s：对每个策略组用该组真实域名做 Clash `delay` 探测，当前节点比最优差 20% 就切
```

宿主机上的配置文件真实路径：`/addon_configs/678b1402_turbo4/data/sing-box/`。

## 策略组

| 组 | 模式 | 候选池 | 探测域名 |
|---|---|---|---|
| YouTube | selector → urltest | 新加坡 / 日本（4 个） | youtube.com |
| MuseAI | selector → urltest | 新加坡 + 日本（6 个） | muse.ai |
| AI | selector → urltest | 新加坡 / 日本 / 美西 | chatgpt.com |
| 流媒体 | selector → urltest | 新加坡 / 日本 / 美西 | netflix.com |
| Emby | selector → urltest | 新加坡优先 | 组内 delay 探测 |
| 游戏 | selector → urltest | 港 / 台 / 日 | gstatic 204 |
| 🎈 DNS-自动 | urltest | 8 个实测可用节点 | gstatic 204 |
| 🚀 节点选择 | selector | 全部节点 + 自动 | — |
| 🎯 全球直连 / 🛑 全球拦截 | selector | direct / block | — |

`urltest` 参数：`interval 2m`、`tolerance 150`、`interrupt_exist_connections false`。

## 分流逻辑要点

- 国内：`GeoSite-CN` + `GeoIP-CN` → `🎯 全球直连`；私有网段同理。
- 国外：`GeoLocation-!CN` → 对应策略组。
- 广告：`Category-Ads` → `🛑 全球拦截`。
- QUIC **走代理**（不是拦截），否则 TikTok 等视频流断。
- `clash_mode` 支持 direct / global 两种覆盖模式。
- ICMP 强制直连。
- DNS：国内域名走 `Local-DNS`（223.5.5.5）；国外域名返回 `Fake-IP`（198.18.0.0/15、fc00::/18）；远程解析走 `https://1.1.1.1/dns-query` + `8.8.8.8:53`，`detour` 指向 `🎈 DNS-自动`（**这是曾经的隐藏故障点**：远程 DNS 若挂在单节点上，节点一抖全网解析就慢）。
- `route.default_domain_resolver = {server: Local-DNS, strategy: ipv4_only}`。

## 还原成自己的可用配置

1. 把 `ha/config.json` 里 30 个 `节点-XX` 的 `server` / `server_port` / `uuid` / `transport.headers.Host` / `tls.server_name` 换成真实值（vmess，ws + tls）。
2. 把节点 tag（`节点-01` …）改回你自己的命名；`selector` / `urltest` 的 `outbounds` 列表同步改名（脚本 `autopick.py` 顶部的 `SG/JP/US/GROUPS` 也要对应）。
3. `experimental.clash_api.secret` 换成随机串：`openssl rand -hex 32`。
4. 校验后启动：

```sh
sing-box check -c config.json -D .
sing-box run   -c config.json -D .
```

## 部署位置（HAOS addon 容器）

```sh
# 配置目录（宿主机）
/addon_configs/678b1402_turbo4/data/sing-box/
  ├── config.json
  ├── sing-box
  ├── rs/stream.json  rs/game.json
  └── sing-box.log

# 容器内同一目录挂载为 /config/data/sing-box
docker exec -i app_678b1402_turbo4 sh -c 'cat > /config/data/sing-box/config.json' < config.json
docker exec app_678b1402_turbo4 ./sing-box check -c /config/data/sing-box/config.json -D /config/data/sing-box
pkill -f "sing[-]box run"   # 容器内；watchdog 20s 内拉起
```

## 验证

```sh
# 内核版本
docker exec app_678b1402_turbo4 ./sing-box version

# 代理出口
curl -s -o /dev/null -w 'baidu  %{http_code} %{time_total}\n' -x http://127.0.0.1:20122 http://www.baidu.com
curl -s -o /dev/null -w 'google %{http_code} %{time_total}\n' -x http://127.0.0.1:20122 https://www.google.com

# 当前选中节点（需要 secret）
curl -s -H "Authorization: Bearer $CLASH_SECRET" http://127.0.0.1:20123/proxies | jq '.proxies[] | select(.now != null) | {name, now}'
```

## 远程规则集下载通道（已迁移到 http_client）

1.14 起 `rule_set[].download_detour` 弃用、1.16 移除。本仓库配置已改为新写法，启动日志无任何 WARN：

```json
{
  "http_clients": [{"tag": "direct-http", "detour": "🎯 全球直连"}],
  "route": {"default_http_client": "direct-http"}
}
```

`default_http_client` 只接受**字符串 tag**（传内联对象会 `cannot unmarshal object into ... of type string`）；也可以在每个 `rule_set` 上单独写 `"http_client": "direct-http"`。

## 声明

本仓库只含**脱敏后的配置结构与脚本**，不含任何可用节点凭证。规则集来自公开项目（MetaCubeX/meta-rules-dat、ACL4SSR 系列），其中 `rs/*.json` 为 `sing-box` binary 规则格式（`{"version":3,"rules":[...]}`）。

## 官方内核 Release

本仓库 Release `sing-box-v1.14.9` 挂了一份官方内核原始资产（未修改、未重打包）：

```
https://github.com/knight914/singbox-ha-config/releases/download/sing-box-v1.14.9/sing-box-1.14.9-linux-arm64-musl.tar.gz
sha256 798cc2578d0dc756e7f0326dad9c9ec50dcfe9257cbfcda3c2cb09899e66ed06
```

上游地址：`https://github.com/SagerNet/sing-box/releases/tag/v1.14.9`（Revision `45705f2f`，go1.26.11，CGO enabled）。
`upstream/fetch-sing-box.sh` 直接走官方地址并校验 sha256，不依赖本仓库 Release。

## 上游源码

官方源码已 fork 到本账号，便于追踪上游改动与自行编译：

- Fork：`https://github.com/knight914/sing-box`（父仓库 `SagerNet/sing-box`，默认分支 `testing`）
- 上游 release：`https://github.com/SagerNet/sing-box/releases/tag/v1.14.9`

同步上游：

```sh
git clone https://github.com/knight914/sing-box.git
cd sing-box
git remote add upstream https://github.com/SagerNet/sing-box.git
git fetch upstream && git checkout testing && git merge --ff-only upstream/testing
```
