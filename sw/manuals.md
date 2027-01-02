# SolidWorks 手册索引 / Field guides

先按任务选一个主题。打开对应小节，遇到新的问题再换主题。程序不会启动 SolidWorks，也不会读取模型或客户图纸。

Pick one topic. The reader opens only its guide, prints that section and leaves CAD sessions and design files alone.

```powershell
python sw/manual.py --find 孔口
python sw/manual.py section
```

源码命令从仓库根目录运行。安装后用技能目录中的 `run.cmd manual section`。省略主题列出目录，`--find` 搜索目录关键词，不把整本手册交给模型。未命中时换关键词或直接选择下面的标识。

Use `run.cmd manual --find mates` from an installed skill or invoke `python sw/manual.py` in a checkout. Search returns titles only. Select an ID to read a section.

按[设计入口](sw-designer/SKILL.md)或[自动化入口](solidworks-automation/SKILL.md)执行授权与审图要求。报告中的示例数值只用于复验。

## 建模方案 / Design

| 主题 / ID | 何时读取 | Keywords / 关键词 |
|---|---|---|
| [brief](sw-designer/references/design-manual.md#brief) | 把任务书拆成可验证的设计条件 | brief, datums, design intent, 基准, 设计意图 |
| [tree](sw-designer/references/design-manual.md#tree) | 编辑零件树，区分独立尺寸和从属尺寸 | feature tree, sketch, 特征树, 草图, 参数化, 法兰 |
| [units](sw-designer/references/design-manual.md#units) | 英寸与毫米切换，查二次换算 | inch, mm, units, 英制, 公制, 单位 |
| [gear](sw-designer/references/design-manual.md#gear) | 改齿数、模数或压力角后核齿形 | gear, tooth, helical, 齿轮, 齿根, 斜齿轮 |
| [variants](sw-designer/references/design-manual.md#variants) | 多配置、方程与批量改参 | configurations, equations, 批量, 变型 |
| [scope](sw-designer/references/design-manual.md#scope) | 判断曲面、钣金、焊件及仿真所需证据 | surface, sheet metal, weldment, simulation, FEA, 展开, 模拟 |

## 原生操作 / Native workflow

| 主题 / ID | 何时读取 | Keywords / 关键词 |
|---|---|---|
| [session](solidworks-automation/references/automation-manual.md#session) | 检查会话、模板和文件归属 | session, template, 安装, 启动, 进程 |
| [build](solidworks-automation/references/automation-manual.md#build) | 从任务书建立原生模型 | studio, plan, build, 新建, SLDPRT |
| [edit](solidworks-automation/references/automation-manual.md#edit) | 改参、保存、重开和回退 | rebuild, rollback, 驱动, 重建, 改尺寸 |
| [step](solidworks-automation/references/automation-manual.md#step) | 从 STEP 提取候选特征树 | tree, reconstruction, 反建, 恢复, 特征树 |
| [refine](solidworks-automation/references/automation-manual.md#refine) | 校准候选、补约束或恢复销套配合 | refine, constraints, 假设, 配合, 全约束 |
| [export](solidworks-automation/references/automation-manual.md#export) | 导出、搬移、检查工程图引用 | SLDDRW, move, references, 迁移, 断链 |
| [handoff](solidworks-automation/references/automation-manual.md#handoff) | 工程 Token 交接与分项验收 | ET, report, 复审, HOLD, PARTIAL |

## 接口排错 / COM and Interop

| 主题 / ID | 何时读取 | Keywords / 关键词 |
|---|---|---|
| [interop](solidworks-automation/references/com-dualinterface-quirks.md#interop) | 区分属性、方法、返回码和空对象 | COM, API, Interop, dispatch, 接口, 类型 |
| [sketch](solidworks-automation/references/com-dualinterface-quirks.md#sketch) | 自动定义返回成功，重开仍欠约束 | COM, sketch, underdefined, 草图, 智能尺寸, 水平, 垂直 |
| [extrude](solidworks-automation/references/com-dualinterface-quirks.md#extrude) | 排查拉伸起点、切除方向与圆弧 | COM, extrusion, profile, arc, 深度, 偏移, 基准面 |
| [stale](solidworks-automation/references/com-dualinterface-quirks.md#stale) | 保存后缓存的面或文档断开 | COM, RPC_E_DISCONNECTED, 0x80010108, 引用失效, 缓存 |
| [body-pattern](solidworks-automation/references/com-dualinterface-quirks.md#body-pattern) | 实体圆周阵列后数量或体积偏小 | COM, pattern, bodies, bearing, 圆周阵列, 滚子, 多实体 |
| [selection](solidworks-automation/references/com-dualinterface-quirks.md#selection) | 选择集、轻化零件与装配上下文 | COM, selection, component, 选面, 配合, 零件插入 |

## 装配调试 / Assembly

| 主题 / ID | 何时读取 | Keywords / 关键词 |
|---|---|---|
| [placement](solidworks-automation/references/assembly-debugging-lessons.md#placement) | 把局部坐标换到总装坐标 | assembly, transform, pose, 装配, 位姿, 坐标系 |
| [mates](solidworks-automation/references/assembly-debugging-lessons.md#mates) | 核对底板、销与隔套自由度 | assembly, mates, sleeve, 自由度, 装配配合, 同心 |
| [bulk-mates](solidworks-automation/references/assembly-debugging-lessons.md#bulk-mates) | 批量加配合后零件翻转或移位 | assembly, mates, align, 批量配合, 移位, 对齐, 轴承 |
| [gear-mates](solidworks-automation/references/assembly-debugging-lessons.md#gear-mates) | 齿轮配合反转或速比颠倒 | assembly, gear mate, ratio, 齿轮配合, 传动比, 转向 |
| [function](solidworks-automation/references/assembly-debugging-lessons.md#function) | 干涉为零时检查油路和连带尺寸 | assembly, oil, key, interference, 油路, 键, 圆锥销, 干涉 |
| [instances](solidworks-automation/references/assembly-debugging-lessons.md#instances) | 配合成功但同规格零件错位 | swap, occurrence, instance, assembly, 配合, 工位, 错位, 实例 |
| [warnings](solidworks-automation/references/assembly-debugging-lessons.md#warnings) | 首次重开出现警告或丢失引用 | assembly, warning, rebuild, 32, 装配重建, 断链 |
| [hatch](solidworks-automation/references/assembly-debugging-lessons.md#hatch) | 装配剖面逐件核对与剖面线变向 | hatch, assembly section, 装配剖视, 剖面线 |

## 从图到模型 / Drawing to 3D

| 主题 / ID | 何时读取 | Keywords / 关键词 |
|---|---|---|
| [views](solidworks-automation/references/drawing-to-3d-lessons.md#views) | 从陌生图纸识别视图、比例和投影 | DWG, DXF, PDF, 视图, 反建, 二维转三维 |
| [holes](solidworks-automation/references/drawing-to-3d-lessons.md#holes) | 从孔组与深度证据恢复切除 | holes, bore, counterbore, 盲孔, 沉孔, 通孔 |
| [section](solidworks-automation/references/drawing-to-3d-lessons.md#section) | 剖视中区分材料和孔口后方可见边 | section, rear edge, 漏线, 全剖, 阶梯剖 |
| [detail](solidworks-automation/references/drawing-to-3d-lessons.md#detail) | 局部放大、局部剖视和引线避让 | detail, broken-out, 遮挡, 碰撞, 局部图 |
| [readback](solidworks-automation/references/drawing-to-3d-lessons.md#readback) | 图纸与模型冲突，或改值后文字仍旧 | annotation, plot, stale text, 公差, 打印, 直径 |

## 材料与模具 / Forming and tooling

| 主题 / ID | 何时读取 | Keywords / 关键词 |
|---|---|---|
| [process](solidworks-automation/references/materials-forming-mold-lessons.md#process) | 区分材料要求、几何和工艺输入 | process, material, 模具, 材料, 工艺, 毛坯 |
| [stamping](solidworks-automation/references/materials-forming-mold-lessons.md#stamping) | 检查冲孔、落料、弯曲和刃口依据 | 模具, punch, blanking, 冲压, 展开, 间隙 |
| [casting](solidworks-automation/references/materials-forming-mold-lessons.md#casting) | 区分收缩率口径和型腔尺寸 | 模具, casting, shrinkage, 压铸, 收缩, 缩水 |
| [mold](solidworks-automation/references/materials-forming-mold-lessons.md#mold) | 核模具装配、分型与运动证据 | mold, tooling, 顶出, 模架, 开模 |
