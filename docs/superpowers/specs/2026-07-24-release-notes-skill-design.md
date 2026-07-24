# release-notes 技能设计文档

日期：2026-07-24
状态：已通过设计评审，待实施

## 1. 定位

一个跨平台 Agent Skill，从纯 git 历史生成高质量发布说明并直发 GitHub Release。

核心叙事：**"git-cliff 需要你 commit 写得乖，我不需要。"**

目标用户：所有需要发版的开发者，尤其是 commit 历史不规范（wip/fix stuff 满天飞）的仓库维护者。这类仓库在现实中占绝大多数，而传统工具（git-cliff 12k★、github-changelog-generator 7.5k★）只能处理遵守 Conventional Commits 的历史。

竞争空位：AI 驱动的 release notes 工具目前没有统治级方案。最接近的 jdx/communique 停在 88★，github/copilot-release-notes 仅 14★ 且未运营。Agent Skill 形态下没有专门做发布说明的高质量技能。

### 命名与触发

- 技能名：`release-notes`
- description 覆盖三类触发词：`release notes`、`changelog`、中文`发版/发布说明`
- 用户说"帮我写 release notes / 准备发版"时自然命中

## 2. 关键决策记录

| 决策点 | 结论 | 理由 |
|--------|------|------|
| 调研目的 | 做开源项目冲热度 | 受众广度、上手门槛、一句话讲清价值为筛选标准 |
| 赛道 | release-notes（胜出：token-miser、demo-video） | 需求已被传统工具验证（12k★），AI 世代无占位者，Releases 页自带传播位 |
| 输入边界 | 纯 git 历史（commits + diff） | 零依赖、任何仓库可用、不依赖 Conventional Commits 是最大卖点 |
| 产出形态 | 草稿 → 确认 → `gh release create` 直发 | Releases 页是公开展示位即增长飞轮；对话中天然有确认环节 |
| 招牌能力（v1） | 烂 commit 语义还原 | 覆盖人群最广的痛点（95% 的仓库 commit 不规范） |
| 兼容性 | 四端兼容：Codex / Claude Code / OpenCode / Hermes | 统一 Agent Skills 标准（SKILL.md + YAML frontmatter），正文零平台专属指令，仅依赖 git + gh |
| 文体 | 叙事 + 结构混合 | Highlights 段落是语义理解的展示橱窗，分组清单保证可扫读 |
| 质量保障 | 证据锚定流程 | 用户确认草稿时查的是语感不是事实，防幻觉必须前置到生成流程中 |

### Hermes 兼容性风险声明

Hermes 是否兼容 Agent Skills 标准格式无可靠资料，列为实施前的第一个验证任务。若不兼容，届时决定单独适配或降级支持，不阻塞 v1。

## 3. 核心流程（证据锚定式）

```
1. 侦查：git tag 按版本排序找最近两个版本（无 tag 则从首个 commit 起算）
         收集区间内的 commit 清单 + 每个 commit 的 diff 统计
2. 理解：逐 commit 读 diff，把 "wip" / "fix stuff" 翻译成真实语义变更
3. 归并：N 个 commit 合并成 M 个用户可感知的变更条目
         琐碎变更（typo、格式化、依赖小版本）降级为内部杂项
4. 起草：Highlights 段落(2-4句) → New/Fixes/Improvements 分组 → Contributors 致谢
         每个条目后附 commit 短哈希作为出处
5. 自查：生成证据映射表（条目 → commit），逐条核对无虚构、无遗漏重大变更
6. 呈现：草稿 + 证据表给用户过目，附版本号建议（基于变更语义，非拍脑袋）
7. 发布：用户确认后执行 gh release create <tag> --notes，可选 --draft
```

### 版本号建议规则

- 存在破坏性变更或行为变化 → major
- 存在新功能 → minor
- 仅修复与内部改进 → patch
- 仅为建议，最终版本号由用户确认

## 4. 结构

- `SKILL.md`：技能主体，YAML frontmatter 仅含 `name` / `description`
- 可选 1-2 个 Python 辅助脚本：证据表的机械核对部分用脚本执行，不烧 token
- 平台兼容约束：正文禁止出现 Codex directive、Claude slash command 等任何平台专属指令；外部命令只用 `git` 与 `gh`；辅助脚本一律 Python（避免 bash/ps1 双维护）

## 5. 错误与边界处理

| 场景 | 行为 |
|------|------|
| 仓库无任何 tag | 从首个 commit 起算，并提示用户 |
| 区间内 commit 超 200 个 | 先输出变更概览，建议用户拆分区间，不硬上 |
| `gh` 未认证或非 GitHub 仓库 | 只产出草稿文件，发布步骤降级为操作说明 |
| merge commit 密集的历史 | 按 merge 分组归并 |
| 区间内无用户可感知变更 | 如实说明，询问是否仍要发版，不硬编内容 |

## 6. 输出格式

```markdown
## Highlights
<2-4 句人话总结：这个版本为什么值得升级>

## New
- <条目> (<短哈希>)

## Fixes
- <条目> (<短哈希>)

## Improvements
- <条目> (<短哈希>)

## Internal
- <琐碎变更归并说明>

## Contributors
- @username, @username
```

条目排序按用户影响面，不按时间。语言跟随仓库现有文档/CHANGELOG 的主要语言，无法判断时默认英文。

## 7. 版本路线

- **v1**（本次实施）：烂 commit 语义还原 + 直发 GitHub Release + 证据锚定
- **v2**：破坏性变更检测 + 迁移指南
- **v3**：受众分层（用户版 + 开发者版）+ 版本号建议增强
- **v4**：CHANGELOG.md 同步（Keep a Changelog 规范，询问式追加）

## 8. 质量与验收

测试方法：构造"烂 commit 语料库"测试仓库——数十条 wip/fix stuff 类 commit，对应已知真实变更（预埋新功能、修复、破坏性变更）。

验收标准：
- 零虚构条目（证据表逐条可追溯）
- 重大变更零遗漏
- Highlights 段落准确反映版本重点

demo 素材：测试仓库上"烂 commit 输入 vs 精美发布说明输出"的对比截图，即传播素材。
