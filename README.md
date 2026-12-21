<p align="center">
  <img src="https://raw.githubusercontent.com/17hwliao/zhihuishu/main/docs/assets/readme-mark.svg" width="88" height="88" alt="智慧树掌握度助手" />
</p>

# 智慧树掌握度助手｜知到 AI 智慧课程自动答题油猴脚本

<p align="center">
  <a href="https://github.com/17hwliao/zhihuishu/releases/latest"><img alt="最新稳定版" src="https://img.shields.io/github/v/release/17hwliao/zhihuishu?label=stable&amp;color=18745a" /></a>
  <img alt="脚本 v2.7.0" src="https://img.shields.io/badge/userscript-v2.7.0-303035" />
  <a href="https://github.com/17hwliao/zhihuishu/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/17hwliao/zhihuishu/actions/workflows/ci.yml/badge.svg" /></a>
  <a href="https://github.com/17hwliao/zhihuishu/stargazers"><img alt="GitHub Stars" src="https://img.shields.io/github/stars/17hwliao/zhihuishu" /></a>
  <img alt="Tampermonkey / ScriptCat" src="https://img.shields.io/badge/Tampermonkey-ScriptCat-456ab1" />
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/license-MIT-18745a" /></a>
  <a href="https://github.com/17hwliao/zhihuishu/issues"><img alt="Issues" src="https://img.shields.io/github/issues/17hwliao/zhihuishu" /></a>
</p>

面向知到（Zhihuishu）AI 智慧课程的开源 Tampermonkey / ScriptCat 油猴自动答题脚本，内置 DeepSeek / 硅基流动 / 阿里云百炼 / 智谱 GLM / Kimi / 火山方舟豆包 / 腾讯混元 / 百度千帆 / OpenAI / 本地 Ollama 等 10 套预设、全渠道「获取模型」、一键跳转「获取 Key」与「保存并测试」，支持自定义掌握度阈值、必学/选学筛选、实时进度条、迷你悬浮胶囊、防风控随机作答间隔、图题视觉作答与后台防冻结。

<p align="center">
  <strong><a href="https://github.com/17hwliao/zhihuishu/releases/latest/download/zhihuishu-mastery.user.js">一键安装或更新稳定版</a></strong>
  · <a href="https://github.com/17hwliao/zhihuishu/releases">发行记录与校验文件</a>
  · <a href="#start">快速上手</a>
  · <a href="#models">模型配置</a>
  · <a href="#faq">常见问题</a>
  · <a href="#english">English</a>
</p>

仅用于有权使用辅助工具的知识点掌握度练习。请遵守课程与平台规则。脚本不刷视频、不签到、不处理正式考试。安装链接始终指向 GitHub 当前公开的稳定附件，安装时请核对脚本管理器中的版本。

### 10 秒实机操作演示（脱敏样例）

<p align="center">
  <img src="https://raw.githubusercontent.com/17hwliao/zhihuishu/main/docs/assets/demo-flow.gif" width="820" alt="智慧树掌握度助手 v2.7.0 实机操作演示：国模预设、保存并测试、90% 仅必学筛选、实时进度条与悬浮胶囊" />
</p>

### 面板预览

以下是 Edge 中使用脱敏样例渲染的 v2.7.0 面板。左侧为筛选后的待处理目录，右侧为内置国模预设、全渠道「获取模型」、一键「获取 Key」、「保存并测试」与防风控作答节奏设置。

<table>
  <tr>
    <td valign="top" width="50%"><img src="https://raw.githubusercontent.com/17hwliao/zhihuishu/main/docs/assets/preview-panel.png" width="372" alt="智慧树掌握度助手面板，目标 90%，仅必学，三个待处理点" /></td>
    <td valign="top" width="50%"><img src="https://raw.githubusercontent.com/17hwliao/zhihuishu/main/docs/assets/preview-settings.png" width="372" alt="内置国模预设、一键获取 Key、模型列表、掌握度预设、必学选学筛选和桌面提醒" /></td>
  </tr>
</table>

## 核心亮点

假设只需要完成必学点，目标为 90%。在面板选择「仅必学」和「90%」，已有 96% 的点将跳过，84% 和 76% 的点会进入队列。每轮结束后，助手重新读取平台最高掌握度，再决定是否继续。

| 使用场景 | 助手的处理方式 |
| --- | --- |
| 国模开箱即用 | 内置 10 套主流国模与 OpenAI 兼容预设（标注免费额度），全渠道支持「获取模型」、一键「获取 Key」与「保存并测试」 |
| 进度可视化与悬浮胶囊 | 运行中展示队列与当前点掌握度双进度条；一键收起为贴边迷你悬浮胶囊（显示状态绿点与进度），跨页记忆位置与折叠态 |
| 防风控作答节奏 | 可切换「标准」或「稳妥随机延迟（1.2–2.8 秒/题）」，切题与交卷前自动加入可中断随机间隔 |
| 全课程扫描 | 合并目录接口和页面卡片，识别免考、无评分和异常项。支持 1–100% 整数目标 |
| 历史提交记录页没有变化 | 识别同一知识点的地址变化，缺分时限次重载，原生开卷未跳转时限次重试，已达标自动结单 |
| 填空、图题与选项换序 | 优先核对当前知识点的历史解析，按内容匹配，多空逐项检查，题图发送单独授权 |
| 中途暂停 | 尽量续接原卷，保留已确认的作答、轮次与临时记忆。未达标原因单独列出 |
| 切换标签页 | 任务运行时可使用 Worker 心跳与单调计时，支持验证码、暂停和完成提醒 |

<a id="start"></a>

## 快速上手（Tampermonkey / 脚本猫 ScriptCat）

1. 在浏览器安装并启用 [Tampermonkey](https://www.tampermonkey.net/) 或 [脚本猫 ScriptCat](https://scriptcat.org/)。
2. 用同一浏览器打开 [zhihuishu-mastery.user.js](https://github.com/17hwliao/zhihuishu/releases/latest/download/zhihuishu-mastery.user.js)，确认安装。已有同名脚本时只保留一份启用的副本。
3. 刷新已登录的智慧树 AI 课程页，展开「API 与重试设置」，选择国模预设后点「获取 Key」前往对应平台复制密钥，点「获取模型」选择模型，再点 **「保存并测试」** 一步完成保存与连通性检测。
4. 在「阈值、筛选、跳题与脚本更新」设置目标掌握度、筛选范围与作答节奏（标准 / 稳妥随机延迟）。展开「待处理知识点」核对队列，再点「开始本课程」。需要腾出页面空间时可点「收起」变为迷你悬浮胶囊。
5. 需要中断时点「暂停」。确认原因并处理后点「继续任务」。重新扫描会建立新任务。

日常使用无需 Node.js、Python 或本机调试服务。如果浏览器直接展示源码，请先检查脚本管理器是否有权限运行用户脚本，再从管理器导入下载的文件。

<a id="models"></a>

## AI 服务商与模型配置

- **DeepSeek 官方**使用固定服务地址（默认 `deepseek-flash`），支持直接点击 **「获取 Key」** 跳转官方控制台、点击 **「获取模型」** 拉取账号可用模型，再点 **「保存并测试」** 一步生效。
- **OpenAI 兼容 / 自定义中转站**内置 **10 套预设**（DeepSeek 官方 `/v1`、SiliconFlow 硅基流动含免费额度、阿里云百炼、智谱 AI GLM Flash 免费、月之暗面 Kimi、火山方舟豆包、腾讯混元、百度千帆、OpenAI 官方、本地 Ollama 免 Key），自动填充兼容接口地址与初始模型，并同步切换「获取 Key」直达链接；也可手填任意兼容中转站地址。
- **全渠道获取模型 & 一键保存并测试**：DeepSeek 官方与全部 OpenAI 兼容渠道均支持手动点击 `GET /models` 拉取模型；同地址同 Key 保存设置保留已拉取列表；点击「保存并测试」会自动校验保存当前草稿并立刻检测连通性；本机回环地址（如本地 Ollama）可免填 Key 直接测试与运行。

完整地址、Key 隔离、图题授权、OCS 排除规则和错误处理见[配置手册](docs/configuration.md)。

## 核心特性与安全边界

| 环节 | 可核对的证据 | 发生异常时 |
| --- | --- | --- |
| 写入 | 页面原生选填状态、题目身份与保存回执 | 无法确认时暂停或暂缓，保留原卷 |
| 提交 | 当前试卷及对应解析、平台判分 | 提交结果不明时先核验，避免重复交卷 |
| 达标 | 平台返回的最高掌握度与本次任务目标 | 达到轮次上限后保留未达标记录 |
| 数据 | Key 按最终端点保存在本机脚本管理器。文字题目、选项和必要错误反馈会发送给选定的模型服务 | 题图需单独授权。切换账号前结束原任务，避免混用临时记忆 |

助手机制不会伪造平台进度，也不能保证满分。验证码由用户本人处理。仅在信任服务商并确认课程内容允许发送时配置模型。

<a id="faq"></a>

## 常见问题（FAQ）

**智慧树刷掌握度脚本为什么没跳过选学内容？**

平台有分类时按筛选保留匹配项，分类混杂时未标记项也会跳过。整组没有任何分类信息时会提示并保留全组，请先核对预览。运行中修改目标和筛选会影响下次新建的任务。

**历史页卡住会一直重开练习吗？**

每个知识点每轮缺少有效响应时至多自动重载一次。格式无效的分数不会触发自动重载。开卷后仍在原页且没有加载遮罩时，最多重试两次，不额外增加轮次。持续失败会暂停。

**为什么在后台仍有可能暂停？**

浏览器可能休眠或丢弃标签页。Worker 可减少定时器受限的影响，无法保证系统休眠期间运行。遇到 OCS 提醒时，可复制排除规则到 OCS 的用户排除列表，刷新后再试。

**如何更新或反馈故障？**

面板可手动检查 GitHub 更新，也可开启每天一次的检查。安装由用户在脚本管理器确认。[提交 Issue](https://github.com/17hwliao/zhihuishu/issues) 时附版本、页面类型和脱敏复现步骤，避免公开 Key、Cookie、身份信息或未处理的日志。详见[回归与反馈说明](docs/regression-and-reporting.md)。

## 本地开发与自动化验证

运行时为单文件原生 JavaScript。开发环境使用 Node.js 22、Python 虚拟环境及已安装的 Microsoft Edge，依赖见 [requirements-dev.txt](requirements-dev.txt)。以下命令在仓库根目录执行。

```powershell
node --check zhihuishu-mastery.user.js
node tests/test_helpers.cjs
.venv\Scripts\python.exe tests/check_mastery_scope.py
.venv\Scripts\python.exe tests/check_mastery_history_resume.py
.venv\Scripts\python.exe tests/check_v260_features.py
```

新版回归会重绘两张预览图。更多测试和打包边界见 [v2.7.0 发行说明](docs/releases/v2.7.0.md)。离线回归覆盖模拟页面与接口，真实平台、服务商授权和脚本管理器升级仍需独立验证。

<a id="english"></a>

## English Overview

**Zhihuishu AI Mastery Auto-Answering Userscript** is an MIT-licensed Tampermonkey / ScriptCat assistant for permitted knowledge-point practice on Zhihuishu (知到) AI courses. It supports configurable mastery targets, required and elective filters, verified save receipts, image questions with opt-in image sharing, and DeepSeek or OpenAI-compatible endpoints. It excludes formal exams, attendance and video playback. [Install the latest stable release](https://github.com/17hwliao/zhihuishu/releases/latest/download/zhihuishu-mastery.user.js) or read the [configuration guide](docs/configuration.md).
