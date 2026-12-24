# 1.4.5 本地试验 / Local evaluation

[程序入口和证据要求 / Commands and constraints](../cad-draw-2d/references/intent.md)

## 适用范围

14 份外部模型与之前三个本地样本目录逐文件比对 SHA-256，未重复。机械使用 FreeCAD-library、Open Dynamic Robot Initiative、HEBI Robotics 和 KiCad 的零件或部件。建筑使用 BIM_Riviera 与 opensourceBIM 的 IFC。区域组合指定输出配置，模型来源不代表区域认证。模型经过可计算性筛选，另有无实体、无法解析、超时或双路径不一致的样本，不计入主试验。

每个试验页由同一份模型产生四个区域。保留关联视图的部分结构、原生标注、索引与剖切依据，擦除其他几何。匹配器在隔离目录内从同专业七个原始模型即时计算。程序没有读取正确图和故障清单，受管层仅用于写入授权。几何生成与检查共用部分投影和离散实现。在同一批输入上调试后复测。结果只衡量此类受控回归试验。

| 条件 / Condition | 结果 / Result |
|---|---|
| 14 张无错对照 | 几何检查范围一致，0 改动 |
| 整个局部图、剖面轮廓及部分主视图清空，删除线长 48.5% 至 80.3% | 14/14 张，5,137 项命中，误修 0，漏修 0 |
| 再清空母图并删除索引源圈，保留尺寸链与引线，删除线长 57.6% 至 96.9% | 13/14 张，5,954/6,011 项命中，误修 0，57 项未修 |
| 去除定位尺寸和引线 | 14/14 张停改，6,134 项几何变更未处理 |
| 15 类负例，每配置一份 | 210 次全部停止写入 |
| 上轮没有定位尺寸链的 14 张重损图 | 前置检查均停改 |

英国建筑的两层外框相同。保留母图部分柱线时，可以排除不相符的楼层。母图全空时保留两个可能解释。另取两张补充图只改变平面切高文字，在 1200 mm 与 3968.6 mm 分别恢复 7 和 5 个局部图元。补充图不计入上述成绩。

无错、错误、证据不足和修复试验共保留 87 个实际 DWG 打印和重开状态。27 张主测修复副本逐图按几何位置、操作、类型和重数核对，检查原生尺寸读数、显示值和指定保护字段。CN-M、US-A 另跑直接 DWG 入口。应用范围限有可置信图面证据的独占图层。不能凭这些结果推定陌生客户图纸的通用准确率、国别标准全面符合或生产可用性。EN-A、DE-A、UK-A 仍需项目版次确认。

## English

Seven STEP and seven IFC models were new by file hash. Each generated sheet used four view regions and surviving graphic evidence. The isolated matcher derived candidates from the seven raw models in each discipline. It did not consume a prior view library or the answer sheet. The drawing and matching stages share some projection code. These are screened regression cases retested after fixes.

All 14 normal controls remained unchanged. All 5,137 edits matched when the detail and section boundaries were erased. With the parent and source circle also removed, 13 sheets matched completely. Of 6,011 changes, 5,954 were repaired with no additional repairs. One ambiguous floor remained on hold. The 57 outstanding changes count as misses. Removing critical positional evidence blocked all 14 sheets, leaving 6,134 changes untouched. The 210 negative checks all blocked edits.

Two supplemental UK floor examples differ only in their visible cut elevation. They yielded seven and five detail entities and are excluded from the base score. The 87 plotted states include original, damaged, held, repaired and supplemental cases. No production certification is implied.
