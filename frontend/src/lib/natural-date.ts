import { addDays, format, nextDay, startOfDay, type Day } from "date-fns";

export interface ParsedNaturalTask {
  cleanTitle: string;
  dueIso: string | null;
  displayLabel: string | null;
}

const WEEKDAY_MAP: Record<string, Day> = {
  sun: 0,
  sunday: 0,
  mon: 1,
  monday: 1,
  tue: 2,
  tuesday: 2,
  wed: 3,
  wednesday: 3,
  thu: 4,
  thursday: 4,
  fri: 5,
  friday: 5,
  sat: 6,
  saturday: 6,
};

function parseTimeToken(raw: string): { hour: number; minute: number } | null {
  const m = raw.match(/^(\d{1,2})(?::(\d{2}))?\s*(am|pm)?$/i);
  if (!m) return null;
  let hour = Number(m[1]);
  const minute = m[2] ? Number(m[2]) : 0;
  const meridiem = m[3]?.toLowerCase();
  if (minute > 59 || hour > 23) return null;
  if (meridiem === "pm" && hour < 12) hour += 12;
  if (meridiem === "am" && hour === 12) hour = 0;
  if (!meridiem && hour > 23) return null;
  return { hour, minute };
}

/**
 * Deterministic natural date preview parser for quick-add task entry.
 * Supports: "today [at 5pm]", "tomorrow [at 14:30]", "in N days [at 9am]",
 * "next monday [at 10am]", "friday [at 3pm]".
 */
export function parseNaturalTaskInput(input: string, now: Date = new Date()): ParsedNaturalTask {
  const trimmed = input.trim();
  if (!trimmed) return { cleanTitle: "", dueIso: null, displayLabel: null };

  const patterns: { re: RegExp; resolve: (m: RegExpMatchArray) => Date | null }[] = [
    {
      re: /\b(today|tod)\b(?:\s+(?:at\s+)?(\d{1,2}(?::\d{2})?\s*(?:am|pm)?))?/i,
      resolve: (m) => {
        const d = startOfDay(now);
        const t = m[2] ? parseTimeToken(m[2]) : { hour: 17, minute: 0 };
        if (!t) return null;
        d.setHours(t.hour, t.minute, 0, 0);
        return d;
      },
    },
    {
      re: /\b(tomorrow|tmr)\b(?:\s+(?:at\s+)?(\d{1,2}(?::\d{2})?\s*(?:am|pm)?))?/i,
      resolve: (m) => {
        const d = addDays(startOfDay(now), 1);
        const t = m[2] ? parseTimeToken(m[2]) : { hour: 17, minute: 0 };
        if (!t) return null;
        d.setHours(t.hour, t.minute, 0, 0);
        return d;
      },
    },
    {
      re: /\bin\s+(\d{1,3})\s+days?\b(?:\s+(?:at\s+)?(\d{1,2}(?::\d{2})?\s*(?:am|pm)?))?/i,
      resolve: (m) => {
        const d = addDays(startOfDay(now), Math.min(365, Number(m[1])));
        const t = m[2] ? parseTimeToken(m[2]) : { hour: 17, minute: 0 };
        if (!t) return null;
        d.setHours(t.hour, t.minute, 0, 0);
        return d;
      },
    },
    {
      re: /\b(?:next\s+)?(sunday|monday|tuesday|wednesday|thursday|friday|saturday|sun|mon|tue|wed|thu|fri|sat)\b(?:\s+(?:at\s+)?(\d{1,2}(?::\d{2})?\s*(?:am|pm)?))?/i,
      resolve: (m) => {
        const target = WEEKDAY_MAP[m[1].toLowerCase()];
        if (target === undefined) return null;
        const d = nextDay(startOfDay(now), target);
        const t = m[2] ? parseTimeToken(m[2]) : { hour: 17, minute: 0 };
        if (!t) return null;
        d.setHours(t.hour, t.minute, 0, 0);
        return d;
      },
    },
  ];

  for (const p of patterns) {
    const match = trimmed.match(p.re);
    if (match) {
      const resolved = p.resolve(match);
      if (resolved) {
        const cleanTitle = trimmed.replace(match[0], "").replace(/\s{2,}/g, " ").trim();
        return {
          cleanTitle: cleanTitle || trimmed,
          dueIso: resolved.toISOString(),
          displayLabel: format(resolved, "EEE, MMM d, yyyy · h:mm a"),
        };
      }
    }
  }

  return { cleanTitle: trimmed, dueIso: null, displayLabel: null };
}

export function formatMinutesCompact(mins: number): string {
  if (mins < 60) return `${mins}m`;
  const h = Math.floor(mins / 60);
  const m = mins % 60;
  return m === 0 ? `${h}h` : `${h}h ${m}m`;
}
