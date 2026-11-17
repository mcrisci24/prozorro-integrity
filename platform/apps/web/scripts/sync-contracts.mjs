// Copies the shared contracts (platform/packages/contracts) into src/contracts so the app can import them.
// The copies are generated: edit the originals, never the copies.
import { cpSync, mkdirSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const src = join(here, "..", "..", "..", "packages", "contracts");
const dst = join(here, "..", "src", "contracts");
mkdirSync(dst, { recursive: true });
for (const f of readdirSync(src)) if (f.endsWith(".json")) cpSync(join(src, f), join(dst, f));
console.log(`contracts synced to ${dst}`);

// MapLibre's web worker, served as a static file (bundlers cannot resolve its worker URL)
const mlSrc = join(here, "..", "node_modules", "maplibre-gl", "dist", "maplibre-gl-worker.mjs");
const mlDst = join(here, "..", "public", "maplibre");
mkdirSync(mlDst, { recursive: true });
cpSync(mlSrc, join(mlDst, "maplibre-gl-worker.mjs"));
console.log("maplibre worker copied to public/maplibre");
