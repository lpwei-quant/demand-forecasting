"""Daily-origin, hourly demand forecasts using only information known by midnight."""
from pathlib import Path
import hashlib
import importlib.metadata
import json
import sys
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import Ridge
from sklearn.ensemble import HistGradientBoostingRegressor
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parent
CAT=['hour','weekday','month','workingday','holiday']
NUM=['trend_days','lag24','lag168','yesterday_mean','previous7_mean','previous28_mean']
FEATURES=CAT+NUM

def features(raw):
    """Index by actual clock time; never shift rows of an incomplete time series."""
    frame=raw.copy()
    frame.index=pd.to_datetime(frame.dteday)+pd.to_timedelta(frame.hr,unit='h')
    if not frame.index.is_unique:
        raise ValueError('Duplicate hourly timestamps')
    frame=frame.sort_index().reindex(pd.date_range(frame.index.min(),frame.index.max(),freq='h'))
    frame['hour']=frame.index.hour
    frame['weekday']=frame.index.dayofweek
    frame['month']=frame.index.month
    frame['trend_days']=(frame.index.normalize()-pd.Timestamp('2011-01-01')).days
    frame['lag24']=frame.cnt.shift(24)
    frame['lag168']=frame.cnt.shift(168)
    daily=frame.cnt.resample('D').mean()  # average of observed hours; unknown != zero
    for name,days in [('yesterday_mean',1),('previous7_mean',7),('previous28_mean',28)]:
        prior=daily.rolling(days,min_periods=days).mean().shift(1)
        frame[name]=frame.index.normalize().map(prior)
    return frame

def metrics(y,p):
    y,p=np.asarray(y,float),np.asarray(p,float)
    if not np.isfinite(y).all() or not np.isfinite(p).all() or y.sum() <= 0:
        raise ValueError('Nonfinite predictions/targets or invalid denominator')
    return dict(n=len(y),mae=float(np.mean(abs(y-p))),rmse=float(np.sqrt(np.mean((y-p)**2))),
                wape=float(np.sum(abs(y-p))/np.sum(y)))

def model(name):
    if name=='ridge':
        prep=ColumnTransformer([('cat',OneHotEncoder(handle_unknown='ignore',sparse_output=False),CAT),
                               ('num',StandardScaler(),NUM)])
        return make_pipeline(prep,Ridge(alpha=10))
    if name=='hist_gradient_boosting':
        return HistGradientBoostingRegressor(max_iter=200,max_leaf_nodes=15,learning_rate=.08,
            l2_regularization=1,early_stopping=False,random_state=42,categorical_features=CAT)
    raise ValueError(name)

def block_interval(daily,seed=42,reps=2000,block=7):
    """Moving-block bootstrap of paired daily MAE differences."""
    x=np.asarray(daily,float)
    if len(x)<block:
        raise ValueError('Too few days')
    rng=np.random.default_rng(seed)
    means=[]
    for _ in range(reps):
        starts=rng.integers(0,len(x)-block+1,size=int(np.ceil(len(x)/block)))
        sample=np.concatenate([x[s:s+block] for s in starts])[:len(x)]
        means.append(sample.mean())
    return dict(daily_mean_difference=float(x.mean()),lower=float(np.quantile(means,.025)),
                upper=float(np.quantile(means,.975)),block_days=block,replicates=reps)

def main():
    out=ROOT/'results';out.mkdir(exist_ok=True)
    source=json.loads((ROOT/'data/source.json').read_text(encoding='utf-8'))
    raw_path=ROOT/'data/raw/hour.csv'
    if hashlib.sha256(raw_path.read_bytes()).hexdigest()!=source['files']['hour.csv']:
        raise ValueError('Source hash mismatch')
    raw=pd.read_csv(raw_path)
    if len(raw)!=17379 or raw.isna().any().any() or not (raw.casual+raw.registered==raw.cnt).all():
        raise ValueError('Unexpected source size, missing cells or count identity')
    if (raw.cnt<0).any() or not raw.hr.between(0,23).all():
        raise ValueError('Invalid counts or hours')
    frame=features(raw)
    clean=frame.dropna(subset=FEATURES+['cnt']).copy()
    train=clean.loc[clean.index<'2012-07-01']
    valid=clean.loc[(clean.index>='2012-07-01')&(clean.index<'2012-10-01')]
    test=clean.loc[clean.index>='2012-10-01']
    assert train.index.max()<valid.index.min()<test.index.min()
    comparisons=[]
    for name in ['ridge','hist_gradient_boosting']:
        estimator=model(name).fit(train[FEATURES],train.cnt)
        p=np.maximum(0,estimator.predict(valid[FEATURES]))
        comparisons.append(dict(model=name,**metrics(valid.cnt,p)))
    baseline_valid=metrics(valid.cnt,valid.lag168)
    pd.DataFrame(comparisons+[dict(model='last_week_same_hour',**baseline_valid)]).to_csv(out/'validation.csv',index=False)
    winner=min(comparisons,key=lambda r:r['mae'])['model']
    estimator=model(winner).fit(pd.concat([train,valid])[FEATURES],pd.concat([train,valid]).cnt)
    pred=np.maximum(0,estimator.predict(test[FEATURES]))
    final=metrics(test.cnt,pred);base=metrics(test.cnt,test.lag168)
    predictions=pd.DataFrame(dict(actual=test.cnt,prediction=pred,baseline=test.lag168),index=test.index)
    predictions.index.name='timestamp'
    predictions['forecast_origin']=predictions.index.normalize()
    predictions.to_csv(out/'test_predictions.csv')
    errors=predictions.assign(model_abs=lambda d:abs(d.actual-d.prediction),baseline_abs=lambda d:abs(d.actual-d.baseline))
    daily=errors[['model_abs','baseline_abs']].resample('D').mean().dropna()
    interval=block_interval(daily.model_abs-daily.baseline_abs)
    slices=[]
    for month,part in predictions.groupby(predictions.index.strftime('%Y-%m')):
        slices.append(dict(segment=month,**metrics(part.actual,part.prediction),baseline_mae=metrics(part.actual,part.baseline)['mae']))
    for name,mask in [('rush_hours',predictions.index.hour.isin([7,8,9,17,18,19])),('other_hours',~predictions.index.hour.isin([7,8,9,17,18,19]))]:
        part=predictions.loc[mask]
        slices.append(dict(segment=name,**metrics(part.actual,part.prediction),baseline_mae=metrics(part.actual,part.baseline)['mae']))
    pd.DataFrame(slices).to_csv(out/'error_slices.csv',index=False)
    coverage=[]
    for label,start,end in [('train','2011-01-01','2012-07-01'),('validation','2012-07-01','2012-10-01'),('test','2012-10-01','2013-01-01')]:
        a=frame.loc[(frame.index>=start)&(frame.index<end)]
        b=clean.loc[(clean.index>=start)&(clean.index<end)]
        coverage.append(dict(split=label,grid_hours=len(a),observed_hours=int(a.cnt.notna().sum()),
            eligible_hours=len(b),fraction_observed=float(len(b)/a.cnt.notna().sum())))
    pd.DataFrame(coverage).to_csv(out/'coverage.csv',index=False)
    result=dict(source_rows=len(raw),grid_hours=len(frame),missing_hours=int(frame.cnt.isna().sum()),
        source_sha256=source['files']['hour.csv'],features=FEATURES,selected_model=winner,
        validation=comparisons,test=final,baseline=base,relative_mae_reduction=1-final['mae']/base['mae'],
        paired_daily_mae_block_interval=interval,coverage=coverage,seed=42,
        python=sys.version.split()[0],versions={p:importlib.metadata.version(p) for p in ['numpy','pandas','scipy','scikit-learn','matplotlib']})
    (out/'summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False})
    fig,axes=plt.subplots(2,1,figsize=(11,7),layout='constrained')
    part=predictions.loc['2012-10-01':'2012-10-07']
    axes[0].plot(part.index,part.actual,label='Observed',color='#183d52',lw=1.4)
    axes[0].plot(part.index,part.prediction,label='Forecast',color='#db7442',lw=1.2)
    axes[0].set_title('First test week: forecasts issued at midnight each day')
    axes[0].set_ylabel('Rentals / hour');axes[0].legend()
    hour=errors.groupby(errors.index.hour)[['model_abs','baseline_abs']].mean()
    axes[1].plot(hour.index,hour.model_abs,label=winner,color='#126b83')
    axes[1].plot(hour.index,hour.baseline_abs,label='Last week same hour',color='#999')
    axes[1].set(xlabel='Hour of day',ylabel='MAE (rentals)',title='Test-period error by hour')
    axes[1].legend();fig.savefig(out/'forecast.png',dpi=160);plt.close(fig)
    table='\n'.join(f"| {c['model']} | {c['mae']:.2f} | {c['wape']:.2%} |" for c in comparisons+[dict(model='last_week_same_hour',**baseline_valid)])
    report=f'''# 分时需求预测：严格时间验证

公开历史数据的 AI 辅助学习项目；没有运营上线或真实节约成本。

## 业务问题与可用信息

每天 00:00 预测当天 24 小时全系统租车次数。输入为日历和昨天及更早的观测量；模型不使用当天实际天气、casual 或 registered。后两者之和就是目标 cnt，加入会直接泄漏答案。

原始 CSV 共 {len(raw):,} 小时，完整时间格 {len(frame):,} 小时，其中 {result['missing_hours']} 小时缺失。缺失不等于零。本项目只在完整特征共同样本评价；最终测试覆盖 {coverage[2]['eligible_hours']:,}/{coverage[2]['observed_hours']:,} 个有观测小时（{coverage[2]['fraction_observed']:.2%}）。早期特征预热和缺失滞后导致的排除见 coverage.csv。UCI 网页总行数与压缩包 README 存在差异，本项目以下载 CSV 和 README 的 17,379 为准。

## 按时间选择模型

训练截止 2012-06-30；验证为 7—9 月；最终测试为 10—12 月。只按验证 MAE 选定 {winner}，重拟合训练+验证后冻结参数。

| 验证模型 | MAE（次/小时） | WAPE |
| --- | ---: | ---: |
{table}

## 最终测试

| 方法 | MAE | RMSE | WAPE |
| --- | ---: | ---: | ---: |
| 上周同小时 | {base['mae']:.2f} | {base['rmse']:.2f} | {base['wape']:.2%} |
| 所选模型 | {final['mae']:.2f} | {final['rmse']:.2f} | {final['wape']:.2%} |

相对基线 MAE 变化：降低 {result['relative_mae_reduction']:.2%}。这是离线误差变化，不是实际成本节约。按日配对 MAE 差（模型减基线）为 {interval['daily_mean_difference']:.2f}，7 天移动块 bootstrap 95% 区间 [{interval['lower']:.2f}, {interval['upper']:.2f}]；负值表示模型误差较低。该区间统计量对每一天等权，与上表每小时等权略有差异。

![预测与误差诊断](forecast.png)

## 解释与局限

测试期允许每天读取此前已发生的销量，不能把这里的成绩说成三个月一次性长程预测。昨日/前几天平均量基于有观测小时，未知小时可能造成偏差；完整特征评估也可能低估缺失时段难度。没有天气预报快照，无法测试恶劣天气预警的价值。租车次数受供给限制，不是潜在需求，更没有单站库存和调度成本。

月度及高峰误差保留在 error_slices.csv，不回头用测试切片选模型。块 bootstrap 是有限历史序列的近似，无法证明未来稳定收益。没有部署、漂移监控或城市外验证。

## 补充解读

验证期基线 MAE {baseline_valid['mae']:.2f}，Ridge 为 {next(c['mae'] for c in comparisons if c['model']=='ridge'):.2f}；候选模型的选择范围是两种机器学习方法，并未把基线作为可选模型。应同时阅读验证期与测试期比较；测试期 MAE 降低 {result['relative_mae_reduction']:.2%} 不证明模型稳定优于基线，也不构成上线建议。
'''
    (out/'report.md').write_text(report,encoding='utf-8')
    print(json.dumps({k:result[k] for k in ['selected_model','test','baseline','relative_mae_reduction','coverage']},ensure_ascii=False,indent=2))

if __name__ == '__main__':
    main()
