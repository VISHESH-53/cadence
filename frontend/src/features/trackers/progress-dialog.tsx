"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import React, { useEffect } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Input, Label, SelectField, Textarea } from "@/components/ui/input";
import { ApiError } from "@/lib/api-client";
import { formatMetricValue } from "@/lib/utils";
import { type ProgressLogFormValues, progressLogSchema } from "@/lib/validation";
import { trackersApi } from "@/services/api";
import type { Tracker } from "@/types/api";

export function LogProgressDialog({
  open,
  onOpenChange,
  tracker,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  tracker: Tracker | null;
}) {
  const queryClient = useQueryClient();

  const {
    register,
    handleSubmit,
    reset,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<ProgressLogFormValues>({
    resolver: zodResolver(progressLogSchema),
    defaultValues: {
      mode: "increment",
      value: 1,
      note: "",
      entry_date: new Date().toISOString().slice(0, 10),
    },
  });

  const mode = watch("mode");

  useEffect(() => {
    if (open && tracker) {
      reset({
        mode: tracker.metric_unit === "boolean" ? "set" : "increment",
        value: tracker.metric_unit === "boolean" ? 1 : tracker.metric_unit === "percent" ? 10 : 1,
        note: "",
        entry_date: new Date().toISOString().slice(0, 10),
      });
    }
  }, [open, tracker, reset]);

  if (!tracker) return null;

  const onSubmit = async (values: ProgressLogFormValues) => {
    try {
      const res = await trackersApi.logProgress(tracker.id, {
        mode: values.mode,
        value: values.value,
        note: values.note || undefined,
        entry_date: values.entry_date || undefined,
      });
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["trackers"] }),
        queryClient.invalidateQueries({ queryKey: ["tracker", tracker.id] }),
        queryClient.invalidateQueries({ queryKey: ["progress", tracker.id] }),
        queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
        queryClient.invalidateQueries({ queryKey: ["analytics"] }),
        queryClient.invalidateQueries({ queryKey: ["activity"] }),
        queryClient.invalidateQueries({ queryKey: ["notifications"] }),
      ]);
      toast.success(`Logged progress — now at ${Math.round(res.tracker.progress_pct)}%.`);
      onOpenChange(false);
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Failed to log progress.");
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        title="Log progress"
        description={`${tracker.title} · Currently ${formatMetricValue(
          tracker.current_value,
          tracker.target_value,
          tracker.metric_unit,
          tracker.custom_unit_label
        )} (${Math.round(tracker.progress_pct)}%)`}
        className="max-w-md"
      >
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <Label htmlFor="pg-mode">Update mode</Label>
              <SelectField id="pg-mode" {...register("mode")}>
                <option value="increment">Add to current (+)</option>
                <option value="set">Set total value (=)</option>
              </SelectField>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="pg-val">{mode === "increment" ? "Amount to add" : "New total"}</Label>
              <Input id="pg-val" type="number" step="any" {...register("value")} />
              {errors.value ? (
                <p className="text-xs text-[var(--destructive)]">{errors.value.message}</p>
              ) : null}
            </div>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="pg-date">Entry date</Label>
            <Input id="pg-date" type="date" {...register("entry_date")} />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="pg-note">Note (optional)</Label>
            <Textarea
              id="pg-note"
              placeholder="What moved this forward?"
              {...register("note")}
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              <span>Save entry</span>
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
