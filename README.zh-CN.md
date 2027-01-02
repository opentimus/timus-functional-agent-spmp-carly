<p align="center">
  <img src="avatars/expert.png" width="150" alt="Carly">
</p>

<h1 align="center">卡利：超级个体的专属智能体</h1>

<p align="center"><b>把项目管理软件拆成 skills，让它跑在你自己的 Agent 里。</b></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-blue.svg" alt="License"></a>
  <img src="https://img.shields.io/badge/Python-3.9%2B-3776ab.svg" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/%E4%BE%9D%E8%B5%96-%E9%9B%B6%E7%AC%AC%E4%B8%89%E6%96%B9-4caf50.svg" alt="零第三方依赖">
  <img src="https://img.shields.io/badge/%E6%95%B0%E6%8D%AE-%E6%9C%AC%E5%9C%B0%20SQLite-ff9800.svg" alt="本地 SQLite">
  <img src="https://img.shields.io/badge/skills-16-8e7cc3.svg" alt="16 skills">
  <a href="https://github.com/opentimus/timus-functional-agent-spmp-carly/actions/workflows/tests.yml"><img src="https://github.com/opentimus/timus-functional-agent-spmp-carly/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
</p>

<p align="center">
  <a href="README.md">English</a> · 简体中文
</p>

---

没有新 App，没有会员，没有云端账号。

Carly 是一套 **16 个 skills 加一个本地页面服务**：你在 Claude Code、Codex、WorkBuddy、CodeBuddy 或 OpenClaw 里说一句话，它按 `SKILL.md` 里的约定操作你自己机器上的 SQLite，然后把结果开成一个本地页面给你核对。要连远端就用 `timus-runtime` 同步，不连就是纯本地。

![本地页面：任务进度、待办看板、经营分析、质量管理](docs/demo.gif)

## 它和传统项目管理软件的区别

| | 传统项目管理软件 | Carly |
| --- | --- | --- |
| 形态 | 一个要注册、要登录的网站 | 一堆 `SKILL.md`，住在你已经开着的 Agent 里 |
| 入口 | 菜单、表单、看板，靠点 | 自然语言对话；它回你一个回环地址 |
| 数据 | 厂商云端的库，导出要走申请 | 你机器上的 `data/timus.sqlite`，一个文件 |
| 部署 | 装服务端、配账号、配权限 | `python3 -S runtime/open.py task` |
| AI | 事后加一个「AI 助手」按钮 | 对话本身就是操作方式，页面只是结果视图 |
| 断网 | 基本停止工作 | 照常读写，远端只是镜像 |
| 扩展 | 提需求，等排期 | 加一个 `SKILL.md` 和一行路由 |
| 依赖 | Node/Java 运行时、数据库、缓存 | Python 3.9+ 标准库，零第三方包 |

## 它是怎么跑的

```
你 ──对话──> Claude Code / Codex / WorkBuddy / CodeBuddy / OpenClaw
                     │ 读 AGENTS.md 和 skills/*/SKILL.md，按约定调用
                     ▼
          python3 -S runtime/open.py <route>     只打印一个回环地址
                     ▼
             本地服务 runtime/server.py         页面、缓存、身份、凭据
                     ▼
        data/timus.sqlite  ←→  timus-runtime 连接器（可选）  ←→  远端
```

1. **对话即操作**：新增、修改、流转都靠说，Skill 决定调哪个页面、写哪张表。
2. **页面即结果**：每次操作开一个 loopback 页面，看得见卡片、泳道、台账，改完再回话里确认。
3. **数据即本地**：所有读写落在 SQLite，远端同步是可选项，不开也能把 SPMP 闭环跑完。

## 60 秒跑起来

```sh
git clone https://github.com/opentimus/timus-functional-agent-spmp-carly.git
cd timus-functional-agent-spmp-carly

python3 -S runtime/open.py --list          # 有哪些页面
python3 -S runtime/open.py task            # 任务进度，打印回环地址
python3 -S runtime/open.py task --project TPJ-053
```

不需要 `pip install`，不需要 Docker，不需要数据库服务。把打印出来的地址在内置浏览器打开即可，同一个服务复用同一个标签页。

## 16 个 skills，覆盖 SPMP 六段

| 阶段 | skills | 你看到什么 |
| --- | --- | --- |
| 渠道与客户 | `manage-channel` `manage-customer-project` | 合作渠道、客户关系，签约项目从客户详情加 |
| 签约与定价 | `manage-project` `manage-project-pricing` | 签约项目、计费项与子项单价、基准报价 |
| 需求拆解 | `decompose-requirement` | 需求 → 业务域 → 分包 → 模块 → 步骤项 → 工作包 |
| 计划与排期 | `manage-project-plan` | 里程碑、角色、点数、起止天数；未下达才能导入进度 |
| 交付与质量 | `manage-task-progress` `manage-defect` `manage-todo` | 产品→设计→开发→测试→发布、缺陷关联任务、泳道看板 |
| 财务与运营 | `manage-receivable-payable` `manage-cash-flow` `analyze-business` | 应收应付、实收实付含核销冲销、回款率/账龄/逾期/预测 |
| 底座 | `timus-app-data` `manage-organization` `manage-organization-member` `send-feishu-message` | 全局配置与语义包、组织与成员、飞书消息 |

路由键与页面的对应关系见 [AGENTS.md](AGENTS.md)；`config` 页是解析后的语义包（安装环境为 `data/timus-team.yaml`；公开仓只带匿名化的 `skills/timus-app-data/references/demo-team.yaml`）的图形编辑器。

## 数据在你手里

- 单文件 `data/timus.sqlite`，`data/` 已被 `.gitignore` 排除，不会误提交。
- 远端在 `config` 页配置（base URL + token），以 600 权限写入 `data/connection.json` —— 从不进入语义包，也从不回传给页面。
- 解析顺序：环境变量 `API_BASE_URL` / `CLIENT_TOKEN` → `connection.json` → 已安装的 Timus 连接器（只读兜底）。三者都没有时服务照常启动，页面照常工作，不排队推送。
- 页面只监听回环地址；打开的标签页每 4 分钟心跳，连续一天无请求自动退出。

## 接进你的 Agent

| 宿主 | 用法 |
| --- | --- |
| Claude Code | 在仓库目录开一个会话，读 `AGENTS.md` 即可 |
| Codex | 同上，把仓库当工作区 |
| WorkBuddy | 作为 `carly-expert` 插件安装，技能与头像随包提供 |
| CodeBuddy | 同上，`.codebuddy-plugin/plugin.json` 已声明 16 个 skills |
| OpenClaw | 读取相同的 `AGENTS.md` 与 `skills/` 目录 |

判断标准只有一条：宿主能读 `SKILL.md` 并执行本地命令，它就能跑 Carly。换宿主不换数据，也不换技能。

## 加一个自己的 skill

```sh
# 1. config/routes.yaml 加一行路由，刷新 AGENTS.md
python3 runtime/router.py --write
# 2. 新目录 skills/<name>/，目录名与 SKILL.md 里的 name 一致
# 3. 在 .codebuddy-plugin/plugin.json 的 skills 里注册
# 4. 跑全量检查
python3 tests/gate.py
```

<details>
<summary>实现细节（缓存、身份映射、导出、打包）</summary>

- 查询按表缓存 5–300 秒，写入即失效；`--refresh` 提前清空，所以先存草稿。
- 身份与平台分离：`local_tables` 存各组件自己的平台表 ID，`local_ids` 是全局唯一的 `L-000001` 序列，`remote_map` 在行推送后把本地 ID 映射到平台记录 ID 与业务编号。平台分配编号前，新行以本地 ID 作业务键。
- `python3 runtime/doctor.py` 检查注册、页面构建、连接配置、缓存与耗时，不查任何记录。
- 页面由 `assets/index.html.tpl` 内联 `style.css` 与 `app.js` 生成，改资源后需重新打开；Python 与连接配置改动在下次启动生效。
- 独立导出需要 `--cred` 和仓库之外的目录，计划与进度导出会把凭据写进去 —— 永不提交、永不外传。
- `python3 tests/gate.py --install-hook` 装成 pre-commit 钩子；分项跑：`python3 -m unittest discover -s tests`、`node --test tests/*.test.js tests/*.test.cjs`、`python3 -S skills/timus-app-data/scripts/i18n_lint.py --strict`。
- 打包：`zip -r carly-expert.zip LICENSE NOTICE AGENTS.md README.md README.zh-CN.md .codebuddy-plugin agents avatars config runtime skills -x '*.DS_Store' '*/__pycache__/*' '*/timus-cred.js'`

</details>

## 开源协议

Apache License 2.0（SPDX：`Apache-2.0`）。全文见 [LICENSE](LICENSE)，版权与署名见 [NOTICE](NOTICE)。

- **版权所有** 2027 Wuhan Haici Technology Co., Ltd.（武汉海辞科技有限公司）
- 允许使用、修改与再分发（含商业用途），须随附许可证、保留版权与署名声明、标注修改过的文件，并在分发时携带 [NOTICE](NOTICE)。
- 按「现状」提供，不附带任何担保；依第 3 节授予的专利许可，在你就本作品发起专利诉讼时终止。
- "Carly"、"Timus" 名称、头像与标识**不在**许可范围内（第 6 节），说明来源时可正常提及项目名称。
- 贡献按同一协议接受（DCO 签名，无 CLA），见 [CONTRIBUTING.md](CONTRIBUTING.md)；安全问题按 [SECURITY.md](SECURITY.md) 上报。
