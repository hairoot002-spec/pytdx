"""
获取全市场行情数据脚本
每5分钟运行一次，获取所有股票的实时行情数据
"""
import sys
from datetime import datetime
from pytdx.hq import TdxHq_API
from pytdx.params import TDXParams
import config


def connect_to_server(api, servers, logger):
    """
    尝试连接到服务器
    
    Args:
        api: TdxHq_API 实例
        servers: 服务器列表
        logger: 日志记录器
    
    Returns:
        (host, port) 如果连接成功，否则返回 (None, None)
    """
    for host, port in servers:
        try:
            logger.info(f"尝试连接到服务器: {host}:{port}")
            if api.connect(host, port):
                logger.info(f"成功连接到服务器: {host}:{port}")
                return host, port
        except Exception as e:
            logger.warning(f"连接服务器 {host}:{port} 失败: {e}")
            continue
    
    return None, None


def get_all_securities(api, logger):
    """
    获取所有股票列表
    
    Args:
        api: TdxHq_API 实例
        logger: 日志记录器
    
    Returns:
        股票列表，格式为 [(market, code), ...]
    """
    all_securities = []
    
    # 获取深圳市场股票
    try:
        sz_count = api.get_security_count(TDXParams.MARKET_SZ)
        logger.info(f"深圳市场股票数量: {sz_count}")
        
        for start in range(0, sz_count, config.BATCH_SIZE):
            stocks = api.get_security_list(TDXParams.MARKET_SZ, start)
            if stocks:
                for stock in stocks:
                    all_securities.append((TDXParams.MARKET_SZ, stock['code']))
                logger.info(f"已获取深圳市场股票: {start} - {start + len(stocks)}")
    except Exception as e:
        logger.error(f"获取深圳市场股票列表失败: {e}")
    
    # 获取上海市场股票
    try:
        sh_count = api.get_security_count(TDXParams.MARKET_SH)
        logger.info(f"上海市场股票数量: {sh_count}")
        
        for start in range(0, sh_count, config.BATCH_SIZE):
            stocks = api.get_security_list(TDXParams.MARKET_SH, start)
            if stocks:
                for stock in stocks:
                    all_securities.append((TDXParams.MARKET_SH, stock['code']))
                logger.info(f"已获取上海市场股票: {start} - {start + len(stocks)}")
    except Exception as e:
        logger.error(f"获取上海市场股票列表失败: {e}")
    
    logger.info(f"总共获取到 {len(all_securities)} 只股票")
    return all_securities


def get_market_quotes():
    """
    获取全市场行情数据
    """
    # 设置日志
    logger = config.setup_logger(
        'market_quotes',
        log_file=f'market_quotes_{datetime.now().strftime("%Y%m%d")}.log'
    )
    
    logger.info("=" * 80)
    logger.info("开始获取全市场行情数据")
    logger.info("=" * 80)
    
    api = TdxHq_API()
    
    try:
        # 连接服务器
        host, port = connect_to_server(api, config.TDX_SERVERS, logger)
        if not host:
            logger.error("无法连接到任何服务器")
            return 1
        
        # 获取所有股票列表
        logger.info("正在获取股票列表...")
        all_securities = get_all_securities(api, logger)
        
        if not all_securities:
            logger.error("未获取到任何股票列表")
            return 1
        
        # 批量获取行情数据
        logger.info("开始获取行情数据...")
        total_count = len(all_securities)
        success_count = 0
        fail_count = 0
        
        # 打印表头
        print("\n" + "=" * 120)
        print(f"{'股票代码':<12} {'股票名称':<20} {'最新价':<10} {'涨跌幅':<10} {'成交量':<15} {'成交额':<15}")
        print("=" * 120)
        
        # 分批获取行情（每批100只）
        for i in range(0, total_count, config.QUOTE_BATCH_SIZE):
            batch = all_securities[i:i + config.QUOTE_BATCH_SIZE]
            try:
                quotes = api.get_security_quotes(batch)
                if quotes:
                    for quote in quotes:
                        if quote:
                            code = quote.get('code', '')
                            name = quote.get('name', '')
                            price = quote.get('price', 0) / 100.0 if quote.get('price') else 0
                            change_percent = quote.get('change_percent', 0) / 100.0 if quote.get('change_percent') else 0
                            volume = quote.get('vol', 0)
                            amount = quote.get('amount', 0)
                            
                            # 打印行情数据
                            print(f"{code:<12} {name:<20} {price:<10.2f} {change_percent:<10.2f}% {volume:<15} {amount:<15}")
                            success_count += 1
                            logger.debug(f"获取 {code} 行情成功")
                
                logger.info(f"已获取行情: {i + 1} - {min(i + config.QUOTE_BATCH_SIZE, total_count)} / {total_count}")
                
            except Exception as e:
                fail_count += len(batch)
                logger.error(f"获取批次 {i}-{i + len(batch)} 行情失败: {e}")
                continue
        
        print("=" * 120)
        print(f"\n行情获取完成: 成功 {success_count} 只, 失败 {fail_count} 只, 总计 {total_count} 只")
        logger.info(f"行情获取完成: 成功 {success_count} 只, 失败 {fail_count} 只, 总计 {total_count} 只")
        
        return 0
        
    except Exception as e:
        logger.error(f"获取行情数据时发生错误: {e}", exc_info=True)
        return 1
    
    finally:
        try:
            api.disconnect()
            logger.info("已断开服务器连接")
        except:
            pass


if __name__ == '__main__':
    sys.exit(get_market_quotes())

