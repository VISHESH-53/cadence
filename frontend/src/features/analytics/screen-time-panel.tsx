"use client";

import { useQuery } from "@tanstack/react-query";
import { Chrome } from "lucide-react";
import Link from "next/link";
import React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PanelHeader } from "@/components/ui/primitives";
import { extensionApi } from "@/services/extension-api";

function fmtMins(seconds: number): string {
  const mins = Math.round(seconds / 60);
  const h = Math.floor(mins / 60);
  const m = mins % 60;
  return h > 0 ? `${h}h ${m}m` : `${m}m`;
}

export function ScreenTimePanel({ days = 7 }: { days?: number }) {
  const { data } = useQuery({
    queryKey: ["screen-time", days],
    queryFn: () => extensionApi.summary(days),
  });

  if (!data || data.total_seconds === 0) {
    return (
      <Panel>
        <PanelHeader>
          <div className="flex items-center gap-2 text-sm font-semibold text-[var(--text)]">
            <Chrome className="h-4 w-4 text-[var(--accent)]" />
            <span>Browser Screen Time</span>
          </div>
          <Badge variant="neutral">Extension</Badge>
        </PanelHeader>
        <div className="flex flex-wrap items-center justify-between gap-3 p-5 text-xs text-[var(--text-muted)]">
          <span>
            Connect the Cadence Chrome Extension to track YouTube, LeetCode, and active study time
            automatically and trigger task/habit auto-completions.
          </span>
          <Button asChild size="sm" variant="outline">
            <Link href="/settings">Connect extension</Link>
          </Button>
        </div>
      </Panel>
    );
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
      <Panel className="lg:col-span-7">
        <PanelHeader>
          <div>
            <h2 className="text-sm font-semibold text-[var(--text)]">
              Browser screen time ({days}d)
            </h2>
            <p className="text-xs text-[var(--text-muted)] font-mono tabular-nums">
              {fmtMins(data.total_seconds)} total · {data.focus_ratio_pct}% productive ·{" "}
              {fmtMins(data.distracting_seconds)} distracting
            </p>
          </div>
          <Badge variant={data.focus_ratio_pct >= 60 ? "emerald" : "amber"}>
            {data.focus_ratio_pct}% focus
          </Badge>
        </PanelHeader>
        <div className="h-[220px] p-4">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.daily_series} margin={{ top: 6, right: 8, left: -20, bottom: 0 }}>
              <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
              <XAxis
                dataKey="label"
                tick={{ fontSize: 10, fill: "var(--text-muted)" }}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                tick={{ fontSize: 10, fill: "var(--text-muted)" }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                contentStyle={{
                  background: "var(--surface)",
                  border: "1px solid var(--border)",
                  borderRadius: "6px",
                  fontSize: "12px",
                }}
              />
              <Bar dataKey="productive_minutes" name="Productive (m)" stackId="a" fill="#059669" isAnimationActive={false} />
              <Bar dataKey="neutral_minutes" name="Neutral (m)" stackId="a" fill="#64748b" isAnimationActive={false} />
              <Bar dataKey="distracting_minutes" name="Distracting (m)" stackId="a" fill="#dc2626" radius={[3, 3, 0, 0]} isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Panel>

      <Panel className="lg:col-span-5">
        <PanelHeader>
          <h2 className="text-sm font-semibold text-[var(--text)]">Top websites</h2>
          <span className="text-[11px] text-[var(--text-muted)]">
            {data.recent_events.length} recent auto-event(s)
          </span>
        </PanelHeader>
        <div className="divide-y divide-[var(--border)] max-h-[220px] overflow-y-auto">
          {data.top_domains.map((d) => (
            <div
              key={d.domain}
              className="flex items-center justify-between gap-2 px-4 py-2 text-xs"
            >
              <div className="flex items-center gap-2 min-w-0">
                <span className="truncate font-medium text-[var(--text)]">{d.domain}</span>
                <Badge
                  variant={
                    d.category === "productive"
                      ? "emerald"
                      : d.category === "distracting"
                      ? "rose"
                      : "neutral"
                  }
                >
                  {d.category}
                </Badge>
              </div>
              <span className="font-mono text-[var(--text-muted)] tabular-nums shrink-0">
                {fmtMins(d.seconds_active)}
              </span>
            </div>
          ))}
        </div>
      </Panel>
    </div>
  );
}
