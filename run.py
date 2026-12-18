"""Rebuild taxi-trip-duration-analysis."""
import hashlib
import sqlite3
from pathlib import Path
from urllib.request import urlopen

import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error

SOURCES = {
    'taxis': ('mwaskom/seaborn-data/master/taxis.csv',
              '08d6d71784dbaa2651fee37fc03389754194c05d72d2d19cbc2c799dea6ac09d'),
}


def read(name):
    url, digest = SOURCES[name]
    path = Path(name + '.csv')
    if not path.exists():
        raw = urlopen('https://raw.githubusercontent.com/' + url, timeout=45).read()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError('Upstream data changed. Review before refreshing.')
        path.write_bytes(raw)
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError('Unexpected snapshot for ' + name)
    return pd.read_csv(path)


def prepare(name):
    d = read('taxis')
    d['time'] = pd.to_datetime(d.pickup)
    d['end'] = pd.to_datetime(d.dropoff)
    d['minutes'] = (d.end - d.time).dt.total_seconds() / 60
    d = d.query('minutes > 0 and minutes <= 180 and distance > 0 and fare > 0').copy()
    d['yellow'] = d.color.eq('yellow').astype(int)
    d['actual'] = d.minutes
    d['band'] = d.distance.clip(upper=20).round()
    features = ['hour', 'weekday', 'yellow', 'distance']
    groups = ['band', 'yellow']
    cutoff = '2019-03-25'
    d['hour'] = d.time.dt.hour
    d['weekday'] = d.time.dt.weekday
    d = d.sort_values('time')
    train = d[d.get('end', d.time) < cutoff].copy()
    test = d[d.time >= cutoff].copy()
    return train, test, features, groups


def evaluate(name):
    train, test, features, groups = prepare(name)
    baseline = train.groupby(groups).actual.median().rename('baseline')
    test = test.join(baseline, on=groups)
    test['baseline'] = test.baseline.fillna(train.actual.median())
    model = RandomForestRegressor(n_estimators=80, min_samples_leaf=6,
                                  random_state=41, n_jobs=2)
    model.fit(train[features], train.actual)
    test['model'] = model.predict(test[features])
    errors = {k: mean_absolute_error(test.actual, test[k]) for k in ['baseline', 'model']}
    winner = 'model'  # Fixed candidate. The holdout is for evaluation only.
    test['expected'] = test[winner]
    test['gap'] = test.actual - test.expected
    test['segment'] = test.hour // 6 * 6
    with sqlite3.connect(':memory:') as db:
        test.to_sql('predictions', db, index=False)
        summary = pd.read_sql(Path('audit.sql').read_text(), db)
    folder = Path(name)
    summary.to_csv(folder / 'audit.csv', index=False)
    cols = ['time', 'hour', 'actual', 'baseline', 'model', 'gap']
    cols += ['pickup_zone', 'dropoff_zone', 'distance']
    priority = test.gap
    queue = test.assign(priority=priority).nlargest(12, 'priority')[cols].round(2)
    queue['decision'] = 'pending'
    queue['reviewer'] = ''
    queue['reason'] = ''
    queue.to_csv(folder / 'review.csv', index=False)
    return dict(project=name, train=len(train), holdout=len(test), **errors, selected=winner)


if __name__ == '__main__':
    scores = pd.DataFrame(map(evaluate, ['dispatch'])).round(3)
    scores.to_csv('scores.csv', index=False)
    print(scores.to_string(index=False))
