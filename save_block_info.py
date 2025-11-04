"""
保存 get_and_parse_block_info 的返回结果到 JSON 文件
"""
import sys
import json
from pytdx.hq import TdxHq_API
from pytdx.params import TDXParams
import config
from datetime import datetime

def save_block_info_to_json():
    """
    获取所有板块信息并保存到 JSON 文件
    """
    logger = config.setup_logger('save_block_info', log_file='save_block_info.log')
    
    logger.info("开始获取板块信息并保存到 JSON")
    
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
        
        # 只获取概念板块
        block_types = {
            'concept': (TDXParams.BLOCK_GN, '概念板块', 1),   # 1 概念
        }
        
        all_block_data = {}
        
        print(f"\n{'='*80}")
        print("正在获取板块信息...")
        print(f"{'='*80}\n")
        
        # 获取各类板块信息
        for block_key, (block_param, block_name, block_type_num) in block_types.items():
            print(f"\n【获取 {block_name}】")
            print("-" * 80)
            
            try:
                # 获取板块列表
                blocks_list = api.get_and_parse_block_info(block_param)
                
                if blocks_list and isinstance(blocks_list, list):
                    # 将 OrderedDict 转换为普通字典
                    blocks_data = []
                    for block_item in blocks_list:
                        if isinstance(block_item, dict):
                            # 转换为普通字典
                            block_dict = {}
                            for key, value in block_item.items():
                                block_dict[key] = value
                            blocks_data.append(block_dict)
                        else:
                            blocks_data.append(block_item)
                    
                    all_block_data[block_key] = {
                        'name': block_name,
                        'type': block_type_num,
                        'total_records': len(blocks_data),
                        'data': blocks_data
                    }
                    
                    print(f"  获取成功: {len(blocks_data)} 条记录")
                else:
                    all_block_data[block_key] = {
                        'name': block_name,
                        'type': block_type_num,
                        'total_records': 0,
                        'data': []
                    }
                    print(f"  获取失败：返回数据为空或格式不正确")
                    
            except Exception as e:
                logger.error(f"获取 {block_name} 失败: {e}", exc_info=True)
                print(f"  错误: {e}")
                all_block_data[block_key] = {
                    'name': block_name,
                    'type': block_type_num,
                    'total_records': 0,
                    'data': [],
                    'error': str(e)
                }
                continue
        
        # 保存到 JSON 文件
        output_file = f"block_info_raw_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        print(f"\n{'='*80}")
        print(f"正在保存数据到: {output_file}")
        print(f"{'='*80}\n")
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(all_block_data, f, ensure_ascii=False, indent=2)
        
        print(f"数据已保存到: {output_file}")
        
        # 统计信息
        total_records = sum(data.get('total_records', 0) for data in all_block_data.values())
        print(f"\n统计:")
        for block_key, data in all_block_data.items():
            print(f"  {data['name']}: {data['total_records']} 条记录")
        print(f"  总计: {total_records} 条记录")
        
        logger.info(f"板块信息已保存到: {output_file}")
        
        return 0
        
    except Exception as e:
        logger.error(f"保存板块信息时发生错误: {e}", exc_info=True)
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
    sys.exit(save_block_info_to_json())
