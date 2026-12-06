# Final Anomaly Interpretation — Historical PM2.5 Test Set

**Source:** `flagged_observations_recalibrated.csv` (recalibrated anomaly flags, not the older `anomaly_episodes.csv` files).  
**Evaluation period represented:** 2025-06-01 to 2025-11-26.  
**Generated from the uploaded analysis; no external pollution incident verification performed.**

## Results

- **407** flagged hourly observations across **385** distinct episodes at **23** historical locations.
- **366** episodes last one flagged hour, **16** last two, and **3** last three.
- Direction relative to model forecast: **142** spike episodes and **243** drop episodes.
- **133** episodes have at least one internal supporting signal; **252** have none under the existing heuristic. These signals are *not* external confirmation.
- Episode-level labels (reconciled): **93** potential increases, **39** potential decreases, **252** unexplained discrepancies, **1** episode with conflicting within-episode labels.
- The existing `possible_data_issue` test flagged **0** of these observations. This does **not** rule out sensor faults, source-data limitations, or modelling errors.

## Scientific interpretation for submission

The trained PM2.5 forecasting model was compared with observed future values in the chronological test period. Large or statistically unusual forecast residuals were flagged as **candidate anomalies**. Nearby pollutant conditions, weather-related signals, and simultaneous multi-site anomalies were used as *supporting indications* where available. The flags do not independently establish the occurrence or cause of a real-world pollution incident.

The 93 candidate increase episodes and 39 candidate decrease episodes have preliminary supporting signals according to the project's existing heuristic. The 252 unexplained episodes and the one mixed-evidence episode should be reviewed rather than interpreted as verified events. Most episodes involve only one flagged hour, limiting the evidence for a sustained event.

Possible alternative explanations include abrupt local environmental changes, unobserved external drivers, sensor or reporting limitations, and forecasting model error. **No original station operator validation, independent field measurements, or external official incident reports were checked here.** Consequently, the strongest scientifically defensible conclusion is that the system identifies **potential events requiring human review**, not confirmed pollution incidents.

## Important file consistency warning

The original `anomaly_episodes.csv` and `anomaly_episodes(1).csv` are older/different detection runs. In the uploaded material they contain 141 and 416 episodes respectively. They must **not** be combined with the recalibrated 407-observation, 385-episode series in one final metric or plot.

## Follow-up validation recommended

1. Match suspicious episodes to station maintenance/status logs and verified neighbouring stations.
2. Check raw PM2.5, PM10 and weather observation completeness, averaging, units and timestamps.
3. Review model error around flagged times and verify that any supporting measurement is truly independent.
4. Use calibrated labels for evidence status rather than declaring a real pollution increase/decrease.

*All source timestamps are preserved as recorded; the project should verify timezone conventions before cross-provider event matching.*
