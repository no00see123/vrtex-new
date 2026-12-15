#!/usr/bin/env python3
"""Guard the iron rule: AI traffic must never go DIRECT.

Run from the repo root: python3 scripts/check_configs.py
Exit 1 and list every violation found.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
errors = []


def err(msg):
    errors.append(msg)


def read(name):
    p = ROOT / name
    if not p.exists():
        err(f"missing file: {name}")
        return ""
    return p.read_text(encoding="utf-8", errors="replace")


AI_HINTS = ("Claude", "Gemini", "Antigravity", "Muse", "ChatGPT", "Grok")
RULE_TYPES = {
    "DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD", "DOMAIN-REGEX",
    "IP-CIDR", "IP-CIDR6", "IP-ASN", "GEOIP", "PROCESS-NAME",
    "PROCESS-PATH", "DST-PORT", "SRC-PORT", "NETWORK",
}
POLICIES = {"DIRECT", "PROXY", "REJECT", "REJECT-DROP"}


def is_ai_group(name):
    return any(h in name for h in AI_HINTS)


def check_group(name, options, where):
    if is_ai_group(name) or "漏网之鱼" in name or "防泄露" in name:
        if "DIRECT" in options:
            err(f"{where}: group '{name}' must not contain DIRECT (iron rule)")
    if is_ai_group(name) and "REJECT" not in options:
        err(f"{where}: AI group '{name}' has no REJECT fallback")


def check_ruleset(name):
    for i, line in enumerate(read(name).splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split(",")]
        if parts[0] not in RULE_TYPES or len(parts) < 2:
            err(f"{name}:{i}: bad ruleset line: {line!r}")
            continue
        extra = parts[2:]
        bad = [p for p in extra if p in POLICIES]
        if bad:
            err(f"{name}:{i}: ruleset line must not carry a policy ({bad[0]}): {line!r}")


def check_clash():
    text = read("clash-verge.yaml")
    if not text:
        return
    try:
        import yaml
    except ImportError:
        err("PyYAML not installed; cannot parse clash-verge.yaml")
        return
    try:
        cfg = yaml.safe_load(text)
    except Exception as e:  # noqa: BLE001
        err(f"clash-verge.yaml: YAML parse failed: {e}")
        return
    if cfg.get("allow-lan"):
        err("clash-verge.yaml: allow-lan must be false (LAN must not use the proxy port)")
    groups = {g["name"]: g for g in cfg.get("proxy-groups", [])}
    for name, g in groups.items():
        check_group(name, g.get("proxies") or [], "clash-verge.yaml")
    providers = cfg.get("rule-providers", {})
    for name in ("vrtex_proxy", "vrtex_direct", "vrtex_antigravity"):
        if name not in providers:
            err(f"clash-verge.yaml: rule-provider '{name}' missing")
        elif not str(providers[name].get("url", "")).endswith("/" + name):
            err(f"clash-verge.yaml: rule-provider '{name}' url does not end with /{name}")
    rules = cfg.get("rules", [])
    for name in ("vrtex_proxy", "vrtex_direct", "vrtex_antigravity"):
        if not any(r.startswith(f"RULE-SET,{name},") for r in rules):
            err(f"clash-verge.yaml: no RULE-SET rule uses '{name}'")
    if any("GoogleCN" in r for r in rules):
        err("clash-verge.yaml: GoogleCN ruleset sends google keyword DIRECT, must stay removed")
    def idx(pred):
        return next((i for i, r in enumerate(rules) if pred(r)), None)
    claude_i = idx(lambda r: "claude.ai" in r)
    for ad in ("RULE-SET,BanAD,", "RULE-SET,BanProgramAD,"):
        ad_i = idx(lambda r, ad=ad: r.startswith(ad))
        if ad_i is not None and claude_i is not None and ad_i < claude_i:
            err(f"clash-verge.yaml: {ad} must come after AI rules, not before")
    for r in rules:
        m = re.match(r"RULE-SET,([^,]+),(.+)$", r)
        if m and m.group(1) not in providers:
            err(f"clash-verge.yaml: rule uses unknown provider '{m.group(1)}'")
        if "my_proxy" in r or "my_direct" in r:
            err(f"clash-verge.yaml: stale old ruleset name in rule: {r}")
    if "my_proxy" in text or "my_direct" in text:
        err("clash-verge.yaml: stale my_proxy/my_direct reference remains")


def check_shadowrocket():
    text = read("shadowrocket.conf")
    if not text:
        return
    for section in ("[General]", "[Proxy Group]", "[Rule]"):
        if text.count(section) != 1:
            err(f"shadowrocket.conf: section {section} appears {text.count(section)} times")
    if "GoogleCN" in text:
        err("shadowrocket.conf: GoogleCN ruleset sends google keyword DIRECT, must stay removed")
    groups = {}
    in_groups = in_rules = False
    for i, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if line.startswith("["):
            in_groups = line == "[Proxy Group]"
            in_rules = line == "[Rule]"
            continue
        if not line or line.startswith("#"):
            continue
        if in_groups and "= select" in line:
            name, rest = line.split("=", 1)
            options = [o.strip() for o in rest.split(",")[1:]]
            options = [o for o in options if o and "=" not in o]
            groups[name.strip()] = options
            check_group(name.strip(), options, "shadowrocket.conf")
        elif in_rules:
            if line.startswith(("AND,", "FINAL,", "RULE-SET,")):
                continue
            parts = [p.strip() for p in line.split(",")]
            if parts[0] in RULE_TYPES and len(parts) < 3:
                err(f"shadowrocket.conf:{i}: rule has no policy: {line!r}")
            elif parts[0] in RULE_TYPES:
                policy = parts[2]
                if policy not in POLICIES and policy not in groups:
                    err(f"shadowrocket.conf:{i}: rule policy '{policy}' is not a known group")


def main():
    for name in ("clash-verge.yaml", "shadowrocket.conf", "vrtex_direct", "vrtex_proxy", "vrtex_antigravity"):
        read(name)
    check_ruleset("vrtex_direct")
    check_ruleset("vrtex_proxy")
    check_ruleset("vrtex_antigravity")
    direct = read("vrtex_direct")
    if "DOMAIN-SUFFIX,tailscale.com" not in direct or "IP-CIDR,100.64.0.0/10" not in direct:
        err("vrtex_direct: tailscale direct protection missing (tailscale.com / 100.64.0.0/10)")
    sr = read("shadowrocket.conf")
    if "DOMAIN-SUFFIX,tailscale.com,DIRECT" not in sr or "IP-CIDR,100.64.0.0/10,DIRECT" not in sr:
        err("shadowrocket.conf: tailscale direct protection missing (tailscale.com / 100.64.0.0/10)")
    check_clash()
    check_shadowrocket()
    if errors:
        print("CONFIG CHECK FAILED:")
        for e in errors:
            print(" -", e)
        return 1
    print("config check passed: AI groups have no DIRECT, rulesets and references OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
