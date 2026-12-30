#!/usr/bin/env python3
"""按 catalog.yaml 生成各服务的清单 lists/<key>.list。

用法：
    git clone --depth 1 https://github.com/v2fly/domain-list-community.git /tmp/dlc
    python3 build.py /tmp/dlc

清单每行一条规则，写法为 类型,值（IP 规则结尾带 ,no-resolve），Clash 系的
rule-providers（behavior: classical, format: text）和小火箭的 RULE-SET 都按这个写法读。

来源文件来自网络，这里逐条按严格格式校验后才写入：值只允许 [a-z0-9._-] 或合法 IP 段，
不合规的条目直接丢弃并打印出来。清单是生成结果，不要手改；要补域名请改 catalog.yaml 的 rules。
"""
import ipaddress
import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
DOMAIN = re.compile(r'^[a-z0-9_]([a-z0-9_-]{0,61}[a-z0-9_])?(\.[a-z0-9_]([a-z0-9_-]{0,61}[a-z0-9_])?)*$')
KEYWORD = re.compile(r'^[a-z0-9._-]{2,63}$')
# 带这些标记的条目不收：@cn 是在国内有接入点的域名，@ads 是广告域名
SKIP_ATTRS = {'@cn', '@ads'}
PREFIXES = {'domain': 'DOMAIN-SUFFIX', 'full': 'DOMAIN', 'keyword': 'DOMAIN-KEYWORD'}
# 一个服务的清单比上一版少掉一半以上时停下来：多半是上游文件改名或结构变了，不能把残缺的清单发出去
MIN_KEEP_RATIO = 0.5


def check(rule_type, value):
    if rule_type in ('DOMAIN', 'DOMAIN-SUFFIX'):
        return len(value) <= 253 and DOMAIN.match(value) is not None
    if rule_type == 'DOMAIN-KEYWORD':
        return KEYWORD.match(value) is not None
    if rule_type in ('IP-CIDR', 'IP-CIDR6'):
        try:
            net = ipaddress.ip_network(value, strict=False)
        except ValueError:
            return False
        return net.version == (4 if rule_type == 'IP-CIDR' else 6) and '/' in value
    return False


def read_source(data_dir, name, exclude, seen, dropped, reviewed):
    """读一个来源文件，递归展开 include（exclude 里的跳过），返回 [(类型, 值)]。"""
    if name in seen:
        return []
    seen.add(name)
    path = data_dir / name
    if not re.fullmatch(r'[a-z0-9!-]+', name) or not path.is_file():
        raise SystemExit(f'来源不存在：{name}')
    out = []
    for raw in path.read_text(encoding='utf-8').splitlines():
        parts = raw.split('#', 1)[0].split()
        if not parts:
            continue
        entry, attrs = parts[0], set(parts[1:])
        prefix, _, value = entry.rpartition(':')
        if prefix == 'include':
            if value not in exclude:
                out += read_source(data_dir, value, exclude, seen, dropped, reviewed)
            continue
        if attrs & SKIP_ATTRS:
            continue
        if entry.startswith('regexp:'):
            if f'{name}: {entry}' not in reviewed:
                raise SystemExit(f'发现未经核对的正则，停止发布：{name}: {entry!r}')
            dropped.append(f'{name}: {entry}（已核对）')
            continue
        rule_type = PREFIXES.get(prefix or 'domain')
        value = value.lower()
        if rule_type is None or not check(rule_type, value):
            dropped.append(f'{name}: {raw.strip()}')
            continue
        out.append((rule_type, value))
    return out


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    data_dir = Path(sys.argv[1]) / 'data'
    catalog = yaml.safe_load((HERE / 'catalog.yaml').read_text(encoding='utf-8'))
    out_dir = HERE / 'lists'
    out_dir.mkdir(exist_ok=True)
    results = {}
    for svc in catalog['services']:
        key = svc['key']
        if not re.fullmatch(r'[a-z0-9]+', key) or key in results:
            raise SystemExit(f'key 不合法或重复：{key}')
        dropped = []
        rules = []
        for line in svc.get('rules', []):
            rule_type, _, value = line.partition(',')
            if not check(rule_type, value):
                raise SystemExit(f'{key} 的手写规则不合法：{line}')
            rules.append((rule_type, value))
        reviewed = set(svc.get('reviewed_regex', []))
        seen = set()
        for source in svc.get('sources', []):
            rules += read_source(data_dir, source, set(svc.get('exclude', [])), seen, dropped, reviewed)
        rules = list(dict.fromkeys(rules))
        if not rules:
            raise SystemExit(f'{key} 没有任何规则')
        target = out_dir / f'{key}.list'
        if target.is_file():
            before = len(target.read_text(encoding='utf-8').splitlines())
            if len(rules) < before * MIN_KEEP_RATIO:
                raise SystemExit(f'{key} 从 {before} 条骤减到 {len(rules)} 条，已中止；确认无误后删掉旧清单再生成')
        # IP 规则不触发 DNS 解析：否则每个域名请求都要先解析才能判断是否命中
        results[key] = ''.join(
            f'{t},{v},no-resolve\n' if t.startswith('IP-CIDR') else f'{t},{v}\n' for t, v in rules)
        print(f'{key:12} {len(rules):5} 条' + (f'，丢弃 {len(dropped)} 条' if dropped else ''))
        for d in dropped:
            print(f'    丢弃 {d}')
    # 全部校验通过后才落盘：中途出错时不会留下一半新一半旧的清单
    for key, text in results.items():
        (out_dir / f'{key}.list').write_text(text, encoding='utf-8')
    for stale in out_dir.glob('*.list'):
        if stale.stem not in results:
            stale.unlink()
            print(f'删除多余文件 {stale.name}')


if __name__ == '__main__':
    main()
