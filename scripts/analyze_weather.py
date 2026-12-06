"""Summarize integrated shark and weather records. Run from repository root."""
import argparse
from pathlib import Path
import pandas as pd
import numpy as np

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--regional', default='results/region_month_frequency.csv')
    parser.add_argument('--individual', default='results/shark_attacks_integrated.csv')
    parser.add_argument('--output', default='results/analysis')
    args = parser.parse_args()
    out = Path(args.output); out.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(args.regional)
    a = pd.read_csv(args.individual)
    d = raw.loc[raw.year.between(1945, 2024)].copy()
    d['country'] = d.country.replace({'Usa':'United States'})
    a['Country'] = a.Country.replace({'Usa':'United States'})
    assert not d.duplicated(['country','region','year','month']).any()
    assert d.attack_count.notna().all() and (d.attack_count >= 0).all()
    def save(table, name):
        table.to_csv(out / (name + '.csv'))
        print('\n'+name+'\n',table.to_string())
    country = d.groupby('country')[['attack_count','unprovoked_count','fatal_count']].sum()
    country['fatal_percentage'] = 100*country.fatal_count/country.attack_count.replace(0,np.nan)
    save(country,'country_summary')
    save(d.groupby(['year','country']).attack_count.sum().unstack(fill_value=0),'annual_counts')
    save(d.groupby(['month','country']).attack_count.sum().unstack(fill_value=0).reindex(range(1,13),fill_value=0),'monthly_counts')
    correlations=[]
    for country,g in d.groupby('country'):
        for col in ['mean_temp_c','mean_temp_anomaly_c','max_storm_wind_kt']:
            v=g[g.storm_count.gt(0)] if col=='max_storm_wind_kt' else g
            v=v.dropna(subset=[col,'attack_count'])
            r=v[col].corr(v.attack_count) if len(v)>=30 and v[col].nunique()>1 and v.attack_count.nunique()>1 else np.nan
            correlations.append({'country':country,'variable':col,'observations':len(v),'incidents':v.attack_count.sum(),'correlation':r})
    save(pd.DataFrame(correlations).set_index(['country','variable']),'correlations')
    t=d.dropna(subset=['mean_temp_c']).copy(); t['temperature_bin']=np.floor(t.mean_temp_c/5)*5
    save(t.groupby(['country','temperature_bin']).attack_count.agg(observations='size',incidents='sum',average='mean'),'temperature_ranges')
    s=d.dropna(subset=['storm_count']).copy(); s['storm_activity']=np.where(s.storm_count.gt(0),'Storm recorded','No storm recorded')
    storm=s.groupby(['country','storm_activity']).agg(region_months=('attack_count','size'),incidents=('attack_count','sum'),fatal_incidents=('fatal_count','sum'),average=('attack_count','mean'))
    storm['fatal_percentage']=100*storm.fatal_incidents/storm.incidents.replace(0,np.nan)
    save(storm,'storm_summary')
    individual=a[a.Year.between(1945,2024)&a.Type.isin(['Provoked','Unprovoked'])].copy()
    individual['outcome']=individual['Fatal Y/N'].astype(str).str.strip().str.upper().map({'Y':'Fatal','YES':'Fatal','N':'Nonfatal','NO':'Nonfatal'})
    m=individual.dropna(subset=['Month Temp (C)','outcome'])
    save(m.groupby(['Country','outcome'])['Month Temp (C)'].agg(['count','mean','median']),'individual_temperature_severity')
    coverage=pd.Series({'All individual records':len(a),'Coordinates available':a[['Geo Latitude','Geo Longitude']].notna().all(axis=1).sum(),'Temperature matched':a['Month Temp (C)'].notna().sum(),'Storm proximity checked':a['Storm Count'].notna().sum(),'Nearby storm identified':a['Storm Count'].gt(0).sum()},name='records')
    save(coverage,'integration_coverage')
    save(d.isna().sum().rename('missing'),'regional_missing_values')
    print('\nRegional rows:',len(d),'Incidents:',d.attack_count.sum(),'Full input incidents:',raw.attack_count.sum())

if __name__=='__main__': main()
