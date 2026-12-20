# Linux App Store

**把散落在 apt、GitHub、官网脚本和官方 API 里的 Linux 软件，收进一个干净、透明、可确认的桌面安装器。**

这不是又一个“套壳商店”。它更像是一个面向真实Linux桌面用户的软件中枢：尊重你系统已有的 apt 源，不偷偷替换镜像，不隐藏安装命令，所有安装、更新、卸载都必须二次确认。对国内用户来说，它把最容易踩坑的“下载慢、证书错、来源不明、脚本乱装、卸载找不到”做成了可看见、可取消、可追踪的流程。

---

## 对标其他软件商店

| 维度 | 本项目 | 系统软件中心 | Snap / Flatpak | apt 命令行 |
|---|---|---|---|---|
| 软件来源 | apt、GitHub、官网脚本、官方 API 统一接入 | 通常受发行版仓库限制 | 依赖各自中心化仓库 | 仅 apt 仓库 |
| 国内网络 | 沿用系统 apt 源，适配国内镜像；版本信息优先走 apt 命令 | 取决于发行版与网络 | 商店与运行时下载受网络环境影响 | 快，但缺界面 |
| 命令透明 | 安装前显示 deb 链接或 apt/官方命令 | 多数不展示底层命令 | 通常不展示 | 命令即界面 |
| 二次确认 | 安装、更新、卸载全部确认 | 部分操作无明确确认 | 一般点击即装 | 用户自行负责 |
| 分类体验 | 侧栏分类、来源徽章、编程专区、隐藏 apt 软件 | 分类较基础 | 分类依赖商店 | 无分类 |
| 缓存策略 | 24 小时本地缓存，批量刷新不卡顿 | 各异 | 各异 | 依赖 apt 缓存 |
| 许可证 | GPL-3.0-or-later | 各异 | 各异 | 开源工具链 |

---

## 核心特性

- **统一软件中心**：100+ 软件条目，覆盖 apt 包、GitHub Release、官网 deb、安装脚本和官方 API。
- **来源一目了然**：每个应用都有醒目的来源徽章，例如 `官网`、`GitHub`、`apt`。
- **命令透明**：安装前显示真实 deb 下载链接或 apt/官方安装命令，不再“点了就不知道发生了什么”。
- **安装 / 更新 / 卸载统一二次确认**：危险操作不静默执行。
- **硬互斥逻辑**：Cloudflare WARP 与 Mesh 互相冲突时直接禁用安装，不再偷偷卸载另一个。
- **卸载入口明确**：已安装应用旁直接显示卸载按钮。
- **编程专区**：Python、C/C++、Java、Go、PHP、Node、Rust、其他八个独立分类，每个软件包平铺展示，按需安装。
- **本地缓存**：默认 24 小时缓存，重复启动不再反复抓包和请求 API。
- **no root 误装**：nvm 等用户级工具按当前用户安装，不会装进 `/root`。

---

## 国内用户专属优化设计

这不是简单汉化，而是针对国内 Linux 用户常见痛点做的工作流优化：

1. **尊重系统 apt 源**
   软件不硬编码国外镜像。如果你的系统已经配置了清华、中科大、阿里云等国内 apt 镜像，安装器直接沿用，下载速度由你的源决定。

2. **版本信息优先用 apt 命令获取**
   apt 软件的版本、下载地址、大小通过 `apt-cache policy` 与 `apt-get download --print-uris` 获取，不额外抓 CDN。

3. **GitHub 下载使用系统 CA 证书**
   针对国内网络常见的证书链问题，下载走系统 CA bundle，减少 `CERTIFICATE_VERIFY_FAILED`。

4. **24 小时缓存 + 批量刷新**
   软件信息缓存到 `~/.cache/linux-app-store/package-index.json`（或 `$XDG_CACHE_HOME/linux-app-store/package-index.json`）。首次加载后，重复启动走缓存；刷新时批量重绘，119 个条目也不会卡住界面。

5. **来源、命令、风险全部可见**
   安装前能看到 deb 链接或 apt 命令；卸载前能看到卸载命令；互斥软件直接禁用并给出红色警告。

6. **中文优先的分类与搜索**
   侧栏分类、来源徽章、编程专区、隐藏 apt 软件按钮，都按中文用户习惯设计。

---

## 快速开始

```bash
git clone https://github.com/yourname/linux-app-store.git
cd linux-app-store
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

运行需要：

- Debian / Ubuntu 系 Linux
- `apt-get`、`dpkg-query`
- `pkexec` 用于管理员授权
- 部分软件需要 `curl`、`gpg`、`bash`

> 安装第三方软件时请确认命令内容。本项目的设计原则是“先看见，再确认，最后执行”。

---

## 目录结构

```text
main.py                 # UI、状态机、二次确认、安装/卸载流程
requirements.txt
app-tools/
├── apps.json           # 外置软件清单
├── manager.py          # 通用调度、缓存、下载、安装扫描
├── common.py           # 统一包契约、架构别名、大小格式化
├── apt/                # apt 软件统一来源与图标
├── url/                # 从 GitHub / 官网 API 抓取下载地址的来源
├── commands/           # 命令式安装来源
├── command_source.py   # 命令来源通用基类
├── zulu_source.py      # Azul Zulu API 通用解析
└── github_release.py   # GitHub Releases 通用基类
```

每个软件按“用途”自治：真正抓 URL 的用 `get-url.py`，命令式安装用 `install.py`，apt 工具链走 `apt/apps.py`。清单外置，`main.py` 只做 UI 与状态机。

---

## 安全与确认机制

- 安装、更新、卸载都需要二次确认。
- 确认框会展示实际执行的命令或 deb 链接。
- 互斥软件（Cloudflare WARP / Mesh）会硬禁用，并给出醒目的红色警告。
- 安装使用 `pkexec apt-get install -y <local deb>`；脚本安装使用官方命令。
- 用户级工具（如 nvm）不会通过 root 安装到错误目录。
- 所有缓存只保存元信息，不保存凭据。

---

## 造访大型开源项目

本项目的交互与结构设计借鉴了这些成熟开源项目：

- **GNOME Software / KDE Discover**：分类、详情、状态化安装体验。
- **Flatpak / Flathub**：来源标识与统一软件中心体验。
- **Homebrew / Scoop / Chocolatey**：软件来源自治、命令可解释。
- **apt / dpkg**：作为 Debian 系软件生态的可靠底座。
- **Flet**：跨桌面 UI 与本地应用快速构建。

我们站在这些项目的肩膀上，但坚持一件事：**让用户看得见命令，看得见来源，也保留取消的权利。**

---

## 许可证

本项目采用 **GPL-3.0-or-later** 许可证。

你可以自由使用、修改和分发，但派生项目必须继续遵守 GPL 的开源义务。完整许可证文本见项目根目录的 [LICENSE](LICENSE) 文件，也可访问：

<https://www.gnu.org/licenses/gpl-3.0.txt>

---

## 免责声明

本项目是本地软件安装器，不托管第三方软件包，也不保证第三方软件的安全性或可用性。安装、更新、卸载前请确认命令内容，并遵守各软件自身的许可证与使用条款。
