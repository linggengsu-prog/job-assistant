import { createStaticDemoApi } from './staticDemoApi'

export interface ApiEnvelope<T> {
  ok: boolean
  data: T
  error: {
    code: string
    message: string
    details?: unknown
  } | null
  meta?: {
    total?: number
    page?: number
    page_size?: number
    qualified_count?: number
    filtered_count?: number
  }
}

export interface HealthData {
  app_name: string
  version: string
  status: string
  sqlite_journal_mode: string
  boss_cli_found: boolean
  boss_cli_path: string
  ai_mode: 'agent' | 'openai_compatible' | 'ollama'
  demo_mode?: boolean
  counts: {
    jobs: number
    companies: number
    analyses: number
    tasks: number
  }
}

export interface BossRiskLockState {
  risk_locked: boolean
  locked_at: string | null
  reason: string | null
  platform_code: number | string | null
  unlock_command: string
}

export interface ParsedBossPage {
  title: string
  salary_raw: string
  city: string
  district: string
  experience: string
  education: string
  welfare_tags: string[]
  hr_name: string
  hr_title: string
  hr_active_status: string
  work_address: string
  jd_text: string
  company_name: string
  company_scale: string
  company_stage: string
  company_industry: string
  company_full_name: string
  legal_representative: string
  established_date: string
  company_type: string
  operating_status: string
  registered_capital: string
  page_updated_at: string
  source_url: string
  encrypt_job_id: string
  is_full_page: boolean
  is_login_wall: boolean
  noise_lines_removed: number
  warnings: string[]
}

export interface AutoCollectRiskAssessment {
  level: 'green' | 'yellow' | 'red'
  label: string
  score: number
  est_daily_requests: number
  reasons: string[]
  recommendation: string
}

export interface AutoCollectState {
  enabled: boolean
  interval_min: number
  per_run: number
  daily_cap: number
  start_hour: number
  end_hour: number
  keywords: string[]
  effective_keywords: string[]
  keywords_source: 'custom' | 'persona' | 'default'
  next_keyword: string
  today_count: number
  today_date: string
  last_run_at: string
  last_status: string
  next_run_at: string | null
  risk_locked: boolean
  running: boolean
  risk_assessment?: AutoCollectRiskAssessment
}

export interface DailyRecommendJob {
  job_id: number
  title: string
  company_name: string
  company_scale: string
  salary_raw: string
  city: string
  district: string
  experience: string
  education: string
  hr_active_status: string
  has_full_jd: boolean
  intel_status: 'none' | 'pending' | 'completed'
  verdict_light: 'green' | 'yellow' | 'red' | null
  total_score: number | null
  recommend_level: string | null
  summary: string
  highlights: string[]
  risks: string[]
}

export interface DailyRecommendState {
  enabled: boolean
  last_date: string
  ran_today: boolean
  last_run_at: string
  last_status: string
  risk_locked: boolean
  running: boolean
  total_fetched: number
  qualified_count: number
  filtered_count: number
  today_jobs: DailyRecommendJob[]
  pending_deep_eval_count: number
  agent_prompt: string
  auto_sync_kb?: boolean
  kb_available?: boolean
  last_kb_sync_at?: string
  last_kb_sync_summary?: string
}

export interface KbSyncResult {
  synced: boolean
  reason?: string
  message: string
  job_id?: number
  job_title?: string
  company_name?: string
  total_score?: number
  cards_written: Array<{
    category: string
    title: string
    filename: string
    path: string
  }>
}

export interface AutoCollectUpdatePayload {
  enabled: boolean
  interval_min: number
  per_run: number
  daily_cap: number
  keywords: string[]
  start_hour: number
  end_hour: number
}

export interface BossStatusData {
  connected: boolean
  auth_state: string
  summary: string
  error_code: string | null
  message: string
  recovery_action: string | null
  checks: Array<{
    name: string
    status: string
    detail: string
  }>
  live_checked: boolean
  risk_lock?: BossRiskLockState
  cdp_available?: boolean
  cdp_url?: string
  detail_cooldown_remaining?: number
}

export interface ProfileData {
  education: string
  target_city: string
  current_role: string
  current_industry: string
  salary_min: number
  salary_max: number
  target_directions: string[]
  strengths: string[]
  preferences: string
  profile_version: number
  updated_at?: string | null
}

export interface SettingsData {
  ai_mode: 'agent' | 'openai_compatible' | 'ollama'
  api_base_url: string
  has_api_key: boolean
  api_key_masked: string
  fast_model: string
  strong_model: string
  pii_redaction_enabled: boolean
  crawl_max_per_run: number
  crawl_delay_min_sec: number
  crawl_delay_max_sec: number
  prefer_cdp_browser: boolean
  cdp_url: string
  updated_at?: string | null
}

export interface SettingsUpdatePayload {
  ai_mode: 'agent' | 'openai_compatible' | 'ollama'
  api_base_url: string
  api_key?: string
  clear_api_key?: boolean
  fast_model: string
  strong_model: string
  pii_redaction_enabled: boolean
  crawl_max_per_run: number
  crawl_delay_min_sec: number
  crawl_delay_max_sec: number
  prefer_cdp_browser: boolean
  cdp_url: string
}

export interface TaskItem {
  id: number
  task_type: string
  status: string
  total_count: number
  processed_count: number
  error_code: string | null
  error_message: string | null
  created_at: string | null
  updated_at?: string | null
}

export interface TaskEventItem {
  id?: number
  task_id: number
  step: string
  level: string
  message: string
  payload?: Record<string, unknown>
  created_at: string | null
  task_status?: string
  processed_count?: number
  total_count?: number
  error_code?: string | null
  error_message?: string | null
}

export interface TaskDetailData extends TaskItem {
  params: Record<string, unknown>
  events: TaskEventItem[]
}

export interface BossSearchPayload {
  keywords: string[]
  city: string
  salary?: string
  experience?: string
  education?: string
  industry?: string
  scale?: string
  stage?: string
  job_type?: string
  welfare?: string
  active?: string
  max_pages: number
  max_results?: number
  fetch_details: boolean
  no_cache: boolean
}

export interface FunnelStageItem {
  stage: string
  count: number
}

export interface QuadrantPoint {
  job_id: number
  title: string
  company_name: string
  district: string
  salary_raw: string
  salary_min: number | null
  salary_max: number | null
  salary_mid_k: number | null
  total_score: number
  completeness_pct: number
  recommend_level: string
  verdict_light: 'green' | 'yellow' | 'red' | 'none'
  has_full_jd: boolean
  hr_active_status: string
}

export interface TopPickItem {
  job_id: number
  title: string
  company_name: string
  salary_raw: string
  total_score: number
  verdict_light: 'green' | 'yellow' | 'red' | 'none'
  has_full_jd: boolean
}

export interface OverviewAnalytics {
  funnel: FunnelStageItem[]
  quadrant_points: QuadrantPoint[]
  district_distribution: Array<{ name: string; count: number }>
  verdict_distribution: { green: number; yellow: number; red: number; none: number }
  top_picks: TopPickItem[]
}

export interface WorkspaceHealth {
  persona_id: number | null
  persona_name: string
  persona_version?: number
  resume_id: number | null
  resume_name?: string
  resume_drifted: boolean
  resume_hash_current: string
  resume_hash_indexed: string
  total_jobs: number
  qualified_count: number
  filtered_count: number
  manual_rescued_count: number
  analyzed_count: number
  stale_analyses_count: number
  needs_cold_start: boolean
  cold_start_threshold: number
  boss_search_links: Array<{ keyword: string; city: string; url: string }>
  agent_cold_start_prompt: string
}

export interface BossListParsedItem {
  title: string
  company_name: string
  salary_raw: string
  city: string
  district: string
  experience: string
  education: string
  company_scale: string
  company_industry: string
  company_stage: string
  welfare_tags: string[]
  hr_name: string
  hr_title: string
  hr_active_status: string
  jd_text: string
  source_tag?: string
}

export interface BatchIngestResult {
  total: number
  new_count: number
  updated_count: number
  skipped_count: number
  job_ids: number[]
  errors: string[]
  parsed_count?: number
  skipped_blocks?: number
  filename?: string
  mapped_fields?: Record<string, string>
  skipped_rows?: number
}

export interface RecalibrateRunResult {
  persona_id: number
  persona_name: string
  old_version: number
  new_version: number
  resume_hash_changed: boolean
  synced_resume_hash: string
  rescreen_counts: {
    total: number
    qualified: number
    filtered: number
    manual_rescued: number
    persona_id: number
  }
  diff: {
    newly_qualified_count: number
    newly_filtered_count: number
    kept_qualified_count: number
    kept_filtered_count: number
    newly_qualified: Array<{ id: number; title: string; company: string; salary: string }>
    newly_filtered: Array<{ id: number; title: string; company: string; salary: string; reason: string }>
  }
  skill_tokens_count: number
  skill_tokens_sample: string[]
  coverage_board: Array<{
    job_id: number
    title: string
    company: string
    salary_raw: string
    has_full_jd: boolean
    coverage_pct: number
    matched_skills: string[]
    missing_jd_terms: string[]
  }>
  agent_re_eval_prompt: string
  workspace_health: WorkspaceHealth
}

export interface OverviewData {
  total_jobs: number
  qualified_jobs: number
  filtered_jobs: number
  full_jd_jobs: number
  analyzed_jobs: number
  high_match_jobs: number
  favorite_jobs: number
  pending_analysis_jobs: number
  qualified_intel_completed?: number
  qualified_strong_match?: number
  qualified_green_light?: number
  resumes_count: number
  personas_count: number
  pending_company_intels: number
  analytics?: OverviewAnalytics
  active_persona: {
    id: number
    name: string
    positioning_summary: string
    recommended_keywords: string[]
  } | null
  ai_mode: 'agent' | 'openai_compatible' | 'ollama'
  has_api_key: boolean
  profile_summary: {
    education: string
    target_city: string
    current_role: string
    current_industry: string
    salary_min: number
    salary_max: number
    target_directions: string[]
    profile_version: number
  }
  recent_tasks: TaskItem[]
  workspace_health?: WorkspaceHealth
}

export type JobActionStatus = 'none' | 'favorite' | 'ignored' | 'pending_analysis'

export interface WorkContentBreakdown {
  daily_tasks?: string[]
  core_deliverables?: string[]
  hidden_reality?: string
  jd_source?: 'full_jd' | 'summary_only'
}

export interface RequirementMatchItem {
  requirement: string
  status: 'met' | 'partial' | 'gap'
  my_evidence: string
  advice: string
}

export interface JobAnalysisSummary {
  id: number
  total_score: number
  completeness_pct: number
  recommend_level: string
  persona_id?: number
  persona_name?: string
  salary_score: number | null
  growth_score: number | null
  match_score: number | null
  stability_score: number | null
  wlb_score: number | null
  summary: string
  strengths?: string[]
  weaknesses?: string[]
  risks?: string[]
  interview_questions?: string[]
  unknown_fields: string[]
  work_content?: WorkContentBreakdown
  requirements_matrix?: RequirementMatchItem[]
  source_engine: string
  created_at: string | null
}

export interface JobItem {
  id: number
  platform: string
  encrypt_job_id?: string | null
  security_id?: string | null
  title: string
  company: {
    id: number
    name: string
    scale: string
    industry: string
    stage: string
    info_source: string
    intel_status?: 'none' | 'pending' | 'completed'
    intel_verdict_light?: 'green' | 'yellow' | 'red' | null
  } | null
  city: string
  district: string
  salary_raw: string
  salary_min: number | null
  salary_max: number | null
  education: string
  experience: string
  welfare_tags: string[]
  hr_active_status: string
  source_url: string
  published_at: string | null
  action_status: JobActionStatus
  action_note: string
  screen_status: 'qualified' | 'filtered' | 'manual_rescued'
  filter_reasons: string[]
  has_full_jd: boolean
  latest_analysis: JobAnalysisSummary | null
  last_seen_at: string | null
}

export interface JobDetailData extends JobItem {
  jd_text: string
  hr_name: string
  hr_title: string
  content_hash: string
  latest_delivery?: {
    id: number
    status: DeliveryStatus
    sent_at: string | null
    resume_version_id: number | null
  } | null
  analyses: Array<
    JobAnalysisSummary & {
      strengths: string[]
      weaknesses: string[]
      risks: string[]
      interview_questions: string[]
    }
  >
}

export interface AnalysisRecord {
  id: number
  job_id: number
  job_title: string
  company_id: number | null
  company_name: string
  company_intel_status: 'none' | 'pending' | 'completed'
  company_verdict_light?: 'green' | 'yellow' | 'red' | null
  salary_raw: string
  city: string
  profile_version: number
  persona_id: number
  persona_name: string
  salary_score: number | null
  growth_score: number | null
  match_score: number | null
  stability_score: number | null
  wlb_score: number | null
  total_score: number
  completeness_pct: number
  recommend_level: string
  summary: string
  strengths: string[]
  weaknesses: string[]
  risks: string[]
  interview_questions: string[]
  unknown_fields: string[]
  work_content?: WorkContentBreakdown
  requirements_matrix?: RequirementMatchItem[]
  source_engine: string
  created_at: string | null
}

export interface ResumeItem {
  id: number
  name: string
  file_name: string
  file_type: string
  text_length: number
  preview: string
  content_hash: string
  is_primary: boolean
  has_original_file?: boolean
  original_file_ext?: string
  editable_slots_count?: number
  locked_slots_count?: number
  personas_count: number
  raw_text?: string
  created_at: string | null
  updated_at: string | null
}

export interface PersonaItem {
  id: number
  resume_id: number | null
  name: string
  positioning_summary: string
  core_strengths: Array<{ skill: string; evidence: string }>
  target_job_families: Array<{
    family_name: string
    reason: string
    search_keywords: string[]
  }>
  avoid_red_flags: string[]
  recommended_keywords: string[]
  target_city: string
  salary_min: number
  salary_max: number
  experience_tier: 'entry' | 'junior' | 'mid' | 'senior'
  graduation_year: string
  major_category: 'media_biz' | 'engineering' | 'tech' | 'general'
  custom_red_flags: string[]
  persona_version: number
  source_resume_hash?: string
  source_engine: string
  is_active: boolean
  created_at: string | null
  updated_at: string | null
}

export interface PersonaSettingsPayload {
  name: string
  target_city: string
  salary_min: number
  salary_max: number
  experience_tier: 'entry' | 'junior' | 'mid' | 'senior'
  graduation_year: string
  major_category: 'media_biz' | 'engineering' | 'tech' | 'general'
  custom_red_flags: string[]
}

export interface CompanyIntelData {
  company_id: number
  company_name: string
  scale: string
  industry: string
  stage: string
  city: string
  info_source: string
  status: 'none' | 'pending' | 'completed'
  official_facts: string[]
  public_findings: Array<{ fact: string; source_name: string; source_url: string }>
  reputation_signals: Array<{
    summary: string
    source_name: string
    source_url: string
    verified: boolean
  }>
  risk_alerts: string[]
  unknown_items: string[]
  hr_verify_questions: string[]
  business_model?: string
  work_environment?: string
  verdict_light?: 'green' | 'yellow' | 'red'
  icebreaker_scripts?: string[]
  overall_assessment: string
  source_engine: string
  updated_at: string | null
  agent_prompt?: string
}

export interface TriggerAnalysisResult {
  mode: string
  persona_id: number
  persona_name: string
  queued_job_ids: number[]
  skipped_cached_ids: number[]
  agent_prompt: string | null
  created_count: number
}

export interface BackupFile {
  filename: string
  size_bytes: number
  created_at: string
}

export interface ResumeDiffSegment {
  op: 'equal' | 'delete' | 'insert'
  text: string
}

export interface ResumeDiffRow {
  type: 'equal' | 'replace' | 'delete' | 'insert'
  left_line_no: number | null
  left_text: string
  right_line_no: number | null
  right_text: string
  left_segments: ResumeDiffSegment[]
  right_segments: ResumeDiffSegment[]
}

export interface ResumeDiffStats {
  added_lines: number
  removed_lines: number
  changed_lines: number
  unchanged_lines: number
  similarity_pct: number
}

export interface ResumeDiffData {
  stats: ResumeDiffStats
  rows: ResumeDiffRow[]
}

export interface TruthfulnessAudit {
  passed_basic_check: boolean
  new_numbers_to_verify: string[]
  message: string
}

export interface ResumeChangeHighlight {
  section: string
  before_hint: string
  after_hint: string
  reason: string
}

export type ResumeVersionStatus = 'draft' | 'ready' | 'archived'

export interface ResumeVersionItem {
  id: number
  base_resume_id: number
  base_resume_name: string
  persona_id: number | null
  job_id: number | null
  job_title: string
  version_name: string
  target_role: string
  target_company: string
  tailored_text: string
  change_highlights: ResumeChangeHighlight[]
  matched_keywords: string[]
  unmatched_gaps: string[]
  truthfulness_checklist: string[]
  preserve_original_layout?: boolean
  has_original_docx?: boolean
  exported_docx_path?: string
  exported_pdf_path?: string
  status: ResumeVersionStatus
  source_engine: 'agent' | 'openai_compatible' | 'ollama' | 'local_rule' | 'manual'
  note: string
  diff_stats: ResumeDiffStats
  truthfulness_audit: TruthfulnessAudit
  created_at: string | null
  updated_at: string | null
}

export type DeliveryStatus =
  | 'pending_confirm'
  | 'greeted'
  | 'chatting'
  | 'resume_sent'
  | 'interview'
  | 'offer'
  | 'closed'
  | 'failed'

export interface DeliveryRecordItem {
  id: number
  job_id: number
  job_title: string
  company_name: string
  salary_raw: string
  city: string
  district: string
  source_url: string
  has_boss_ids: boolean
  persona_id: number | null
  resume_version_id: number | null
  resume_version_name: string
  preserve_original_layout: boolean
  status: DeliveryStatus
  greeting_message: string
  attachment_docx_path: string
  attachment_pdf_path: string
  has_docx_file: boolean
  has_pdf_file: boolean
  boss_greet_result: {
    ok?: boolean
    error_code?: string | null
    error_message?: string | null
    recovery_action?: string | null
  }
  sent_at: string | null
  note: string
  created_at: string | null
  updated_at: string | null
}

export interface DeliveryListData {
  items: DeliveryRecordItem[]
  counts: {
    total: number
    pending_confirm: number
    greeted: number
    chatting: number
    resume_sent: number
    interview: number
    offer: number
    closed: number
    failed: number
  }
  risk_lock: BossRiskLockState
  greet_cooldown_remaining: number
}

export interface ResumeVersionDetail extends ResumeVersionItem {
  base_text: string
  diff: ResumeDiffData
}

export interface TailorResumeResult {
  mode: string
  base_resume_id?: number
  base_resume_name?: string
  job_id?: number
  job_title?: string
  company_name?: string
  suggested_matched_keywords?: string[]
  suggested_unmatched_gaps?: string[]
  agent_prompt: string | null
  version: ResumeVersionDetail | null
  diff?: ResumeDiffData
  truthfulness_audit?: TruthfulnessAudit
}

export interface SimilarJobFamilyItem {
  family_name: string
  category_tag: string
  match_score_hint: number
  source_basis: string
  reason: string
  expected_salary_band: string
  existing_sample_count: number
  new_keywords_count: number
  suggested_keywords: Array<{ keyword: string; is_new: boolean }>
}

export interface SimilarJobsDiscoveryData {
  persona_id: number | null
  persona_name: string
  seed_job_count: number
  seed_job_highlights: string[]
  existing_keywords_count: number
  families: SimilarJobFamilyItem[]
  agent_prompt: string
}

export class ApiError extends Error {
  code: string
  status: number

  constructor(code: string, message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.status = status
  }
}

async function request<T>(
  path: string,
  init?: RequestInit
): Promise<{ data: T; meta?: ApiEnvelope<T>['meta'] }> {
  const res = await fetch(path, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    ...init,
  })

  const json = (await res.json().catch(() => null)) as ApiEnvelope<T> | null
  if (!res.ok || !json || !json.ok) {
    throw new ApiError(
      json?.error?.code ?? `HTTP_${res.status}`,
      json?.error?.message ?? `请求失败（状态码 ${res.status}）`,
      res.status
    )
  }
  return { data: json.data, meta: json.meta }
}

export const IS_STATIC_DEMO = import.meta.env.VITE_STATIC_DEMO === 'true'

const remoteApi = {
  health: () => request<HealthData>('/api/health').then((r) => r.data),
  bossStatus: (live = false) =>
    request<BossStatusData>(`/api/boss/status?live=${live ? 'true' : 'false'}`).then(
      (r) => r.data
    ),
  launchBossLoginBrowser: () =>
    request<{ launched: boolean; mode: string; login_url: string; message: string }>(
      '/api/boss/launch-login-browser',
      { method: 'POST' }
    ).then((r) => r.data),
  syncBossCdpLogin: () =>
    request<{ synced: boolean; login_url: string; message: string }>(
      '/api/boss/sync-cdp-login',
      { method: 'POST' }
    ).then((r) => r.data),
  getAutoCollect: () =>
    request<AutoCollectState>('/api/auto-collect').then((r) => r.data),
  updateAutoCollect: (payload: AutoCollectUpdatePayload) =>
    request<AutoCollectState>('/api/auto-collect', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }).then((r) => r.data),
  runAutoCollectNow: () =>
    request<{
      result: { ran: boolean; ok?: boolean; message: string; reason?: string }
      state: AutoCollectState
    }>('/api/auto-collect/run-now', { method: 'POST' }).then((r) => r.data),
  getDailyRecommend: () =>
    request<DailyRecommendState>('/api/daily-recommend').then((r) => r.data),
  updateDailyRecommend: (payload: { enabled: boolean; auto_sync_kb?: boolean }) =>
    request<DailyRecommendState>('/api/daily-recommend', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }).then((r) => r.data),
  syncJobToKb: (jobId?: number) =>
    request<{ sync_result: KbSyncResult; state: DailyRecommendState }>(
      '/api/daily-recommend/sync-kb',
      {
        method: 'POST',
        body: JSON.stringify({ job_id: jobId ?? null }),
      }
    ).then((r) => r.data),
  checkDailyRecommendCatchup: () =>
    request<{
      result: { ran: boolean; ok?: boolean; message: string; reason?: string }
      state: DailyRecommendState
    }>('/api/daily-recommend/check-catchup', { method: 'POST' }).then((r) => r.data),
  runDailyRecommendNow: () =>
    request<{
      result: { ran: boolean; ok?: boolean; message: string; reason?: string }
      state: DailyRecommendState
    }>('/api/daily-recommend/run-now', { method: 'POST' }).then((r) => r.data),
  overview: () => request<OverviewData>('/api/overview').then((r) => r.data),
  getProfile: () => request<ProfileData>('/api/profile').then((r) => r.data),
  updateProfile: (payload: Omit<ProfileData, 'profile_version' | 'updated_at'>) =>
    request<ProfileData>('/api/profile', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }).then((r) => r.data),
  getSettings: () => request<SettingsData>('/api/settings').then((r) => r.data),
  updateSettings: (payload: SettingsUpdatePayload) =>
    request<SettingsData>('/api/settings', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }).then((r) => r.data),
  listJobs: (params: Record<string, string | number | boolean | undefined>) => {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '') {
        qs.set(k, String(v))
      }
    })
    return request<JobItem[]>(`/api/jobs?${qs.toString()}`)
  },
  getJobDetail: (jobId: number) =>
    request<JobDetailData>(`/api/jobs/${jobId}`).then((r) => r.data),
  refreshJobDetail: (jobId: number) =>
    request<JobDetailData>(`/api/jobs/${jobId}/detail`, {
      method: 'POST',
    }).then((r) => r.data),
  saveManualJd: (jobId: number, jd_text: string, hr_active_status?: string) =>
    request<JobDetailData>(`/api/jobs/${jobId}/jd`, {
      method: 'POST',
      body: JSON.stringify({ jd_text, hr_active_status }),
    }).then((r) => r.data),
  pasteJobPage: (jobId: number, raw_text: string, source_url = '') =>
    request<{
      job: JobDetailData
      parsed: ParsedBossPage
      extracted_fields: string[]
      warnings?: string[]
    }>(`/api/jobs/${jobId}/paste-page`, {
      method: 'POST',
      body: JSON.stringify({ raw_text, source_url }),
    }).then((r) => r.data),
  parsePastePreview: (raw_text: string, source_url = '') =>
    request<{ parsed: ParsedBossPage }>('/api/jobs/parse-preview', {
      method: 'POST',
      body: JSON.stringify({ raw_text, source_url }),
    }).then((r) => r.data),
  openBossUrl: (url: string) =>
    request<{ opened_in_cdp: boolean; url: string; message: string }>(
      '/api/boss/open-url',
      {
        method: 'POST',
        body: JSON.stringify({ url }),
      }
    ).then((r) => r.data),
  importPastedJob: (raw_text: string, source_url = '') =>
    request<{
      job: JobDetailData
      created: boolean
      parsed: ParsedBossPage
      warnings?: string[]
    }>('/api/jobs/import-paste', {
      method: 'POST',
      body: JSON.stringify({ raw_text, source_url }),
    }).then((r) => r.data),
  previewBossListPaste: (raw_text: string, default_city = '') =>
    request<{
      items: BossListParsedItem[]
      parsed_count: number
      skipped_blocks: number
    }>('/api/jobs/import-list-preview', {
      method: 'POST',
      body: JSON.stringify({ raw_text, default_city }),
    }).then((r) => r.data),
  importBossListPaste: (raw_text: string, default_city = '', source_platform = 'zhipin') =>
    request<BatchIngestResult>('/api/jobs/import-list', {
      method: 'POST',
      body: JSON.stringify({ raw_text, default_city, source_platform }),
    }).then((r) => r.data),
  importJobsTable: async (file: File, defaultCity = '', defaultPlatform = 'manual_table') => {
    const fd = new FormData()
    fd.append('file', file)
    if (defaultCity.trim()) fd.append('default_city', defaultCity.trim())
    if (defaultPlatform.trim()) fd.append('default_platform', defaultPlatform.trim())
    const res = await fetch('/api/jobs/import-table', { method: 'POST', body: fd })
    const json = (await res.json().catch(() => null)) as ApiEnvelope<BatchIngestResult> | null
    if (!res.ok || !json || !json.ok) {
      throw new ApiError(
        json?.error?.code ?? `HTTP_${res.status}`,
        json?.error?.message ?? '导入表格失败',
        res.status
      )
    }
    return json.data
  },
  getJobsImportTemplateUrl: () => '/api/jobs/import-template.csv',
  getRecalibrateStatus: (personaId?: number | null) =>
    request<WorkspaceHealth>(
      personaId ? `/api/recalibrate/status?persona_id=${personaId}` : '/api/recalibrate/status'
    ).then((r) => r.data),
  runRecalibrate: (payload?: {
    persona_id?: number | null
    sync_resume_hash?: boolean
    bump_version?: boolean
  }) =>
    request<RecalibrateRunResult>('/api/recalibrate/run', {
      method: 'POST',
      body: JSON.stringify({
        persona_id: payload?.persona_id ?? null,
        sync_resume_hash: payload?.sync_resume_hash ?? true,
        bump_version: payload?.bump_version ?? true,
      }),
    }).then((r) => r.data),
  startBossSearch: (payload: BossSearchPayload) =>
    request<TaskItem>('/api/jobs/search', {
      method: 'POST',
      body: JSON.stringify(payload),
    }).then((r) => r.data),
  updateJobAction: (jobId: number, status: JobActionStatus, note = '') =>
    request<{ job_id: number; status: JobActionStatus; note: string }>(
      `/api/jobs/${jobId}/action`,
      {
        method: 'POST',
        body: JSON.stringify({ status, note }),
      }
    ).then((r) => r.data),
  rescreenJobs: () =>
    request<{ total: number; qualified: number; filtered: number; manual_rescued: number }>(
      '/api/jobs/rescreen',
      { method: 'POST' }
    ).then((r) => r.data),
  updateJobScreen: (jobId: number, screen_status: 'manual_rescued' | 'filtered') =>
    request<{ job_id: number; screen_status: string; filter_reasons: string[] }>(
      `/api/jobs/${jobId}/screen`,
      {
        method: 'POST',
        body: JSON.stringify({ screen_status }),
      }
    ).then((r) => r.data),
  listAnalyses: (personaId?: number | null) =>
    request<AnalysisRecord[]>(
      personaId !== undefined && personaId !== null
        ? `/api/analyses?persona_id=${personaId}`
        : '/api/analyses'
    ),
  triggerAnalyses: (jobIds: number[], personaId?: number | null, force = false) =>
    request<TriggerAnalysisResult>('/api/analyses/trigger', {
      method: 'POST',
      body: JSON.stringify({
        job_ids: jobIds,
        persona_id: personaId ?? null,
        force,
      }),
    }).then((r) => r.data),
  listResumes: () => request<ResumeItem[]>('/api/resumes').then((r) => r.data),
  getResume: (id: number) =>
    request<ResumeItem>(`/api/resumes/${id}`).then((r) => r.data),
  createResume: (payload: { name: string; raw_text: string; is_primary?: boolean }) =>
    request<ResumeItem>('/api/resumes', {
      method: 'POST',
      body: JSON.stringify(payload),
    }).then((r) => r.data),
  uploadResume: async (file: File, name = '', isPrimary = false) => {
    const fd = new FormData()
    fd.append('file', file)
    if (name.trim()) fd.append('name', name.trim())
    fd.append('is_primary', isPrimary ? 'true' : 'false')
    const res = await fetch('/api/resumes/upload', { method: 'POST', body: fd })
    const json = (await res.json().catch(() => null)) as ApiEnvelope<ResumeItem> | null
    if (!res.ok || !json || !json.ok) {
      throw new ApiError(
        json?.error?.code ?? `HTTP_${res.status}`,
        json?.error?.message ?? '上传解析失败',
        res.status
      )
    }
    return json.data
  },
  deleteResume: (id: number) =>
    request<{ deleted_id: number }>(`/api/resumes/${id}`, {
      method: 'DELETE',
    }).then((r) => r.data),
  extractPersona: (resumeId: number) =>
    request<{
      mode: string
      resume_id: number
      agent_prompt: string | null
      persona: PersonaItem | null
    }>(`/api/resumes/${resumeId}/extract-persona`, {
      method: 'POST',
    }).then((r) => r.data),
  listPersonas: () => request<PersonaItem[]>('/api/personas').then((r) => r.data),
  activatePersona: (id: number) =>
    request<PersonaItem>(`/api/personas/${id}/activate`, {
      method: 'POST',
    }).then((r) => r.data),
  updatePersona: (id: number, payload: PersonaSettingsPayload) =>
    request<{
      persona: PersonaItem
      rescreen_counts: {
        total: number
        qualified: number
        filtered: number
        manual_rescued: number
      }
    }>(`/api/personas/${id}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }).then((r) => r.data),
  deletePersona: (id: number) =>
    request<{ deleted_id: number }>(`/api/personas/${id}`, {
      method: 'DELETE',
    }).then((r) => r.data),
  getCompanyIntel: (companyId: number) =>
    request<CompanyIntelData>(`/api/companies/${companyId}/intel`).then((r) => r.data),
  requestCompanyIntel: (companyId: number) =>
    request<CompanyIntelData>(`/api/companies/${companyId}/intel/request`, {
      method: 'POST',
    }).then((r) => r.data),
  listTasks: () => request<TaskItem[]>('/api/tasks'),
  getTaskDetail: (taskId: number) =>
    request<TaskDetailData>(`/api/tasks/${taskId}`).then((r) => r.data),
  controlTask: (taskId: number, action: 'pause' | 'resume' | 'cancel') =>
    request<{ task_id: number; action: string; status: string }>(
      `/api/tasks/${taskId}/control`,
      {
        method: 'POST',
        body: JSON.stringify({ action }),
      }
    ).then((r) => r.data),
  listBackups: () => request<BackupFile[]>('/api/backups').then((r) => r.data),
  createBackup: () =>
    request<BackupFile>('/api/backup', { method: 'POST' }).then((r) => r.data),
  restoreBackup: (filename: string) =>
    request<{ restored_from: string; safety_backup: string }>('/api/backup/restore', {
      method: 'POST',
      body: JSON.stringify({ filename }),
    }).then((r) => r.data),
  // V2.0 AI 简历定向改写中心
  listResumeVersions: (params?: {
    base_resume_id?: number
    job_id?: number
    status?: string
  }) => {
    const qs = new URLSearchParams()
    if (params?.base_resume_id) qs.set('base_resume_id', String(params.base_resume_id))
    if (params?.job_id) qs.set('job_id', String(params.job_id))
    if (params?.status && params.status !== 'all') qs.set('status', params.status)
    const suffix = qs.toString() ? `?${qs.toString()}` : ''
    return request<ResumeVersionItem[]>(`/api/resume-versions${suffix}`).then((r) => r.data)
  },
  getResumeVersion: (id: number) =>
    request<ResumeVersionDetail>(`/api/resume-versions/${id}`).then((r) => r.data),
  tailorResume: (payload: {
    job_id: number
    base_resume_id?: number
    persona_id?: number
    create_local_draft?: boolean
  }) =>
    request<TailorResumeResult>('/api/resume-versions/tailor', {
      method: 'POST',
      body: JSON.stringify(payload),
    }).then((r) => r.data),
  createResumeVersion: (payload: {
    base_resume_id: number
    job_id?: number | null
    persona_id?: number | null
    version_name: string
    target_role?: string
    target_company?: string
    tailored_text: string
    status?: ResumeVersionStatus
    source_engine?: 'agent' | 'openai_compatible' | 'ollama' | 'local_rule' | 'manual'
    note?: string
  }) =>
    request<ResumeVersionDetail>('/api/resume-versions', {
      method: 'POST',
      body: JSON.stringify(payload),
    }).then((r) => r.data),
  updateResumeVersion: (
    id: number,
    payload: {
      version_name: string
      target_role?: string
      target_company?: string
      tailored_text: string
      status: ResumeVersionStatus
      note?: string
    }
  ) =>
    request<ResumeVersionDetail>(`/api/resume-versions/${id}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }).then((r) => r.data),
  deleteResumeVersion: (id: number) =>
    request<{ deleted_id: number }>(`/api/resume-versions/${id}`, {
      method: 'DELETE',
    }).then((r) => r.data),
  getResumeVersionPreviewUrl: (id: number, maskPii = false) =>
    `/api/resume-versions/${id}/preview-html?mask_pii=${maskPii ? 1 : 0}`,
  getResumeVersionExportUrl: (id: number, format: 'docx' | 'pdf', maskPii = false) =>
    `/api/resume-versions/${id}/export/${format}?mask_pii=${maskPii ? 1 : 0}`,
  // V2.0 相近岗位动态发现
  getSimilarJobsDiscovery: (personaId?: number | null) =>
    request<SimilarJobsDiscoveryData>(
      personaId ? `/api/discovery/similar-jobs?persona_id=${personaId}` : '/api/discovery/similar-jobs'
    ).then((r) => r.data),
  applyDiscoveryKeywords: (
    keywords: string[],
    target: 'persona' | 'auto_collect' | 'both' = 'auto_collect'
  ) =>
    request<{
      added_to_persona: string[]
      added_to_auto_collect: string[]
      requested_keywords: string[]
    }>('/api/discovery/apply-keywords', {
      method: 'POST',
      body: JSON.stringify({ keywords, target }),
    }).then((r) => r.data),
  // V2.1 原件存档与人工确认投递队列
  attachResumeFile: async (resumeId: number, file: File, syncText = false) => {
    const fd = new FormData()
    fd.append('file', file)
    fd.append('sync_text', syncText ? 'true' : 'false')
    const res = await fetch(`/api/resumes/${resumeId}/attach-file`, {
      method: 'POST',
      body: fd,
    })
    const json = (await res.json().catch(() => null)) as ApiEnvelope<ResumeItem> | null
    if (!res.ok || !json || !json.ok) {
      throw new ApiError(
        json?.error?.code ?? `HTTP_${res.status}`,
        json?.error?.message ?? '绑定原件失败',
        res.status
      )
    }
    return json.data
  },
  getResumeOriginalDownloadUrl: (resumeId: number) =>
    `/api/resumes/${resumeId}/download-original`,
  listDeliveries: (params?: { status?: string; job_id?: number }) => {
    const qs = new URLSearchParams()
    if (params?.status && params.status !== 'all') qs.set('status', params.status)
    if (params?.job_id) qs.set('job_id', String(params.job_id))
    const suffix = qs.toString() ? `?${qs.toString()}` : ''
    return request<DeliveryListData>(`/api/deliveries${suffix}`).then((r) => r.data)
  },
  prepareDelivery: (payload: {
    job_id: number
    resume_version_id?: number
    greeting_message?: string
  }) =>
    request<{
      delivery: DeliveryRecordItem
      layout_mode: string
      already_delivered_warning: boolean
    }>('/api/deliveries/prepare', {
      method: 'POST',
      body: JSON.stringify(payload),
    }).then((r) => r.data),
  updateDelivery: (
    deliveryId: number,
    payload: {
      greeting_message?: string
      resume_version_id?: number
      status?: DeliveryStatus
      note?: string
    }
  ) =>
    request<DeliveryRecordItem>(`/api/deliveries/${deliveryId}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }).then((r) => r.data),
  confirmSendDelivery: (
    deliveryId: number,
    payload: { greeting_message?: string; force_resend?: boolean }
  ) =>
    request<{
      sent: boolean
      message: string
      error_code?: string | null
      recovery_action?: string | null
      delivery: DeliveryRecordItem
    }>(`/api/deliveries/${deliveryId}/confirm-send`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }).then((r) => r.data),
  openDeliveryFolder: (deliveryId: number, fileType: 'pdf' | 'docx' = 'pdf') =>
    request<{ opened: boolean; path?: string; demo_mode?: boolean; message?: string }>(
      `/api/deliveries/${deliveryId}/open-folder?file_type=${fileType}`,
      { method: 'POST' }
    ).then((r) => r.data),
  deleteDelivery: (deliveryId: number) =>
    request<{ deleted_id: number }>(`/api/deliveries/${deliveryId}`, {
      method: 'DELETE',
    }).then((r) => r.data),
  getExportUrl: (format: 'json' | 'csv') => `/api/export?format=${format}`,
}

export const api: typeof remoteApi = IS_STATIC_DEMO
  ? (createStaticDemoApi() as typeof remoteApi)
  : remoteApi

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

export function formatTime(iso?: string | null): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString('zh-CN', { hour12: false })
}

export function aiModeLabel(mode?: string): string {
  switch (mode) {
    case 'openai_compatible':
      return '外接 API'
    case 'ollama':
      return '本地 Ollama'
    default:
      return 'Agent 协同'
  }
}

export function taskStatusLabel(status?: string): string {
  switch (status) {
    case 'running':
      return '执行中'
    case 'paused':
      return '已暂停'
    case 'completed':
      return '已完成'
    case 'cancelled':
      return '已取消'
    case 'failed':
      return '已停止/失败'
    default:
      return status || '未知'
  }
}

export function actionStatusLabel(status: JobActionStatus): string {
  switch (status) {
    case 'favorite':
      return '已收藏'
    case 'pending_analysis':
      return '待分析'
    case 'ignored':
      return '已忽略'
    default:
      return '未标记'
  }
}
