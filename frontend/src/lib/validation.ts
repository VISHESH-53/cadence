import { z } from "zod";

export const passwordPolicySchema = z
  .string()
  .min(10, "Password must be at least 10 characters long.")
  .max(128, "Password must not exceed 128 characters.")
  .regex(/[a-z]/, "Include at least one lowercase letter.")
  .regex(/[A-Z]/, "Include at least one uppercase letter.")
  .regex(/\d/, "Include at least one number.")
  .regex(/[^A-Za-z0-9]/, "Include at least one special character.");

export const loginSchema = z.object({
  email: z.string().trim().email("Enter a valid email address."),
  password: z.string().min(1, "Enter your password."),
  remember_me: z.boolean(),
});

export const registerSchema = z
  .object({
    full_name: z.string().trim().min(2, "Full name must be at least 2 characters.").max(120),
    email: z.string().trim().email("Enter a valid email address."),
    password: passwordPolicySchema,
    confirm_password: z.string().min(1, "Confirm your password."),
    accept_terms: z.boolean().refine((v) => v === true, {
      message: "You must accept the Terms of Service to continue.",
    }),
  })
  .refine((data) => data.password === data.confirm_password, {
    path: ["confirm_password"],
    message: "Passwords do not match.",
  });

export const forgotPasswordSchema = z.object({
  email: z.string().trim().email("Enter a valid email address."),
});

export const resetPasswordSchema = z
  .object({
    new_password: passwordPolicySchema,
    confirm_password: z.string().min(1, "Confirm your new password."),
  })
  .refine((data) => data.new_password === data.confirm_password, {
    path: ["confirm_password"],
    message: "Passwords do not match.",
  });

export const trackerFormSchema = z.object({
  title: z.string().trim().min(1, "Title is required.").max(160),
  description: z.string().max(4000).optional().or(z.literal("")),
  category_id: z.string().optional().or(z.literal("")),
  priority: z.enum(["low", "medium", "high", "urgent"]),
  status: z.enum(["not_started", "in_progress", "paused", "completed", "archived"]),
  metric_unit: z.enum(["percent", "count", "hours", "boolean", "custom"]),
  custom_unit_label: z.string().max(32).optional().or(z.literal("")),
  target_value: z.coerce.number().positive("Target must be greater than 0.").max(999999),
  current_value: z.coerce.number().min(0, "Current value cannot be negative.").max(999999),
  start_date: z.string().optional().or(z.literal("")),
  due_date: z.string().optional().or(z.literal("")),
  tag_ids: z.array(z.string()),
});

export const progressLogSchema = z.object({
  mode: z.enum(["increment", "set"]),
  value: z.coerce.number({ invalid_type_error: "Enter a valid number." }).finite(),
  note: z.string().max(2000).optional().or(z.literal("")),
  entry_date: z.string().optional().or(z.literal("")),
});

export const profileFormSchema = z.object({
  full_name: z.string().trim().min(2, "Full name must be at least 2 characters.").max(120),
  email: z.string().trim().email("Enter a valid email address."),
  job_title: z.string().max(120).optional().or(z.literal("")),
  timezone: z.string().min(1, "Select a timezone."),
  bio: z.string().max(600).optional().or(z.literal("")),
});

export const changePasswordSchema = z
  .object({
    current_password: z.string().optional().or(z.literal("")),
    new_password: passwordPolicySchema,
    confirm_password: z.string().min(1, "Confirm your new password."),
  })
  .refine((data) => data.new_password === data.confirm_password, {
    path: ["confirm_password"],
    message: "Passwords do not match.",
  });

export type LoginFormValues = z.infer<typeof loginSchema>;
export type RegisterFormValues = z.infer<typeof registerSchema>;
export type TrackerFormValues = z.infer<typeof trackerFormSchema>;
export type ProgressLogFormValues = z.infer<typeof progressLogSchema>;
export type ProfileFormValues = z.infer<typeof profileFormSchema>;
export type ChangePasswordFormValues = z.infer<typeof changePasswordSchema>;
