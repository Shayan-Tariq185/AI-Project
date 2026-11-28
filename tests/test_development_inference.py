import numpy as np
import pandas as pd
import pytest
from sklearn.ensemble import RandomForestClassifier

from f1_dashboard.development_inference import predict, validate_custom_order
import m3
from f1_dashboard import development_inference


def test_custom_order_preserves_explicit_unclassified_rows():
    rows = validate_custom_order(
        "driver_number,driver_name,qualifying_position\n"
        "1,Driver One,1\n4,Driver Four,2\n16,Driver Sixteen,3\n27,Driver Twenty Seven,\n"
    )
    assert rows.qualifying_position.tolist() == [1, 2, 3, 0]
    assert rows.unclassified.tolist() == [0, 0, 0, 1]


@pytest.mark.parametrize("csv, message", [
    ("driver_number,driver_name,qualifying_position\n1,A,1\n1,B,2\n4,C,3\n", "unique"),
    ("driver_number,driver_name,qualifying_position\n1,A,1\n4,B,1\n16,C,3\n", "unique positive"),
    ("driver_number,driver_name,qualifying_position\n1,A,1\n4,B,2\n16,C,\n", "At least three"),
    ("driver_number,driver_name,qualifying_position\n1,A,1\n4,B,bad\n16,C,3\n", "positive integers or explicitly blank"),
    ("driver_number,driver_name,qualifying_position\n1,A,1\n4,B,2\n16,C,99\n", "unique positive"),
    ("driver_number,name,qualifying_position\n1,A,1\n4,B,2\n16,C,3\n", "header"),
])
def test_invalid_custom_order_is_rejected(csv, message):
    with pytest.raises(ValueError, match=message):
        validate_custom_order(csv)


def test_predictions_are_from_sklearn_model_and_return_three_picks():
    training = pd.DataFrame({"qualifying_position": [1, 2, 3, 4, 5, 6],
                             "unclassified": [0, 0, 0, 0, 0, 0]})
    labels = [1, 1, 1, 0, 0, 0]
    model = RandomForestClassifier(n_estimators=20, max_depth=3, random_state=42, n_jobs=1).fit(training, labels)
    drivers = pd.DataFrame({"driver_number": [1, 4, 16, 55],
                            "driver_name": ["A", "B", "C", "D"],
                            "qualifying_position": [2, 1, 3, 4],
                            "unclassified": [0, 0, 0, 0]})
    results = predict(model, drivers)
    assert len(results.loc[results.is_podium_pick]) == 3
    assert np.isfinite(results.podium_probability).all()
    assert results.predicted_rank.tolist() == [1, 2, 3, 4]
    with pytest.raises(ValueError, match="Post-race/grid fields"):
        predict(model, drivers.assign(is_podium_actual=[1, 0, 0, 0]))


def test_experimental_artifact_namespace_is_separate_from_production():
    assert development_inference.ARTIFACT_DIR != m3.ARTIFACTS
    assert development_inference.ARTIFACT_DIR not in m3.ARTIFACTS.parents
    assert m3.ARTIFACTS not in development_inference.ARTIFACT_DIR.parents
