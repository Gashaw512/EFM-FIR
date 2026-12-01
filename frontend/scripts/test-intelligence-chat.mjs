import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import { fileURLToPath } from "node:url";
import ts from "typescript";

const sourcePath = fileURLToPath(new URL("../src/lib/intelligenceChat.ts", import.meta.url));
const source = readFileSync(sourcePath, "utf8");
const assistantSource = readFileSync(fileURLToPath(new URL("../src/components/GlobalIntelligenceAssistant.tsx", import.meta.url)), "utf8");
const workspaceSource = readFileSync(fileURLToPath(new URL("../src/pages/EfmIntelligence.tsx", import.meta.url)), "utf8");
const compiled = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
const module = { exports: {} };
runInNewContext(compiled, { module, exports: module.exports, Date });
const { isReportRequest, operationalIntent, parseReportRequest, requestedPeriod } = module.exports;

const october = parseReportRequest("Generate an incident register for October 2026");
assert.equal(october.endpoint, "/reports/incidents.csv");
assert.equal(october.params.date_from, "2026-10-01");
assert.equal(october.params.date_to, "2026-10-31");

assert.equal(parseReportRequest("Download the fraud category summary").params.group_by, "fraud_category");
assert.equal(parseReportRequest("Prepare a monthly financial loss report").params.group_by, "monthly_financial");
assert.equal(parseReportRequest("Generate departmental coordination report").endpoint, "/reports/coordination.csv");
assert.deepEqual(Array.from(parseReportRequest("Export historical entity relationships").requiredPermissions), ["report.view", "export.records", "entity.view"]);
assert.deepEqual(Array.from(parseReportRequest("Export cross-incident historical relationships").requiredPermissions), ["report.view", "export.records", "victim.view", "entity.view", "indicator.search"]);
assert.equal(parseReportRequest("Download fraud category summary for category: Digital Banking").requestedFilters[0].label, "Digital Banking");
assert.equal(parseReportRequest("Generate incident register for category Digital Banking during October 2026").requestedFilters[0].label, "Digital Banking");
assert.equal(parseReportRequest("Generate incident register for fraud type Digital Banking").requestedFilters[0].label, "Digital Banking");
assert.equal(isReportRequest("Download the fraud category summary"), true);
assert.equal(parseReportRequest("Prepare an unknown report"), null);
assert.equal(operationalIntent("How many confirmed fraud incidents?"), "count");
assert.equal(operationalIntent("Show financial loss by currency"), "financial");
assert.equal(operationalIntent("Show the regional distribution"), "unsupported");
assert.equal(operationalIntent("Compare current and previous quarter incident totals"), "unsupported");
assert.equal(operationalIntent("Show the highest-priority incidents I am authorized to access"), "unsupported");
assert.equal(operationalIntent("Show departmental request backlog"), "coordination");
assert.equal(operationalIntent("Which departments have the most open requests?"), "coordination");
assert.equal(operationalIntent("Explain EFM"), null);
assert.deepEqual(Object.keys(requestedPeriod("Analyze incidents over the last six months")).sort(), ["end_date", "start_date"]);
assert.equal(assistantSource.includes('"/intelligence/query"'), true);
assert.equal(assistantSource.includes("/intelligence-demo/query"), false);
assert.equal(assistantSource.includes("/intelligence-demo/ai-status"), false);
assert.equal(assistantSource.includes('addEventListener("efm-intelligence:open"'), true);
assert.equal(workspaceSource.includes('new CustomEvent("efm-intelligence:open"'), true);
assert.equal(workspaceSource.includes('section === "Assistant" && canAssistant'), true);
assert.equal(workspaceSource.includes('section === "Data & Access" && canManageAi'), true);
assert.equal(workspaceSource.includes('section === "Email Delivery" && canManageAi'), true);

process.stdout.write("intelligence chat helper and operational routing tests passed (30 assertions)\n");
