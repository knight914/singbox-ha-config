# 迁移实录：sing-box 1.13.12 → 1.14.9（DNS 旧式 fakeip）

## 触发

面板 GUI.for.SingBox 里的内核长期停在 `1.13.12`（Revision `1086ab25`，go1.25.9，musl 容器 Alpine 3.18）。拉官方最新 release 为 `v1.14.9`（2026-12-11 发布）。

## 现象

新内核直接替换后启动失败：

```
FATAL[0000] decode config at /config/data/sing-box/config.json:
dns: legacy DNS fakeip options are deprecated in sing-box 1.12.0
and removed in sing-box 1.14.0,
checkout migration: https://sing-box.sagernet.org/migration/#migrate-to-new-dns-server-formats
```

## 根因

旧配置把 fakeip 的网段写在 DNS 顶层：

```json
"dns": {
  "servers": [
    {"tag": "Fake-IP", "type": "fakeip", "inet4_range": "198.18.0.0/15", "inet6_range": "fc00::/18"},
    ...
  ],
  "final": "Local-DNS",
  "fakeip": {"inet6_range": "fc00::/18"},     // ← 旧式顶层 fakeip 块，1.14 已删除
  "strategy": "ipv4_only"                      // ← 旧式顶层 strategy，1.12 起弃用
}
```

`servers[]` 里其实早就是新格式（`type: fakeip/udp/https` + `detour`），只是顶层残留了两块旧字段。

## 改法（最小改动，保留原逻辑）

```diff
   "dns": {
     "servers": [ ... 保持不变 ... ],
     "rules": [ ... 保持不变 ... ],
     "disable_cache": false,
     "disable_expire": false,
     "independent_cache": false,
     "final": "Local-DNS",
-    "fakeip": {"inet6_range": "fc00::/18"},
-    "strategy": "ipv4_only"
   },
   "route": {
+    "default_domain_resolver": {"server": "Local-DNS", "strategy": "ipv4_only"},
     ...
   }
```

`route.default_domain_resolver` 原本就存在（`{"server": "Local-DNS"}`），只补 `strategy` 保住原来的 IPv4-only 行为；`dns.rules` 里 `GeoSite-CN → Local-DNS`、`GeoLocation-!CN → Fake-IP` 不变。

## 验证流程

```sh
# 1) 先用新内核 check，不碰运行中的进程
cd /config/data/sing-box/new
./sing-box-1.14.9-linux-arm64-musl/sing-box check -c /config/data/sing-box/config.test.json -D /config/data/sing-box
# → 无输出即通过（1.14 只在失败时打印 FATAL）

# 2) 备份并替换
cd /config/data/sing-box
cp -p sing-box  sing-box.bak-1.13.12-20261214        # 54,329,600 B
cp -p config.json config.json.bak-pre114-20261214     # 31,809 B
mv sing-box.new sing-box && mv config.test.json config.json

# 3) 让内核重启（watchdog 20s 内拉起）
pkill -f "sing[-]box run"

# 4) 生效确认
docker exec app_678b1402_turbo4 ./sing-box version   # 1.14.9
curl -s -o /dev/null -w "%{http_code}\n" -x http://127.0.0.1:20122 http://www.baidu.com   # 200
curl -s -o /dev/null -w "%{http_code}\n" -x http://127.0.0.1:20122 https://www.google.com  # 302
```

结果：内核 `1.14.9` 正常运行，`urltest` 组仍在自动选点，代理与 TUN 出站均正常。

## 遗留告警（无害）

```
WARN[0000] legacy `download_detour` remote rule-set option is deprecated in sing-box 1.14.0
           and will be removed in sing-box 1.16.0.
```

rule_set 的 `download_detour: "🎯 全球直连"` 属于 1.14 弃用项，1.16 前必须改成 `http_client` / `route.default_http_client`。当前仍可用。

## 回滚

```sh
cd /config/data/sing-box
cp -p config.json.bak-pre114-20261214 config.json
cp -p sing-box.bak-1.13.12-20261214 sing-box
pkill -f "sing[-]box run"
```

## 踩坑记录

- 用 `pkill -f "sing-box run"` 杀进程时，`sh -c` 自己的命令行里也含 `sing-box run`，会把自身一起匹配；改用 `pkill -f "sing[-]box run"` 或先替换文件后单独发一次 kill。
- 面板的 Clash API `PUT /configs?force=true` 返回 204 但不真正换配置，改配置必须重启内核进程。
- 容器内是 Alpine 3.18（musl），必须拿 `-linux-arm64-musl` 的包，拿 glibc 版会直接 `not found`。
- 二进制替换用 `mv`（新 inode），运行中的进程不受影响，重启后才生效。
