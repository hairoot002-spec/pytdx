"""
单独测试一只股票的板块信息获取
使用正确的方法：通过 blockcode 获取板块成分股
"""
import sys
from pytdx.hq import TdxHq_API
from pytdx.params import TDXParams
import config
import json

def test_single_stock_blocks(stock_code):
    """
    测试获取单只股票的板块信息
    
    Args:
        stock_code: 股票代码，如 '603043'
    """
    # 设置日志
    logger = config.setup_logger('test_stock_blocks', log_file='test_stock_blocks.log')
    
    logger.info(f"开始测试股票 {stock_code} 的板块信息获取")
    
    api = TdxHq_API()
    
    try:
        # 连接服务器
        host, port = None, None
        for h, p in config.TDX_SERVERS:
            try:
                logger.info(f"尝试连接到服务器: {h}:{p}")
                if api.connect(h, p):
                    host, port = h, p
                    logger.info(f"成功连接到服务器: {h}:{p}")
                    break
            except Exception as e:
                logger.warning(f"连接服务器 {h}:{p} 失败: {e}")
                continue
        
        if not host:
            logger.error("无法连接到任何服务器")
            return 1
        
        # 获取板块类型配置
        # 注意：1=概念，2=行业，3=地域
        block_types = {
            'concept': (TDXParams.BLOCK_GN, '概念板块'),   # 1 概念
        }
        
        stock_blocks = {
            'code': stock_code,
            'concept': [],
        }
        
        print(f"\n{'='*80}")
        print(f"正在获取股票 {stock_code} 的板块信息（使用新方法：通过blockcode获取）")
        print(f"{'='*80}\n")
        
        # 获取各类板块信息
        for block_key, (block_param, block_name) in block_types.items():
            print(f"\n【获取 {block_name}】")
            print("-" * 80)
            
            try:
                # 获取板块列表（扁平结构：每条记录是板块-股票对应关系）
                blocks_list = api.get_and_parse_block_info(block_param)
                
                if not blocks_list or not isinstance(blocks_list, list):
                    print(f"  获取失败：返回数据为空或格式不正确")
                    continue
                
                print(f"  共获取到 {len(blocks_list)} 条记录")
                
                # 按板块名称分组（同一个板块可能有多条记录，每条对应一只股票）
                blocks_by_name = {}  # {blockname: [stock_codes]}
                
                for block_item in blocks_list:
                    if isinstance(block_item, dict):
                        blockname = block_item.get('blockname', '')
                        code = block_item.get('code', '')
                        
                        if blockname and code:
                            # 直接使用API返回的blockname，不清理
                            if blockname not in blocks_by_name:
                                blocks_by_name[blockname] = []
                            blocks_by_name[blockname].append(code)
                
                print(f"  去重后有效板块数（有中文名称）: {len(blocks_by_name)}")
                
                # 查找包含目标股票的板块
                found_blocks = []
                for blockname, stock_codes in blocks_by_name.items():
                    if stock_code in stock_codes:
                        found_blocks.append({
                            'name': blockname,
                            'stock_count': len(stock_codes)
                        })
                        if blockname not in stock_blocks[block_key]:
                            stock_blocks[block_key].append(blockname)
                
                print(f"  找到包含该股票的板块: {len(found_blocks)} 个")
                
                # 显示找到的板块
                if found_blocks:
                    print(f"\n  有效板块列表:")
                    for i, block in enumerate(found_blocks[:10], 1):  # 只显示前10个
                        print(f"    {i}. {block['name']} (包含 {block['stock_count']} 只股票)")
                    if len(found_blocks) > 10:
                        print(f"    ... 还有 {len(found_blocks) - 10} 个板块")
                else:
                    print(f"  [警告] 没有找到包含该股票的有效板块")
                    
            except Exception as e:
                logger.error(f"获取 {block_name} 失败: {e}", exc_info=True)
                print(f"  错误: {e}")
                import traceback
                traceback.print_exc()
                continue
        
        # 输出最终结果
        print(f"\n{'='*80}")
        print(f"股票 {stock_code} 的板块信息汇总")
        print(f"{'='*80}\n")
        
        result = {
            'code': stock_code,
            'concept': stock_blocks['concept'],
        }
        
        print(json.dumps(result, ensure_ascii=False, indent=2))
        
        print(f"\n统计:")
        print(f"  概念板块: {len(stock_blocks['concept'])} 个")
        
        # 检查是否有问题
        total_blocks = len(stock_blocks['concept'])
        if total_blocks == 0:
            print(f"\n[警告] 该股票没有任何板块信息！")
            print(f"   可能是:")
            print(f"   1. 服务器返回的数据中确实没有该股票的板块信息")
            print(f"   2. 该股票是新股或特殊股票，尚未分配板块")
            print(f"   3. 板块数据中该股票的代码格式不同（如包含市场代码前缀）")
        
        return 0
        
    except Exception as e:
        logger.error(f"测试过程中发生错误: {e}", exc_info=True)
        print(f"\n错误: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    finally:
        try:
            api.disconnect()
            logger.info("已断开服务器连接")
        except:
            pass


if __name__ == '__main__':
    stock_code = '603043'
    if len(sys.argv) > 1:
        stock_code = sys.argv[1]
    
    sys.exit(test_single_stock_blocks(stock_code))
