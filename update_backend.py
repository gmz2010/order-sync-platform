import re

# 读取文件
with open('src/api/backend.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. 在导入部分添加 SyncLog
if 'SyncLog' not in content:
    content = content.replace(
        'from src.models.database import get_db, User, Platform, Order, RpaOperationLog, BusinessSystem, hash_password, SyncConfig',
        'from src.models.database import get_db, User, Platform, Order, RpaOperationLog, BusinessSystem, hash_password, SyncConfig, SyncLog'
    )

# 2. 修改同步频率默认值
content = content.replace('sync_frequency: str = Field("hourly"', 'sync_frequency: str = Field("5min"')
content = content.replace('sync_frequency: str = Field("daily"', 'sync_frequency: str = Field("5min"')

# 写回文件
with open('src/api/backend.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("✅ backend.py 修改完成！")
