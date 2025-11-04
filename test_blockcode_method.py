"""
测试如何获取blockcode
"""
from pytdx.hq import TdxHq_API
from pytdx.params import TDXParams

api = TdxHq_API()

try:
    if api.connect('180.153.18.170', 7709):
        print("连接成功\n")
        
        # 获取概念板块 - 尝试使用不同的方法
        print("方法1: get_and_parse_block_info")
        blocks = api.get_and_parse_block_info(TDXParams.BLOCK_GN)
        
        if blocks and len(blocks) > 0:
            # 按板块名称分组
            blocks_by_name = {}
            for b in blocks:
                if isinstance(b, dict):
                    blockname = b.get('blockname', '')
                    code = b.get('code', '')
                    
                    if blockname:
                        if blockname not in blocks_by_name:
                            blocks_by_name[blockname] = []
                        blocks_by_name[blockname].append(code)
            
            print(f"找到 {len(blocks_by_name)} 个不同的板块")
            print(f"前3个板块:")
            
            for i, (name, codes) in enumerate(list(blocks_by_name.items())[:3], 1):
                print(f"\n  {i}. 板块名: {name}")
                print(f"     包含 {len(codes)} 只股票")
                print(f"     前5只股票: {codes[:5]}")
                
                # 尝试查找是否有blockcode相关的方法
                # 可能需要通过板块名称来获取blockcode
                
        # 尝试直接获取某个板块的成分股（需要知道blockcode）
        print("\n\n方法2: 尝试查找blockcode")
        # 查看api对象有哪些方法
        api_methods = [m for m in dir(api) if 'block' in m.lower()]
        print(f"API中与block相关的方法: {api_methods}")
        
        # 如果有get_block_stock方法，尝试不同的参数
        if hasattr(api, 'get_block_stock'):
            print("\n尝试调用 get_block_stock...")
            # 可能需要通过其他方式获取blockcode
            # 或者blockcode就是blockname本身
            
        api.disconnect()
except Exception as e:
    print(f"错误: {e}")
    import traceback
    traceback.print_exc()
