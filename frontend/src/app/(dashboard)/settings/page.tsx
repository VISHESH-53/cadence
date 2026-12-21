"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import * as Tabs from "@radix-ui/react-tabs";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Laptop,
  Loader2,
  Plus,
  Trash2,
  Upload,
} from "lucide-react";
import { useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import React, { useEffect, useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { PageHeader } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/controls";
import { Input, Label, SelectField, Textarea } from "@/components/ui/input";
import { Panel, PanelHeader } from "@/components/ui/primitives";
import { useAuth } from "@/features/auth/auth-context";
import { IntegrationsSettingsPanel } from "@/features/settings/integrations-panel";
import { ApiError } from "@/lib/api-client";
import { cn, COLOR_DOT_CLASSES, formatDateTime, getInitials } from "@/lib/utils";
import {
  type ChangePasswordFormValues,
  changePasswordSchema,
  type ProfileFormValues,
  profileFormSchema,
} from "@/lib/validation";
import { categoriesApi, tagsApi, usersApi } from "@/services/api";
import type { ColorToken, UserPreferences } from "@/types/api";

const TIMEZONES = [
  "UTC",
  "America/New_York",
  "America/Chicago",
  "America/Denver",
  "America/Los_Angeles",
  "Europe/London",
  "Europe/Berlin",
  "Europe/Paris",
  "Asia/Kolkata",
  "Asia/Singapore",
  "Asia/Tokyo",
  "Australia/Sydney",
];

const COLORS: ColorToken[] = ["slate", "blue", "emerald", "amber", "rose", "violet", "cyan", "orange"];

export default function SettingsPage() {
  const { user, setSessionUser, refetchUser } = useAuth();
  const { setTheme } = useTheme();
  const router = useRouter();
  const queryClient = useQueryClient();
  const fileRef = useRef<HTMLInputElement | null>(null);

  const [deletePassword, setDeletePassword] = useState("");
  const [deletePhrase, setDeletePhrase] = useState("");
  const [newCatName, setNewCatName] = useState("");
  const [newCatColor, setNewCatColor] = useState<ColorToken>("blue");
  const [newTagName, setNewTagName] = useState("");

  const profileForm = useForm<ProfileFormValues>({
    resolver: zodResolver(profileFormSchema),
    defaultValues: {
      full_name: "",
      email: "",
      job_title: "",
      timezone: "UTC",
      bio: "",
    },
  });

  const passwordForm = useForm<ChangePasswordFormValues>({
    resolver: zodResolver(changePasswordSchema),
    defaultValues: { current_password: "", new_password: "", confirm_password: "" },
  });

  useEffect(() => {
    if (user) {
      profileForm.reset({
        full_name: user.profile.full_name,
        email: user.email,
        job_title: user.profile.job_title || "",
        timezone: user.profile.timezone || "UTC",
        bio: user.profile.bio || "",
      });
    }
  }, [user, profileForm]);

  const { data: sessions = [], refetch: refetchSessions } = useQuery({
    queryKey: ["sessions"],
    queryFn: usersApi.sessions,
  });

  const { data: categories = [] } = useQuery({
    queryKey: ["categories"],
    queryFn: categoriesApi.list,
  });

  const { data: tags = [] } = useQuery({
    queryKey: ["tags"],
    queryFn: tagsApi.list,
  });

  const prefMut = useMutation({
    mutationFn: (payload: Partial<UserPreferences>) => usersApi.updatePreferences(payload),
    onSuccess: (updated) => {
      if (updated.theme) setTheme(updated.theme);
      void refetchUser();
      toast.success("Preferences saved.");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not save preferences."),
  });

  const avatarUploadMut = useMutation({
    mutationFn: (file: File) => usersApi.uploadAvatar(file),
    onSuccess: (updatedUser) => {
      setSessionUser(updatedUser);
      toast.success("Profile picture updated.");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Upload failed."),
  });

  const avatarRemoveMut = useMutation({
    mutationFn: () => usersApi.removeAvatar(),
    onSuccess: (updatedUser) => {
      setSessionUser(updatedUser);
      toast.success("Profile picture removed.");
    },
  });

  const revokeSessionMut = useMutation({
    mutationFn: (id: string) => usersApi.revokeSession(id),
    onSuccess: () => {
      void refetchSessions();
      toast.success("Session revoked.");
    },
  });

  const revokeOthersMut = useMutation({
    mutationFn: () => usersApi.revokeOtherSessions(),
    onSuccess: (res) => {
      void refetchSessions();
      toast.success(res.message);
    },
  });

  const disconnectGoogleMut = useMutation({
    mutationFn: () => usersApi.disconnectGoogle(),
    onSuccess: (updated) => {
      setSessionUser(updated);
      toast.success("Google account disconnected.");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not disconnect Google."),
  });

  const createCatMut = useMutation({
    mutationFn: () => categoriesApi.create({ name: newCatName.trim(), color: newCatColor }),
    onSuccess: () => {
      setNewCatName("");
      queryClient.invalidateQueries({ queryKey: ["categories"] });
      toast.success("Category added.");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not create category."),
  });

  const deleteCatMut = useMutation({
    mutationFn: (id: string) => categoriesApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["categories"] });
      queryClient.invalidateQueries({ queryKey: ["trackers"] });
      toast.success("Category deleted.");
    },
  });

  const createTagMut = useMutation({
    mutationFn: () => tagsApi.create({ name: newTagName.trim(), color: "slate" }),
    onSuccess: () => {
      setNewTagName("");
      queryClient.invalidateQueries({ queryKey: ["tags"] });
      toast.success("Tag added.");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not create tag."),
  });

  const deleteTagMut = useMutation({
    mutationFn: (id: string) => tagsApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tags"] });
      toast.success("Tag deleted.");
    },
  });

  const deleteAccountMut = useMutation({
    mutationFn: () =>
      usersApi.deleteAccount({
        password: user?.has_password ? deletePassword : undefined,
        confirmation: deletePhrase,
      }),
    onSuccess: () => {
      setSessionUser(null);
      toast.success("Your account has been permanently deleted.");
      router.replace("/login");
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Deletion failed."),
  });

  if (!user) return null;

  const onSaveProfile = async (values: ProfileFormValues) => {
    try {
      const updated = await usersApi.updateMe(values);
      setSessionUser(updated);
      toast.success(
        values.email !== user.email
          ? "Profile updated. Please verify your new email address."
          : "Profile updated."
      );
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not update profile.");
    }
  };

  const onSavePassword = async (values: ChangePasswordFormValues) => {
    try {
      const res = await usersApi.updatePassword({
        current_password: user.has_password ? values.current_password : undefined,
        new_password: values.new_password,
        confirm_password: values.confirm_password,
      });
      passwordForm.reset();
      void refetchUser();
      void refetchSessions();
      toast.success(res.message);
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not update password.");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings"
        description="Manage your profile, security, sessions, preferences, and workspace taxonomy."
      />

      <Tabs.Root defaultValue="profile" className="space-y-5">
        <Tabs.List className="flex flex-wrap gap-1 border-b border-[var(--border)]">
          {[
            { value: "profile", label: "Profile" },
            { value: "security", label: "Security & Sessions" },
            { value: "preferences", label: "Preferences" },
            { value: "taxonomy", label: "Categories & Tags" },
          ].map((tab) => (
            <Tabs.Trigger
              key={tab.value}
              value={tab.value}
              className="border-b-2 border-transparent px-3 py-2 text-xs font-medium text-[var(--text-muted)] transition-colors hover:text-[var(--text)] data-[state=active]:border-[var(--accent)] data-[state=active]:text-[var(--text)] cursor-pointer"
            >
              {tab.label}
            </Tabs.Trigger>
          ))}
        </Tabs.List>

        {/* PROFILE TAB */}
        <Tabs.Content value="profile" className="space-y-5">
          <Panel>
            <PanelHeader>
              <div>
                <h2 className="text-sm font-semibold text-[var(--text)]">Profile details</h2>
                <p className="text-xs text-[var(--text-muted)]">
                  Your avatar and personal metadata across Cadence.
                </p>
              </div>
            </PanelHeader>
            <div className="p-5 space-y-5">
              <div className="flex flex-wrap items-center gap-4">
                {user.profile.avatar_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={user.profile.avatar_url}
                    alt={user.profile.full_name}
                    className="h-14 w-14 rounded-full border border-[var(--border)] object-cover"
                  />
                ) : (
                  <div className="flex h-14 w-14 items-center justify-center rounded-full border border-[var(--border)] bg-[var(--surface-subtle)] text-base font-medium">
                    {getInitials(user.profile.full_name)}
                  </div>
                )}
                <div className="flex flex-wrap items-center gap-2">
                  <input
                    ref={fileRef}
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    className="hidden"
                    onChange={(e) => {
                      const file = e.target.files?.[0];
                      if (file) avatarUploadMut.mutate(file);
                      e.target.value = "";
                    }}
                  />
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={avatarUploadMut.isPending}
                    onClick={() => fileRef.current?.click()}
                  >
                    <Upload className="h-3.5 w-3.5" />
                    <span>{avatarUploadMut.isPending ? "Uploading..." : "Upload picture"}</span>
                  </Button>
                  {user.profile.avatar_url ? (
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => avatarRemoveMut.mutate()}
                    >
                      Remove
                    </Button>
                  ) : null}
                  <p className="w-full text-[11px] text-[var(--text-muted)]">
                    PNG, JPEG, or WebP up to 2 MB. Re-encoded server-side with metadata stripped.
                  </p>
                </div>
              </div>

              <form onSubmit={profileForm.handleSubmit(onSaveProfile)} className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <Label htmlFor="pf-name">Full name</Label>
                  <Input id="pf-name" {...profileForm.register("full_name")} />
                  {profileForm.formState.errors.full_name ? (
                    <p className="text-xs text-[var(--destructive)]">
                      {profileForm.formState.errors.full_name.message}
                    </p>
                  ) : null}
                </div>
                <div className="space-y-1.5">
                  <div className="flex items-center gap-2">
                    <Label htmlFor="pf-email">Email address</Label>
                    <Badge variant={user.email_verified ? "emerald" : "amber"}>
                      {user.email_verified ? "Verified" : "Unverified"}
                    </Badge>
                  </div>
                  <Input id="pf-email" type="email" {...profileForm.register("email")} />
                  {profileForm.formState.errors.email ? (
                    <p className="text-xs text-[var(--destructive)]">
                      {profileForm.formState.errors.email.message}
                    </p>
                  ) : null}
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="pf-title">Role / Job title</Label>
                  <Input id="pf-title" placeholder="Product Engineer" {...profileForm.register("job_title")} />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="pf-tz">Timezone</Label>
                  <SelectField id="pf-tz" {...profileForm.register("timezone")}>
                    {TIMEZONES.map((tz) => (
                      <option key={tz} value={tz}>
                        {tz}
                      </option>
                    ))}
                  </SelectField>
                </div>
                <div className="space-y-1.5 sm:col-span-2">
                  <Label htmlFor="pf-bio">Bio</Label>
                  <Textarea id="pf-bio" placeholder="Optional note about your focus areas..." {...profileForm.register("bio")} />
                </div>
                <div className="sm:col-span-2 flex justify-end">
                  <Button type="submit" disabled={profileForm.formState.isSubmitting}>
                    {profileForm.formState.isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                    <span>Save profile</span>
                  </Button>
                </div>
              </form>
            </div>
          </Panel>
        </Tabs.Content>

        {/* SECURITY TAB */}
        <Tabs.Content value="security" className="space-y-5">
          <Panel>
            <PanelHeader>
              <div>
                <h2 className="text-sm font-semibold text-[var(--text)]">
                  {user.has_password ? "Change password" : "Set a password"}
                </h2>
                <p className="text-xs text-[var(--text-muted)]">
                  Updating your password signs out all other active sessions.
                </p>
              </div>
            </PanelHeader>
            <form onSubmit={passwordForm.handleSubmit(onSavePassword)} className="p-5 grid grid-cols-1 sm:grid-cols-3 gap-4">
              {user.has_password ? (
                <div className="space-y-1.5">
                  <Label htmlFor="sec-cur">Current password</Label>
                  <Input id="sec-cur" type="password" {...passwordForm.register("current_password")} />
                </div>
              ) : null}
              <div className="space-y-1.5">
                <Label htmlFor="sec-new">New password</Label>
                <Input id="sec-new" type="password" {...passwordForm.register("new_password")} />
                {passwordForm.formState.errors.new_password ? (
                  <p className="text-xs text-[var(--destructive)]">
                    {passwordForm.formState.errors.new_password.message}
                  </p>
                ) : null}
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="sec-confirm">Confirm new password</Label>
                <Input id="sec-confirm" type="password" {...passwordForm.register("confirm_password")} />
                {passwordForm.formState.errors.confirm_password ? (
                  <p className="text-xs text-[var(--destructive)]">
                    {passwordForm.formState.errors.confirm_password.message}
                  </p>
                ) : null}
              </div>
              <div className="sm:col-span-3 flex justify-end">
                <Button type="submit" disabled={passwordForm.formState.isSubmitting}>
                  Update password
                </Button>
              </div>
            </form>
          </Panel>

          <Panel>
            <PanelHeader>
              <div>
                <h2 className="text-sm font-semibold text-[var(--text)]">Connected Google account</h2>
                <p className="text-xs text-[var(--text-muted)]">
                  OAuth 2.0 federated sign-in status.
                </p>
              </div>
              <Badge variant={user.google_connected ? "emerald" : "neutral"}>
                {user.google_connected ? "Connected" : "Not connected"}
              </Badge>
            </PanelHeader>
            <div className="flex items-center justify-between gap-4 p-5 text-xs text-[var(--text-secondary)]">
              <span>
                {user.google_connected
                  ? "Your Google identity is linked to this Cadence account."
                  : "Sign in with Google on the login screen using the same verified email to link it."}
              </span>
              {user.google_connected ? (
                <Button
                  variant="outline"
                  size="sm"
                  disabled={disconnectGoogleMut.isPending}
                  onClick={() => disconnectGoogleMut.mutate()}
                >
                  Disconnect
                </Button>
              ) : null}
            </div>
          </Panel>

          <IntegrationsSettingsPanel />

          <Panel>
            <PanelHeader>
              <div>
                <h2 className="text-sm font-semibold text-[var(--text)]">Active sessions</h2>
                <p className="text-xs text-[var(--text-muted)]">
                  Manage browsers and devices currently signed in.
                </p>
              </div>
              {sessions.length > 1 ? (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => revokeOthersMut.mutate()}
                >
                  Sign out others
                </Button>
              ) : null}
            </PanelHeader>
            <div className="divide-y divide-[var(--border)]">
              {sessions.map((s) => (
                <div
                  key={s.id}
                  className="flex flex-col gap-2 px-5 py-3 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="flex items-start gap-2.5 min-w-0">
                    <Laptop className="mt-0.5 h-4 w-4 shrink-0 text-[var(--text-muted)]" />
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="truncate text-xs font-medium text-[var(--text)]">
                          {s.user_agent?.slice(0, 72) || "Unknown device"}
                        </span>
                        {s.is_current ? <Badge variant="blue">Current</Badge> : null}
                      </div>
                      <p className="text-[11px] font-mono text-[var(--text-muted)] tabular-nums">
                        IP {s.ip_address || "unknown"} · Active {formatDateTime(s.last_active_at, user.profile.timezone)}
                      </p>
                    </div>
                  </div>
                  {!s.is_current ? (
                    <Button
                      variant="ghost"
                      size="sm"
                      className="text-xs text-[var(--destructive)]"
                      onClick={() => revokeSessionMut.mutate(s.id)}
                    >
                      Revoke
                    </Button>
                  ) : null}
                </div>
              ))}
            </div>
          </Panel>

          {/* Danger Zone */}
          <Panel className="border-red-200 dark:border-red-900/60">
            <PanelHeader>
              <div>
                <h2 className="text-sm font-semibold text-[var(--destructive)]">Delete account</h2>
                <p className="text-xs text-[var(--text-muted)]">
                  Permanently remove your account, trackers, progress logs, sessions, and notifications.
                </p>
              </div>
            </PanelHeader>
            <div className="p-5 space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {user.has_password ? (
                  <div className="space-y-1.5">
                    <Label htmlFor="del-pw">Confirm password</Label>
                    <Input
                      id="del-pw"
                      type="password"
                      value={deletePassword}
                      onChange={(e) => setDeletePassword(e.target.value)}
                    />
                  </div>
                ) : null}
                <div className="space-y-1.5">
                  <Label htmlFor="del-phrase">Type DELETE to confirm</Label>
                  <Input
                    id="del-phrase"
                    placeholder="DELETE"
                    value={deletePhrase}
                    onChange={(e) => setDeletePhrase(e.target.value)}
                  />
                </div>
              </div>
              <Button
                variant="destructive"
                size="sm"
                disabled={deletePhrase.trim() !== "DELETE" || deleteAccountMut.isPending}
                onClick={() => deleteAccountMut.mutate()}
              >
                {deleteAccountMut.isPending ? "Deleting..." : "Permanently delete account"}
              </Button>
            </div>
          </Panel>
        </Tabs.Content>

        {/* PREFERENCES TAB */}
        <Tabs.Content value="preferences" className="space-y-5">
          <Panel>
            <PanelHeader>
              <div>
                <h2 className="text-sm font-semibold text-[var(--text)]">Appearance & notifications</h2>
                <p className="text-xs text-[var(--text-muted)]">
                  Stored per account and synced across sessions.
                </p>
              </div>
            </PanelHeader>
            <div className="divide-y divide-[var(--border)]">
              <div className="flex items-center justify-between px-5 py-3.5">
                <div>
                  <p className="text-sm font-medium text-[var(--text)]">Theme</p>
                  <p className="text-xs text-[var(--text-muted)]">Choose interface appearance.</p>
                </div>
                <SelectField
                  aria-label="Theme preference"
                  className="h-8 w-36 text-xs"
                  value={user.preferences.theme}
                  onChange={(e) =>
                    prefMut.mutate({ theme: e.target.value as UserPreferences["theme"] })
                  }
                >
                  <option value="system">System</option>
                  <option value="light">Light</option>
                  <option value="dark">Dark</option>
                </SelectField>
              </div>

              {(
                [
                  {
                    key: "deadline_reminders",
                    label: "Deadline reminders",
                    desc: "Alert before upcoming and overdue tracker deadlines.",
                  },
                  {
                    key: "completion_notifications",
                    label: "Completion alerts",
                    desc: "Notify when a tracker reaches 100%.",
                  },
                  {
                    key: "status_change_notifications",
                    label: "Status updates",
                    desc: "Notify when a tracker changes status.",
                  },
                  {
                    key: "email_notifications",
                    label: "Email delivery",
                    desc: "Send verified reminder digests by email when SMTP is configured.",
                  },
                  {
                    key: "task_reminders",
                    label: "Task reminders",
                    desc: "Alert when scheduled task reminders arrive.",
                  },
                  {
                    key: "habit_reminders",
                    label: "Habit reminders",
                    desc: "Alert in your configured timezone for daily scheduled habits.",
                  },
                  {
                    key: "goal_deadline_alerts",
                    label: "Goal deadline alerts",
                    desc: "Alert as goal target dates approach.",
                  },
                  {
                    key: "project_milestone_alerts",
                    label: "Project milestone alerts",
                    desc: "Alert before upcoming project milestones.",
                  },
                  {
                    key: "focus_completion_notifications",
                    label: "Focus completion alerts",
                    desc: "Notify when a Pomodoro or deep-work session completes.",
                  },
                ] as const
              ).map((item) => (
                <div key={item.key} className="flex items-center justify-between px-5 py-3.5">
                  <div>
                    <p className="text-sm font-medium text-[var(--text)]">{item.label}</p>
                    <p className="text-xs text-[var(--text-muted)]">{item.desc}</p>
                  </div>
                  <Switch
                    checked={user.preferences[item.key]}
                    onCheckedChange={(checked) => prefMut.mutate({ [item.key]: checked })}
                    aria-label={item.label}
                  />
                </div>
              ))}

              <div className="flex items-center justify-between px-5 py-3.5">
                <div>
                  <p className="text-sm font-medium text-[var(--text)]">Reminder lead time</p>
                  <p className="text-xs text-[var(--text-muted)]">
                    Hours before deadline to send reminders.
                  </p>
                </div>
                <SelectField
                  aria-label="Reminder lead time"
                  className="h-8 w-36 text-xs"
                  value={String(user.preferences.reminder_hours_before)}
                  onChange={(e) =>
                    prefMut.mutate({ reminder_hours_before: Number(e.target.value) })
                  }
                >
                  <option value="6">6 hours</option>
                  <option value="12">12 hours</option>
                  <option value="24">24 hours</option>
                  <option value="48">48 hours</option>
                  <option value="72">3 days</option>
                  <option value="168">7 days</option>
                </SelectField>
              </div>

              <div className="flex items-center justify-between px-5 py-3.5">
                <div>
                  <p className="text-sm font-medium text-[var(--text)]">Daily focus target</p>
                  <p className="text-xs text-[var(--text-muted)]">
                    Used on My Day and in the Productivity Score calculation.
                  </p>
                </div>
                <SelectField
                  aria-label="Daily focus target"
                  className="h-8 w-36 text-xs"
                  value={String(user.preferences.daily_focus_target_minutes)}
                  onChange={(e) =>
                    prefMut.mutate({ daily_focus_target_minutes: Number(e.target.value) })
                  }
                >
                  <option value="60">1 hour</option>
                  <option value="90">1.5 hours</option>
                  <option value="120">2 hours</option>
                  <option value="180">3 hours</option>
                  <option value="240">4 hours</option>
                </SelectField>
              </div>
            </div>
          </Panel>
        </Tabs.Content>

        {/* TAXONOMY TAB */}
        <Tabs.Content value="taxonomy" className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <Panel>
            <PanelHeader>
              <h2 className="text-sm font-semibold text-[var(--text)]">Categories</h2>
            </PanelHeader>
            <div className="p-4 space-y-3">
              <div className="flex gap-2">
                <Input
                  value={newCatName}
                  onChange={(e) => setNewCatName(e.target.value)}
                  placeholder="New category name..."
                  className="h-8 text-xs"
                />
                <SelectField
                  value={newCatColor}
                  onChange={(e) => setNewCatColor(e.target.value as ColorToken)}
                  className="h-8 w-28 text-xs"
                >
                  {COLORS.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </SelectField>
                <Button
                  size="sm"
                  className="h-8"
                  disabled={!newCatName.trim() || createCatMut.isPending}
                  onClick={() => createCatMut.mutate()}
                >
                  <Plus className="h-3.5 w-3.5" />
                </Button>
              </div>
              <div className="divide-y divide-[var(--border)] rounded-md border border-[var(--border)]">
                {categories.map((cat) => (
                  <div key={cat.id} className="flex items-center justify-between px-3 py-2 text-xs">
                    <span className="flex items-center gap-2 font-medium text-[var(--text)]">
                      <span className={cn("h-2 w-2 rounded-full", COLOR_DOT_CLASSES[cat.color])} />
                      {cat.name}
                      <span className="text-[11px] font-mono text-[var(--text-muted)]">
                        ({cat.tracker_count})
                      </span>
                    </span>
                    <Button
                      variant="ghost"
                      size="iconSm"
                      aria-label={`Delete category ${cat.name}`}
                      onClick={() => deleteCatMut.mutate(cat.id)}
                      className="h-7 w-7 hover:text-[var(--destructive)]"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                ))}
              </div>
            </div>
          </Panel>

          <Panel>
            <PanelHeader>
              <h2 className="text-sm font-semibold text-[var(--text)]">Tags</h2>
            </PanelHeader>
            <div className="p-4 space-y-3">
              <div className="flex gap-2">
                <Input
                  value={newTagName}
                  onChange={(e) => setNewTagName(e.target.value)}
                  placeholder="New tag (e.g. q4, fitness)..."
                  className="h-8 text-xs"
                />
                <Button
                  size="sm"
                  className="h-8"
                  disabled={!newTagName.trim() || createTagMut.isPending}
                  onClick={() => createTagMut.mutate()}
                >
                  <Plus className="h-3.5 w-3.5" />
                </Button>
              </div>
              {tags.length === 0 ? (
                <p className="text-xs text-[var(--text-muted)] py-4 text-center">No tags yet.</p>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {tags.map((t) => (
                    <span
                      key={t.id}
                      className="inline-flex items-center gap-1.5 rounded-md border border-[var(--border)] bg-[var(--surface-subtle)] px-2.5 py-1 text-xs font-mono"
                    >
                      #{t.name}
                      <span className="text-[10px] text-[var(--text-muted)]">({t.tracker_count})</span>
                      <button
                        type="button"
                        aria-label={`Delete tag ${t.name}`}
                        onClick={() => deleteTagMut.mutate(t.id)}
                        className="ml-0.5 text-[var(--text-muted)] hover:text-[var(--destructive)] cursor-pointer"
                      >
                        ×
                      </button>
                    </span>
                  ))}
                </div>
              )}
            </div>
          </Panel>
        </Tabs.Content>
      </Tabs.Root>
    </div>
  );
}
