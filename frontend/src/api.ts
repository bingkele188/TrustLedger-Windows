export type Row = Record<string, any>;
let token = "";
export async function csrf() {
  const r = await fetch("/api/csrf", { credentials: "same-origin" });
  if (!r.ok) throw new Error("无法获取安全令牌");
  token = (await r.json()).token;
}
export async function api<T = any>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const headers: Record<string, string> = {};
  if (method !== "GET") {
    if (!token) await csrf();
    headers["X-CSRF-TOKEN"] = token;
  }
  let data: BodyInit | undefined;
  if (body instanceof FormData) data = body;
  else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    data = JSON.stringify(body);
  }
  const response = await fetch("/api" + path, {
    method,
    headers,
    body: data,
    credentials: "same-origin",
  });
  const text = await response.text();
  let result: any;
  try {
    result = text ? JSON.parse(text) : null;
  } catch {
    throw new Error("服务器响应异常，请检查服务是否已启动");
  }
  if (!response.ok) {
    if (response.status === 401)
      window.dispatchEvent(new Event("session-expired"));
    throw new Error(result?.detail || "请求未完成");
  }
  return result;
}
export const labels: Record<string, string> = {
  ACTIVE: "有效",
  PENDING: "等待链上确认",
  CONFIRMED: "链上已确认",
  UNKNOWN: "待核查",
  FAILED: "执行失败",
  QUEUED: "等待执行",
  RUNNING: "分析中",
  SUCCEEDED: "已完成",
  EVIDENCE_PENDING: "存证确认中",
  RECORDED: "待独立审核",
  REVIEW_PENDING: "审核确认中",
  APPROVED: "审核通过",
  REJECTED: "审核驳回",
  REVOKED: "已撤销",
  DEACTIVATED: "已停用",
  SENDING: "正在提交",
  NEW: "等待提交",
  SOFTWARE: "软件身份",
  ORGANIZATION: "组织身份",
  ADMIN: "管理员",
  PUBLISHER: "发布者",
  REVIEWER: "审核者",
  READER: "查看者",
  PASS: "通过",
  FAIL: "不一致",
  VERIFIED: "文件核验通过",
  RECORD_VERIFIED: "发布记录核验通过",
  INVALID: "发现不一致",
  IDENTITY_DEACTIVATED: "身份已停用",
  NOT_PROVIDED: "未提交待验文件",
  READY: "可用",
  SYNC_DATABASE: "漏洞库同步",
  ANALYZE: "软件分析",
  Critical: "严重",
  High: "高危",
  Medium: "中危",
  Low: "低危",
  Unknown: "未知",
  Negligible: "可忽略",
};
export const label = (value: any) =>
  labels[String(value)] || String(value ?? "—");
export const short = (s: any, n = 18) =>
  s ? (String(s).length > n ? String(s).slice(0, n) + "…" : String(s)) : "—";
export const num = (x: any) => Number(x || 0).toLocaleString("zh-CN");
export const date = (x: any) =>
  x ? new Date(x).toLocaleString("zh-CN", { hour12: false }) : "—";
export const positive = (s: any) =>
  [
    "ACTIVE",
    "CONFIRMED",
    "APPROVED",
    "SUCCEEDED",
    "PASS",
    "VERIFIED",
    "RECORD_VERIFIED",
    "READY",
  ].includes(s);
export const negative = (s: any) =>
  [
    "FAILED",
    "REJECTED",
    "REVOKED",
    "DEACTIVATED",
    "FAIL",
    "INVALID",
    "IDENTITY_DEACTIVATED",
  ].includes(s);
