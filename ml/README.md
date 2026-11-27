# Machine-learning integration

## Runtime

The isolated environment was created at the project root in `.venv` with
CPython 3.12.2. Direct runtime dependencies are pinned in `requirements.txt`;
the complete resolved environment used for verification is in
`requirements-lock.txt`.

Verified versions: NumPy 2.2.6, SciPy 1.16.3, Librosa 0.10.2.post1,
SoundFile 0.14.0, scikit-learn 1.8.0, Joblib 1.5.3, and pandas 2.2.3.
No compatibility aliases or runtime monkey patches were used.

## Feature input contract

`feature_extractor.py` returns the 58 numeric columns in the exact order
recorded by the training CSV and saved estimators. It decodes audio to mono at
22,050 Hz, uses reflection padding for the affected Librosa calculations, and
aggregates each descriptor using its mean and population variance. Always use
the named feature mapping or an already ordered 58-element sequence accepted
by `GenrePredictionService`; the service rejects missing/extra keys, wrong
lengths, and non-finite values.

On the clean Librosa 0.10.2.post1 environment, all 1,000 GTZAN WAV paths were
attempted. 999 extracted successfully; `jazz.00054.wav` failed to decode, as
in Phase 2B. The 58-column order matches exactly. Per-feature validation
metrics are in `feature_validation_results_librosa_0_10_2.csv`.
Relative-error values omit reference values at or below
`max(1e-12, 1% × median(abs(reference)))`; absolute-error metrics include all
compared values.

The mean of each feature's MAE normalized by its reference mean absolute
value is 0.019087%. Most errors are very small, but tempo is a material
exception: MAE 0.303 BPM, RMSE 4.230 BPM, maximum absolute error 83.163 BPM.
The next largest raw MAE is `rolloff_var` at 0.243 (RMSE 2.560, maximum
36.949). These discrepancies are not hidden or treated as exact compatibility.
Phase 2B's full comparison with Librosa 0.8.1 had tempo differences at only
floating-point epsilon, so the remaining tempo outliers indicate a change in
Librosa's beat/tempo calculation across versions. The installed runtime is
kept on a current Python/NumPy-compatible Librosa release and uses explicit
reflection padding; it does not use aliases or monkey patches.

For the first WAV in each of the ten genres, the fresh feature vectors
produced the same predicted genre as the corresponding CSV feature vector for
all four models. This confirms inference wiring on those samples, not full
dataset label agreement or model accuracy. The full-set feature discrepancy,
especially tempo, means a feature vector can still produce a different model
prediction on affected tracks.

## Saved model behavior

`models/` contains copies of the four existing Joblib artifacts. KNN, SVM,
and Logistic Regression are saved pipelines with their fitted
`StandardScaler`; Decision Tree has no scaler. The service passes the ordered
DataFrame directly to each artifact, so saved preprocessing is applied by the
pipeline where applicable and no external scaler is added.

KNN, Decision Tree, and Logistic Regression expose `predict_proba`. Those
values are model-produced probabilities and have not been asserted to be
calibrated confidence. The saved SVM has `probability=False`, so its response
contains its predicted genre and no probabilities or substitute confidence
score.
