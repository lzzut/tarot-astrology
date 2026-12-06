# tarot-astrology

塔罗牌和本命盘的计算，各一个脚本。给 Agent Skill 用，也可以直接在命令行跑。

纯娱乐。牌和盘都不预测任何事，也不构成医疗、心理、法律、财务或感情上的建议。

## 默认规则

两个脚本都有默认值，默认值是大众最常见的那种做法。不传参数就是它，不用记：

| 模块 | 默认用什么 | 换成别的 |
|---|---|---|
| 塔罗 | `classic`：洗牌七次、切牌三次、有逆位 | `--ritual quick`（洗三次切一次）／`--ritual upright`（不出逆位） |
| 星盘 | `weights`：每颗星自带容许度半径，两颗取大的 | `--orbs types`（每个相位一个数） |

换法就是加一个参数，用在 `new` / `chart.py` 上：

```bash
python scripts/tarot.py new --ritual upright
python scripts/chart.py --date 2000-06-15 --time 09:15 --utc-offset 8 --city tokyo --orbs types
```

用了哪套会写在状态文件和 `chart.json` 里，事后能对得上。下面两节讲具体数值。

## 里面有什么

| 文件 | 做什么 | 依赖 |
|---|---|---|
| `SKILL.md` | 给 agent 看的说明书：流程、规矩、话术边界 | 无 |
| `references/cards.md` | 78 张牌的正逆位关键词 | 无 |
| `references/spreads.md` | 几种牌阵的摆法与读法 | 无 |
| `references/astrology.md` | 宫位、行星、相位、解盘顺序 | 无 |
| `scripts/tarot.py` | 洗牌、切牌、摊扇、按槽位取牌 | 无 |
| `scripts/chart.py` | 本命盘：十体黄经、四轴、宫位、相位 | 无（可选 pymeeus） |
| `scripts/wheel.py` | 把本命盘画成 PNG | Pillow |
| `tests/test_skill.py` | 端到端自测，70 项，几分钟跑完 | 无 |

## 塔罗怎么用

```bash
python scripts/tarot.py new                 # 开一局，洗牌 + 切牌 + 摊扇 78 张
python scripts/tarot.py new --ritual quick  # 洗三次、切一次，快问快答
python scripts/tarot.py new --ritual upright   # 不出逆位
python scripts/tarot.py fan                 # 看扇面槽位，1–78
python scripts/tarot.py draw 17 42 63       # 报数字取牌，取走不放回
python scripts/tarot.py draw 17 42 63 --expect 3   # 差一张就拒抽，多一张只取前三
python scripts/tarot.py last                # 回看这一局
python scripts/tarot.py selftest
```

规矩是固定的：洗牌、切牌、正逆位在洗完之后定死、摊扇后槽位 1–78、由提问者报数字、
抽走不放回、报数的顺序就是牌位的顺序。默认 `classic`（洗七次、切三次、有逆位），
三个档位见上面的表。脚本会把用的哪套写进状态文件，事后可以核对。

数字不重复，重复会直接报错——牌已经从扇面上取走了。

十种牌阵，按问法挑：

| 问法 | 牌阵 | 张数 |
|---|---|---|
| 一句话的是非、当下状态 | 单张 | 1 |
| 一件事的来龙去脉 | 三张时间流 | 3 |
| 一件事问到根上 | 凯尔特十字 | 10 |
| 两条路选哪个 | 二选一 | 4 |
| 事业和感情一起问 | 双宫十牌 | 10 |
| 两个人、两段关系 | 双排六张 | 6 |
| 一段关系本身 | 关系阵 | 5 |
| 要不要做、会不会成 | 是/否阵 | 1 或 3 |
| 未来一年 | 十二个月阵 | 12+1 |
| 未来一周 | 周阵 | 7 |
| 未来一个月 | 月阵 | 4 |
| 一件事的六个侧面 | 六芒星 | 7 |
| 照镜子、看结构 | 生命之树 | 10 |
| 不要预言只要动作 | 四张行动阵 | 4 |

每个位置的问法写在 `references/spreads.md`，抽牌前先念清楚，抽完不许改。

先说想测什么、还是直接点阵名都行：说事就由我挑阵，点阵名就问你想问什么，
两样都说了就直接开始。报数时一次报齐 N 个不重复的数字。报不满就等着，不会先给你解一半；
报多了只用前 N 个。

## 星盘怎么用

```bash
python scripts/chart.py --date 2000-06-15 --time 09:15 --utc-offset 8 --city tokyo
python scripts/chart.py --date 2000-06-15 --time 09:15 --utc-offset 0 \
                       --lat 51.51 --lon -0.13 --json chart.json
python scripts/chart.py --date 2000-06-15 --time 09:15 --utc-offset 8 --city 北京
python scripts/chart.py --list-cities
python scripts/chart.py --selftest
python scripts/chart.py --date 2000-06-15 --time 09:15 --utc-offset 8 --city tokyo --orbs types
```

输出十体黄经与落座落宫、上升与天顶、Porphyry 十二宫宫头、主要相位（按容许度从紧到松排）。

城市名可以写拼音（`tokyo`、`shanghai`）也可以直接写中文（`北京`、`上海市`），内置的是近似坐标，
正式使用建议自己给经纬度。

`--utc-offset` 是按出生那一刻当地的实际时区填，不是现在的时区。夏令时出生的要自己减一小时。

出图：

```bash
python scripts/wheel.py chart.json chart.png     # 默认 1500×1500
python scripts/wheel.py chart.json chart.png --size 900 --no-aspects
```

上升画在九点钟、天顶在十二点，黄经逆时针增加，外环是十二星座，内圈是相位线。
图中央会印出生地经纬度，发出去之前想一下这东西能不能公开。

![示例盘](assets/example-wheel.png)

## 精度

| 项目 | 内置算法 | 装了 pymeeus | 装了 pyswisseph |
|---|---|---|---|
| 太阳 | 0.005° | ~1″ | 毫角秒 |
| 月亮 | 0.03° | ~1″ | 毫角秒 |
| 水星–海王星 | 0.02–0.16° | ~1″ | 毫角秒 |
| 冥王星 | 0.1–0.7° | ~1″ | 毫角秒 |
| 上升、天顶 | 全看出生时间，4 分钟约 1° | 同左 | 同左 |
| 宫位 | Porphyry（象限四等分） | 同左 | 同左 |

不装任何东西也能用，内置算法是 Meeus 截断级数加 JPL 近似轨道根数，本地算，不下载星历文件。
想要角分级精度就装 pymeeus：

```bash
install-deps.cmd        # Windows 双击
./install-deps.sh       # macOS / Linux
```

装进仓库自己的 `.deps/` 目录，不动系统环境。python 找不到它会自己退回内置算法，不会报错崩掉。
pyswisseph 精度最高，但要有 C 编译器或者对应的预编译轮子（3.13 以上目前没有），不是必需品。

## 容许度

默认 `weights`。两套主流做法都实现了，`--orbs` 选：

| 模式 | 规则 | 数值 |
|---|---|---|
| `weights`（默认） | 每颗星自带半径，两颗取大的 | 日月 10°、水金火 7°、外行星 5°、四轴 6° |
| `types` | 每个相位一个数 | 合冲 8°、三刑 7°、六合 6°，涉及日月 +2°，涉及四轴最多 6° |

两套的出处和差别写在 `references/astrology.md` 里。同一张盘只用一套，用的哪套会记在输出的
`orbs.mode` 字段里，方便事后核对。

## 设计说明

**抽牌那一步留给提问者。** 脚本不替人抽，也不"随机帮你选一张"——数字由人来报，脚本只负责
把数字落成牌。这样一局牌事后是可以复算的，谁都能验。

**一局一题。** 同一个问题反复抽，结果会越抽越散。脚本不拦着，但 SKILL.md 里写明了不鼓励。

**上升靠出生时间。** 没有准确到分钟的出生时间，就不出宫位和上升，只讲行星落座。这是诚实问题，
不是技术限制——时间差四分钟，上升就走一度，编一个出来只是让答案看着完整。

**宫位制写死 Porphyry。** 纯几何四等分，不需要查表。换 Placidus 会差几度，属于正常流派差异，
不用别的网站的数字来纠正它。

**两个模块不互相验证。** 塔罗和星盘各说各的，不拿牌面去印证盘面。同一件事用两套语言讲一遍，
最后只会强化提问者本来就相信的那一半。

## 自测

```bash
python tests/test_skill.py
```

70 项检查，覆盖三个脚本的边界情况，也检查 README 和 SKILL.md 里写的东西跟代码对不对得上。
在本机算完就结束，不调任何外部接口，临时文件跑完自己删。

## 许可

MIT，见 `LICENSE`。牌面和盘面都仅供参考，别拿它做任何决定。
