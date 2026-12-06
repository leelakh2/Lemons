"""Create figures from analyze_weather.py output tables."""
import argparse
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import calendar

def main():
    p=argparse.ArgumentParser(); p.add_argument('--input',default='results/analysis'); p.add_argument('--output',default='results/visualizations'); args=p.parse_args()
    src=Path(args.input); out=Path(args.output); out.mkdir(parents=True,exist_ok=True)
    def read(name): return pd.read_csv(src/(name+'.csv'),index_col=0)
    def finish(ax,name,title,x,y):
        ax.set(title=title,xlabel=x,ylabel=y); ax.grid(axis='y',alpha=.2); ax.figure.tight_layout(); ax.figure.savefig(out/(name+'.png'),dpi=220,bbox_inches='tight'); plt.close(ax.figure)
    c=read('country_summary')
    ax=c.attack_count.plot.bar(rot=0,figsize=(8,5)); ax.bar_label(ax.containers[0]); finish(ax,'country_counts','Recorded shark incidents, 1945–2024','Country','Incidents')
    yearly=read('annual_counts'); decade=yearly.groupby(yearly.index//10*10).sum(); ax=decade.plot(marker='o',figsize=(9,5)); finish(ax,'decade_counts','Recorded incidents by decade (edge decades incomplete)','Decade','Incidents')
    monthly=read('monthly_counts'); monthly.index=[calendar.month_abbr[i] for i in monthly.index]; ax=monthly.plot.bar(rot=0,figsize=(10,5)); finish(ax,'monthly_counts','Recorded incidents by calendar month','Month','Incidents')
    r=pd.read_csv(src/'correlations.csv'); temp=r[r.variable!='max_storm_wind_kt'].pivot(index='country',columns='variable',values='correlation').rename(columns={'mean_temp_c':'Mean temperature','mean_temp_anomaly_c':'Temperature anomaly'}); ax=temp.plot.bar(rot=0,figsize=(9,5)); ax.set_ylim(-.1,.1); ax.axhline(0,color='black',linewidth=.8); finish(ax,'temperature_correlations','Temperature and incident frequency','Country','Pearson correlation')
    t=pd.read_csv(src/'temperature_ranges.csv'); fig,ax=plt.subplots(figsize=(9,5));
    for country,g in t[t.observations>=30].groupby('country'): ax.plot(g.temperature_bin,g.average,marker='o',label=country)
    ax.legend(); finish(ax,'temperature_ranges','Mean incidents by 5°C temperature interval','Lower interval bound (°C)','Incidents per region-month')
    s=pd.read_csv(src/'storm_summary.csv'); sizes=s.pivot(index='country',columns='storm_activity',values='region_months'); eligible=sizes.dropna().index[sizes.dropna().min(axis=1)>=30]; storm=s.pivot(index='country',columns='storm_activity',values='average').loc[eligible];
    if not storm.empty:
        ax=storm.plot.bar(rot=0,figsize=(9,5)); finish(ax,'storm_activity','Incident frequency by recorded storm activity','Country','Incidents per region-month')
    w=r[r.variable=='max_storm_wind_kt'].dropna(subset=['correlation']);
    if not w.empty:
        ax=w.set_index('country').correlation.plot.bar(rot=0,figsize=(8,5)); ax.axhline(0,color='black',linewidth=.8); ax.set_ylim(-.1,.1); finish(ax,'storm_intensity','Storm wind speed and incident frequency','Country','Pearson correlation')
    ax=c.fatal_percentage.plot.bar(rot=0,figsize=(8,5)); ax.bar_label(ax.containers[0],fmt='%.1f%%'); finish(ax,'fatality_percentage','Share of all recorded incidents classified as fatal','Country','Percentage')
    ax=read('integration_coverage').records.plot.barh(figsize=(10,5)); ax.bar_label(ax.containers[0]); ax.invert_yaxis(); finish(ax,'integration_coverage','Individual incident integration coverage (all years)','Records','')
    print('Saved',len(list(out.glob('*.png'))),'figures to',out)

if __name__=='__main__': main()
