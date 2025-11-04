"""
高效获取 A 股实时行情并在后续补充板块信息。
"""

import csv
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

from pytdx.hq import TdxHq_API
from pytdx.params import TDXParams

import config

VALID_PREFIXES = ("60", "68", "00", "30", "92")
MAX_EMPTY_PAGES = 3
SH_MAX_OFFSET = 32000
SZ_MAX_OFFSET = 64000


def connect_to_server(api: TdxHq_API, servers: Iterable[Tuple[str, int]], logger):
    """依次尝试连接服务器。"""
    for host, port in servers:
        try:
            logger.info(f"尝试连接服务器: {host}:{port}")
            if api.connect(host, port):
                logger.info(f"成功连接服务器: {host}:{port}")
                return host, port
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"连接 {host}:{port} 失败: {exc}")
    return None, None


def is_valid_stock_code(code: Optional[str]) -> bool:
    if not code or len(code) < 6 or not code.isdigit():
        return False
    return any(code.startswith(prefix) for prefix in VALID_PREFIXES)


def determine_market(code: str) -> int:
    if code.startswith(("60", "68")):
        return TDXParams.MARKET_SH
    if code.startswith("92"):
        return 2  # 北交所
    return TDXParams.MARKET_SZ


def chunked(items: List[str], size: int) -> Iterable[List[str]]:
    for i in range(0, len(items), size):
        yield items[i : i + size]


def clean_block_name(name: str) -> str:
    return "".join(ch for ch in name if ch.isprintable()).strip()


def load_beijing_codes(file_path: str, logger) -> Dict[str, str]:
    """读取北交所代码清单。"""
    codes: Dict[str, str] = {}
    path = Path(file_path)
    if not path.exists():
        logger.warning(f"北交所代码文件 {file_path} 不存在，跳过补充")
        return codes

    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        code = parts[0]
        name = "".join(parts[1:]) if len(parts) > 1 else ""
        if is_valid_stock_code(code):
            codes[code] = name
    logger.info(f"北交所代码文件读取完成，发现 {len(codes)} 只股票")
    return codes


def fetch_security_names(api: TdxHq_API, logger) -> Dict[str, str]:
    """拉取沪深（含 92 段北交所）股票代码。"""
    markets = [
        (TDXParams.MARKET_SH, "上海市场", SH_MAX_OFFSET),
        (TDXParams.MARKET_SZ, "深圳市场", SZ_MAX_OFFSET),
    ]
    names: Dict[str, str] = {}

    for market, label, max_offset in markets:
        start = 0
        empty_pages = 0
        seen_bj_codes = False

        while start <= max_offset:
            try:
                records = api.get_security_list(market, start)
            except Exception as exc:  # noqa: BLE001
                logger.info(f"{label} 偏移 {start} 获取失败: {exc}")
                empty_pages += 1
                if empty_pages >= MAX_EMPTY_PAGES:
                    break
                start += 1000
                continue

            if not records:
                empty_pages += 1
                logger.debug(f"{label} 偏移 {start} 返回为空")
                if empty_pages >= MAX_EMPTY_PAGES:
                    if market == TDXParams.MARKET_SZ and not seen_bj_codes and start + 1000 <= max_offset:
                        start += 1000
                        continue
                    break
                start += 1000
                continue

            empty_pages = 0
            added = 0
            for item in records:
                code = (item.get("code") or "").strip()
                if not is_valid_stock_code(code):
                    continue
                if market == TDXParams.MARKET_SZ and code.startswith("92"):
                    seen_bj_codes = True
                if code not in names:
                    names[code] = ""
                    added += 1

            logger.info(f"{label} 偏移 {start} 获取 {len(records)} 条，新增 {added} 条有效股票")

            start += len(records)
            if len(records) < 1000:
                if market == TDXParams.MARKET_SZ and not seen_bj_codes:
                    continue
                break

        if market == TDXParams.MARKET_SZ and not seen_bj_codes:
            logger.warning("尚未在深圳市场列表中发现 92 开头的北交所股票，可尝试更换服务器或扩大偏移范围")

    logger.info(f"共纳入 {len(names)} 只股票代码")
    return names


def build_quote_record(quote) -> Optional[Dict[str, object]]:
    code = (quote.get("code") or "").strip()
    if not is_valid_stock_code(code):
        return None

    def to_number(value) -> float:
        return float(value) if isinstance(value, (int, float)) else 0.0

    price = to_number(quote.get("price"))
    open_price = to_number(quote.get("open"))
    high = to_number(quote.get("high"))
    low = to_number(quote.get("low"))
    pre_close = to_number(quote.get("last_close"))
    amount = to_number(quote.get("amount"))
    volume = quote.get("vol") or 0

    change_percent = 0.0
    if pre_close > 0:
        change_percent = round(((price - pre_close) / pre_close) * 100.0, 2)

    return {
        "code": code,
        "name": "",
        "open": open_price,
        "close": price,
        "high": high,
        "low": low,
        "pre_close": pre_close,
        "volume": volume,
        "amount": amount,
        "change_percent": change_percent,
        "servertime": quote.get("servertime", ""),
    }


def fetch_quotes(api: TdxHq_API, codes: List[str], logger) -> Tuple[Dict[str, Dict[str, object]], Set[str]]:
    quotes: Dict[str, Dict[str, object]] = {}
    missing: Set[str] = set()

    for batch in chunked(codes, config.QUOTE_BATCH_SIZE):
        request = [(determine_market(code), code) for code in batch]
        try:
            response = api.get_security_quotes(request)
        except Exception as exc:  # noqa: BLE001
            logger.error(f"批量 {batch[0]}~{batch[-1]} 获取行情失败: {exc}")
            missing.update(batch)
            continue

        if not response:
            missing.update(batch)
            continue

        returned: Set[str] = set()
        for quote in response:
            record = build_quote_record(quote)
            if not record:
                continue
            quotes[record["code"]] = record
            returned.add(record["code"])

        missing.update(set(batch) - returned)

    if not missing:
        return quotes, set()

    logger.info(f"批量阶段缺失 {len(missing)} 只股票，执行二次批量补拉")
    second_missing: Set[str] = set()

    for batch in chunked(sorted(missing), config.QUOTE_BATCH_SIZE):
        request = [(determine_market(code), code) for code in batch]
        try:
            response = api.get_security_quotes(request)
        except Exception as exc:  # noqa: BLE001
            logger.debug(f"补批 {batch[0]}~{batch[-1]} 获取失败: {exc}")
            second_missing.update(batch)
            continue

        if not response:
            second_missing.update(batch)
            continue

        returned: Set[str] = set()
        for quote in response:
            record = build_quote_record(quote)
            if not record:
                continue
            quotes[record["code"]] = record
            returned.add(record["code"])

        second_missing.update(set(batch) - returned)

    return quotes, second_missing


def load_concept_block_data(api: TdxHq_API, logger):
    """加载或缓存当天的概念板块数据。"""
    cache_dir = Path("cache")
    cache_dir.mkdir(exist_ok=True)
    cache_file = cache_dir / f"concept_blocks_{datetime.now().strftime('%Y%m%d')}.json"

    if cache_file.exists():
        logger.info("使用缓存的概念板块数据")
        with cache_file.open("r", encoding="utf-8") as f:
            return json.load(f)

    logger.info("开始下载概念板块数据")
    try:
        raw_data = api.get_and_parse_block_info(TDXParams.BLOCK_GN)
    except Exception as exc:  # noqa: BLE001
        logger.error(f"下载概念板块失败: {exc}")
        return []

    cleaned = []
    for item in raw_data or []:
        if not isinstance(item, dict):
            continue
        code = (item.get("code") or "").strip()
        block_name = clean_block_name(item.get("blockname", ""))
        if not code or not block_name:
            continue
        cleaned.append({"code": code, "blockname": block_name})

    with cache_file.open("w", encoding="utf-8") as f:
        json.dump(cleaned, f, ensure_ascii=False, indent=2)
    logger.info(f"概念板块数据已缓存到 {cache_file}")
    return cleaned


def fetch_block_mappings(api: TdxHq_API, logger, valid_codes: Set[str]):
    """仅处理概念板块，并使用缓存减少重复请求。"""

    def empty_entry():
        return {"industry": set(), "concept": set(), "region": set()}

    block_map = defaultdict(empty_entry)
    concept_data = load_concept_block_data(api, logger)
    added = 0
    for item in concept_data:
        code = item["code"]
        if code not in valid_codes:
            continue
        block_map[code]["concept"].add(item["blockname"])
        added += 1

    logger.info(f"概念板块处理完成，共关联 {added} 条记录")

    return block_map


def summarize_block_performance(quotes: List[Dict[str, object]], blocks, logger):
    """输出涨跌幅超过±5%的概念板块统计。"""
    up_codes = {q["code"] for q in quotes if q.get("change_percent", 0) >= 5}
    down_codes = {q["code"] for q in quotes if q.get("change_percent", 0) <= -5}

    concept_counts: Dict[str, Dict[str, int]] = defaultdict(lambda: {"up": 0, "down": 0})

    for code in up_codes:
        for concept in blocks.get(code, {}).get("concept", []):
            concept_counts[concept]["up"] += 1

    for code in down_codes:
        for concept in blocks.get(code, {}).get("concept", []):
            concept_counts[concept]["down"] += 1

    top_up = sorted(
        ((concept, counts["up"]) for concept, counts in concept_counts.items() if counts["up"] > 0),
        key=lambda x: x[1],
        reverse=True,
    )[:10]
    top_down = sorted(
        ((concept, counts["down"]) for concept, counts in concept_counts.items() if counts["down"] > 0),
        key=lambda x: x[1],
        reverse=True,
    )[:10]

    logger.info("=== 涨幅 ≥5% 概念板块 TOP10 ===")
    for concept, count in top_up:
        logger.info(f"{concept}: {count} 只")

    logger.info("=== 跌幅 ≤-5% 概念板块 TOP10 ===")
    for concept, count in top_down:
        logger.info(f"{concept}: {count} 只")

    print("\n涨幅 ≥5% 概念板块 TOP10:")
    for concept, count in top_up:
        print(f"{concept}: {count} 只")

    print("\n跌幅 ≤-5% 概念板块 TOP10:")
    for concept, count in top_down:
        print(f"{concept}: {count} 只")


def write_quotes_csv(quotes: List[Dict[str, object]], logger):
    path = "stock_quotes_realtime.csv"
    fieldnames = [
        "code",
        "name",
        "open",
        "close",
        "high",
        "low",
        "pre_close",
        "volume",
        "amount",
        "change_percent",
        "servertime",
    ]

    with open(path, "w", newline="", encoding="utf-8-sig") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(quotes)

    logger.info(f"行情数据已写入 {path}")


def write_blocks_json(quotes: List[Dict[str, object]], blocks, logger):
    payload = []
    for item in quotes:
        code = item["code"]
        info = blocks.get(code, {"industry": set(), "concept": set(), "region": set()})
        payload.append(
            {
                "code": code,
                "name": item["name"],
                "industry": sorted(info["industry"]),
                "concept": sorted(info["concept"]),
                "region": sorted(info["region"]),
            }
        )

    path = "stock_blocks.json"
    with open(path, "w", encoding="utf-8") as jsonfile:
        json.dump(payload, jsonfile, ensure_ascii=False, indent=2)

    logger.info(f"板块数据已写入 {path}")


def write_missing_report(missing: Set[str], names: Dict[str, str], logger):
    if not missing:
        return

    path = f"missing_stocks_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    with open(path, "w", newline="", encoding="utf-8-sig") as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(["code", "name"])
        for code in sorted(missing):
            writer.writerow([code, names.get(code, "")])

    logger.warning(f"仍缺失 {len(missing)} 只股票，详情见 {path}")


def get_stock_quotes() -> int:
    logger = config.setup_logger(
        "stock_quotes",
        log_file=f"stock_quotes_{datetime.now().strftime('%Y%m%d')}.log",
    )

    logger.info("=" * 80)
    logger.info("开始获取 A 股实时行情")
    logger.info("=" * 80)

    api = TdxHq_API()
    try:
        host, port = connect_to_server(api, config.TDX_SERVERS, logger)
        if not host:
            logger.error("无法连接到任何行情服务器")
            return 1

        security_names = fetch_security_names(api, logger)
        beijing_codes = load_beijing_codes("beijing_market_codes.txt", logger)
        for code, name in beijing_codes.items():
            if code not in security_names:
                security_names[code] = name
            elif name:
                security_names[code] = name

        target_codes = sorted(security_names.keys())
        if not target_codes:
            logger.error("未获取到任何有效股票代码")
            return 1

        # 重新建立连接，确保行情接口处于干净状态
        try:
            api.disconnect()
        except Exception:
            pass

        api = TdxHq_API()
        if not api.connect(host, port):
            logger.warning("重新连接原服务器失败，尝试重新选择服务器")
            host, port = connect_to_server(api, config.TDX_SERVERS, logger)
            if not host:
                logger.error("行情阶段无法重新连接服务器")
                return 1

        quotes_by_code, missing = fetch_quotes(api, target_codes, logger)
        if not quotes_by_code:
            logger.error("行情接口未返回任何数据")
            return 1

        block_map = fetch_block_mappings(api, logger, set(quotes_by_code.keys()))

        quotes = [quotes_by_code[code] for code in sorted(quotes_by_code.keys())]
        write_quotes_csv(quotes, logger)
        write_blocks_json(quotes, block_map, logger)
        write_missing_report(missing, security_names, logger)
        summarize_block_performance(quotes, block_map, logger)

        logger.info(f"行情抓取完成：成功 {len(quotes)} 只，缺失 {len(missing)} 只")
        print(f"成功获取 {len(quotes)} 只股票行情，缺失 {len(missing)} 只。")
        return 0

    except Exception as exc:  # noqa: BLE001
        logger.error(f"执行过程中发生异常: {exc}", exc_info=True)
        return 1

    finally:
        try:
            api.disconnect()
            logger.info("已断开行情服务器连接")
        except Exception:  # noqa: BLE001
            pass


if __name__ == "__main__":
    sys.exit(get_stock_quotes())
