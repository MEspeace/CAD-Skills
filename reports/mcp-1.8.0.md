# CAD Skills 1.8.0 本地 MCP 服务与出图流程

本次把界面限制在单个已配置的工程。客户端能够查询任务、图纸及复核证据，修复必须另开已授权的会话。独立盲审、绘图与修复互斥。文中的图纸用于工程复核，不能作为投产授权。

## 上游阅读记录

仅静态阅读本地固定快照，未执行这两个项目中的代码，没有复制它们的实现和别名库。下列链接固定到所读提交。两个快照都附 MIT 许可证。

| 项目 | 查到的做法和约束 | 在本项目中的取舍 |
| --- | --- | --- |
| [U-C4N 的检索变换](https://github.com/U-C4N/Autocad-MCP/blob/1a8c3415a83bfdbfd491211fb30ffc43b16c291e/discovery/transform.py) | 在 FastMCP 的 BM25 排序上叠加领域别名，默认常驻批处理、图纸信息和图元列表。检索、描述和代理调用共用授权范围。 | 只常驻三个发现入口。会话建立时先按权限过滤，再索引。使用本地小词表、中文单字与双字、英文词和逆文档频率加权，精确名与完整别名优先。没有沿用上游的私有检索接口。 |
| [U-C4N 的卡片序列化](https://github.com/U-C4N/Autocad-MCP/blob/1a8c3415a83bfdbfd491211fb30ffc43b16c291e/discovery/serialize.py) 与 [别名](https://github.com/U-C4N/Autocad-MCP/blob/1a8c3415a83bfdbfd491211fb30ffc43b16c291e/discovery/aliases.py) | 先给简略说明和必填项，可再索要完整参数。熟悉 CAD 的人可用命令词找工具。 | 用中文或英文搜操作，例如“剖视”“尺寸”“漏线”。执行只接受规范工具名，检索词始终作为数据。别名、盲审策略不会混进 MCP 工具定义。 |
| [daobataotie 的 CAD 控制器](https://github.com/daobataotie/CAD-MCP/blob/daf7502951175e01aba9126a702400186ba2d4f9/src/cad_controller.py) | 串行执行 COM 调用，按句柄细查对象。实体列表默认最多 50 项，total 为模型空间总数，按类型筛选后也沿用该总数。CAD 未运行时可能返回空列表。 | 图元选择依赖图纸版本与句柄，查询摘要不能当作完整覆盖证据。工具检索显式区分命中数、返回数和是否截断。没有开放任意 CAD 命令，也没有增加并发 COM 入口。 |
| [daobataotie 的服务层](https://github.com/daobataotie/CAD-MCP/blob/daf7502951175e01aba9126a702400186ba2d4f9/src/server.py) | 工具注解提示读写风险，截图可返回标准图片内容。 | 用只读和破坏性提示说明风险，在服务端执行权限检查。图片以单独的 PNG 内容块返回，避免把 base64 当作文字上下文。 |

## 对规划和实际出图的影响

1. **确定任务与图纸身份。** 延续 [startup171.py](../cad/cad-draw-2d/scripts/startup171.py) 的启动约束。图幅、比例、单位、投影、文字与模板属于出图前的选择。检索结果不会覆盖它们。当前 [sheet180.py](../cad/cad-draw-2d/scripts/sheet180.py) 的试验路径只处理 A3 复核页，按任务冻结零件名、版次、七种机械配置之一、STEP 来源与剖切路径。尚未支持的模板不得冒充已出图。
2. **从三维确定表达。** 先读取模型并选好视图和偏移剖切路线，结合几何范围和可用纸面确定比例。检查模型摘要与冻结参数后才调用已有出图程序。若接下来只需要查剖切、单位或比例，按需取得对应工具的参数和证据。图形生成继续由本地确定性程序完成，避免 AI 依次发送成百上千条容易漏画的线段命令。
3. **生成后观察。** 从图模生成草图并写出原生图，保存重开后以 DWG 回读、PDF、测量记录和模型为依据。图面拥挤时局部检查可读性，缺边及尺寸一致性仍需计算核对。窗口裁剪、缩略图或命中前几条的检索都不能用来证明图形完整。
4. **隔离与复核。** [prepare180.py](../cad/cad-draw-2d/scripts/prepare180.py) 把回读证据和任务映射到通用工程 Token，检查打包解包一致性。盲审会话先独立观察。需要修复时另开权限进程，候选修复留在受控工程历史中，再次检查后才决定保留或回滚。未覆盖、证据冲突或自动判断不充分时保留 HOLD。无明确设计依据时不填公差、材料、工艺及签批。

## 启动和调用

从本仓库根目录运行，解释器需具备所选后端操作的依赖。适配器只用 Python 标准库。启动者指定可信工程目录，客户端无法通过工具参数更换这个目录。

```powershell
python -B cad/cad-draw-2d/scripts/mcp180.py --workspace "$workspace"
python -B cad/cad-draw-2d/scripts/mcp180.py --workspace "$workspace" --blind
python -B cad/cad-draw-2d/scripts/mcp180.py --workspace "$workspace" --eager
python -B cad/cad-draw-2d/scripts/mcp180.py --workspace "$workspace" --allow-repair
python -B cad/cad-draw-2d/scripts/mcp180.py --workspace "$drawingWorkspace" --drafting
python -B cad/cad-draw-2d/scripts/mcp180.py --workspace "$drawingWorkspace" --drafting --allow-draw
```

仅 stdio，每行 UTF-8 JSON-RPC 2.0。参照 MCP 官方的 [生命周期](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle)、[传输](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) 与 [工具](https://modelcontextprotocol.io/specification/2025-11-25/server/tools) 实现同步子集。支持 2025-11-25、2025-06-18、2025-03-26。客户端完成 initialize 与 notifications/initialized 后调用 tools/list、tools/call，可 ping。按版本输出 JSON 文本与结构化内容，旧版只发文本及可选图片。未实现 HTTP、资源订阅、后台任务和执行中的取消。客户端应等待当前请求完成，特别是修复阶段，不要并发重复写入。

- `search_tools(query, limit=5)` 最多返回 32 项。用 `*` 查看目录摘要。查看 total、returned、truncated，截断时改用更精确的检索词或在新进程中加 `--eager`。后者直接暴露当前权限下全部专用工具，取消三个发现入口。
- `describe_tool(name)` 获取目标完整参数和风险注解。`call_tool(name, arguments)` 先核对入口再核对目标参数。枚举、必填、类型、取值范围、数组和额外字段都在执行前检查。工具定义使用当前后端需要的 JSON Schema 子集，未知关键字在建立目录时拒绝。
- `--drafting` 选择隔离的绘图后端，只允许访问其专用的规划与出图操作。仅 `--drafting --allow-draw` 可启用绘图写入。两种绘图模式均拒绝与审图的 `--blind`、`CAD180_BLIND=1` 或 `--allow-repair` 同开。客户端无法通过工具调用改变启动权限。
- 所有写入操作默认不可用。没有明确只读声明或同时声明破坏性的操作也按写入处理。`--allow-repair` 将代理标为可能写入，写入控制仍由后端执行。`--blind` 或 `CAD180_BLIND=1` 在导入后端前生效，从工具索引中移除受限项目，并拒绝同时允许修复。盲审只约束本进程的工具和后端输出。若 AI 还有其他文件、命令或网络工具，调用者要另外限制，避免形成旁路。
- 输入上限为每行 1 MiB，常规字符串不超过 4096 字符。重复 JSON 键、无效 UTF-8、非有限数、命令及路径参数均受限。只接受已注册操作。图纸中的文字和工具返回的图面数据始终作为待核事实处理。处理异常返回 `isError=true`，隐藏本地异常细节。业务层返回的 `status=HOLD` 可伴随 `isError=false`，调用成功不表示图纸通过。
- 按需加载的对象是客户端看到的工具定义。服务进程启动会构建完整的授权目录与索引，未衡量 Python 模块导入耗时或内存降幅。

## 实测与成本口径

### 真实审图会话

用官方 MCP Python SDK 1.30.0 以子进程启动本地脚本，连接审图工程 `77BA42F8`。该工程为 US-M、英寸、第三角的 A3 复核页。对照所用原生计数为 17 个三维实体、100 个面、198 条模型边。以下是客户端读回测试，未启动新的 AutoCAD 实例，没有改动原生文件。

| 验证项 | 实际观察 |
| --- | --- |
| 证据与绘图规划 | 取回任务、图幅分区、模型与拓扑摘要、尺寸实测、文字、剖切与填充信息。ET 返回 12 行，批次标识与图纸当前版本一致。 |
| 逐页读取 | 原生 CENSUS 共 244 个图元。按 50 个一页读取，依次返回 50、50、50、50、44，顺序与索引逐项相同，句柄集合与原生 CENSUS 一致。末项 FF 单独取回，筛选其所在图层再走一遍分页。游标等于总数返回空页，大于总数报错。 |
| 视图与纸面窗口 | SDK 取回 SECTION 与标题栏区域两张独立 PNG，Pillow 解码并检查灰度范围，确认收到非空图。此项验证传输及裁剪，不能单独证明画法或可读性达标。 |
| 搜索 | “漏线”“尺寸”“标题栏”“剖视图”“启动配置”“局部截图”分别首选 review_scope、dim_observe、text_search、cut_schedule、plan_contract、view_crop。属于定向回归，没有推算开放语料召回率。 |
| 隔离 | 一般会话可以查询程序结论，盲审无法描述该工具。盲审全量模式仍能读取最后一个图元，无法调用写入工具。测试前后的当前快照未变。 |

### 绘图模式的只读实测

通过 SDK 连接两个已绑定目录。该项覆盖本地配套工程的规划、原生回读和旧图差异。生成操作由另外的已授权流程完成，本测试没有调用 `draw_pair` 或修复工具。

| 阶段 | 调用与核对结果 |
| --- | --- |
| 配置 | `legacy/CN` 下 `plan_startup` 返回 CN-M 与 Arial、SimHei。`plan_style` 读取样式依据。`plan_sheet` 按角色取得定位底板 A3、1:1 和双销定位总成 A1、2:1，图名和图幅与原任务相符。 |
| 尺寸和明细 | `plan_chain` 的四条跨距与任务一致，END 为参考尺寸。`plan_parts` 返回三行明细，五个实体。 |
| 历史图纸 | `legacy/old` 的 `draft_inventory` 返回每英寸 25.4 毫米，当前 244 个图元。与基线相比 242 项未变，移除或编辑 1 项，增加或编辑 2 项。差异包括 TEXT 和 V02 的 LWPOLYLINE。UNKNOWN 4、CHECK 1 均保留。 |
| 保存重开 | `draft_progress` 显示零件图 98→99 个图元，总装图 173→174。各增加一个 ACAD_TABLE。两图各有 UNKNOWN 1、CHECK 1，不能据此判定为漏线或自动放行。`draft_status` 回读四份 ET 摘要，当前状态 REVIEW、approved=false。 |
| 打印结果 | `draft_print` 对两页各取全图和四个象限，共 10 张 PNG。每页五张内容互异，灰度范围均为 0–255，A3 为 1450×1025 像素，A1 为 1450×1024 像素。 |

### 目录占用

以相同授权的专用工具目录为基线，tiktoken 0.14.0 的 o200k_base 编码器度量 UTF-8 紧凑 JSON。初始目录仅计算 `tools/list` 的 result 对象。示例后续取证包括 `search_tools(query="漏线",limit=1)` 和 `describe_tool(name="review_scope")`，绘图模式的后续取证改用“标题栏”和 plan_sheet。仅检索和读取定义，未调用具体工具。

| 会话 | 专用工具数 | 完整目录 | 三入口目录 | 初始降幅 | 目录加两次结果的文本 | 目录加两次完整结果 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 只读 | 20 | 1568 | 267 | 83.0% | 441 | 665 |
| 可修复 | 22 | 1744 | 267 | 84.7% | 441 | 665 |
| 独立盲审 | 16 | 1306 | 267 | 79.6% | 441 | 665 |
| 绘图只读 | 11 | 848 | 267 | 68.5% | 403 | 587 |
| 允许出图 | 13 | 1042 | 267 | 74.4% | 403 | 587 |

完整结果包含 text 与 structuredContent 两份内容。客户端可能只向模型展示其中一种。以上数值不含 MCP 消息外壳、请求、初始化指令、图片、模型输出、缓存和调用轮次成本。它们只能衡量描述与检索载荷，不能用来换算 Claude 的账单。连续检索许多工具时，动态检索开销可能超过一次性完整目录。

### 测试与复现

本轮共 32 项测试，覆盖合成后端、错误输入、权限、盲审、绘图隔离和真实 SDK 读回。22 个审图工具的 88 条中英文校准查询分两组各 44 条，每组初测有 34 条首选符合预期、41 条在前五项中。加入领域别名后，88 条校准查询均命中首选。该数据可用于回归，无法代表陌生问法的召回率。检索排名不等于写入授权。

复现时使用带有测试依赖的解释器，工作目录在 `MechanicalStudio` 根。环境变量 PYTHONPATH 需覆盖当前项目的 `cad/cad-draw-2d/scripts`、同级 `EngineeringTokens` 与 `TokenReview/src`。确保 `CAD180_BLIND` 未设定，专用的盲审测试会在子进程中设置隔离标记。

```powershell
$env:MCP180_LIVE = (Resolve-Path 'runs/1.8.0/work/77BA42F8').Path
$env:MCP180_DRAFT = (Resolve-Path 'runs/1.8.0/legacy').Path
python -B -m unittest discover -s tests -p test_mcp180.py
```

该测试使用既有本地测试工程，不随源码分发。未提供 MCP180_LIVE 或 MCP180_DRAFT 时跳过对应只读集成测试，缺少 MCP SDK 时也会跳过官方客户端测试。下列代码复算审图目录载荷，需确保能导入 tiktoken 与脚本目录。复算绘图目录时将后端改为 drafting180，去掉 blind 循环项，把“漏线”和 review_scope 分别改为“标题栏”和 plan_sheet。

```python
from pathlib import Path
from mcp180 import Server, encode
import engine180, tiktoken
codec=tiktoken.get_encoding("o200k_base")
def size(value):
    return len(codec.encode_ordinary(encode(value)))
for mode in ({}, {"allow_repair":True}, {"blind":True}):
    def start(eager):
        s=Server(Path.cwd(), engine180.catalog(), engine180.dispatch, eager=eager, **mode)
        s.version="2025-11-25"
        return s
    lazy, eager=start(False), start(True)
    calls=[lazy.invoke("search_tools",{"query":"漏线","limit":1}),
           lazy.invoke("describe_tool",{"name":"review_scope"})]
    direct=size({"tools":eager.catalogue.public()})
    initial=size({"tools":lazy.catalogue.public()})
    visible=initial+sum(len(codec.encode_ordinary(c["content"][0]["text"])) for c in calls)
    results=initial+sum(map(size,calls))
    print(mode,len(eager.visible),direct,initial,round(100*(1-initial/direct),1),visible,results)
```
