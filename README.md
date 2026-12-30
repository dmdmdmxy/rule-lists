# rule-lists

按服务整理的域名 / IP 清单，供代理客户端作为远程规则引用。

## 引用方式

每个服务一个文件：`lists/<key>.list`，每行一条规则，写法为 `类型,值`（IP 规则结尾带 `,no-resolve`）：

```
DOMAIN-SUFFIX,netflix.com
DOMAIN,example.netflix.net
DOMAIN-KEYWORD,apiproxy-device-prod-nlb-
IP-CIDR,91.108.4.0/22,no-resolve
```

Clash 系（mihomo）：

```yaml
rule-providers:
  netflix:
    type: http
    behavior: classical
    format: text
    url: https://raw.githubusercontent.com/<owner>/<repo>/main/lists/netflix.list
    interval: 86400
rules:
  - RULE-SET,netflix,Netflix
```

Shadowrocket：

```
[Rule]
RULE-SET,https://raw.githubusercontent.com/<owner>/<repo>/main/lists/netflix.list,Netflix
```

只用到 `DOMAIN`、`DOMAIN-SUFFIX`、`DOMAIN-KEYWORD`、`IP-CIDR`、`IP-CIDR6` 五种类型。

## 维护

- `catalog.yaml`：每个服务的来源、要排除的部分和手写补充。要加域名、加服务都改这里。
- `build.py`：按 `catalog.yaml` 生成 `lists/`。清单是生成结果，不要手改。
- `.github/workflows/update.yml`：每天北京时间 03:17 计划自动拉取上游数据重新生成，有变化才提交；改了 `catalog.yaml` 或 `build.py` 也会触发。

本地生成：

```bash
git clone --depth 1 https://github.com/v2fly/domain-list-community.git /tmp/dlc
```

```bash
python3 build.py /tmp/dlc
```

生成时逐条按严格格式校验：值只允许 `[a-z0-9._-]` 或合法的 IP 段；上游的正则条目、带 `@cn` / `@ads` 标记的条目不收。
新增或变更的上游正则会在写入前中止整个构建。核对分流范围后，按需在对应服务的 `rules` 补充兼容规则，再将 `来源名: regexp:表达式` 用 YAML 单引号加入该服务的 `reviewed_regex`。已核对不代表完整覆盖，例如 GitHub 的 Azure 结果域名仅保留原有编号 0–19。

某个服务的清单比上一版少掉一半以上时脚本会中止，避免上游变动导致发布残缺的清单。

`key`（即文件名）被引用方写在配置里，不要随意改名或删除。

## 数据来源

域名数据来自 [v2fly/domain-list-community](https://github.com/v2fly/domain-list-community)（MIT 许可，见 `NOTICE`），
加上 `catalog.yaml` 里的手写补充。
