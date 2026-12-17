# 色板对照

![色板](assets/palettes.png)

## Okabe-Ito（色盲安全，8 色）

| 名称 | hex | 与白底对比度 |
|---|---|---|
| black | `#000000` | 21.0:1 |
| orange | `#E69F00` | 2.2:1 |
| sky blue | `#56B4E9` | 2.3:1 |
| bluish green | `#009E73` | 3.4:1 |
| yellow | `#F0E442` | 1.3:1 |
| blue | `#0072B2` | 5.1:1 |
| vermillion | `#D55E00` | 3.9:1 |
| reddish purple | `#CC79A7` | 3.0:1 |

## Paul Tol Bright（7 色）

| 名称 | hex | 与白底对比度 |
|---|---|---|
| blue | `#4477AA` | 4.7:1 |
| red | `#EE6677` | 3.1:1 |
| green | `#228833` | 4.5:1 |
| yellow | `#CCBB44` | 1.9:1 |
| cyan | `#66CCEE` | 1.8:1 |
| purple | `#AA3377` | 6.1:1 |
| grey | `#BBBBBB` | 1.9:1 |

## Paul Tol Muted（9 色）

| 名称 | hex | 与白底对比度 |
|---|---|---|
| indigo | `#332288` | 12.7:1 |
| cyan | `#88CCEE` | 1.7:1 |
| teal | `#44AA99` | 2.8:1 |
| green | `#117733` | 5.6:1 |
| olive | `#999933` | 3.0:1 |
| sand | `#DDCC77` | 1.6:1 |
| rose | `#CC6677` | 3.6:1 |
| wine | `#882255` | 8.9:1 |
| purple | `#AA4499` | 5.3:1 |

## Paul Tol High-contrast（3 色）

| 名称 | hex | 与白底对比度 |
|---|---|---|
| yellow | `#DDAA33` | 2.1:1 |
| red | `#BB5566` | 4.5:1 |
| blue | `#004488` | 9.8:1 |

## 怎么用

- **DEMMS 默认仍用黑白红绿蓝**（AGENTS.md 已钉死），本表用于「必须色盲友好」的场合。
- 曲线类：优先 Okabe-Ito 的 blue / vermillion / bluish green / orange 四色。
- 分类散点/柱：Tol Bright 7 色足够；超过 7 类改用标记形状区分。
- 连续量：不要用这些定性色板，改用 viridis / cividis（cividis 更色盲友好）。
- 灰度打印检查：上述色板转灰度后需仍能区分，否则加标记或线型。
