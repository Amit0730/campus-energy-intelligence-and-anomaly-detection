# Campus Energy Operations

Open http://localhost:8540 after running `..\.venv\Scripts\python.exe server.py` from this directory on Windows. The application uses FastAPI, Uvicorn, Pandas, scikit-learn and XGBoost. See the linked references and actual model scores in Research & evidence.

The earlier Streamlit dashboard provided monitoring and historic estimates, but its evaluation, deployment and model descriptions differed across versions. This local console uses the separately evaluated day-ahead artifacts from project commit 1d53af4. Its forecast and incident demonstration use a synthetic five-building campus. The independent external result measures one BDG2 education-building meter and covers forecasting only.

The incident desk ranks deviations, displays evidence, persists review status and notes in SQLite per browser and exports the saved case. The rate is a user-entered scenario. The meter page trains a separate XGBoost model on an uploaded CSV and compares it with yesterday on a chronological holdout before forecasting the next 24 hours. Timestamps are normalized to UTC and the server binds only to loopback. Uploads are processed in memory.

A campus pilot would require authorized interval-meter exports, verified floor areas, a local tariff, verified maintenance events and a review of alert thresholds. The current console makes recommendations for inspection. It has no building-control connection.

