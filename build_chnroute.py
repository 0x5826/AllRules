#!/usr/bin/env python3
"""Fetch upstream chnroute list, merge local IPv4 overlay, and generate outputs."""

from __future__ import annotations

import http.client
import ipaddress
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

UPSTREAM_URL = "https://raw.githubusercontent.com/mayaxcn/china-ip-list/master/chnroute.txt"
MIN_UPSTREAM_ENTRIES = 3500
MAX_UPSTREAM_ENTRIES = 20000
MAX_UPSTREAM_BYTES = 5 * 1024 * 1024
FETCH_RETRIES = 3
FETCH_TIMEOUT = 30

ROOT = Path(__file__).resolve().parent
CUSTOM_FILE = ROOT / "custom" / "extra_direct_v4.txt"
OUT_TXT = ROOT / "chnroute" / "chnroute_v4.txt"
OUT_RSC = ROOT / "mikrotik" / "chnroute_v4.rsc"
RSC_LIST_NAME = "chnroute_v4"


def parse_ipv4_cidrs(text: str, source_name: str, reject_private: bool = False) -> list[ipaddress.IPv4Network]:
    nets: list[ipaddress.IPv4Network] = []
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        try:
            net = ipaddress.IPv4Network(line, strict=False)
        except ValueError as exc:
            raise ValueError(f"{source_name}:{lineno}: invalid IPv4 CIDR '{line}'") from exc
        if net.prefixlen == 0:
            raise ValueError(f"{source_name}:{lineno}: refusing default route '{line}'")
        if reject_private and not net.is_global:
            raise ValueError(f"{source_name}:{lineno}: refusing non-global CIDR '{line}'")
        nets.append(net)
    return nets


def fetch_upstream(url: str) -> str:
    last_err: Exception | None = None
    for attempt in range(1, FETCH_RETRIES + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "AllRules-Builder/1.0"})
            with urllib.request.urlopen(req, timeout=FETCH_TIMEOUT) as resp:
                if resp.status != 200:
                    raise RuntimeError(f"HTTP {resp.status}")
                data = resp.read(MAX_UPSTREAM_BYTES + 1)
                if len(data) > MAX_UPSTREAM_BYTES:
                    raise RuntimeError(f"Upstream response exceeds {MAX_UPSTREAM_BYTES} bytes")
                return data.decode("utf-8")
        except (urllib.error.URLError, http.client.HTTPException, OSError, TimeoutError, RuntimeError) as exc:
            last_err = exc
            if attempt < FETCH_RETRIES:
                time.sleep(2 * attempt)
    raise RuntimeError(f"Failed to download upstream list from {url}: {last_err}")


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    try:
        tmp_path.write_text(content, encoding="utf-8")
        os.replace(tmp_path, path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def main() -> int:
    print(f"Fetching upstream: {UPSTREAM_URL}")
    upstream_text = fetch_upstream(UPSTREAM_URL)
    upstream_nets = parse_ipv4_cidrs(upstream_text, "upstream")

    if not (MIN_UPSTREAM_ENTRIES <= len(upstream_nets) <= MAX_UPSTREAM_ENTRIES):
        raise RuntimeError(
            f"Upstream entry count out of range: {len(upstream_nets)} "
            f"(expected {MIN_UPSTREAM_ENTRIES}..{MAX_UPSTREAM_ENTRIES})"
        )
    print(f"Upstream entries: {len(upstream_nets)}")

    if not CUSTOM_FILE.is_file():
        raise FileNotFoundError(f"Missing custom overlay file: {CUSTOM_FILE}")
    custom_text = CUSTOM_FILE.read_text(encoding="utf-8")
    custom_nets = parse_ipv4_cidrs(custom_text, str(CUSTOM_FILE.relative_to(ROOT)), reject_private=True)
    print(f"Custom overlay entries: {len(custom_nets)}")

    merged = list(ipaddress.collapse_addresses(upstream_nets + custom_nets))
    print(f"Merged & collapsed entries: {len(merged)}")

    txt_content = "\n".join(str(net) for net in merged) + "\n"
    rsc_lines = [
        f"/ip firewall address-list remove [/ip firewall address-list find list={RSC_LIST_NAME}]",
        "/ip firewall address-list",
        *(f"add address={net} disabled=no list={RSC_LIST_NAME}" for net in merged),
    ]
    rsc_content = "\n".join(rsc_lines) + "\n"

    atomic_write(OUT_TXT, txt_content)
    atomic_write(OUT_RSC, rsc_content)
    print(f"Wrote {OUT_TXT.relative_to(ROOT)} and {OUT_RSC.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
