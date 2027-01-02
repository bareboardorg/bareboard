 

import { readdirSync, statSync } from "node:fs";
import { join } from "node:path";

 
export function collectHtml(dir, found) {
  const entries = readdirSync(dir).sort();
  for (const name of entries) {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) collectHtml(full, found);
    else if (name.endsWith(".html")) found.push(full);
  }
  return found;
}
