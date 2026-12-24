# 律词 Lexi · 法务桌面悬浮词典

纯白卡片风格的双向查词工具：网页端可预览，Windows 桌面端可常驻系统托盘并全局划词。

## 在线体验

- GitHub Pages：https://Averi-0205.github.io/lexi-dictionary/
- 桌面端下载：[最新 Release](https://github.com/Averi-0205/lexi-dictionary/releases/latest)
- 桌面端源码：[desktop/main.py](desktop/main.py)

## 桌面端功能

- 纯白圆角悬浮窗（392 × 656），默认位于屏幕右下角，可拖动、可置顶
- 自动识别英 / 中并切换查询方向，也可手动选择英译中 / 中译英
- 全局热键默认 `Ctrl+Shift+Z`：抓取任意软件中选中的文字并查询
- 热键可重新录制；被占用时弹出注册失败提示并保留原热键
- 内置高频法务词库提供音标、词性、基础释义、法律僻义与语域同义替换
- 其他词条在线调用 Free Dictionary API 与 MyMemory 翻译；结果写入本地缓存，重复查询不联网
- 可清空缓存、最小化到系统托盘、登录后自动启动

## 本地运行

```powershell
.\.venv\Scripts\python.exe .\desktop\main.py
```

## 重新打包 EXE

```powershell
.\desktop\build.ps1
```

产物位于 `desktop\dist\Lexi.exe`。缓存和设置位于 `%APPDATA%\LexiDictionary`。

## 网页端

`docs/index.html` 是单文件、完全离线可打开的交互看板。GitHub Pages 从 `main` 分支的 `/docs` 目录发布。

> 公共词典与翻译接口无需密钥，但存在速率限制；正式合同翻译仍应由专业人员复核。