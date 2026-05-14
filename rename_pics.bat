@echo off
cd /d "d:\projects\yuyin  robot\pictures"
mkdir temp

REM 图1-图4 不变，直接复制
copy "图1.png" "temp\图1.png"
copy "图2.png" "temp\图2.png"
copy "图3.png" "temp\图3.png"
copy "图4.png" "temp\图4.png"

REM 图5: 文本与语音对话运行页面 (原图9=文本, 原图10=语音)
copy "图9.png" "temp\图5(a).png"
copy "图10.png" "temp\图5(b).png"

REM 图6: 后端健康检查 (原图16)
copy "图16.png" "temp\图6.png"

REM 图7: 在线与离线问答流程图 (原图6)
copy "图6.png" "temp\图7.png"

REM 图8: 语音对话处理流程图 (原图5)
copy "图5.png" "temp\图8.png"

REM 图9: 本地知识库管理结果 (原图12)
copy "图12.png" "temp\图9.png"

REM 图10: 知识库同步与检索流程图 (原图8)
copy "图8.png" "temp\图10.png"

REM 图11: 数据存储关系图 (原图7)
copy "图7.png" "temp\图11.png"

REM 图12: 历史对话管理结果 (原图11)
copy "图11.png" "temp\图12.png"

REM 图13: 智能提醒管理结果 (原图14)
copy "图14.png" "temp\图13.png"

REM 图14: 系统设置与语音参数配置 (原图15a/b/c)
copy "图15(a).png" "temp\图14(a).png"
copy "图15(b).png" "temp\图14(b).png"
copy "图15(c).png" "temp\图14(c).png"

REM 图15: 文本对话实验结果 (原图9)
copy "图9.png" "temp\图15.png"

REM 图16: 语音问答实验结果 (原图10)
copy "图10.png" "temp\图16.png"

REM 图17: 离线知识库问答结果 (原图13)
copy "图13.png" "temp\图17.png"

REM 删除旧文件
del "图1.png" "图2.png" "图3.png" "图4.png" "图5.png" "图6.png" "图7.png" "图8.png" "图9.png" "图10.png" "图11.png" "图12.png" "图13.png" "图14.png" "图15(a).png" "图15(b).png" "图15(c).png" "图16.png"

REM 移动新文件回来
move "temp\*.*" "."
rmdir temp

echo Done!
