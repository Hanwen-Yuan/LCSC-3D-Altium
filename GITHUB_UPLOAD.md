# 上传到 GitHub 并发布项目：完整中文教程

本教程把当前项目发布为 **公开、源码可见、禁止商业使用** 的 GitHub 项目，并把免安装 EXE 放到 Release 中供别人下载。

> 重要：npnp 的许可证禁止商业使用并要求署名、相同方式共享。因此当前版本不能宣称为 MIT/Apache 等 OSI 完全开源项目。可以公开源码、接受Issue和贡献，但必须保留非商业限制。详见仓库中的 `LICENSE` 与 `THIRD_PARTY_NOTICES.md`。

## 一、发布前准备

建议准备以下 3 个 Release 文件：

```text
LCSC_3D_Altium_GUI.exe          # 最终用户下载的软件
LCSC-3D-Altium-source.zip      # 与 EXE 对应的干净源码
SHA256SUMS.txt                 # 文件完整性校验值
```

如需自己重新生成：

```bash
python scripts/build_windows.py
python scripts/package_source.py
```

发布前运行测试：

```bash
python -m unittest discover -s tests -p "test_*.py"
```

不要上传 `npnp.exe`、Python 运行时、`.cache/`、`build/`、个人输出目录、Edge 配置、测试截图或本机绝对路径。仓库内的 `.gitignore` 已排除常见构建产物。

## 二、注册并创建 GitHub 仓库

1. 打开 <https://github.com/>，注册或登录账号。
2. 点击右上角 **+ → New repository**。
3. **Repository name** 建议填写：`LCSC-3D-Altium`。
4. **Description** 可填写：
   `Export cleaned LCSC STEP models and Altium libraries with an integrated 3D viewer. Non-commercial use only.`
5. 选择 **Public**，别人才能查看源码和下载 Release。
6. 因为我们已有完整项目文件：
   - 不勾选 **Add a README file**；
   - **Add .gitignore** 选 `None`；
   - **Choose a license** 选 `None`，不要选择 MIT/Apache。
7. 点击 **Create repository**。

仓库已经有自己的 `README.md`、`.gitignore` 和非商业 `LICENSE`，不要使用 GitHub 模板覆盖它们。

## 三、方式 A：只用网页上传（最适合新手）

1. 解压 `LCSC-3D-Altium-source.zip`。
2. 在刚创建的空仓库页面，点击 **uploading an existing file**；也可进入仓库后点 **Add file → Upload files**。
3. 打开解压后的 `LCSC-3D-Altium` 文件夹，选择并上传**文件夹里面的全部内容**，包括：
   - `app.py`、`run.cmd`；
   - `web/`、`scripts/`、`tests/`、`third_party/`；
   - `README.md`、`LICENSE`、`THIRD_PARTY_NOTICES.md`；
   - `GITHUB_UPLOAD.md` 和 `.gitignore`。
4. 确认显示的是仓库根目录下的 `app.py`，而不是多套一层 `LCSC-3D-Altium/LCSC-3D-Altium/`。
5. 在 **Commit changes** 中填写：`Initial source release`，然后提交。
6. 等待上传完成，检查 `README.md` 是否正常显示，并确认 `web/vendor/occt-import-js.wasm` 存在。

GitHub 网页对批量文件数量和浏览器稳定性有限制；如果上传中断，使用下面的 Git 命令方式。不要把 EXE 拖进源码上传页面。

## 四、方式 B：使用 Git 命令上传（推荐长期使用）

### 1. 安装并配置 Git

从 <https://git-scm.com/download/win> 安装 Git。第一次使用时，在源码目录打开终端并设置你的提交身份：

```bash
git config --global user.name "你的 GitHub 用户名"
git config --global user.email "你的 GitHub 邮箱"
```

### 2. 初始化并推送

在包含 `app.py` 的项目根目录执行：

```bash
git init
git add .
git status
git commit -m "Initial source release"
git branch -M main
git remote add origin https://github.com/你的用户名/LCSC-3D-Altium.git
git push -u origin main
```

把命令中的 `你的用户名` 替换为真实 GitHub 用户名。如果远程仓库不是空的，先不要强制推送；先执行 `git pull --rebase origin main`，检查冲突后再推送。

GitHub 不接受账号密码作为 Git 密码。可按提示通过浏览器授权 Git Credential Manager，或使用 Personal Access Token。Token 只能保存在凭据管理器中，**不要写进源码、README 或截图**。

## 五、完善仓库信息

1. 打开仓库右侧 **About → 设置图标**。
2. 添加简介，并设置 Topics，例如：
   - `lcsc`
   - `easyeda`
   - `altium-designer`
   - `step`
   - `pcblib`
   - `3d-viewer`
   - `source-available`
   - `non-commercial`
3. 不要添加 `mit-license` 或 `commercial-use` 等误导主题。
4. 确认根目录保留 `LICENSE` 和 `THIRD_PARTY_NOTICES.md`。GitHub 对这种自定义非商业许可证可能只显示 “View license”，这是正常现象。

建议同时确认：

- `README.md` 中的 Release 下载说明可用；
- Releases 页面能正常打开；
- 仓库没有个人路径、API Token、运行状态文件或测试浏览器配置。

## 六、创建 Release 并上传 EXE

1. 进入仓库，点击右侧 **Releases → Create a new release**。
2. 点击 **Choose a tag**，输入 `v1.0.0`，选择 **Create new tag**。
3. **Target** 选择 `main`。
4. **Release title** 填写：`LCSC 3D & Altium v1.0.0`。
5. Release 说明可使用：

```markdown
首个公开版本。

- 搜索立创 C 编号并导出 STEP、PcbLib、SchLib 和官方数据手册
- 对 STEP 及 PcbLib 内嵌模型执行真实几何图标清理
- 内置真实 STEP 预览、旋转、右键平移和缩放
- Windows x64 单文件 EXE，无需安装 Python

仅限非商业使用，请阅读 LICENSE 和 THIRD_PARTY_NOTICES.md。
下载后请使用 SHA256SUMS.txt 校验文件。
```

6. 在 **Attach binaries** 区域上传：
   - `LCSC_3D_Altium_GUI.exe`
   - `LCSC-3D-Altium-source.zip`
   - `SHA256SUMS.txt`
7. 正式版本不要勾选 **Set as a pre-release**；测试版可以勾选。
8. 点击 **Publish release**。

EXE 应放在 Release，不要塞进 Git 源码提交。与 EXE 同版本的源码 ZIP 必须一起发布；`THIRD_PARTY_NOTICES.md` 还列出了 npnp、occt-import-js 和 Open CASCADE 的精确上游源码入口。若修改这些第三方组件，仅上传本应用源码不够，还需公开第三方修改和完整对应构建材料。

## 七、下载后校验文件

Windows PowerShell 中执行：

```powershell
Get-FileHash .\LCSC_3D_Altium_GUI.exe -Algorithm SHA256
```

把输出与 `SHA256SUMS.txt` 中对应行比较，完全一致才说明文件未损坏或被替换。

## 八、后续修改和发布新版本

日常更新源码：

```bash
git status
git add .
git diff --cached
git commit -m "描述这次修改"
git push
```

发布新版本前：

1. 更新 README 或版本说明。
2. 运行全部测试。
3. 重新构建 EXE 和源码 ZIP。
4. 使用新版本号，例如 `v1.0.1`，不要覆盖旧 Release 的二进制。
5. 创建新 Git 标签并推送：

```bash
git tag v1.0.1
git push origin v1.0.1
```

6. 在 GitHub 基于该标签创建 Release，上传新生成的 EXE、源码 ZIP 和校验文件。

如果修改了 `scripts/prepare_dependencies.py` 中的依赖版本，必须同步更新版本、SHA-256、第三方说明和实际测试结果，不能只改下载地址。

## 九、接受别人贡献时

- 要求贡献者保留第三方署名和许可证。
- 不接受把项目改成 MIT/Apache 或移除非商业限制的提交。
- 审查贡献中是否包含 Token、个人路径、下载账号、浏览器配置或不明二进制。
- 合并修改后重新运行测试并发布对应源码。
- npnp 上游贡献另有其许可证第 5 条约定；向上游提交代码前应阅读该条款。

## 十、常见问题

**GitHub 显示 “View license” 而不是许可证名称？**  
自定义非商业许可证不在 GitHub 的标准许可证识别列表中，保留文本即可，不要为了显示徽章而改选 MIT。

**可以把项目叫作开源项目吗？**  
可以公开托管和协作，但准确说法是“源码可见、非商业使用”。按 OSI 定义，限制商业使用不属于完全开源。

**以后想改成 MIT 可以吗？**  
只有在移除或替换 npnp、确认其他代码与资产允许该许可，并完成新的许可证审计后才可以。不能直接在现版本上更换许可证名称。

**EXE 上传失败怎么办？**  
先检查网络与文件是否被占用。EXE 应通过 Release 附件上传，而不是网页源码上传或 Git 大文件提交。

**别人双击后 Windows SmartScreen 提示怎么办？**  
当前 EXE 没有商业代码签名证书，系统可能提示未知发布者。发布者应提供 SHA-256；下载者只从项目的官方 Release 获取文件。不要通过关闭安全功能来规避提示。
