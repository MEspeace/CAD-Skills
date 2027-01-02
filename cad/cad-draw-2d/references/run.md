# 本地执行

标注文字、箭头或引线在 AutoCAD 中变化时，见[标注文字与引线排错](dimtext.md)。

在技能目录使用 Python 3.10 或更高版本，实际验证为 3.12。项目预检和标准索引只需标准库。DXF 需要 ezdxf，验证版本 1.4.5。用户要求安装时可在独立虚拟环境用 `python -m pip install ezdxf==1.4.5 "Pillow>=11,<14"`。已有合适依赖可直接运行。离线机器提前从可信来源准备对应系统和 Python 版本的依赖包。脚本不会联网安装。

```text
python scripts/project.py assets/part.json
python scripts/cad.py assets/part.json --out run-01
python scripts/preview.py run-01/drawing.dxf run-01/preview.svg
python scripts/cad.py assets/part.json --verify run-01/drawing.dxf
```

用其他相对目录举一反三。--out 只接受新目录。--dwg 需要安装带 Core Console 的 AutoCAD，可指定 --acad 或 AUTOCAD_CORE。只在可信项目副本上运行，中文和空格路径已实测，临时目录使用不含分号的本地盘路径。转换器使用独立的 /isolate 配置，不附着当前窗口，不执行输入提供的脚本。未安装时交付 DXF 并说明 DWG 未生成。

```text
python scripts/cad.py assets/plan.json --out run-02 --dwg
python scripts/cad.py assets/plan.json --verify run-02/drawing.dwg
python scripts/preview.py run-02/readback.dxf run-02/preview.svg
```

输出包含任务副本、DXF、可选 DWG 与回读 DXF、audit.json。0 代表已实施的检查通过，1 代表输入或运行失败，2 代表有项目待核项，3 代表文件差异。--verify 单独比对程序写入 CAD2D 标识的同源图元，仅报告文件层检查，不审核陌生 DWG 或设计正确性。运行中断时可能保留部分文件，检查报告未生成时不能据此交付成功。

回读覆盖主图元 ID、单位置换、图层属性、支持的几何字段、标注覆盖、主要显示参数和指定数值。样条复核拟合点及阶次，不检查所有节点权重或任意曲线间的几何等价性。模型空间使用二维坐标和单一主比例。CN-M 另支持多边形内孔、简化评审图框、字高与线型检查，见 [使用规则](cn-input.md)。批准模板、打印字体、正式图签、装配明细、视口、文字碰撞与生产公差另行落实。SVG 用于目视核对，按范围适配页面。它不证明纸面实尺或原生打印字体可用。
