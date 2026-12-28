import fs from "node:fs";
import path from "node:path";

const ROOT = path.resolve(import.meta.dirname, "..");
const DIRS = ["js", "pages", "components", "tests"];
const BANNED = [/razorpay/i, /firebase/i];

let failures = 0;

for (const dir of DIRS) {
  const fullDir = path.join(ROOT, dir);
  if (!fs.existsSync(fullDir)) continue;
  for (const entry of fs.readdirSync(fullDir)) {
    if (!entry.endsWith(".js") && !entry.endsWith(".mjs")) continue;
    const filePath = path.join(fullDir, entry);
    const content = fs.readFileSync(filePath, "utf8");
    for (const pattern of BANNED) {
      if (pattern.test(content)) {
        console.error(`Forbidden reference ${pattern} found in ${filePath}`);
        failures += 1;
      }
    }
    if (/VITE_.*SECRET|SUPABASE_SECRET_KEY/i.test(content)) {
      console.error(`Potential secret exposure in frontend file ${filePath}`);
      failures += 1;
    }
  }
}

if (failures > 0) {
  process.exit(1);
}
console.log("Frontend lint and security checks passed.");
