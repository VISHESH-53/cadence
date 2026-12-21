"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, Plus } from "lucide-react";
import React, { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Input, Label, SelectField, Textarea } from "@/components/ui/input";
import { ApiError } from "@/lib/api-client";
import { type TrackerFormValues, trackerFormSchema } from "@/lib/validation";
import { cn } from "@/lib/utils";
import { categoriesApi, tagsApi, trackersApi } from "@/services/api";
import type { Tracker } from "@/types/api";

export function TrackerFormDialog({
  open,
  onOpenChange,
  tracker,
  onSaved,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  tracker?: Tracker | null;
  onSaved?: (tracker: Tracker) => void;
}) {
  const queryClient = useQueryClient();
  const isEditing = Boolean(tracker);
  const [newCategoryName, setNewCategoryName] = useState("");
  const [newTagName, setNewTagName] = useState("");

  const { data: categories = [] } = useQuery({
    queryKey: ["categories"],
    queryFn: categoriesApi.list,
    enabled: open,
  });

  const { data: tags = [] } = useQuery({
    queryKey: ["tags"],
    queryFn: tagsApi.list,
    enabled: open,
  });

  const {
    register,
    handleSubmit,
    reset,
    watch,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<TrackerFormValues>({
    resolver: zodResolver(trackerFormSchema),
    defaultValues: {
      title: "",
      description: "",
      category_id: "",
      priority: "medium",
      status: "not_started",
      metric_unit: "percent",
      custom_unit_label: "",
      target_value: 100,
      current_value: 0,
      start_date: "",
      due_date: "",
      tag_ids: [],
    },
  });

  const metricUnit = watch("metric_unit");
  const selectedTagIds = watch("tag_ids") || [];

  useEffect(() => {
    if (!open) return;
    if (tracker) {
      reset({
        title: tracker.title,
        description: tracker.description || "",
        category_id: tracker.category?.id || "",
        priority: tracker.priority,
        status: tracker.status,
        metric_unit: tracker.metric_unit,
        custom_unit_label: tracker.custom_unit_label || "",
        target_value: tracker.target_value,
        current_value: tracker.current_value,
        start_date: tracker.start_date || "",
        due_date: tracker.due_date ? tracker.due_date.slice(0, 10) : "",
        tag_ids: tracker.tags.map((t) => t.id),
      });
    } else {
      reset({
        title: "",
        description: "",
        category_id: "",
        priority: "medium",
        status: "not_started",
        metric_unit: "percent",
        custom_unit_label: "",
        target_value: 100,
        current_value: 0,
        start_date: "",
        due_date: "",
        tag_ids: [],
      });
    }
  }, [open, tracker, reset]);

  const createCategory = useMutation({
    mutationFn: (name: string) => categoriesApi.create({ name, color: "blue" }),
    onSuccess: (cat) => {
      queryClient.invalidateQueries({ queryKey: ["categories"] });
      setValue("category_id", cat.id);
      setNewCategoryName("");
      toast.success(`Added category "${cat.name}".`);
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not add category."),
  });

  const createTag = useMutation({
    mutationFn: (name: string) => tagsApi.create({ name, color: "slate" }),
    onSuccess: (tag) => {
      queryClient.invalidateQueries({ queryKey: ["tags"] });
      setValue("tag_ids", [...selectedTagIds, tag.id]);
      setNewTagName("");
      toast.success(`Added tag "${tag.name}".`);
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not add tag."),
  });

  const onSubmit = async (values: TrackerFormValues) => {
    try {
      const dueIso = values.due_date ? `${values.due_date}T23:59:59Z` : null;
      const saved = isEditing && tracker
        ? await trackersApi.update(tracker.id, {
            title: values.title,
            description: values.description || "",
            category_id: values.category_id || null,
            clear_category: !values.category_id,
            priority: values.priority,
            status: values.status,
            metric_unit: values.metric_unit,
            custom_unit_label: values.metric_unit === "custom" ? values.custom_unit_label || "" : "",
            target_value: values.metric_unit === "boolean" ? 1 : values.target_value,
            start_date: values.start_date || null,
            due_date: dueIso,
            clear_due_date: !dueIso,
            tag_ids: values.tag_ids,
          })
        : await trackersApi.create({
            title: values.title,
            description: values.description || undefined,
            category_id: values.category_id || null,
            priority: values.priority,
            status: values.status,
            metric_unit: values.metric_unit,
            custom_unit_label: values.metric_unit === "custom" ? values.custom_unit_label || undefined : undefined,
            target_value: values.metric_unit === "boolean" ? 1 : values.target_value,
            current_value: values.current_value,
            start_date: values.start_date || null,
            due_date: dueIso,
            tag_ids: values.tag_ids,
          });

      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["trackers"] }),
        queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
        queryClient.invalidateQueries({ queryKey: ["analytics"] }),
        queryClient.invalidateQueries({ queryKey: ["activity"] }),
        queryClient.invalidateQueries({ queryKey: ["notifications"] }),
      ]);
      toast.success(isEditing ? "Tracker updated." : "Tracker created.");
      onOpenChange(false);
      onSaved?.(saved);
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Failed to save tracker.");
    }
  };

  const toggleTag = (id: string) => {
    setValue(
      "tag_ids",
      selectedTagIds.includes(id)
        ? selectedTagIds.filter((tid) => tid !== id)
        : [...selectedTagIds, id]
    );
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        title={isEditing ? "Edit tracker" : "Create tracker"}
        description="Define clear targets, category, priority, and timeline."
        className="max-w-xl"
      >
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
          <div className="space-y-1.5">
            <Label htmlFor="tr-title">Title</Label>
            <Input
              id="tr-title"
              placeholder="e.g. Complete AWS Solutions Architect certification"
              {...register("title")}
            />
            {errors.title ? (
              <p className="text-xs text-[var(--destructive)]">{errors.title.message}</p>
            ) : null}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="tr-desc">Description</Label>
            <Textarea
              id="tr-desc"
              placeholder="Key milestones, scope, or success criteria..."
              {...register("description")}
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            <div className="space-y-1.5">
              <Label htmlFor="tr-category">Category</Label>
              <SelectField id="tr-category" {...register("category_id")}>
                <option value="">Uncategorized</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </SelectField>
              <div className="flex gap-1.5">
                <Input
                  value={newCategoryName}
                  onChange={(e) => setNewCategoryName(e.target.value)}
                  placeholder="New category..."
                  className="h-7 text-xs"
                />
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-7 px-2"
                  disabled={!newCategoryName.trim() || createCategory.isPending}
                  onClick={() => createCategory.mutate(newCategoryName.trim())}
                >
                  <Plus className="h-3 w-3" />
                </Button>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2.5">
              <div className="space-y-1.5">
                <Label htmlFor="tr-priority">Priority</Label>
                <SelectField id="tr-priority" {...register("priority")}>
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                  <option value="urgent">Urgent</option>
                </SelectField>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="tr-status">Status</Label>
                <SelectField id="tr-status" {...register("status")}>
                  <option value="not_started">Not started</option>
                  <option value="in_progress">In progress</option>
                  <option value="paused">Paused</option>
                  <option value="completed">Completed</option>
                </SelectField>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
            <div className="space-y-1.5">
              <Label htmlFor="tr-unit">Metric unit</Label>
              <SelectField id="tr-unit" {...register("metric_unit")}>
                <option value="percent">Percent (%)</option>
                <option value="count">Count / Items</option>
                <option value="hours">Hours</option>
                <option value="boolean">Done / Not done</option>
                <option value="custom">Custom unit</option>
              </SelectField>
            </div>
            {metricUnit !== "boolean" ? (
              <div className="space-y-1.5">
                <Label htmlFor="tr-target">Target</Label>
                <Input
                  id="tr-target"
                  type="number"
                  step="any"
                  min="0.01"
                  {...register("target_value")}
                />
                {errors.target_value ? (
                  <p className="text-xs text-[var(--destructive)]">{errors.target_value.message}</p>
                ) : null}
              </div>
            ) : null}
            {!isEditing && metricUnit !== "boolean" ? (
              <div className="space-y-1.5">
                <Label htmlFor="tr-current">Starting value</Label>
                <Input
                  id="tr-current"
                  type="number"
                  step="any"
                  min="0"
                  {...register("current_value")}
                />
              </div>
            ) : null}
            {metricUnit === "custom" ? (
              <div className="space-y-1.5 sm:col-span-3">
                <Label htmlFor="tr-custom-unit">Custom unit label</Label>
                <Input id="tr-custom-unit" placeholder="e.g. pages, km, lessons" {...register("custom_unit_label")} />
              </div>
            ) : null}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            <div className="space-y-1.5">
              <Label htmlFor="tr-start">Start date</Label>
              <Input id="tr-start" type="date" {...register("start_date")} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="tr-due">Deadline</Label>
              <Input id="tr-due" type="date" {...register("due_date")} />
            </div>
          </div>

          <div className="space-y-1.5">
            <Label>Tags</Label>
            <div className="flex flex-wrap gap-1.5">
              {tags.map((tag) => {
                const active = selectedTagIds.includes(tag.id);
                return (
                  <button
                    key={tag.id}
                    type="button"
                    onClick={() => toggleTag(tag.id)}
                    className={cn(
                      "rounded-md border px-2 py-0.5 text-xs transition-colors cursor-pointer",
                      active
                        ? "border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--accent-text)] font-medium"
                        : "border-[var(--border)] bg-[var(--surface)] text-[var(--text-secondary)] hover:bg-[var(--surface-hover)]"
                    )}
                  >
                    #{tag.name}
                  </button>
                );
              })}
            </div>
            <div className="flex gap-1.5 pt-1 max-w-xs">
              <Input
                value={newTagName}
                onChange={(e) => setNewTagName(e.target.value)}
                placeholder="Add new tag..."
                className="h-7 text-xs"
              />
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="h-7 px-2"
                disabled={!newTagName.trim() || createTag.isPending}
                onClick={() => createTag.mutate(newTagName.trim())}
              >
                Add
              </Button>
            </div>
          </div>

          <div className="flex justify-end gap-2 border-t border-[var(--border)] pt-4">
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              <span>{isEditing ? "Save changes" : "Create tracker"}</span>
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
