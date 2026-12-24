# 按工序分配尺寸 · 1.6.2

## 先核依据，再排工序

- 先按[技术要求与加工依据](requirements161.md)取得设计单、配对销及图号版次。工艺卡 route.json 要单独审核，明确工序、定位条件、处理漂移、毛坯范围、退刀余量、孔底余壁和转序规则。用独立受控登记取得卡片 SHA-256。文件内自报摘要不证明授权。缺失工序依据时保留几何复核，工序页停出。
- 脚本针对中心通孔、单侧 45° 倒角、两个底孔的矩形板。以工艺卡中允许的工序和装夹为边界，按已建立的基准和前序依赖重排。每个字段仅有一个归属工序。重复、循环、无效的装夹条件或交叠归属均应拦截。工艺卡已声明五个位置及其能力，本程序未推断任意夹具、切削顺序、刀具或切削参数。
- PROC 仅用作转序与过程控制。FINAL 是最终验收要求，必须在最后一次可能影响它的加工或处理后复验。PAIR 是配对件输入，REF 是由端点组合计算的参考量。禁止用右边距或配合间隙作为额外驱动尺寸。SET 和 CHECK 是操作条件。复测同一尺寸不创建新的尺寸所有者。

| 工序 | 定位或前置条件 | 要求 |
|---|---|---|
| 10 · S1 | 毛坯夹持 | 复核长宽厚及首面加工余量，建立 A、左边 X0、下边 Y0 |
| 20 · S2 | 翻面，以 A、X0、Y0 定位 | 外形、B 面、厚度、中心孔位置及粗加工直径 |
| 30 · S3 | 有预加工孔且材料匹配 | 仅按明确资料执行稳定化、涂层或热处理，计入直径的正负变化范围 |
| 40 · S4 | 处理后重新找正 | 复核 A、X0、Y0、长宽厚和位置。失效时停工。保证 F1 终孔、表面、入口倒角及 B 对 A 平行度 |
| 50 · S4 | 保持指定装夹 | 区分底孔直径、孔深和完整螺纹要求，核对孔位、节距、牙长、退刀与盲孔最小余壁 |
| 60 · S5 | 独立检验 | 查最终要求、配对销和材料，复算间隙及右侧封闭项。不得以图上已标或通过校核替代实物测量 |

## 数值核对

处理后直径上下限为预加工极限加同向漂移极限。最小单边余量为最小终孔减最大处理后直径，再除以二、减去最大径向转序误差。最大值取相反端点并加转序误差。须同时落入工艺卡允许区间。另核双轴最坏定位差的合成距离、最浅有效底孔、最低完整牙长与最大孔深下的最小底厚。未知工艺变化不得按零处理。

保存重开后分别核对两页原生尺寸及显示、表格单元次序、工序归属、层可见性、平行度框、断面与打印墨迹。独立读回从实际单元枚举极端组合。预加工图展示理想中间形状，最终页以 STEP 与设计协议核对。US-M 的图面尺寸及原生框用英寸，表内长度为毫米，粗糙度为微米。DE-M 使用小数逗号。图纸仅供复核。

## 本地执行

从 cad-draw-2d 目录进入。需要本机 AutoCAD 2024、已编译的 CadReview14.dll、项目 Python 依赖、Poppler。Case 为含 plate.step、pin.step、card.json、release.json 和 route.json 的目录，TrustedRouteDigest 从外部批准记录取得。输出目录必须为新路径。以下前两行只制作模拟数据，正式资料跳过。合成输入没有生产授权。

```powershell
python -B scripts/requirements161samples.py "$DesignTrial"
python -B scripts/process162samples.py "$DesignTrial" "$RouteTrial"
python -B scripts/process162run.py "$Case" --profile CN-M --approved "$TrustedRouteDigest" --out "$Out" --dll "$CadReviewDll"
python -B scripts/process162run.py "$Case" --profile CN-M --approved "$TrustedRouteDigest" --out "$Out" --verify
```

## Operation ownership and verification

Require independent design and route evidence. Schedule only authorized operations after their datums and prerequisites exist. Keep one owner per controlled characteristic. Distinguish in-process limits, final inspections, mating inputs and derived values. Requalify transferred datums after treatment and account for radial registration error when bounding one-sided bore stock. Verify native dimensions, visible table blocks, source geometry and plot output after reopening. This controlled plate fixture does not establish general manufacturability.
