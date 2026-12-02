export type ReportFilter = { kind: "category" | "subtype" | "branch" | "status" | "severity" | "channel" | "currency"; label: string };
export type ReportDefinition = {
  id: string;
  label: string;
  endpoint: "/reports/incidents.csv" | "/reports/summary.csv" | "/reports/history.csv" | "/reports/coordination.csv";
  params: Record<string, string>;
  requiredPermissions: string[];
  filename: string;
  requestedFilters?: ReportFilter[];
};

const monthNames: Record<string, number> = {
  january: 0, february: 1, march: 2, april: 3, may: 4, june: 5,
  july: 6, august: 7, september: 8, october: 9, november: 10, december: 11,
};

function periodParams(text: string, startName: string, endName: string): Record<string, string> {
  const range = text.match(/\b(?:from|between)\s+(\d{4}-\d{2}-\d{2})\s+(?:to|and)\s+(\d{4}-\d{2}-\d{2})\b/i);
  if (range) return { [startName]: range[1], [endName]: range[2] };
  const month = text.match(/\b(january|february|march|april|may|june|july|august|september|october|november|december)\s+(20\d{2})\b/i);
  if (!month) return {};
  const index = monthNames[month[1].toLowerCase()];
  const year = Number(month[2]);
  const first = new Date(Date.UTC(year, index, 1));
  const last = new Date(Date.UTC(year, index + 1, 0));
  return { [startName]: first.toISOString().slice(0, 10), [endName]: last.toISOString().slice(0, 10) };
}

export function parseReportRequest(question: string): ReportDefinition | null {
  const original = question;
  const text = question.toLowerCase();
  if (!/\b(generate|prepare|download|export|create)\b/.test(text) || !/\b(report|register|summary|export|download)\b/.test(text)) return null;

  const requestedFilters: ReportFilter[] = [];
  const stop = "(?=\\s+(?:during|between|from|in\\s+branch|with\\s+status|with\\s+severity|via|currency|severity|channel)\\b|[,.;]|$)";
  const filterRules: Array<[ReportFilter["kind"], RegExp]> = [
    ["category", new RegExp(`\\b(?:for|under)\\s+(?:(?:fraud\\s+)?categor(?:y|ies)|fraud\\s+type)\\s+(.+?)${stop}|\\b(?:category|fraud\\s+type):\\s*(.+?)${stop}`, "i")],
    ["subtype", new RegExp(`\\b(?:for|under)\\s+(?:fraud\\s+)?subtype\\s+(.+?)${stop}|\\bsubtype:\\s*(.+?)${stop}`, "i")],
    ["branch", new RegExp(`\\b(?:in|at|for)\\s+branch\\s+(.+?)${stop}|\\bbranch:\\s*(.+?)${stop}`, "i")],
    ["status", new RegExp(`\\bwith\\s+status\\s+(.+?)${stop}|\\bstatus:\\s*(.+?)${stop}`, "i")],
    ["severity", /\bwith\s+severity\s+(low|medium|high|critical)|\bseverity:\s*(low|medium|high|critical)/i],
    ["channel", new RegExp(`\\bvia\\s+(?:the\\s+)?(?:reporting\\s+)?channel\\s+(.+?)${stop}|\\bchannel:\\s*(.+?)${stop}`, "i")],
    ["currency", /\bcurrency\s+(ETB|USD|EUR|GBP)\b|\bcurrency:\s*(ETB|USD|EUR|GBP)\b/i],
  ];
  for (const [kind, pattern] of filterRules) {
    const match = original.match(pattern);
    const label = match?.[1] ?? match?.[2];
    if (label) requestedFilters.push({ kind, label: label.trim() });
  }

  if (/\b(coordination|departmental request|department requests)\b/.test(text)) {
    return { id: "coordination", label: "Departmental coordination summary", endpoint: "/reports/coordination.csv",
      params: periodParams(text, "start_date", "end_date"), requiredPermissions: ["report.view", "export.records", "coordination.request.view"], filename: "efm-coordination-summary.csv", requestedFilters };
  }
  if (/\b(entity|entities|people and organization)\b/.test(text) && /\b(history|historical|relationship)\b/.test(text)) {
    return { id: "history-entity", label: "Historical entity relationships", endpoint: "/reports/history.csv",
      params: { report: "entity", ...periodParams(text, "date_from", "date_to") }, requiredPermissions: ["report.view", "export.records", "entity.view"], filename: "efm-entity-history.csv", requestedFilters };
  }
  if (/\b(victim|indicator|cross[- ]incident)\b/.test(text) && /\b(history|historical|relationship)\b/.test(text)) {
    const kind = /\bvictim\b/.test(text) ? "victim" : /\bindicator\b/.test(text) ? "indicator" : "cross_incident";
    const extraPermissions = kind === "victim" ? ["victim.view"] : kind === "indicator" ? ["indicator.search"]
      : kind === "cross_incident" ? ["victim.view", "entity.view", "indicator.search"] : ["entity.view"];
    return { id: `history-${kind}`, label: `Historical ${kind.replace("_", " ")} relationships`, endpoint: "/reports/history.csv",
      params: { report: kind, ...periodParams(text, "date_from", "date_to") }, requiredPermissions: ["report.view", "export.records", ...extraPermissions], filename: `efm-${kind}-history.csv`, requestedFilters };
  }
  if (/\b(incident register|incident registry|list of incidents|incident report)\b/.test(text)) {
    return { id: "incident-register", label: "Incident register", endpoint: "/reports/incidents.csv",
      params: periodParams(text, "date_from", "date_to"), requiredPermissions: ["report.view", "export.records"], filename: "efm-incident-register.csv", requestedFilters };
  }
  const summaries: Array<[RegExp, string, string]> = [
    [/\bmonthly financial loss\b/, "monthly_financial", "Monthly financial loss by currency"],
    [/\bmonthly recovery\b/, "monthly_recovery", "Monthly recovery by currency"],
    [/\bfinancial (?:loss|exposure|impact)\b/, "financial", "Financial impact by currency"],
    [/\bmonthly trend|incident trend\b/, "monthly_trend", "Monthly incident trend"],
    [/\bfraud category|fraud categor(?:y|ies)\b/, "fraud_category", "Fraud Category summary"],
    [/\bfraud type|fraud types|subtype\b/, "fraud_type", "Fraud Type summary"],
    [/\bbranch(?:es)?\b/, "branch", "Branch summary"],
    [/\bseverity\b/, "severity", "Severity summary"],
    [/\bstatus\b/, "status", "Incident status summary"],
  ];
  const selected = summaries.find(([pattern]) => pattern.test(text));
  if (!selected) return null;
  return { id: `summary-${selected[1]}`, label: selected[2], endpoint: "/reports/summary.csv",
    params: { group_by: selected[1], ...periodParams(text, "start_date", "end_date") },
    requiredPermissions: ["report.view", "export.records"], filename: `efm-${selected[1]}-report.csv`, requestedFilters };
}

export function isReportRequest(question: string): boolean {
  return /\b(generate|prepare|download|export|create)\b/i.test(question) && /\b(report|register|export|download)\b/i.test(question);
}

export type OperationalIntent = "count" | "status" | "category" | "subtype" | "branch" | "severity" | "trend" | "financial" | "coordination" | "unsupported";

export function operationalIntent(question: string): OperationalIntent | null {
  const q = question.toLowerCase();
  if (/\b(compare|comparison|versus|\bvs\.?\b)\b/.test(q)) return "unsupported";
  if (/\b(region|regional)\b/.test(q)) return "unsupported";
  if (/\b(coordination|departmental requests?|outstanding requests?|pending requests?|overdue requests?|open requests?|request backlog|department workload|awaiting department response|awaiting efm review)\b/.test(q)) return "coordination";
  if (/\b(loss|recovery|recovered|exposure|amount involved|financial)\b/.test(q)) return "financial";
  if (/\b(monthly|trend|over time|by month)\b/.test(q)) return "trend";
  if (/\b(severit(?:y|ies))\b/.test(q)) return "severity";
  if (/\b(branch(?:es)?)\b/.test(q)) return "branch";
  if (/\b(subtype|subtypes)\b/.test(q)) return "subtype";
  if (/\b(category|categories|fraud categor(?:y|ies))\b/.test(q)) return "category";
  if (/\b(fraud type|fraud types|subtype|subtypes)\b/.test(q)) return "subtype";
  if (/\b(status|statuses|open|closed|pending)\b/.test(q)) return "status";
  if (/\b(how many|count|number of|incident volume|total incidents|total cases)\b/.test(q)) return "count";
  if (/\b(incidents?|fraud|branches?|departments?|recovered|loss|requests?)\b/.test(q)) return "unsupported";
  return null;
}

export function requestedPeriod(question: string): Record<string, string> {
  const q = question.toLowerCase();
  const explicit = periodParams(q, "start_date", "end_date");
  if (Object.keys(explicit).length) return explicit;
  const monthCountWords: Record<string, string> = { one: "1", two: "2", three: "3", four: "4", five: "5", six: "6", seven: "7", eight: "8", nine: "9", ten: "10", eleven: "11", twelve: "12" };
  const months = q.match(/\blast\s+(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+months?\b/);
  if (months) {
    const end = new Date();
    const start = new Date(end);
    start.setMonth(start.getMonth() - Number(monthCountWords[months[1]] ?? months[1]));
    return { start_date: start.toISOString().slice(0, 10), end_date: end.toISOString().slice(0, 10) };
  }
  if (/\b(?:this|current) quarter\b/.test(q)) {
    const now = new Date(); const quarter = Math.floor(now.getUTCMonth() / 3);
    return { start_date: new Date(Date.UTC(now.getUTCFullYear(), quarter * 3, 1)).toISOString().slice(0, 10), end_date: now.toISOString().slice(0, 10) };
  }
  if (/\bprevious quarter|last quarter\b/.test(q)) {
    const now = new Date(); const quarterStart = Math.floor(now.getUTCMonth() / 3) * 3;
    return { start_date: new Date(Date.UTC(now.getUTCFullYear(), quarterStart - 3, 1)).toISOString().slice(0, 10), end_date: new Date(Date.UTC(now.getUTCFullYear(), quarterStart, 0)).toISOString().slice(0, 10) };
  }
  return {};
}
