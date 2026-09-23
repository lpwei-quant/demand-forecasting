# 分时需求预测与时间验证

用 UCI 公开历史租车数据，模拟每天 00:00 预测当天各小时租车次数。展示时钟对齐、预测时点、缺失语义、时间验证和基线比较。

**公开数据学习作品，AI 辅助实现；没有部署、车辆调度或真实成本收益。**

- [PDF 报告：直接预览](report/分时需求预测报告.pdf)
- [在线文字报告](results/report.md) / [离线单文件网页](results/report.html)
- [建模前约定](ANALYSIS_PLAN.md)
- [数据与特征字典](DATA_DICTIONARY.md)

## 复现

Python 3.12，在项目目录中运行：

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python download.py
.\.venv\Scripts\python build.py
.\.venv\Scripts\python -m unittest -v
.\.venv\Scripts\python render_report.py
```

下载只需首次联网；原始数据不会覆盖，SHA-256 不符会报错。其余过程离线。代码不保存 pickle 模型，复现时重新拟合。

## 设计

训练截至 2012-06-30，7—9 月验证，10—12 月测试。比较 Ridge 与固定参数的梯度提升，只按验证 MAE 选模型；最终与上周同小时基线比较。负预测统一截到零。

只用日历和预测起点前已观测的数据；不使用目标小时真实天气。先补齐时间索引再取滞后，缺失目标保持未知。共同完整特征样本的覆盖率单独报告。

5 项验证包括未来目标扰动不改变当天特征、标准库时钟映射重算全部滞后、独立重算测试误差、禁用泄漏列与样本覆盖，以及块 bootstrap 的已知例子。

## 来源

Hadi Fanaee-T (2013), Bike Sharing, UCI Machine Learning Repository，[DOI: 10.24432/C5W894](https://doi.org/10.24432/C5W894)，CC BY 4.0。

[官方页面](https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset)与压缩包保留于下载说明和 data/source.json。原 CSV 17,379 行，官方压缩包 README 同样如此；网页元数据的 17,389 不作为计算口径。源数据许可允许署名再分发，但本作品仍默认忽略 raw 以缩小仓库。

结果不代表未观测时段或未来城市的效果；按日滚动预测也不是一次性预测未来三个月。

## 结果解读

验证期上周同小时基线 MAE 为 56.00，优于 Ridge 的 60.80；Ridge 是两个机器学习候选中的较优者，并未赢过验证期基线。测试期 MAE 由基线 69.47 降到 63.84（约 8.1%），仅描述该测试期，不能据此主张稳定优于基线或应当上线。

PDF 是当前已核验结果的排版快照；build.py 重建结果和 Markdown，render_report.py 重建离线 HTML。修改数据或模型后，应同步更新 PDF。GitHub 文件页可预览 PDF 与 Markdown，HTML 需下载后打开。
