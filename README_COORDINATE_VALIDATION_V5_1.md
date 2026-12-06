# V5.1 — Invalid Coordinate Bug Fix

**Reported case:** entering `(latitude 0, longitude 0)` on the Air Quality page returned data.

**Explanation:** (0,0) is a real point in the Atlantic Ocean. A general atmospheric API may provide modelled data there. For this Government-of-India-focused project, it is not an acceptable operating location.

**Fix:** All Government environmental/prediction API routes reject locations outside the rough Indian geographic operating rectangle: latitude 6–37.5°N and longitude 68–97.5°E. The manual Air Quality and Forecast controls, the Forecast map picker, and any saved previous browser location apply the same guard. No environmental API call or ML inference is made for `(0,0)`. The rectangle is *not* an exact India country polygon and can include sea or neighbouring-country points; the existing 50 km historical-site rule further restricts ML predictions.

**Test:** `(0,0)` should be rejected with the Indian geographic-window error. `(17.385,78.4867)` should be a valid coordinate pair, though provider network access is required to display modelled pollutant values. Other locations can be rejected under the separate ML 50 km limit.
