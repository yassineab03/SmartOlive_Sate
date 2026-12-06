"""Controlled fixtures only; no simulated measurements enter scientific datasets."""
from pathlib import Path
import tempfile
import numpy as np
import pandas as pd
from prepare_improved_satellite import ROOT,build

def main():
    calendar=pd.date_range('2020-01-01','2021-12-01',freq='MS')
    rows=[]
    for unit in ['seen','reserved']:
        for time in calendar:
            ok=time!=pd.Timestamp('2021-02-01')
            rows.append(dict(parcel_id=unit,region='fixture',month=time.strftime('%Y-%m'),
                acquisition_date=(time+pd.Timedelta(days=9)).isoformat()+'Z',accepted=ok,
                ndvi=.4 if ok else np.nan,savi=.3 if ok else np.nan,red=.1 if ok else np.nan,nir=.3 if ok else np.nan))
    frame=pd.DataFrame(rows)
    groups=pd.DataFrame(dict(parcel_id=['seen','reserved'],zone=['fixture']*2,
        spatial_group=['g1','g2'],reserved=[False,True]))
    with tempfile.TemporaryDirectory(dir=ROOT/'tmp',prefix='causal_test_') as t:
        folder=Path(t)
        m=build(frame,groups,folder/'good','2020-12-01','2021-06-01','2021-12-01','fixture')
        assert m['counts']==dict(train=6,validation=1,test=4,independent=4)
        meta=pd.read_csv(folder/'good/samples.csv')
        val=meta[meta.split.eq('validation')].iloc[0]
        assert val.target_time.startswith('2021-01') and val.input_end.startswith('2020-12')
        # Equal/future acquisition timestamps must cause explicit rejection.
        bad=frame.copy();bad.loc[(bad.parcel_id=='seen')&bad.month.eq('2020-06'),'acquisition_date']='2022-01-01T00:00:00Z'
        try:build(bad,groups,folder/'bad','2020-12-01','2021-06-01','2021-12-01','fixture')
        except ValueError as e:assert 'Input observation' in str(e)
        else:raise AssertionError('Future observation was accepted')
    print('OK: causal cross-boundary context; no future acquisition; missing months never interpolated; reserved units isolated.')

if __name__=='__main__':main()
