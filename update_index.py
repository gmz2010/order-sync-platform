import re

# 读取文件
with open('src/api/index.html', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. 修改同步频率默认值
content = content.replace("sync_frequency: 'hourly'", "sync_frequency: '5min'")
content = content.replace("sync_frequency: 'daily'", "sync_frequency: '5min'")

# 2. 更新同步频率选项（查找并替换）
# 旧的选项：hourly, daily, weekly
# 新的选项：5min, 10min, 30min, 2h, 5h, 12h, 1d

# 查找旧的选项列表并替换
old_options_pattern = r'<el-option label="每小时" value="hourly">.*?</el-option>\s*<el-option label="每天" value="daily">.*?</el-option>\s*<el-option label="每周" value="weekly">.*?</el-option>'

new_options = '''<el-option label="5分钟" value="5min">
                            <span>5分钟</span>
                            <span style="color: #8492a6; font-size: 12px; margin-left: 10px;">每5分钟执行一次</span>
                        </el-option>
                        <el-option label="10分钟" value="10min">
                            <span>10分钟</span>
                            <span style="color: #8492a6; font-size: 12px; margin-left: 10px;">每10分钟执行一次</span>
                        </el-option>
                        <el-option label="30分钟" value="30min">
                            <span>30分钟</span>
                            <span style="color: #8492a6; font-size: 12px; margin-left: 10px;">每30分钟执行一次</span>
                        </el-option>
                        <el-option label="2小时" value="2h">
                            <span>2小时</span>
                            <span style="color: #8492a6; font-size: 12px; margin-left: 10px;">每2小时执行一次</span>
                        </el-option>
                        <el-option label="5小时" value="5h">
                            <span>5小时</span>
                            <span style="color: #8492a6; font-size: 12px; margin-left: 10px;">每5小时执行一次</span>
                        </el-option>
                        <el-option label="12小时" value="12h">
                            <span>12小时</span>
                            <span style="color: #8492a6; font-size: 12px; margin-left: 10px;">每12小时执行一次</span>
                        </el-option>
                        <el-option label="1天" value="1d">
                            <span>1天</span>
                            <span style="color: #8492a6; font-size: 12px; margin-left: 10px;">每天凌晨执行一次</span>
                        </el-option>'''

content = re.sub(old_options_pattern, new_options, content, flags=re.DOTALL)

# 3. 更新同步频率显示文本
# 查找并替换显示逻辑
old_display_pattern = r'<span v-if="row\.sync_frequency === \'hourly\'">每小时</span>\s*<span v-else-if="row\.sync_frequency === \'daily\'">每天</span>\s*<span v-else-if="row\.sync_frequency === \'weekly\'">每周</span>'

new_display = '''<span v-if="row.sync_frequency === '5min'">5分钟</span>
                                <span v-else-if="row.sync_frequency === '10min'">10分钟</span>
                                <span v-else-if="row.sync_frequency === '30min'">30分钟</span>
                                <span v-else-if="row.sync_frequency === '2h'">2小时</span>
                                <span v-else-if="row.sync_frequency === '5h'">5小时</span>
                                <span v-else-if="row.sync_frequency === '12h'">12小时</span>
                                <span v-else-if="row.sync_frequency === '1d'">1天</span>
                                <span v-else-if="row.sync_frequency === 'hourly'">每小时</span>
                                <span v-else-if="row.sync_frequency === 'daily'">每天</span>
                                <span v-else-if="row.sync_frequency === 'weekly'">每周</span>'''

content = re.sub(old_display_pattern, new_display, content, flags=re.DOTALL)

# 写回文件
with open('src/api/index.html', 'w', encoding='utf-8') as f:
    f.write(content)

print("✅ index.html 修改完成！")
