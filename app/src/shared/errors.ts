// Engine error codes → plain-language messages and the one action that fixes them.
import type { Key } from "./i18n";

export type ErrorCode = "auth" | "billing" | "rate_limit" | "network" | "timeout" | "not_logged_in" | "not_installed"
  | "model" | "permission" | "no_knowledge" | "knowledge_file" | "knowledge_too_large" | "capture" | "keychain"
  | "microphone"
  | "unknown";

export type ErrorAction = "ai-settings" | "permissions" | "knowledge" | "retry" | "diagnostics";

export const ERROR_INFO: Record<ErrorCode, { title: Key; hint: Key; action: ErrorAction }> = {
  auth: { title: "errAuth", hint: "errAuthHint", action: "ai-settings" },
  billing: { title: "errBilling", hint: "errBillingHint", action: "ai-settings" },
  rate_limit: { title: "errRateLimit", hint: "errRateLimitHint", action: "retry" },
  network: { title: "errNetwork", hint: "errNetworkHint", action: "retry" },
  timeout: { title: "errTimeout", hint: "errTimeoutHint", action: "retry" },
  not_logged_in: { title: "errNotLoggedIn", hint: "errNotLoggedInHint", action: "ai-settings" },
  not_installed: { title: "errNotInstalled", hint: "errNotInstalledHint", action: "ai-settings" },
  model: { title: "errModel", hint: "errModelHint", action: "ai-settings" },
  permission: { title: "errPermission", hint: "errPermissionHint", action: "permissions" },
  capture: { title: "errCapture", hint: "errCaptureHint", action: "permissions" },
  no_knowledge: { title: "errNoKnowledge", hint: "errNoKnowledgeHint", action: "knowledge" },
  knowledge_file: { title: "errKnowledgeFile", hint: "errKnowledgeFileHint", action: "knowledge" },
  knowledge_too_large: { title: "errTooLarge", hint: "errTooLargeHint", action: "knowledge" },
  keychain: { title: "errKeychain", hint: "errKeychainHint", action: "ai-settings" },
  microphone: { title: "errMic", hint: "errMicHint", action: "permissions" },
  unknown: { title: "errUnknown", hint: "errUnknownHint", action: "diagnostics" },
};

export const ACTION_LABEL: Record<ErrorAction, Key> = {
  "ai-settings": "actOpenAi", permissions: "actFixPermissions", knowledge: "actAddKnowledge",
  retry: "actRetry", diagnostics: "actCopyDiagnostics",
};
