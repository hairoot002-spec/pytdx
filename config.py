"""
配置文件 - 行情服务器和日志配置
"""
import logging
import os

# 行情服务器配置
# 可以从 pytdx.config.hosts 导入，也可以自定义
# 备用服务器列表（从文档中获取的示例服务器）
TDX_SERVERS = [
    ('119.147.212.81', 7709),
    ('180.153.18.170', 7709),
    ('180.153.18.171', 7709),
    ('180.153.39.76', 7709),
]

# 日志配置
LOG_DIR = 'logs'
LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
LOG_DATE_FORMAT = '%Y-%m-%d %H:%M:%S'

# 确保日志目录存在
if not os.path.exists(LOG_DIR):
    os.makedirs(LOG_DIR)

def setup_logger(name: str, log_file: str = None, level: int = logging.INFO) -> logging.Logger:
    """
    配置日志记录器
    
    Args:
        name: 日志记录器名称
        log_file: 日志文件名（可选，如果为None则只输出到控制台）
        level: 日志级别
    
    Returns:
        配置好的日志记录器
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # 清除已有的处理器
    logger.handlers.clear()
    
    # 控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_formatter = logging.Formatter(LOG_FORMAT, LOG_DATE_FORMAT)
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)
    
    # 文件处理器（如果指定了日志文件）
    if log_file:
        log_path = os.path.join(LOG_DIR, log_file)
        file_handler = logging.FileHandler(log_path, encoding='utf-8')
        file_handler.setLevel(level)
        file_formatter = logging.Formatter(LOG_FORMAT, LOG_DATE_FORMAT)
        file_handler.setFormatter(file_formatter)
        logger.addHandler(file_handler)
    
    return logger

# 市场代码常量
MARKET_SZ = 0  # 深圳
MARKET_SH = 1  # 上海

# 批量获取股票时的批次大小
BATCH_SIZE = 1000  # 每次获取1000只股票

# 行情获取配置
QUOTE_BATCH_SIZE = 40  # 批量获取行情时，每次最多获取80只股票（API限制每次最多返回80只）

