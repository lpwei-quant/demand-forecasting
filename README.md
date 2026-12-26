# 共享单车逐小时预测

**整体 MAE 降了 8.1%，早高峰却比“上周同小时”多错 3.67 次/小时。** 每天零点预测未来 24 小时的全系统租车次数。2012 年第四季度，Ridge 在 2,101 个可评估小时上将平均绝对误差从 69.47 降至 63.84 次/小时。按每小时误差降幅看，晚高峰改善最大。

[PDF 报告](report/分时需求预测报告.pdf) · [文字报告](results/report.md) · [离线网页](results/report.html) · [预测约定](ANALYSIS_PLAN.md) · [特征字典](DATA_DICTIONARY.md)

## 哪些时段需要优先检查

下表沿用原报告的高峰时段，进一步把早晚分开。每行按该时段所有可评估小时等权计算，误差单位均为次/小时。负差值代表模型误差较低。

| 时段（小时起点） | 小时数 | 上周同小时 MAE | Ridge MAE | 模型减基线 |
| --- | ---: | ---: | ---: | ---: |
| 早高峰 07、08、09 时 | 261 | 103.49 | 107.16 | +3.67 |
| 晚高峰 17、18、19 时 | 267 | 128.81 | 109.23 | −19.58 |
| 其余小时 | 1,573 | 53.76 | 48.95 | −4.81 |

将早高峰的少报量和多报量分别加总，再各除以 261。相较上周同小时基线，Ridge 的平均多报量从 64.62 降至 60.60，但平均少报量从 38.87 增至 46.56，抵消了这部分改进。若使用者更关注低估风险，下一轮应单独验证早高峰少报量。

![首周逐小时预测与测试期各小时平均绝对误差](results/forecast.png)

## 是否靠某一周拉低了误差

逐一剔除测试期内连续 7 个自然日，分别重算其余小时的 MAE 差。**86 个窗口下，模型比基线少错 3.45 至 7.23 次/小时**，其中剔除 11 月 28 日至 12 月 4 日后优势最小。窗口保留缺失日期的位置，剩余小时等权。窗口相互重叠，这个范围只描述结果对单周的敏感程度。

上述早晚高峰拆分和逐周剔除分析均为事后诊断，仅使用[已保存的逐小时预测](results/test_predictions.csv)，没有据此更换模型、调整参数或组合预测。运行[诊断脚本](diagnostics.py)仅需 Python 标准库，无需下载原始数据。

```sh
python diagnostics.py
python -m unittest -v test_diagnostics
```

## 验证设计与结果边界

- **信息截止时间**。每天 00:00 只用日历和前一天 23:00 及更早的观测值，禁用目标小时实际天气和构成目标的两项计数。先补齐小时索引，再生成 24 和 168 小时滞后。165 个缺失小时保留未知值。测试期 2,168 个有观测小时中，2,101 个具备完整特征，覆盖率 96.91%。[特征与训练代码](build.py) · [样本覆盖](results/coverage.csv)
- **模型选择**。训练截至 2012 年 6 月，7 至 9 月验证，10 至 12 月测试。只在 Ridge（验证 MAE 60.80）和固定参数的梯度提升（68.38）之间选模。上周同小时基线的验证 MAE 更低（56.00），按原约定只做对照。合并训练与验证数据重拟合后冻结参数，逐日更新滞后值，负预测截到零。[验证结果](results/validation.csv)
- **时间稳定性**。10 月模型 MAE 63.94，仍高于基线 63.13。按有可评估小时的 91 天计算日均 MAE 配对差，均值为 −5.99 次/小时。以连续 7 个有效日为块，移动块 bootstrap 2,000 次得到近似 95% 区间 [−12.62, −1.73]。这里每天等权，与上表每小时等权及连续自然日删窗的口径不同。[分月结果](results/error_slices.csv) · [完整指标](results/summary.json)
- **适用范围**。真实租车次数还受可用车辆限制。此处只评估离线预测误差，无法推出单站缺车数量、实际调度节约或其他城市的效果。

## 复现

原建模环境为 Python 3.12。在项目目录中运行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python download.py
.\.venv\Scripts\python build.py
.\.venv\Scripts\python diagnostics.py
.\.venv\Scripts\python -m unittest -v
.\.venv\Scripts\python render_report.py
```

下载只需首次联网。原始数据不会覆盖，SHA-256 不符会报错。其余过程离线。代码不保存 pickle 模型，复现时重新拟合。

[原有 5 项测试](test_forecast.py)检查未来目标扰动、时钟滞后重算、测试误差、禁用列及样本覆盖、块 bootstrap 已知例子。[新增 4 项测试](test_diagnostics.py)检查误差分解、时段边界、缺失整日处理，以及按逐行过滤独立复核全部 86 个窗口。

## 来源

Hadi Fanaee-T (2013), Bike Sharing, UCI Machine Learning Repository，[DOI: 10.24432/C5W894](https://doi.org/10.24432/C5W894)，CC BY 4.0。

[官方页面](https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset)与压缩包保留于下载说明和 data/source.json。原 CSV 17,379 行，与官方压缩包 README 一致（网页元数据的 17,389 不作为计算口径）。

PDF 保留原建模结果。build.py 重建结果和 Markdown，render_report.py 重建离线 HTML。GitHub 文件页可预览 PDF 与 Markdown，HTML 需下载后打开。

<sub>使用 AI 编程工具辅助开发，验证方案、结果核验与结论由本人负责。</sub>
