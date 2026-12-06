/* Pure directory helpers shared by map UI and offline tests.
   Station coordinates come from MySQL government archive; never treated as live measured air pollution. */
(function(root, factory) {
  const api = factory();
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  if (root) root.StationDirectory = api;
})(typeof window !== 'undefined' ? window : null, function() {
  const normal = value => String(value ?? '').trim().toLocaleLowerCase('en');
  const key = station => `${normal(station.city)}|${normal(station.state)}`;
  const valid = s => Boolean(s.has_coordinates) && Number.isFinite(Number(s.latitude))
    && Number.isFinite(Number(s.longitude)) && Number(s.latitude) >= -90
    && Number(s.latitude) <= 90 && Number(s.longitude) >= -180 && Number(s.longitude) <= 180;
  function cities(stations) {
    const groups = new Map();
    for (const s of stations) {
      if (!valid(s)) continue;
      const id = key(s);
      if (!groups.has(id)) groups.set(id, { key: id, city: String(s.city || ''), state: String(s.state || ''), count: 0 });
      groups.get(id).count++;
    }
    return [...groups.values()].sort((a,b) =>
      a.city.localeCompare(b.city, 'en-IN') || a.state.localeCompare(b.state, 'en-IN'));
  }
  function preferredCity(stations, place) {
    const exact = stations.find(s => place.station_id && Number(s.id) === Number(place.station_id));
    if (exact && valid(exact)) return key(exact);
    const city = normal(place.city || String(place.label || '').split(',')[0]);
    if (!city) return '';
    const found = stations.find(s => valid(s) && normal(s.city) === city);
    return found ? key(found) : '';
  }
  function filter(stations, opts = {}) {
    const cityKey = normal(opts.cityKey);
    const pollutant = String(opts.pollutant || '');
    const term = normal(opts.term);
    return stations.filter(s => valid(s)
      && (!cityKey || key(s) === cityKey)
      && (!pollutant || Object.prototype.hasOwnProperty.call(s.pollutants || {}, pollutant))
      && (!term || [s.name, s.city, s.state].some(v => normal(v).includes(term)))
    );
  }
  function asLocation(station) {
    if (!valid(station)) throw new Error('Station has no valid saved coordinates.');
    return {
      label: `${station.name} — ${station.city}, ${station.state} (archived station)`,
      latitude: Number(station.latitude), longitude: Number(station.longitude),
      city: String(station.city || ''), state: String(station.state || ''),
      type: 'archived_station', station_id: Number(station.id),
    };
  }
  return { cities, preferredCity, filter, asLocation, valid };
});
