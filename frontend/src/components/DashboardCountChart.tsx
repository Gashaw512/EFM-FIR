import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Card, EmptyState } from "./ui";

interface Point { label: string; count: number }

export default function DashboardCountChart({ title, data, vertical = false }: { title: string; data: Point[]; vertical?: boolean }) {
  return <Card title={title}>
    {data.length === 0 ? <EmptyState title="No data to display" description="Charts populate as incidents are registered." /> : <div className="h-64" role="img" aria-label={title}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout={vertical ? "vertical" : "horizontal"} margin={{ left: vertical ? 8 : 0, right: 8 }}>
          <CartesianGrid stroke="#E2E8F0" strokeDasharray="3 3" horizontal={!vertical} vertical={vertical} />
          {vertical ? <><XAxis type="number" allowDecimals={false} tick={{ fontSize: 11, fill: "#64748B" }} /><YAxis type="category" dataKey="label" width={170} tick={{ fontSize: 11, fill: "#1E293B" }} /></> : <><XAxis dataKey="label" tick={{ fontSize: 11, fill: "#64748B" }} /><YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#64748B" }} /></>}
          <Tooltip cursor={{ fill: "#F1F5F9" }} />
          <Bar dataKey="count" name="Incidents" fill="#112E82" radius={[2, 2, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>}
  </Card>;
}
