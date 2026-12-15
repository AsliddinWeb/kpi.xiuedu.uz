export type Track = "titled" | "untitled";
export type CategoryCode = "methodical" | "international" | "science" | "social" | "leadership";
export const REVIEW_CATEGORIES = ["methodical", "international", "science", "social"] as const;
export type ArizaStatus = "submitted" | "returned" | "verified" | "scored";
export type LeaderSlot = "rector" | "prorektor_birinchi" | "prorektor_oquv" | "prorektor_xalqaro";

export type Capabilities = {
  can_teach: boolean;
  review_categories: CategoryCode[];
  can_score: boolean;
  recommend_slot: LeaderSlot | null;
  is_admin: boolean;
  can_monitor: boolean;
  has_team: boolean;
  must_change_password: boolean;
  must_setup_totp: boolean;
  needs_direction: boolean;
  /** HEMIS lavozimidan vazifa topilmadi va hali biriktirilmagan */
  has_duty: boolean;
};

export type ArizaFile = {
  id: number;
  original_filename: string;
  content_type: string | null;
  size_bytes: number | null;
  uploaded_at: string;
};

export type Ariza = {
  id: number;
  period: string;
  status: ArizaStatus;
  title: string;
  employee_comment: string | null;
  link_url: string | null;
  authors_count: number;
  co_authors: string | null;
  submitted_at: string;
  user_id: number;
  user_full_name: string;
  user_department: string | null;
  user_position: string | null;
  user_image: string | null;
  user_track: Track | null;
  category_code: CategoryCode | null;
  category_name: string;
  category_max: number;
  category_awarded: number;
  indicator_id: number;
  indicator_number: string | null;
  indicator_name: string;
  indicator_max: number;
  split_by_authors: boolean;
  sub_item_id: number | null;
  sub_item_letter: string | null;
  sub_item_label: string | null;
  per_author_cap: number | null;
  max_score: number;
  room: number;
  reviewer_name: string | null;
  reviewer_comment: string | null;
  reviewed_at: string | null;
  raw_score: number | null;
  awarded_score: number | null;
  scorer_name: string | null;
  scorer_comment: string | null;
  scored_at: string | null;
  files: ArizaFile[];
  has_pending_act: boolean;
};

export type ArizaEvent = { action: string; actor_name: string; comment: string | null; score: number | null; created_at: string };
export type ArizaDetail = Ariza & {
  events: ArizaEvent[];
  duplicates: { ariza_id: number; user_full_name: string; title: string; same_user: boolean }[];
};

export type Subject = {
  name: string;
  code: string | null;
  semester: string | null;
  training_types: string[];
  groups: string[];
  lessons_count: number;
};

export type TeacherProfile = {
  user_id: number;
  full_name: string;
  image_url: string | null;
  department_name: string | null;
  position_title: string | null;
  academic_degree_name: string | null;
  academic_rank_name: string | null;
  employee_number: string | null;
  track: Track | null;
  track_locked: boolean;
  degree_conflict: boolean;
  positions: { position: string | null; department: string | null; form: string | null; rate: string | null; is_teaching: boolean }[];
  subjects: Subject[];
  hemis_linked: boolean;
  synced_at: string | null;
  sync_error: string | null;
};

export type KpiSubItem = {
  id: number;
  letter: string | null;
  label: string;
  max_score: number;
  per_author_cap: number | null;
  awarded: number;
  room: number;
  leader_slot: LeaderSlot | null;
  leader_comment: string | null;
};

export type KpiIndicator = {
  id: number;
  number: string | null;
  name: string;
  max_score: number;
  awarded: number;
  room: number;
  split_by_authors: boolean;
  requires_file: boolean;
  /** Faqat tavsiya (a, b, c ...): nima yuklash mumkin. Hujjat bandga bitta umumiy yuklanadi. */
  hints: string[];
  sub_items: KpiSubItem[];
  arizalar: Ariza[];
};

export type KpiCategory = {
  id: number;
  code: CategoryCode | null;
  name: string;
  max_score: number;
  awarded: number;
  is_bonus: boolean;
  indicators: KpiIndicator[];
};

export type MyKpi = {
  period: string;
  profile: TeacherProfile;
  template_name: string | null;
  total_score: number;
  total_max: number;
  minimal_score: number | null;
  performance_group: "high" | "medium" | "low" | null;
  result_approved: boolean;
  deadline: string | null;
  can_submit: boolean;
  is_restricted: boolean;
  categories: KpiCategory[];
  other_arizalar: Ariza[];
};

export type Act = {
  id: number;
  number: string | null;
  kind: "ariza" | "recommendation";
  ariza_id: number | null;
  snapshot: Record<string, string | number | null>;
  reason: string;
  status: "pending" | "approved" | "rejected";
  requested_by_id: number;
  requested_by_name: string;
  requested_at: string;
  decided_by_name: string | null;
  decided_at: string | null;
  decision_comment: string | null;
  can_decide: boolean;
};

export type RecommendationRow = {
  user_id: number;
  full_name: string;
  department_name: string | null;
  position_title: string | null;
  image_url: string | null;
  track: Track | null;
  base_score: number;
  recommendation_id: number | null;
  score: number | null;
  comment: string | null;
  given_at: string | null;
  has_pending_act: boolean;
  /** Yillik natija tasdiqlangan: endi ball qo'yilmaydi. */
  is_final: boolean;
};

export type RecommendationSheet = {
  period: string;
  slot: LeaderSlot;
  max_score: number;
  open_from: string;
  open_until: string;
  is_open: boolean;
  rows: RecommendationRow[];
};

export type TemplateSubItem = { id?: number; letter: string | null; label: string; max_score: number; per_author_cap: number | null };
export type TemplateIndicator = {
  id?: number;
  number: string | null;
  name: string;
  max_score: number;
  split_by_authors: boolean;
  requires_file: boolean;
  hints?: string[];
  sub_items: TemplateSubItem[];
};
export type TemplateCategory = {
  id: number;
  code: CategoryCode | null;
  name: string;
  max_score: number;
  is_bonus_category: boolean;
  indicators: TemplateIndicator[];
};
export type TemplateSummary = {
  id: number;
  name: string;
  annex_code: string;
  academic_year: string;
  track: Track | null;
  is_active: boolean;
  total_max_score: number;
  teacher_count: number;
};
export type Template = TemplateSummary & { has_arizalar: boolean; categories: TemplateCategory[] };

export type Responsible = { category_code: CategoryCode; users: { id: number; full_name: string; email: string; department_name: string | null }[] };
export type PositionNorm = { title: string; minimal_score: number | null; teacher_count: number };

export type Overview = {
  period: string;
  teachers_titled: number;
  teachers_untitled: number;
  average_score: number | null;
  pipeline: { category_code: CategoryCode; submitted: number; returned: number; verified: number; scored: number }[];
  groups: { high: number; medium: number; low: number };
  pending_acts: number;
  active_correction_plans: number;
  active_force_majeure: number;
  sync_errors: number;
  unassigned_categories: CategoryCode[];
};

export type Badges = { unread: number; returned: number; review: number; score: number; acts: number; recommend: number; plans: number };
export const NOTIFICATION_GROUPS = ["documents", "scores", "plans", "acts", "system"] as const;
export type NotificationGroup = (typeof NOTIFICATION_GROUPS)[number];
export type NotificationPage = { items: AppNotification[]; has_more: boolean; unread: Record<NotificationGroup, number> };
export type AppNotification = {
  id: number;
  kind: string;
  group: NotificationGroup;
  params: Record<string, string | number>;
  href: string | null;
  created_at: string;
  is_read: boolean;
  /** Ish hali bajarilmagan: server bajarilgach o'zi o'chiradi. */
  needs_action: boolean;
};
