import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Card, EmptyState } from "./ui";

interface Point { label: string; count: number }

export default function DashboardCountChart({ title, data, vertical = false }: { title: string; data: Point[]; vertical?: boolean }) {
  return <Card title={title}>
    {data.length === 0 ? <EmptyState title="No data to display" description="Charts populate as incidents are registered." /> : <div className="h-64" role="img" aria-label={title}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout={vertical ? "vertical" : "horizontal"} margin={{ left: vertical ? 8 : 0, right: 8 }}>
          <CartesianGrid stroke="var(--efm-border)" strokeDasharray="3 3" horizontal={!vertical} vertical={vertical} />
          {vertical ? <><XAxis type="number" allowDecimals={false} tick={{ fontSize: 11, fill: "rgb(var(--wegagen-slate))" }} /><YAxis type="category" dataKey="label" width={170} tick={{ fontSize: 11, fill: "rgb(var(--wegagen-slate))" }} /></> : <><XAxis dataKey="label" tick={{ fontSize: 11, fill: "rgb(var(--wegagen-slate))" }} /><YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "rgb(var(--wegagen-slate))" }} /></>}
          <Tooltip cursor={{ fill: "var(--efm-chart-hover)" }} />
          <Bar dataKey="count" name="Incidents" fill="rgb(var(--wegagen-orange))" radius={[2, 2, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>}
  </Card>;
}
