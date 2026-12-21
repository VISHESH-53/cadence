"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarClock, Loader2 } from "lucide-react";
import React, { useMemo, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Input, Label, SelectField } from "@/components/ui/input";
import { VoiceInputButton } from "@/components/ui/voice-input";
import { parseNaturalTaskInput } from "@/lib/natural-date";
import { projectsApi, tasksApi } from "@/services/productivity-api";
import type { TrackerPriority } from "@/types/api";
import type { TaskStatus } from "@/types/productivity";

export function QuickAddTaskDialog({
  open,
  onOpenChange,
  defaultStatus = "inbox",
  defaultProjectId = "",
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  defaultStatus?: TaskStatus;
  defaultProjectId?: string;
}) {
  const queryClient = useQueryClient();
  const [rawTitle, setRawTitle] = useState("");
  const [priority, setPriority] = useState<TrackerPriority>("medium");
  const [status, setStatus] = useState<TaskStatus>(defaultStatus);
  const [projectId, setProjectId] = useState(defaultProjectId);
  const [estimatedMins, setEstimatedMins] = useState("");
  const [saving, setSaving] = useState(false);

  const { data: projects = [] } = useQuery({
    queryKey: ["projects"],
    queryFn: () => projectsApi.list(false),
    enabled: open,
  });

  const parsed = useMemo(() => parseNaturalTaskInput(rawTitle), [rawTitle]);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!parsed.cleanTitle) return;
    setSaving(true);
    try {
      await tasksApi.create({
        title: parsed.cleanTitle,
        priority,
        status,
        project_id: projectId || null,
        due_at: parsed.dueIso,
        estimated_minutes: estimatedMins ? Number(estimatedMins) : null,
      });
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["tasks"] }),
        queryClient.invalidateQueries({ queryKey: ["my-day"] }),
        queryClient.invalidateQueries({ queryKey: ["calendar"] }),
        queryClient.invalidateQueries({ queryKey: ["projects"] }),
      ]);
      toast.success("Task added.");
      setRawTitle("");
      setEstimatedMins("");
      onOpenChange(false);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Could not add task.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        title="Quick add task"
        description='Type naturally, e.g. "Submit report tomorrow at 5 PM". Interpreted date is previewed before saving.'
        className="max-w-md"
      >
        <form onSubmit={onSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="qa-title">Task</Label>
            <div className="flex gap-2">
              <Input
                id="qa-title"
                autoFocus
                value={rawTitle}
                onChange={(e) => setRawTitle(e.target.value)}
                placeholder="Ship release notes tomorrow at 4pm"
                className="flex-1"
              />
              <VoiceInputButton onTranscript={(t) => setRawTitle((prev) => (prev ? `${prev} ${t}` : t))} />
            </div>
            {parsed.displayLabel ? (
              <div className="flex items-center gap-1.5 rounded-md border border-blue-200 dark:border-blue-900/60 bg-[var(--accent-soft)] px-2.5 py-1.5 text-xs text-[var(--accent-text)]">
                <CalendarClock className="h-3.5 w-3.5 shrink-0" />
                <span>
                  Title: <strong>{parsed.cleanTitle}</strong> · Due{" "}
                  <strong>{parsed.displayLabel}</strong>
                </span>
              </div>
            ) : null}
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <Label htmlFor="qa-priority">Priority</Label>
              <SelectField
                id="qa-priority"
                value={priority}
                onChange={(e) => setPriority(e.target.value as TrackerPriority)}
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="urgent">Urgent</option>
              </SelectField>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="qa-status">List / Status</Label>
              <SelectField
                id="qa-status"
                value={status}
                onChange={(e) => setStatus(e.target.value as TaskStatus)}
              >
                <option value="inbox">Inbox</option>
                <option value="todo">To do</option>
                <option value="in_progress">In progress</option>
                <option value="blocked">Blocked</option>
              </SelectField>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <Label htmlFor="qa-proj">Project</Label>
              <SelectField
                id="qa-proj"
                value={projectId}
                onChange={(e) => setProjectId(e.target.value)}
              >
                <option value="">No project</option>
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </SelectField>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="qa-est">Est. minutes</Label>
              <Input
                id="qa-est"
                type="number"
                min={0}
                placeholder="30"
                value={estimatedMins}
                onChange={(e) => setEstimatedMins(e.target.value)}
              />
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-1">
            <Button type="button" variant="outline" size="sm" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" size="sm" disabled={!rawTitle.trim() || saving}>
              {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
              <span>Add task</span>
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
