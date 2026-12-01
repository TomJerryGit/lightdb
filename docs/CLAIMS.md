# 宣称登记表（2026-12-01 审计 E-01）

> 目的：让"对外说的每一句话"都能落到一个**可复核的产物或断言**上。
> 机器可读的登记表是 [`claims.json`](claims.json)，校验脚本是
> [`scripts/check_claims.py`](../scripts/check_claims.py)，CI 必跑。

## 规则

每条宣称必须有：

| 字段 | 说明 |
|---|---|
| `id` | 唯一编号（`C-xx`） |
| `claim` | 宣称原文/摘要 |
| `source` | 宣称出处（`README.md:LINE` 或代码文件） |
| `marker` | 若出现在 README「当前状态」，必须与 `<!-- claim:C-xx -->` 一致 |
| `checks` | 非空数组，元素为 `file` / `grep` / `command` |
| `ci` | 是否纳入 CI 校验 |

三种检查：

- **`file`**：路径存在（脚本/文档/测试）；
- **`grep`**：文件内容匹配正则（默认值、哈希、关键字）；
- **`command`**：可复跑命令。**脚本与 CI 永不执行它**——它登记的是人工/发布时
  可运行、需要环境（GUI/客户端/十几分钟）的验证方式。

## 双向标记校验

README 里的 `<!-- claim:C-xx -->` 与登记表的 `marker` 必须**互相覆盖**：

- README 有标记但登记表没有 → CI 失败（"未登记的宣称"）；
- 登记表声明了 marker 但 README 没有 → CI 失败（"文档已删但登记表过期"）。

## 当前登记（12 条）

| ID | 宣称 | 主要证据 |
|---|---|---|
| C-00 | 定位与明确限制 | `docs/LIMITS.md`、`docs/POSITIONING.md` |
| C-01 | CI 门禁参数 | `docs/CI_BASELINE.md`、`scripts/check_junit.py` |
| C-02 | 崩溃矩阵 18/18 | `scripts/crash_matrix.py`、`docs/DURABILITY_MATRIX.md` |
| C-03 | 客户端兼容（含 Navicat 口径） | `scripts/client_matrix.py`、`scripts/jdbc_smoke.py` |
| C-05 | 发布物 SHA256 | `docs/RELEASE_NOTES_4.0.1.md` 中的 64 位哈希 |
| C-06 | 默认监听 127.0.0.1 | `lightdb/config.py` |
| C-07 | root 非空口令 | `lightdb/db/database.py`、`tests/test_auth_defaults.py` |
| C-08 | JWT 密钥不硬编码 | `web/auth.py`、`tests/test_web_security.py` |
| C-09 | 多进程准入 | `lightdb/net/admission.py` 及测试 |
| C-10 | 授权矩阵 | `docs/SECURITY_MATRIX.md`、`tests/test_authz_matrix.py` |
| C-11 | Web 攻击面收敛 | `tests/test_web_hardening.py`、`web/production.py` |
| C-12 | 备份自动化 | `scripts/backup_automation.py`、`docs/BACKUP_AUTOMATION.md` |

## 如何新增

1. 在 `claims.json` 加条目（先确认 `checks` 能通过）；
2. 若属于 README「当前状态」，在对应 bullet 末尾加 `<!-- claim:C-xx -->`；
3. 本地跑 `python scripts/check_claims.py`；
4. 若宣称依赖耗时验证，用 `command` 记录命令并设 `ci: false`（不要塞进 CI）。

## 已知边界

- `command` 类检查不会被执行；它们只保证"验证方式存在且被记录"；
- `grep` 只能证明"某个字符串在文件里"，不能证明行为正确——行为正确性由对应测试承担；
- 登记表不替代测试：它是**索引**，不是证据本身。
