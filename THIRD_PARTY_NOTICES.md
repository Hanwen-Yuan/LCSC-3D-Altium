# 第三方软件与许可证说明

本项目的原创代码采用根目录 `LICENSE` 中的非商业、相同方式共享许可。下列第三方组件仍采用各自许可证；本项目的许可不替换、不削减第三方许可证授予的权利。

## 组件清单

| 组件 | 固定版本 | 许可证 | 用途与对应文件 |
|---|---|---|---|
| **npnp by kurveno** | 4.0.0 | npnp Non-Commercial Share-Alike License 1.0 | STEP 几何清理、PcbLib/SchLib 生成与回读；构建时下载 `npnp.exe` |
| **seex by kurveno** | 随 npnp 4.0.0 同步 | seex Non-Commercial Share-Alike License 1.0 | npnp 内含的同步代码与资产；其声明保留在 npnp 许可证中 |
| CPython | 3.13.14 embed amd64 | PSF-2.0；附带库见运行时声明 | Windows EXE 的 Python 运行时 |
| Three.js（含 OrbitControls） | 0.128.0 | MIT | 3D 渲染与旋转、平移、缩放 |
| occt-import-js | 0.0.23 | LGPL-2.1 | 在浏览器 Worker 中读取 STEP B-rep 并三角化 |
| Open CASCADE Technology | occt-import-js 0.0.23 锁定的提交 `d2abb6d844231cb8f29be6894440874a4700e4a5` | LGPL-2.1 + Open CASCADE exception 1.0 | occt-import-js WASM 中的几何内核 |

## 原始项目、源代码与构建材料

- **npnp by kurveno**：<https://github.com/kurveno/npnp>
  - v4.0.0 发布页：<https://github.com/kurveno/npnp/releases/tag/v4.0.0>
  - v4.0.0 对应源码：<https://github.com/kurveno/npnp/archive/refs/tags/v4.0.0.zip>
  - Windows x86_64 ZIP 的 SHA-256：`34bfcc12e1ce619ba45c38430da2835ffd6414c6a2b06395fa79a8931b427524`
  - 完整许可证：`third_party/npnp-LICENSE.txt`
  - 本项目直接调用官方命令行程序，没有修改 npnp 源代码。
- **seex by kurveno**：<https://github.com/kurveno/seex>；相关声明包含在上述 npnp 许可证文件内。
- **Python**：<https://www.python.org/downloads/release/python-31314/>
  - 运行时包：<https://www.python.org/ftp/python/3.13.14/python-3.13.14-embed-amd64.zip>
  - SHA-256：`90b4e5b9898b72d744650524bff92377c367f44bd5fbd09e3148656c080ad907`
  - 源码保留副本：`third_party/Python-LICENSE.txt`；准备依赖后位于 `build/runtime/LICENSE.txt`，打包后位于应用安装目录的 `runtime/LICENSE.txt`。
- **Three.js**：<https://github.com/mrdoob/three.js/tree/r128>
  - 完整许可证：`web/vendor/three-LICENSE.txt`
- **occt-import-js**：<https://github.com/kovacsv/occt-import-js/tree/0.0.23>
  - 对应提交：`c2148e54b456b571238d35cac037d304053d64b2`
  - 对应源码：<https://github.com/kovacsv/occt-import-js/archive/refs/tags/0.0.23.zip>
  - 构建说明：上游仓库的 `tools/setup_emscripten_win.bat`、`tools/build_wasm_win_release.bat` 与 `CMakeLists.txt`
  - 完整许可证：`web/vendor/occt-import-js-LICENSE.md`、`web/vendor/license.occt-import-js.txt`
- **Open CASCADE Technology**：<https://github.com/Open-Cascade-SAS/OCCT>
  - 对应源码提交：<https://github.com/Open-Cascade-SAS/OCCT/tree/d2abb6d844231cb8f29be6894440874a4700e4a5>
  - 上游构建来源由 occt-import-js 0.0.23 的 `.gitmodules` 和子模块提交锁定
  - LGPL 文本：`web/vendor/license.occt.txt`
  - 附加例外：源码中的 `third_party/OCCT_LGPL_EXCEPTION.txt`；EXE 安装目录中的 `OCCT_LGPL_EXCEPTION.txt`

## 再分发要求

1. **禁止商业使用**：使用、修改和分发包含 npnp 的本应用时，必须遵守 npnp 的非商业限制；商业用途需先取得相应权利人的书面许可。
2. **保留署名**：文档中必须保留 `npnp by kurveno`、`seex by kurveno` 及其原始仓库链接，不得删除第三方许可证。
3. **提供对应源码**：发布 EXE 时，应在同一 Release 提供本应用源码包，并保留上述精确版本的上游源码入口。若修改 npnp、occt-import-js 或 Open CASCADE，还必须公开相应修改、完整对应源码及构建所需材料。
4. **允许替换 LGPL 组件**：不得阻碍用户修改或替换 occt-import-js/Open CASCADE。上述上游源码和构建说明用于重新生成相应 JavaScript/WASM 文件。
5. **MIT 声明**：Three.js 的版权和 MIT 许可声明必须随其代码一起保留。

本说明用于记录项目发布时的许可证义务，不构成法律意见。
