import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Card, EmptyState } from "./ui";
import { monthText } from "../lib/incidents";

interface Point { label: string; count: number }

export default function DashboardCountChart({ title, data, vertical = false, onPointClick }: { title: string; data: Point[]; vertical?: boolean; onPointClick?: (label: string) => void }) {
  return <Card title={title}>
    {data.length === 0 ? <EmptyState title="No matching incidents" description="No records match the current reporting filters." /> : <>
      <div className="h-64" role="img" aria-label={title}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} layout={vertical ? "vertical" : "horizontal"} margin={{ left: vertical ? 8 : 0, right: 8 }} onClick={onPointClick ? (event) => {
            const payload = (event as { activePayload?: { payload?: Point }[] } | null)?.activePayload?.[0]?.payload;
            if (payload?.label) onPointClick(payload.label);
          } : undefined}>
            <CartesianGrid stroke="var(--efm-border)" strokeDasharray="3 3" horizontal={!vertical} vertical={vertical} />
            {vertical ? <><XAxis type="number" allowDecimals={false} tick={{ fontSize: 11, fill: "rgb(var(--wegagen-slate))" }} /><YAxis type="category" dataKey="label" width={170} tick={{ fontSize: 11, fill: "rgb(var(--wegagen-slate))" }} /></> : <><XAxis dataKey="label" tickFormatter={monthText} tick={{ fontSize: 11, fill: "rgb(var(--wegagen-slate))" }} /><YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "rgb(var(--wegagen-slate))" }} /></>}
            <Tooltip cursor={{ fill: "var(--efm-chart-hover)" }} labelFormatter={monthText} formatter={(value) => [Number(value).toLocaleString(), "Incidents"]} />
            <Bar dataKey="count" name="Incidents" fill="rgb(var(--wegagen-orange))" radius={[2, 2, 0, 0]} cursor={onPointClick ? "pointer" : undefined} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      {onPointClick && <p className="mt-2 text-xs text-ink-muted">Select a bar to open the matching incidents.</p>}
    </>}
  </Card>;
}
