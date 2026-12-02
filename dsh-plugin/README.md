# dsh-tarot-astrology

DeepSeek Harness 的插件包，装好之后技能目录里多一个 `tarot-astrology`。技能内容随包带上，脚本在本机跑，不调任何外部接口。

## 包里有什么

- `index.js`：零依赖的 Host 插件，向技能注册表注册一个 provider，技能目录用 `import.meta.url` 定位到包内。
- `skills/tarot-astrology/`：技能本体。
  - `SKILL.md`：技能说明，模型读的就是这份。
  - `scripts/tarot.py`：78 张牌，洗牌、切牌、摊扇、按号取牌，抽走不放回。
  - `scripts/chart.py`：本命盘，十体黄经、四轴、Porphyry 宫位、相位。
  - `scripts/wheel.py`：把盘面画成 PNG，要 Pillow。
  - `references/`：牌义表、牌阵问法、解盘顺序。
  - `assets/example-wheel.png`：示例盘面。
- `locale/en.json`、`locale/zh.json`：Plugins 页上显示的标题和说明。
- `docs/DETAIL.md`、`docs/preview.svg`：详情页的图。
- `icon.svg`：图标。

## 装之前

机器上要有 Python 3.8 或更高。

`tarot.py` 和 `chart.py` 只用标准库，装了 Python 就能跑。`wheel.py` 要 Pillow，
没装也能排盘和解读，只是不出图。

想提高星历精度可以另装 `pymeeus`（一弧秒左右）或 `pyswisseph`（毫角秒，需要 Python 3.13 或更老）。
技能目录里有 `install-deps.cmd`（Windows 双击）和 `install-deps.sh`（macOS / Linux），
会把可选依赖装进技能目录下的 `.deps/`，删掉这个目录就还原。

不需要网络、API key 或任何 npm 依赖。

## 装

Plugins 页面点 Add plugin，选这个目录。或者让 `plugin_manager` 装，`target` 填包目录的绝对路径：

```
plugin_manager(action="install_bundle", target="<path-to-dsh-plugin>")
```

装完开一个新会话，技能列表里会出现 `tarot-astrology`。它是 user-invocable 的，
也可以直接输入 `/tarot-astrology`。

## 隐私

不发起网络请求，不采集遥测，不写日志。三个脚本只读命令行参数和本地状态文件，只往标准输出写结果。

塔罗状态文件 `.tarot_state.json` 落在当前工作目录，删掉即重置。出生数据只在本机参与计算；
排出的盘和解读会进入当前会话，会话怎么保存由 DSH 和用户设置决定。

## 许可

MIT。技能目录里有完整的 `LICENSE`。

## 验证状态

`node --check index.js` 通过，`package.json` 和两份 locale 能解析，
`skills/tarot-astrology/scripts/` 下的两个 selftest 都输出 `RESULT: PASS`。

还没在真实 DSH 运行时里装过、跑过，Plugins 页的渲染也没看过。第一次安装时留意一下技能有没有正常出现。
