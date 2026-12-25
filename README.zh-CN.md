<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/film-zh-dark.svg"><img src="docs/film-zh-light.svg" width="880" alt="owlight：一个应用白天看着好好的，一切到深色，图标、一句话、一张卡片、图表的字和输入框都看不见了。owlight 把它们一个个圈出来，标上量到的对比度和是哪一行代码，AI 一个个修好，再量一遍：一个不剩"></picture></p>

<p align="center"><b>我解决了一开深色模式，半个应用就看不见的问题。</b>给网页应用，也给帮你写网页的 AI 编程工具。<br><a href="README.md">English</a> · 中文</p>

对你的 AI 编程工具说一句话。脚本会用真的浏览器打开每个页面，浅色、深色各看一遍，**量出来**哪些东西看不见，告诉 AI 是哪个文件哪一行、换成什么颜色。AI 改完，脚本再看一遍，直到一个不剩。

## 开始用

**1.** 在你的应用文件夹里运行这一行，在列表里选你用的 AI：

```bash
npx skills add Chenqiaofou/owlight
```

**2.** 在同一个文件夹里打开你的 AI，对它说：

> 把深色模式修好。

还没有深色模式？就说**加一个深色模式**。

做完你会得到一个页面，双击打开，拖动中间那条线就能看改之前和改之后。

需要 Python 3.9 或更新的版本，以及 Chrome、Chromium 或 Edge。别的什么都不装。

<details><summary>别的安装方法</summary>

**Claude Code 插件**

```
/plugin marketplace add Chenqiaofou/owlight
/plugin install owlight@owlight
```

**没有 Node，或者你的 AI 不支持技能？** 就对它说：

> 下载 https://github.com/Chenqiaofou/owlight ，把里面的 `skills/owlight` 文件夹复制到这里的 `.agents/skills/owlight`，然后照着里面的 `SKILL.md` 把我的深色模式修好。

**所有项目都能用**：在第一行命令后面加 `-g`。

</details>

## 它能找到什么

左边是修之前，右边是修之后。

<table>
<tr>
<td align="center"><img src="docs/kinds/text.webp" width="250" alt="黑底上的深灰字，和改好后的浅色字"><br>看不清的<b>文字</b></td>
<td align="center"><img src="docs/kinds/icon.webp" width="250" alt="黑底上的黑图标，和改好后的白图标"><br>消失的<b>图标</b></td>
<td align="center"><img src="docs/kinds/popup.webp" width="250" alt="白菜单上的浅色字，和改好后的深色菜单"><br>还是白的<b>弹出菜单</b></td>
</tr>
<tr>
<td align="center"><img src="docs/kinds/field.webp" width="250" alt="白输入框里的白字，和改好后的深色输入框"><br><b>输入框</b>和滚动条</td>
<td align="center"><img src="docs/kinds/border.webp" width="250" alt="没有分隔线的列表，和改好后有线的列表"><br>消失的或刺眼的<b>边框</b>和分隔线</td>
<td align="center"><img src="docs/kinds/shadow.webp" width="250" alt="和背景混在一起的卡片，和改好后亮一点的卡片"><br>不起作用的<b>阴影</b></td>
</tr>
<tr>
<td align="center"><img src="docs/kinds/logo.webp" width="250" alt="黑字标志放在黑底上，和改好后的白字标志"><br>黑字的<b>标志</b></td>
<td align="center"><img src="docs/kinds/chart.webp" width="250" alt="看不见文字的图表，和改好后看得见的图表"><br><b>图表</b>，画在画布上的也行</td>
<td align="center"><img src="docs/kinds/code.webp" width="250" alt="白底浅字的代码块，和改好后的深色代码块"><br><b>代码块</b></td>
</tr>
<tr>
<td align="center"><img src="docs/kinds/focus.webp" width="250" alt="看不见选中框的按钮，和改好后有蓝框的按钮"><br><b>键盘焦点</b>、鼠标悬停、选中的文字</td>
<td align="center"><img src="docs/kinds/chosen.webp" width="250" alt="三个看起来一样的标签，和改好后亮起来的那一个"><br><b>选中的是哪个</b></td>
<td align="center"><img src="docs/kinds/flash.webp" width="250" alt="打开时先白后黑，和改好后一开始就是黑的"><br>打开时<b>闪一下白</b></td>
</tr>
</table>

重新打开后忘了你选的深色、修的时候把浅色弄坏了，它也会发现。

## 它会怎么说

一个 React 小应用的真实输出（脚本说英文，AI 会用你的语言讲给你听）：

```
11 things to fix, the worst first:
 1. A block that stays light, and 8 texts on it cannot be read: <div.bg-white.border> (6x)
    on /, /settings, after pressing "Add plant": #ffffff in both themes; not readable: "Monstera", "Snake plant", "Basil"
    src/Plants.jsx:24, src/Plants.jsx:35, src/Settings.jsx:6   class bg-white
    -> add `dark:bg-gray-900` next to `bg-white`. Its border stays #e5e7eb and will glare then: add `dark:border-gray-800` as well
```

修完之后：

```
Compared with 2026-12-24 05:09: 11 fixed, 0 left, 0 new.
The light theme looks the same as before.
```

- **按原因列，不按位置列。** 十句灰字用的是同一个变量，就只算一个问题，改一处。
- **按你项目的写法改。** 用 Tailwind 就给 `dark:` 类名，用变量就说是哪个变量，用图表库就说该改哪个选项。
- **只报深色弄坏的。** 先量浅色。浅色里本来就这么淡的、品牌色、不能点的按钮、照片、二维码，都不算错。
- **拿不准的单独列**：白底商品图、浅色小标签、压在图片上的字，让 AI 看了再定。
- **每次都告诉 AI 下一步做什么。** 看不了图的 AI，会被提醒要老实说没看过。

## 它很小心

- 只打开你自己电脑上的地址，用一个看不见的窗口和一份空白的浏览器资料。
- 为了找到所有页面，它会打开链接，也会点导航栏和侧栏里的按钮。删除、付款、发送、保存、取消订阅、退出登录，还有「同步」这种一点就开始做事的，它都不碰；中英文都认，只剩一个垃圾桶图标也认得出。
- 菜单和「新建对话」这类按钮，只在拦住「会改数据的请求」时才点开。（只读取数据的 GET 请求照常发出。）
- 它靠文字、图标和地址来认，名字起得很特别的按钮或链接可能漏过去。数据要紧的话，请用测试账号让它看。
- 深色模式的开关是真的会点。如果你的应用把这个选择存在服务器上，登录的那个账号会记住它。
- 要登录才能看？它打开一个窗口，你自己登录一次。AI 不会问你要密码。

## 和别的有什么不同？

| | 怎么找 | 修完之后 | 适合 |
|---|---|---|---|
| **owlight** | 两种颜色都打开，逐页量，拿浅色做对照 | 再看一遍：修好的、剩下的、新出现的，加一页前后对比 | 从头到尾修好或加上深色模式 |
| [adaptive-dark-mode](https://github.com/BoughtSpot/adaptive-dark-mode-skill) | 读代码，再用浏览器探查 | 给 AI 一份检查清单 | 让网站适应 Safari 的自动深色 |
| [dark-mode-bug-finder](https://github.com/PramodDutta/qaskills) | 教你写 Playwright 测试 | 测试留在项目里 | 已经在用 Playwright 的团队 |
| [dark-mode-testing](https://github.com/spencerpauly/awesome-cursor-skills) | AI 看两张截图 | AI 再看一次 | 在 Cursor 里快速看一眼 |
| [AccessLint](https://github.com/AccessLint/skills) | 按无障碍规则检查打开的页面 | 对比两次检查 | 整体的无障碍，不只是深色 |

<sub>依据各项目自己的页面，2026 年 12 月。</sub>

## 试过哪些

| | 修之前 | 修之后 | 谁修的 |
|---|---|---|---|
| 自己写的养植物应用，React + Tailwind 4 | 11 处 | 0 | Claude Haiku，只说一句话 |
| 自己写的菜谱网站，普通网页 | 没有深色 | 跟随系统，有按钮，0 处 | Claude Haiku，只说一句话 |
| [Apex 后台面板](https://github.com/trananhtuat/apex-admin-dashboard)，开源，普通网页 | 3 处 | 0 | Claude Haiku，只说一句话 |
| [Simple social dashboard](https://github.com/lscblack/simple_social_dashboard_pure_html_css_js)，开源，普通网页 | 6 处 | 0 | Claude Haiku，只说一句话 |
| 自己写的记账应用，Vue 3 + 颜色变量 | 10 处 | 0 | Claude Opus，也就是写 owlight 的那个 |

这几个 Haiku 之前都没见过 owlight。它们做错的、没看懂的地方，都改回脚本里了。这些数字是电脑窗口大小下的。那个 social dashboard 在手机大小的屏幕上还剩一张没有边框的卡片，因为那个 AI 没去看手机尺寸。另外两个开源网页只检查了，没有修。

自动测试里，每一类问题都有一个「坏的」和一个「好的」小页面：坏的必须找到，好的不能乱报，修好后必须判成修好了。测试在 GitHub 的 Windows 和 Linux 机器上通过（Python 3.9 和最新版），在自己的 Mac 上也通过（Python 3.9 和 3.14）。

**还没试过**：亲手在 Windows 和 Linux 上用（那里只跑过自动测试），真实项目里的 Next.js、Nuxt、SvelteKit、MUI、Bootstrap、shadcn/ui，以及 Claude 以外的 AI。

## 它不做什么

- 它只量颜色。好不好看，只有你和 AI 看得出来，所以才给你图。
- 它用 Chrome 看，不用 Safari 和 Firefox。
- 一次最多看 12 个页面，可以用 `--most 40` 加多。没有链接能到的页面，要自己告诉它。
- 不是网页的手机应用和电脑软件，它看不了。

## 自己运行

选 Claude Code 的话，技能在 `.claude/skills`，其他大多在 `.agents/skills`。Windows 上写 `python`。

```bash
python3 .claude/skills/owlight/scripts/owlight.py look http://localhost:5173
```

*owl-light* 是英语里「黄昏」的老说法，猫头鹰出门的时候。

[MIT](LICENSE)。最上面的动图是用 [followshot](https://github.com/Chenqiaofou/followshot) 做的。
