"use client";

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from "recharts";

export interface JobMatchChartDatum {
  role: string;
  match: number;
  openings: number;
}

export function JobMatchChart({ data }: { data: JobMatchChartDatum[] }) {
  return (
    <div className="h-[240px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={data}
          margin={{ top: 8, right: 12, left: -16, bottom: 0 }}
          barCategoryGap="24%"
        >
          <CartesianGrid
            strokeDasharray="3 3"
            vertical={false}
            stroke="rgba(61, 74, 50, 0.12)"
          />
          <XAxis
            dataKey="role"
            axisLine={false}
            tickLine={false}
            tick={{ fill: "#3D4A32", fontSize: 12 }}
          />
          <YAxis
            domain={[0, 100]}
            axisLine={false}
            tickLine={false}
            tick={{ fill: "rgba(61, 74, 50, 0.65)", fontSize: 12 }}
            tickFormatter={(value) => `${value}%`}
          />
          <Tooltip
            cursor={{ fill: "rgba(163, 177, 138, 0.18)" }}
            contentStyle={{
              backgroundColor: "#3D4A32",
              border: "1px solid #303B27",
              borderRadius: "8px",
              color: "#F6F1E7",
              fontSize: "12px",
            }}
            itemStyle={{ color: "#A3B18A" }}
            labelStyle={{ color: "#F6F1E7" }}
            formatter={(value) => [`${value}%`, "Match Score"]}
          />
          <Bar dataKey="match" radius={[6, 6, 0, 0]} maxBarSize={44}>
            {data.map((entry, index) => (
              <Cell
                key={entry.role}
                fill={index === 0 ? "#3D4A32" : "#A3B18A"}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
