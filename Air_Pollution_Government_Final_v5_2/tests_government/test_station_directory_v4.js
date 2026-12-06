'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const d = require('../web/station_directory.js');
const records = [
 {id:1,name:'Somajiguda',city:'Hyderabad',state:'Telangana',latitude:17.417094,longitude:78.457437,has_coordinates:true,pollutants:{PM10:{n:1}}},
 {id:2,name:'Sanathnagar',city:'Hyderabad',state:'Telangana',latitude:17.4559,longitude:78.4332,has_coordinates:true,pollutants:{PM2_5:{n:1}}},
 {id:3,name:'IIT Delhi',city:'Delhi',state:'Delhi',latitude:28.546,longitude:77.193,has_coordinates:true,pollutants:{PM10:{n:1}}},
 {id:4,name:'No coordinates',city:'Hyderabad',state:'Telangana',latitude:null,longitude:null,has_coordinates:false,pollutants:{}},
 {id:5,name:'False latitude',city:'Hyderabad',state:'Telangana',latitude:92,longitude:78,has_coordinates:true,pollutants:{}},
];
const city=d.cities(records);
assert.deepEqual(city.map(x=>x.city), ['Delhi','Hyderabad']);
assert.equal(city.find(x=>x.city==='Hyderabad').count,2);
assert.equal(d.preferredCity(records,{label:'Hyderabad, Telangana, India'}),'hyderabad|telangana');
assert.equal(d.preferredCity(records,{station_id:3}),'delhi|delhi');
assert.equal(d.filter(records,{cityKey:'hyderabad|telangana'}).length,2);
assert.equal(d.filter(records,{cityKey:'hyderabad|telangana',term:'somaji'}).length,1);
assert.equal(d.filter(records,{cityKey:'hyderabad|telangana',pollutant:'PM10'}).length,1);
assert.equal(d.filter(records,{cityKey:'',term:'delhi'}).length,1);
assert.equal(d.filter(records).length,3);
assert.equal(d.asLocation(records[0]).station_id,1);
assert.equal(d.asLocation(records[0]).latitude,17.417094);
assert.equal(d.asLocation(records[0]).type,'archived_station');
assert.throws(()=>d.asLocation(records[3]),/coordinates/);
assert.equal(d.preferredCity(records,{city:'Unknown'}),'');
// Check map -> forecast and archive routing is wired, without needing a browser or network.
const app=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8');
assert.ok(app.includes("changePageForStation(s, 'predict')"));
assert.ok(app.includes("changePageForStation(s, 'historical')"));
assert.ok(app.includes("changePageForStation(s, 'live')"));
assert.ok(app.includes("state.pendingStationForecastId"));
assert.ok(app.includes("runPrediction();"));
assert.ok(app.includes("const cityGroups = StationDirectory.cities(stations);"));
assert.ok(app.includes("StationDirectory.filter(stations, { cityKey, pollutant, term });"));
console.log('Station directory: 16 behavior and wiring checks passed.');
