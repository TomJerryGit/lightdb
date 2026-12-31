# LightDB Studio 部署指南

> 适用版本：4.5.0。支持平台：Windows 10/11 x64（已验证 Win10 22H2）；Python 源码方式需要
> Python 3.8+（推荐 3.11）。完整边界见 [LIMITS](LIMITS.md) 与 [POSITIONING](POSITIONING.md)。

## 1. 发行版（推荐）

从 [最新 Release](https://github.com/TomJerryGit/lightdb/releases/latest) 下载：

| 文件 | 说明 |
|---|---|
| `LightDB-Studio-Setup-4.5.0.exe` | 桌面端安装包（未签名 beta） |
| `LightDB-Studio-4.5.0-win64.zip` | 桌面端便携版，解压后运行 `LightDB-Studio.exe` |
| `lightdb_studio-4.5.0-py3-none-any.whl` | Python wheel：引擎、Studio / Web 包与三个入口 |
| `release_manifest.json`、`SHA256SUMS` | 更新清单与 SHA256 校验 |

1. 运行安装包，或解压便携版。
2. 启动 **LightDB Studio**，新建连接，填入 LightDB（或 MySQL 兼容）服务端的地址、端口、
   用户名与口令。
3. 安装包未签名（Authenticode: NotSigned），SmartScreen 可能提示；下载后请核对
   [发布说明](RELEASE_NOTES_4.5.0.md) / `SHA256SUMS` 中的哈希。

> 桌面端是客户端，本身不启动数据库服务。本地还没有可连接的服务时，请使用下一节的 LightDB
> 服务端，或连接已有的 MySQL 服务。

## 2. 运行本地 LightDB 服务端

### 2.1 从 wheel 安装（仅服务端）

```powershell
python -m pip install lightdb_studio-4.5.0-py3-none-any.whl
lightdb-server --mode single --host 127.0.0.1 --port 8899 --data-dir data_demo
```

- 首次启动会生成随机 root 口令并写入 `<data_dir>/root.password`；使用该口令连接。
- `--allow-empty-password` 是**仅限本机演示**的显式降级，不要用于网络暴露的服务。
- wheel 默认安装引擎与基础依赖；GUI / Web 的可选依赖见 `pyproject.toml` 的
  `[gui]` / `[web]` / `[all]`，或使用桌面安装包。

### 2.2 从源码运行（开发 / 本地 Demo）

```powershell
git clone https://github.com/TomJerryGit/lightdb.git
cd lightdb
python -m pip install -e ".[all]"
.\run_studio.cmd
```

`run_studio.cmd` 会在 `127.0.0.1:8899` 启动单进程服务端（数据目录 `data_demo`）并打开
Studio；关闭 Studio 不会自动停止后台服务，脚本会打印停止命令。

手动启动等价命令：

```powershell
# 终端 A：本地演示服务端（root 空口令仅限本机演示）
python -m lightdb.main --mode single --host 127.0.0.1 --port 8899 `
    --data-dir data_demo --allow-empty-password

# 终端 B：桌面端
python -m lightdb_studio.app
```

> `run_studio.ps1` / `run_studio.cmd` 明确传入了 `--allow-empty-password`，只适合本地 Demo。
> 网络可达或长期使用时请去掉该参数并使用强口令（参见下一节与
> [SECURITY_BASELINE](SECURITY_BASELINE.md)）。

## 3. Web 控制台

从源码安装 `[all]` 依赖后：

```powershell
python -m web.start
# 默认 http://127.0.0.1:8080
```

也可使用入口 `lightdb-studio-web`（需要 Web 可选依赖）。默认只监听回环地址；对外暴露前
请自行配置 TLS / 反向代理、强口令与访问控制。

## 4. 升级与备份

- 升级前请自行备份数据目录与连接配置；升级后核对版本与连接配置。
- 备份需要数据目录短暂静默，不支持热备份；没有在线升级 / 自动回滚工具链。
- 详见 [BACKUP_RESTORE_GUIDE](BACKUP_RESTORE_GUIDE.md)、
  [BACKUP_AUTOMATION](BACKUP_AUTOMATION.md)、[UPGRADE_ROLLBACK_GUIDE](UPGRADE_ROLLBACK_GUIDE.md)。

## 5. 限制与安全

- 仅支持单机 Windows x64；一个数据目录同一时间只能由一个进程打开。
- 规模、SQL 兼容性与平台限制见 [LIMITS](LIMITS.md)；部署安全清单见
  [SECURITY_BASELINE](SECURITY_BASELINE.md)。
