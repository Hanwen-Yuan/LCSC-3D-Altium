# LCSC 3D & Altium

输入立创商城 `Cxxxx` 编号，搜索器件并导出经过几何图标清理的 STEP、Altium Designer PCB 封装、原理图库和官方数据手册。导出的 STEP 可以直接在软件右侧旋转、平移和缩放预览。

> **许可提醒：本项目是“源码可见、非商业使用”项目，不是 OSI 定义的完全开源软件。** 由于使用 **npnp by kurveno**，不得将本项目重新标为 MIT/Apache 或用于商业用途。详见 [LICENSE](LICENSE) 和 [第三方许可说明](THIRD_PARTY_NOTICES.md)。

## 功能

- **STEP**：获取官方 3D 模型，通过真实几何操作清理凸字、凹字或浮雕图标；无法安全清理时明确报错。
- **PCB 封装**：生成 Altium Designer 可导入的 `.PcbLib`，并通过 npnp 回读检查。
- **原理图库**：生成并检查 `.SchLib`。
- **数据手册**：从立创商品信息中定位并下载官方 PDF，校验文件格式。
- **内置 STEP 查看器**：Three.js + OpenCascade WASM，本地解析真实 B-rep，不需要上传模型到第三方网站。
- **桌面式界面**：搜索 → 勾选导出项目 → 导出 → 预览；保留最近记录并支持打开输出目录。
- **免配置 EXE**：内置 Python、npnp、界面和 WASM；最终用户不需要安装 Python。

## 最终用户运行

1. 从本仓库的 **Releases** 下载 `LCSC_3D_Altium_GUI.exe`。
2. 在 64 位 Windows 10/11 上运行，系统需带 Microsoft Edge。
3. 输入完整编号（例如 `C2040`）或纯数字，点击搜索。
4. 勾选 STEP、PCB 封装、原理图或数据手册，然后导出。
5. 在右侧查看模型：左键旋转、右键平移、滚轮缩放。

首次启动会释放到 `%LOCALAPPDATA%\LCSC2AD\App`，导出文件位于：

```text
%USERPROFILE%\LCSC2AD_Output\C编号\
```

应用使用独立 Edge 配置目录，不修改日常浏览器的右键手势设置。已导出的 STEP 可离线预览；搜索和新增导出需要联网。

## 从源码运行

仅开发需要 Python 3.13；应用本身只使用 Python 标准库。

```bash
python scripts/prepare_dependencies.py --npnp-only
python app.py
```

准备脚本从 npnp 官方 Release 下载固定版本并校验 SHA-256。`npnp.exe`、`.cache/` 和 `build/` 已被 `.gitignore` 排除，不应提交到源码仓库。

## 构建 Windows EXE

在 Windows 上运行：

```bash
python scripts/build_windows.py
```

脚本会：

1. 下载并校验 npnp 4.0.0 与 Python 3.13.14 embed amd64。
2. 生成 Windows `tar` 可读取的运行时和 Web 归档。
3. 动态生成不含开发者个人路径的 IExpress 配置。
4. 调用 Windows 自带 IExpress，输出 `dist/LCSC_3D_Altium_GUI.exe` 和 `dist/SHA256SUMS.txt`。

如果依赖已经准备好，可使用：

```bash
python scripts/build_windows.py --skip-download
```

只检查打包暂存内容、不调用 IExpress：

```bash
python scripts/build_windows.py --skip-download --stage-only
```

## 测试

```bash
python -m unittest discover -s tests -p "test_*.py"
```

测试覆盖 STEP UUID 提取、几何清理参数、残留图标拒绝、Altium 库检查、PDF 校验、空选项、历史文件隔离、HTTP token，以及可移植打包配置。`tests/ui_e2e.mjs` 是可选的真实 Edge/WebGL 联调脚本，不属于默认测试流程。

## 生成源码发布包

```bash
python scripts/package_source.py
```

输出 `dist/LCSC-3D-Altium-source.zip`，并把 SHA-256 写入 `dist/SHA256SUMS.txt`。

## 项目结构

```text
LCSC-3D-Altium/
├─ app.py                       # 本地后端、导出与窗口生命周期
├─ run.cmd                      # EXE 首次释放与启动脚本
├─ web/                         # 界面、Three.js 查看器及第三方许可证
├─ scripts/
│  ├─ prepare_dependencies.py   # 固定版本下载与哈希校验
│  ├─ build_windows.py          # 可移植 IExpress 构建
│  └─ package_source.py         # 干净源码 ZIP
├─ tests/                       # 单元测试与可选 UI 联调
├─ third_party/                 # npnp 与 Open CASCADE 补充声明
├─ LICENSE
├─ THIRD_PARTY_NOTICES.md
└─ GITHUB_UPLOAD.md             # 中文上传与 Release 教程
```

## 发布到 GitHub

完整的网页上传、Git 命令、仓库设置、Release 和后续更新步骤见 **[GITHUB_UPLOAD.md](GITHUB_UPLOAD.md)**。EXE 应作为 Release 附件发布，不要提交进源码历史。

## 数据与商标

本项目不是嘉立创、立创商城、EasyEDA、Altium 或 Microsoft 的官方产品。器件数据、模型、数据手册及各自商标归相应权利人所有；使用者还需遵守数据来源网站的使用条款。输出文件在用于生产前应由工程师复核封装、引脚、3D 方向和尺寸。
