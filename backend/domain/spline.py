from collections import defaultdict
from statistics import mean

from sklearn.linear_model import Ridge
from sklearn.preprocessing import SplineTransformer
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import make_pipeline


def design(rows, length):
    return [[r["position_mm"]/length,r["caption_count"]] for r in rows]


def build_model():
    transform=ColumnTransformer([("position",SplineTransformer(n_knots=5,degree=2),[0])],
                                remainder="passthrough")
    return make_pipeline(transform,Ridge(alpha=0.02))


def fit(rows, marks, length):
    cohorts=defaultdict(list)
    for row in rows:
        cohorts[row["rehearsal_code"]].append(row)
    holdout=cohorts.pop(max(cohorts))
    training=[r for group in cohorts.values() for r in group]
    model=build_model()
    model.fit(design(training,length),[r["dwell_ms"] for r in training])
    errors=[abs(y-r["dwell_ms"]) for y,r in zip(model.predict(design(holdout,length)),holdout,strict=True)]
    model.fit(design(rows,length),[r["dwell_ms"] for r in rows])
    output=[max(1000,min(90000,round(y))) for y in model.predict(design(marks,length))]
    return output,round(mean(errors),3)
