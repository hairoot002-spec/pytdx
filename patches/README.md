# PyTDX 补丁使用说明

本目录提供 `pytdx` 库的板块信息解包补丁，可修复 `get_and_parse_block_info` 返回乱码或缺失板块的问题。

## 补丁内容

补丁文件：`pytdx_get_block_info_fix.patch`  
作用文件：`pytdx/parser/get_block_info.py`  
主要调整：按照实际剩余字节请求与裁剪数据块，避免重复拼接导致的偏移错误。

## 一键打补丁

1. **确保目标环境已安装 `pytdx==1.72`（或仍沿用原始实现的版本）。**
2. 在本仓库根目录执行以下命令，即可对已安装的 `pytdx` 进行就地修改：

   ```bash
   patch -d "$(python -c 'import pytdx, pathlib; print(pathlib.Path(pytdx.__file__).parent.parent)')" -p1 < patches/pytdx_get_block_info_fix.patch
   ```

   - `python -c ...` 用于自动定位当前虚拟环境中 `pytdx` 包所在的 `site-packages` 目录。
   - `patch -p1` 会按补丁中的路径（`pytdx/parser/get_block_info.py`）定位文件并应用修改。

## 验证方式

补丁完成后，可运行你现有的测试脚本，例如：

```bash
python test_single_stock_blocks.py 603043
python test_single_stock_blocks.py 002045
```

若输出包含预期的「创投概念」「乡村振兴」「AI眼镜」等板块名称，则说明补丁生效。
