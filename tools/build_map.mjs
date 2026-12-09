// Builds docs/data/map.json: projected state outlines around PJM and the position of each
// PJM zone's main load centres. Run once (the map does not change):
//   npm i us-atlas topojson-client d3-geo && node tools/build_map.mjs zones.json
import fs from "fs";
import { createRequire } from "module";
const require = createRequire(import.meta.url);
const topo = require("us-atlas/states-10m.json");
const { feature, mesh } = require("topojson-client");
const d3 = require("d3-geo");

const zones = JSON.parse(fs.readFileSync(process.argv[2] || "zones.json", "utf8"));
const W = 1000, H = 600;
const PJM_STATES = new Set(["17","18","21","26","39","42","34","10","24","11","51","54","37","47"]);
const NEAR = new Set([...PJM_STATES, "36","55","19","29","05","01","13","45","09","25","44","50","33","23","28"]);
const states = feature(topo, topo.objects.states).features.filter(f => NEAR.has(f.id));
const pjm = { type: "FeatureCollection", features: states.filter(f => PJM_STATES.has(f.id)) };
// Frame the map on the zones' load centres (with a margin), not on whole states.
const pts = Object.values(zones).flat().map(([n, la, lo]) => [lo, la]);
const lons = pts.map(p => p[0]), lats = pts.map(p => p[1]);
const frame = { type: "MultiPoint", coordinates: [[Math.min(...lons) - 1.6, Math.min(...lats) - 1.4], [Math.max(...lons) + 1.6, Math.max(...lats) + 1.2]] };
const proj = d3.geoConicConformal().parallels([36, 41]).rotate([80, 0]).fitExtent([[10, 10], [W - 10, H - 10]], frame);
const path = d3.geoPath(proj).digits(1);
const out = {
  width: W, height: H,
  note: "State outlines from us-atlas (U.S. Census Bureau cartographic boundaries). Zones drawn at their main load centres, not their service territories.",
  states: states.map(f => ({ id: f.id, name: f.properties.name, pjm: PJM_STATES.has(f.id), d: path(f) })),
  borders: path(mesh(topo, topo.objects.states, (a, b) => a !== b && (NEAR.has(a.id) || NEAR.has(b.id)))),
  zones: Object.fromEntries(Object.entries(zones).map(([z, pts]) => {
    const xy = pts.map(([n, la, lo]) => proj([lo, la]));
    const cx = xy.reduce((s, p) => s + p[0], 0) / xy.length, cy = xy.reduce((s, p) => s + p[1], 0) / xy.length;
    return [z, { x: +cx.toFixed(1), y: +cy.toFixed(1), points: pts.map(([n, la, lo], i) => ({ name: n, x: +xy[i][0].toFixed(1), y: +xy[i][1].toFixed(1) })) }];
  })),
};
fs.writeFileSync("docs/data/map.json", JSON.stringify(out));
console.log("map.json", JSON.stringify(out).length, "bytes");
