export const API_BASE = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export type Config = {
  region: string;
  allowed_instance_types: string[];
  instance_count: { min: number; max: number };
  volume_gb: { min: number; max: number };
};

export type SchemaProperty = {
  type: string;
  enum?: string[];
  default?: unknown;
  minimum?: number;
  maximum?: number;
};

export type Profile = {
  name: string;
  default_port: number;
  schema: { type: string; properties: Record<string, SchemaProperty> };
};

export type ProfileSelection = Record<string, Record<string, unknown>>;

export type InboundRule = { port: number; cidr: string };

export type GroupSummary = {
  id: string;
  name: string;
  status: string;
  instance_count: number;
  created_at: string;
};

export type RunResult = {
  status: string;
  exit_code: number | null;
  output: string;
  reason: string | null;
};

export type Instance = {
  id: string;
  ordinal: number;
  state: string;
  instance_id: string | null;
  private_ip: string | null;
  public_ip: string | null;
  last_result: RunResult | null;
};

export type GroupDetail = GroupSummary & {
  latest_job_id: string | null;
  instance_type: string;
  volume_gb: number;
  inbound_rules: InboundRule[];
  profiles: ProfileSelection;
  instances: Instance[];
};

export type CreateGroupBody = {
  name: string;
  instance_type: string;
  instance_count: number;
  volume_gb: number;
  inbound_rules: InboundRule[];
  profiles: ProfileSelection;
};

export type JobSummary = {
  id: string;
  group_id: string;
  type: string;
  status: string;
  log: string;
  created_at: string;
  finished_at: string | null;
};

export type JobDetail = JobSummary;

export class ApiError extends Error {
  field?: string;
  jobId?: string;

  constructor(message: string, field?: string, jobId?: string) {
    super(message);
    this.field = field;
    this.jobId = jobId;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, init);
  if (!response.ok) {
    let field: string | undefined;
    let jobId: string | undefined;
    let message = `request failed with ${response.status}`;
    try {
      const body = await response.json();
      if (body?.detail && typeof body.detail === "object") {
        field = body.detail.field;
        jobId = body.detail.job_id;
        message = body.detail.message ?? message;
      } else if (typeof body?.detail === "string") {
        message = body.detail;
      }
    } catch {
      // keep the status-based message
    }
    throw new ApiError(message, field, jobId);
  }
  return response.json() as Promise<T>;
}

export function getConfig(): Promise<Config> {
  return request<Config>("/api/config");
}

export function getProfiles(): Promise<Profile[]> {
  return request<Profile[]>("/api/profiles");
}

export function getGroups(): Promise<GroupSummary[]> {
  return request<GroupSummary[]>("/api/groups");
}

export function getGroup(id: string): Promise<GroupDetail> {
  return request<GroupDetail>(`/api/groups/${id}`);
}

export function getJobs(): Promise<JobSummary[]> {
  return request<JobSummary[]>("/api/jobs");
}

export function getJob(id: string): Promise<JobDetail> {
  return request<JobDetail>(`/api/jobs/${id}`);
}

function post(path: string, body?: unknown): Promise<{ job_id: string }> {
  return request<{ job_id: string }>(path, {
    method: "POST",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

export function rerunGroup(id: string): Promise<{ job_id: string }> {
  return post(`/api/groups/${id}/rerun`);
}

export function destroyGroup(id: string, name: string): Promise<{ job_id: string }> {
  return post(`/api/groups/${id}/destroy`, { name });
}

export function refreshGroup(id: string): Promise<GroupDetail> {
  return request<GroupDetail>(`/api/groups/${id}/refresh`, { method: "POST" });
}

export function createGroup(body: CreateGroupBody): Promise<{ id: string; job_id: string }> {
  return request<{ id: string; job_id: string }>("/api/groups", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}
