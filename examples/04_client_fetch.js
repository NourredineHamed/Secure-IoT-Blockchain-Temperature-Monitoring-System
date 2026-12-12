/**
 * Example 04: Node.js / Browser Fetch Integration
 * Demonstrates querying the /api/v1 endpoints from JavaScript.
 *
 * To run in Node.js (v18+):
 *   node examples/04_client_fetch.js
 */

const API_BASE = "http://localhost:8000/api/v1";

async function main() {
  console.log("=================================================");
  console.log("  Example 04: JavaScript Fetch Client Demo");
  console.log("=================================================");

  try {
    // 1. Fetch blockchain
    console.log("[1] GET /api/v1/chain...");
    const chainRes = await fetch(`${API_BASE}/chain`);
    const chainData = await chainRes.json();
    console.log(` -> Total Blocks: ${chainData.total_blocks}`);

    // 2. Validate chain
    console.log("\n[2] GET /api/v1/validate...");
    const valRes = await fetch(`${API_BASE}/validate`);
    const valData = await valRes.json();
    console.log(` -> Chain Valid: ${valData.is_valid}`);

    // 3. Fetch registered devices
    console.log("\n[3] GET /api/v1/devices...");
    const devRes = await fetch(`${API_BASE}/devices`);
    const devData = await devRes.json();
    console.log(` -> Registered Devices: ${devData.total_devices}`);

    console.log("\n[Example 04 Finished Successfully]");
  } catch (err) {
    console.log(`\nNote: Backend not running at ${API_BASE} (${err.message}).`);
    console.log("Start backend before running: python backend/run_backend.py");
  }
}

main();
