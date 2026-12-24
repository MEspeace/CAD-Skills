# 1.5.3 实体与构造复核 / Solid and detail review

从 cad-draw-2d 目录调用 [1.5.2 运行环境和切面约定](detailed152.md)。使用当前版本的原生桥接源码。文件只当数据。自动出图需要源几何，不依赖模型服务。输出写入新目录，保留原件。

```powershell
python scripts/draft153.py part.step --profile CN-M --title PART --out check1 --dll native/build/CadReview14.dll
python scripts/draft153.py pump.step --profile US-M --projection third --out check2 --dll native/build/CadReview14.dll
python scripts/draft153.py house.ifc --profile ISO-A --out check3 --dll native/build/CadReview14.dll
python scripts/draft153.py plan.dxf --profile JP-A --out check4 --dll native/build/CadReview14.dll
```

1. 确认来源、版次、单位、投影、切面和地区规则卡。未指定切高时按模型楼层选取，不能把提议值当批准值。内部长度单位 mm，体积 mm³。美国图面转换为 in 和 in³。不要从已舍入的图面数值反算。可选 --assembly-plane Y 12.7 和有依据的 --whole-body 编号。省略 --dll 仅作 DXF 草审。
2. 单件先读 register.json 中的 forms 和 gauges。对正交内圆柱每个直径分别用贯穿全件包围盒的圆柱探测，标记轴向区间、实物阻挡、局部间隔和锥面。PASS 只说明最小径减去计算余量后能通过。FROM + 或 FROM - 仅对应给定轴方向的单侧入口。RESTRICTED 表示孔段覆盖区内有实体，CAPTIVE 表示两侧均受阻。主探测每侧留 min(0.001 mm, 0.0005 D)。前一阶段 CHECK 的孔轴复测 min(0.01 mm, 0.005 D)，每段最多取三个截面、每圈 32 个位置核对内外材料。查看 secondary.json 的 stable 和 full_at_sample。孔壁缺口、刀具伸出、圆角、工艺可行性以及公差需单独判断。
3. 装配看 intrusions。把共同材料求交与扣除前后体积差比较。若整件体积差出现数值消减，保留原值，在对侧实体以重叠包围盒外扩 0.17 和 0.47 mm 两个范围重算，两次均须符合相同误差界。每个区域在两件上分别测试同一内点和正负三轴偏移点。共面接触、穿入和设计许可分别记录。图面展示每对的最大相交区，体积含全部区域。重复几何只能提示检查配合、简化或工作状态，不允许自动改件。
4. 建筑检查 nodes。按主层选有依据的代表性开口，窗口按窗头、窗台、窗侧组织，门洞按门头、门槛和门侧组织，另选可验证的墙板节点。按对象编号分别裁切三角网格与实体截线。开口核查宿主、填充、洞口及 GUID。层厚与几何冲突时禁止套用，缺层表标为 UNKNOWN。检查铺设方向、局部轴、起始偏移和两侧边界。仅在开口墙材为多层且外缘可对上时给出独立分层剖面。内部分界按声明层次推导，以宿主实际截面裁切。严禁把推导层线当作源模型已绘线。平面 DXF 仅核对二维连接。收口、防水、锚固、结构机电协调和项目批准需独立依据。
5. 仅在 status.json 为 NATIVE_REVIEW 时检查 DWG、回读 DXF、打印 PDF、checks.json、coverage.json 和 secondary.json。确认每页图层、线型、尺寸、表格、可见边、填充和孔槽均与输入相符。必要时另用 compare152.py 做同版逐视图打印对照。任何变化均先复核。退出 2 代表可供复核，退出 1 或 HOLD 需处理失败，不得签发。

## English

Use the commands above from cad-draw-2d with the [1.5.2 environment](detailed152.md) and the current bridge. Preserve inputs, confirm revision and units, and choose the regional card. All plane coordinates use mm. US plots use inches and cubic inches. Omitting --dll generates DXF drafts only. Exit 2 means review required, 1 means held.

- Test each coaxial cylinder size through the whole part. PASS concerns only the smallest guarded probe. FROM + and FROM - describe the available side. RESTRICTED indicates material inside the axial zone. CAPTIVE indicates obstruction on both sides. Primary radial guard is min(0.001 mm, 0.0005 D). Repeat earlier CHECK groups with min(0.01 mm, 0.005 D) and circumferential samples. Check secondary.json before interpreting a clear path. No tooling, fits or tolerances are authorized.
- Confirm common material using subtraction and internal points on both originals. If global subtraction suffers cancellation, verify the opposite operand in two nested local windows with unchanged acceptance limits. Preserve the original difference. The plotted section shows the largest region and the volume includes all regions. Repetition cannot prove intent.
- Verify representative opening heads, sills, thresholds, jambs and wall to slab details against separate solid and mesh cuts by ID. Confirm opening links, GUIDs, stack thickness, direction, offset and outer limits. Internal layer lines are derived within verified wall masks on a separate sheet. Plan DXFs lack vertical evidence. Retain project holds for sealing, fastening, finishes and coordination.
- Inspect status, register, secondary evidence, coverage and individual native checks. Never issue automatically. Use same-revision print comparison in addition to the source geometry checks.
