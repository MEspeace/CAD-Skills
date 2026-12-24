# CN-M 字段和执行边界

[English](cn-input.en.md) · [CN-M](profiles/CN-M.md) · [返回索引](index.md)

`project.profile` 为 `CN-M` 才启用。两个技能使用相同的预检器。脚本不请求网络或 AI 服务。运行 `python scripts/project.py CN-M` 读核心来源索引，运行 `python scripts/project.py 文件.json` 查看当前任务中的 active_sources、layout、errors 与 review。下表解释程序会读哪些字段，不能直接将未证实的设计值填入示例。

## 基本字段

先按 [交接字段](job.md) 填写项目。所有图元坐标统一使用 unit，标明 _mm 的长度字段以毫米为单位。孔组中心、剖切路径和图框原点使用源坐标。standards 是已选标准，程序按适用场景提示需要核对的编号。缺少依据不自行新增合同约定。

可选对象 `project.cn` 包含以下字段。不要把这些字段放在根级。

| 字段 | 可用值和核对方式 |
|---|---|
| kind | study 为局部试图，part 为零件，assembly 为装配。后两者提示检查图签和版次 |
| name、drawing_number、revision | 名称、代号、版次均为字符串，缺失时提示待核。sheet_index 与 sheets 同时给正整数 |
| frame | 只有主动指定才生成评审框，示例 `{"origin":[0,0],"orientation":"landscape"}`。竖幅用 portrait。由 sheet、binding、scale 计算，预留右下角 168×40 mm 评审栏。该尺寸是程序选值。不得用它替代客户批准的标题栏 |
| positions | 仅声明多视图的基本投影相对位置，例如 `{"left":"right","top":"below"}`。projection、left_view 在 project。第三角有明确依据时可设 confirmed_projection 为 true |
| basis_date | 仅限冻结版历史复核，格式 YYYY-MM-DD。保留版本提示。新图声明已登记的废止版会阻断 |
| sections | 每项含 id、parent、kind。kind 选 full、half、local、offset、aligned、removed 或 revolved。offset/ aligned 说明 direction 和 path 点列。阶梯路径按切段、换面段交替，连接段不当作零件边。旋转剖另给 method 为 rotate 或 unfold。half 或 local 可给 separator。误填 hatch_void 或阶梯剖 show_transition 为 true 会阻断 |
| details / breaks | 每项都给 id 与 parent。局部图另给 center、radius 和 scale；断裂图分别填 full_mm 与 dimension_mm。缺全长须补证。检查声明，不从已有图纸反推 |
| fits | 每项给 nominal_mm、basis，按需提供 hole、shaft、pair 或 upper_mm、lower_mm。只查常见代号大小写格式、输入和偏差次序，不生成偏差表 |
| datums / gdt | datums 为已定义代号列表。gdt 每项给 target、kind、value_mm、basis、datums。支持 straightness、flatness、roundness、cylindricity、parallelism、perpendicularity、angularity、runout、total_runout、coaxiality、symmetry、position、line_profile、surface_profile。位置与轮廓的具体条件另核 |
| threads / gears | threads 每项给 designation，盲孔再给 blind、thread_mm、drill_mm。gears 每项给 type、module_mm、teeth、pressure_deg。spur 可给 pitch_diameter_mm 和分度圆 pitch_entity。只对直齿圆柱齿轮按 m×z 校核 |
| features | 选用 bearing、weld、spline（花键）、spring、seal、profile（轮廓公差）、isometric 触发相应依据提示，未涵盖的专业另列选版待核 |
| bom / balloons | 明细每项含字符串 item、part 与正整数 qty。balloons 是序号字符串列表。可重复指向同件，不能引用不存在的件号 |

## 图元交叉检查

给完整 job 时使用下列项目字段。单独规划没有 entities 时只核方案字段。视图、断裂、尺寸链、配合、装配与公差等对象是声明的验证数据，内置脚本不会据此自动推导几何、生成多视图、原生 GD&T 符号或整套正式装配表。

- `role_map` 为客户层名到标准用途层的映射。客户层需另在根级 layers 定义。预设 outline、fine、center、short_axis、hidden、phantom、cut、dim、text、hatch、frame。自定义层沿用标准用途的线宽线型。颜色差异待核。短线自动简化仅用于默认 center 层上的独立直线。
- `dimension_refs` 按直径标注 ID 对应源圆 ID。中心与半径均要吻合。未显式关联时，孤立或重合的圆提示复核。`leaders_mm` 按直径标注 ID 指定沿引出方向超出半径的纸面距离。
- `patterns` 每项给 ids、count、center、diameter_mm、pcd_mm、uniform。只有 uniform 为 true 才核相邻分度角。可附带 dimension 作为代表孔的直径标注，并在 dimension_refs 中关联到本组一孔。程序由 count 生成数量前缀并保留测量占位符。当前不验证首孔相位、额外未列入孔或深度，按需另设独立 checks。
- `chain` 每项给 segments 的尺寸 ID 列表与 total 尺寸 ID。仅用于同向相加的线性尺寸链。reference 可指定其中一个为参考尺寸。程序只核指定链的数值和参考属性声明。
- hatch 图元可添加 islands，为多个互不相交、完全在闭合外环内的简单多边形点列。不能用于相接、重叠或嵌套孔。pitch 是源坐标间距。`parts` 映射填充 ID 到所属件 ID，`adjacent` 按一对填充 ID 声明明确相邻的金属件。同件检查方向和间距，邻件相同方向且相同间距时报错。没有空腔位置声明时，程序无法自行判断漏画的孔。

## 处理结果

| 结果或代码 | 下一步 |
|---|---|
| BLOCKED、CN_LINE_STYLE、FRAME、CN_OFFSET_PATH | 纠正明确矛盾，保留来源。先不要生成结果文件 |
| CN_DIAMETER_LINK、CN_HOLE_…、CN_GEAR_…、CN_HATCH_… | 核图元 ID、关联范围和毫米真值；不得把预期改成实测值来消错 |
| REVIEW、CHECK_SOURCE、CN_…BASIS、CN_WITHDRAWN | 查批准版、原文、模板或特征定义。不得把 REVIEW 标为已签发 |
| PRECHECK_ONLY | 当前已声明的输入通过筛查。几何尚需绘图端验证 |
| DIFFERENCE、CN_TITLE_KEEP_OUT、CN_OUTSIDE_FRAME | 回读不符或图面越界，定位对象后修正布局，另存新版本 |
| ROUNDTRIP_OK | 仅已实施的文件检查吻合。尺寸文字避让、线型相位、符号字库、正式图签和最终打印仍需核对 |
