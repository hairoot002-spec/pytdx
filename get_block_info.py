"""
获取板块信息脚本
每天运行一次，获取所有股票的概念板块、行业板块等信息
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


def get_block_info():
    """
    获取所有板块信息
    """
    # 设置日志
    logger = config.setup_logger(
        'block_info',
        log_file=f'block_info_{datetime.now().strftime("%Y%m%d")}.log'
    )
    
    logger.info("=" * 80)
    logger.info("开始获取板块信息")
    logger.info("=" * 80)
    
    api = TdxHq_API()
    
    try:
        # 连接服务器
        host, port = connect_to_server(api, config.TDX_SERVERS, logger)
        if not host:
            logger.error("无法连接到任何服务器")
            return 1
        
        # 板块类型配置
        block_types = {
            '概念板块': TDXParams.BLOCK_GN,
            '行业板块': TDXParams.BLOCK_FG,
            '指数板块': TDXParams.BLOCK_SZ,
            '默认板块': TDXParams.BLOCK_DEFAULT,
        }
        
        all_block_data = {}
        
        # 获取各类板块信息
        for block_name, block_param in block_types.items():
            logger.info(f"正在获取 {block_name} 信息...")
            try:
                block_data = api.get_and_parse_block_info(block_param)
                if block_data:
                    all_block_data[block_name] = block_data
                    block_count = len(block_data) if isinstance(block_data, list) else 1
                    logger.info(f"{block_name} 获取成功，共 {block_count} 个板块")
                else:
                    logger.warning(f"{block_name} 获取结果为空")
            except Exception as e:
                logger.error(f"获取 {block_name} 失败: {e}", exc_info=True)
        
        # 打印板块信息
        print("\n" + "=" * 120)
        print("板块信息汇总")
        print("=" * 120)
        
        for block_name, block_data in all_block_data.items():
            print(f"\n【{block_name}】")
            print("-" * 120)
            
            if isinstance(block_data, list):
                print(f"{'板块名称':<30} {'股票数量':<15} {'股票代码列表':<60}")
                print("-" * 120)
                
                for block in block_data:
                    if isinstance(block, dict):
                        block_name_item = block.get('blockname', '')
                        stock_list = block.get('stock_list', [])
                        stock_count = len(stock_list) if isinstance(stock_list, list) else 0
                        stock_codes = ', '.join(stock_list[:10]) if isinstance(stock_list, list) else ''
                        if len(stock_list) > 10:
                            stock_codes += f' ... (共{stock_count}只)'
                        
                        print(f"{block_name_item:<30} {stock_count:<15} {stock_codes:<60}")
                        logger.debug(f"{block_name} - {block_name_item}: {stock_count} 只股票")
                    else:
                        print(f"{str(block):<120}")
            else:
                print(f"{str(block_data):<120}")
        
        print("\n" + "=" * 120)
        
        # 统计信息
        total_blocks = sum(
            len(data) if isinstance(data, list) else 1
            for data in all_block_data.values()
        )
        logger.info(f"板块信息获取完成，共获取 {len(all_block_data)} 类板块，总计 {total_blocks} 个板块")
        print(f"\n统计: 共获取 {len(all_block_data)} 类板块，总计 {total_blocks} 个板块")
        
        return 0
        
    except Exception as e:
        logger.error(f"获取板块信息时发生错误: {e}", exc_info=True)
        return 1
    
    finally:
        try:
            api.disconnect()
            logger.info("已断开服务器连接")
        except:
            pass


if __name__ == '__main__':
    sys.exit(get_block_info())

