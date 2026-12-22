# AllRules

[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](https://github.com/the-shop/mitnc/blob/main/LICENSE)

1. `mikrotik/` 目录定期更新合并自定义白名单后的 chnroute v4 RouterOS address-list（`mikrotik/chnroute_v4.rsc`）。
2. `chnroute/` 目录同步输出纯 IPv4 CIDR 文本（`chnroute/chnroute_v4.txt`），供 OpenWrt / FlowProxy 直接订阅。
3. `custom/extra_direct_v4.txt` 为人工维护的低延迟直连覆盖清单，更新后自动合并去重并重新生成产物。
4. `smartdns/` 目录定期基于 GEOSITE 更新域名规则。

## 此仓库仅自用
