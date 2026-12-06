# Live demonstration script — ONE stakeholder: Government

**Government decision-support scenario:** An environmental authority chooses a priority urban area or monitoring station, examines modelled pollutant conditions and possible source patterns, reviews archival context, investigates a historical anomaly and records a follow-up note.

1. **Opening (30 seconds):** “This platform is designed for government environmental monitoring and pollution-control departments. It is a decision-support prototype, not an official real-time sensor or regulatory alert system.”
2. **Government Overview:** Choose **Hyderabad** from the **14 project-selected priority urban areas**. Emphasize this is an explicit curated list, **not** population-density modelling. Show current modelled pollutant cards and MySQL archive counts.
3. **Government Overview — source indicators:** Show seven pollutant values, their time and modelled origin, the hourly change graph and exploratory *possible-source* indicators. Explain that CO+NO₂ may be consistent with traffic/combustion, SO₂ with industrial fuel use, coarse PM with road/construction dust, ozone only when sunlight context is available, and PM2.5 with low wind with weak dispersion. **None establishes a cause.**
4. **Monitoring Station Map (V4):** Select Hyderabad from the city filter and show the 14 archived station locations. Click Somajiguda, view its exact archived coordinates and raw snapshot values, then choose **Forecast PM2.5 here** to execute the local XGBoost model for modelled inputs near that station. Repeat with another Hyderabad site and optionally Delhi/Mumbai to prove nationwide station selection. Station-specific inputs are NOT station-measured values, and distinct locations do not guarantee different predictions.
5. **Archived Station Records:** Select a station and show saved source timestamps, raw values, filtering, export. Note that imported government values lack verified units/averaging periods.
6. **Area Comparison:** Demonstrate comparison for selected stations/pollutants without treating missing unit information as verified concentrations.
7. **PM2.5 AI Forecast:** Run the project's trained XGBoost one-hour forecast at a supported historical-location area; point out the fixed 32-feature contract, estimated inputs, 50 km coverage rule and experimental accuracy caveat. XGBoost predicts PM2.5 **only**.
8. **Anomaly Investigations:** Show historical candidate flags, the episode list and a selected episode; explain why they require official follow-up and are not confirmed incidents.
9. **Model Evaluation & SHAP:** Show saved comparison results (RF/XGBoost/persistence/seasonal), SHAP importance and K-Means outputs from offline research. A model association is not an emissions diagnosis.
10. **Government Investigation Notes:** Create a test note on a station, refresh to read it, edit it, then delete it. Verify CRUD happens only in user-created `research_notes`, not the government source archive.
11. **Conclusion:** “We combined a government station archive, modelled pollutant data, careful source-screening rules, our trained next-hour PM2.5 forecast and MySQL investigation records. Production deployment would require official hourly measured data, operational validation and secure user accounts.”

## Historical model metrics (118,288 common test rows)

| Model | MAE | RMSE | R² |
|---|---:|---:|---:|
| Random Forest | 1.78230 | 3.92041 | 0.97853 |
| XGBoost | 1.88757 | 3.89232 | 0.97884 |
| Persistence baseline | 2.34440 | 4.49141 | 0.97182 |
| Seasonal naive | 8.55752 | 13.76576 | 0.73532 |

These metrics are from historical holdout testing, **not** accuracy of the current experimental forecast using modelled environment data.

## Demonstration fallback

If internet/API fails, the local MySQL archive, station records, CRUD and saved anomaly/SHAP/clustering evidence can still be demonstrated. Do not represent offline research outputs as newly fetched live measurements.
