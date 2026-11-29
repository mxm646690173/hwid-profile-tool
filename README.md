# HWID 档案生成器

一个**双击即可运行**的 Windows 程序：生成成套的硬件标识测试数据，并一键填入 [EASY-HWID-SPOOFER](https://github.com/FiYHer/EASY-HWID-SPOOFER) 的图形界面。

## 下载

打开本仓库的 [Releases](../../releases) 页面，下载最新版 `HWID档案生成器.exe`，双击运行即可。无需安装 Python 或任何运行环境。

如果 Releases 页面还没有文件，说明自动打包尚未完成：进入 `Actions` 标签页，等待最新的 `Build Windows EXE` 工作流运行成功后刷新。

## 使用方法

1. 先启动上游项目编译出的原程序（窗口标题 `硬件信息修改器 v1.0`），并按原程序说明加载驱动。
2. 双击 `HWID档案生成器.exe`。
3. 点击「生成新档案」；可双击表格中的值手动修改。
4. 点击「一键填充并应用」自动填写并点击原程序对应的应用按钮；「只填充」则仅填值不触发修改。
5. 勾选「按当前界面值裁剪长度」后生成，会把每个值裁到原界面当前值的长度，避免内核原地覆盖时被截断（代价是值可能不再是标准格式）。

档案可保存为 JSON、再次导入。

## 安全边界

本程序**不包含、不下载、不加载任何内核驱动**，不绕过任何反作弊系统，也不修改注册表或系统文件。它只在本地生成随机测试数据，并通过 Win32 窗口消息向已经运行的原程序输入框填写文本。上游项目本身声明其代码是演示性质，不应在反作弊场景下使用；请自行承担使用责任。

## 从源码构建（可选）

```bash
python -m pip install pyinstaller
python -m PyInstaller --onefile --noconsole --name HWID档案生成器 hwid_gui.py
```

产物在 `dist/` 目录。GitHub Actions 会在每次推送到 `main` 或手动触发时自动执行同样步骤，并把 exe 上传到 Actions 产物和 Release。
