import React, { useEffect, useState } from "react";
import {
  Activity,
  AudioLines,
  Award,
  Briefcase,
  CalendarClock,
  CheckCircle2,
  Cloud,
  Code2,
  Copy,
  Download,
  ExternalLink,
  FileText,
  Film,
  FolderHeart,
  Globe,
  GraduationCap,
  HelpCircle,
  History,
  Home,
  Image as ImageIcon,
  Instagram,
  Lock,
  LogOut,
  Mail,
  Megaphone,
  Menu,
  Moon,
  Pause,
  Phone,
  Play,
  QrCode,
  RefreshCw,
  Rocket,
  Search,
  Server,
  Settings,
  Share2,
  Shield,
  Sliders,
  Sparkles,
  Star,
  Sun,
  Terminal,
  Trash2,
  Upload,
  User,
  Users,
  Video,
  X,
  Youtube,
} from "lucide-react";
import { apiFetch, downloadUrlForJob, getApiBase, getToken, qrUrlForJob, setToken } from "./api.js";

const USER_NAV = [
  { id: "home", label: "Home", icon: Home },
  { id: "feed", label: "Posts & Ads Hub", icon: Megaphone },
  { id: "downloader", label: "Downloader", icon: Download },
  { id: "instagram", label: "Instagram", icon: Instagram },
  { id: "youtube", label: "YouTube", icon: Youtube },
  { id: "social", label: "Social Media", icon: Share2 },
  { id: "video-tools", label: "Video Tools", icon: Video },
  { id: "audio-tools", label: "Audio Tools", icon: AudioLines },
  { id: "image-tools", label: "Image Tools", icon: ImageIcon },
  { id: "pdf-tools", label: "PDF & Word Studio", icon: FileText },
  { id: "deploy-hub", label: "Deploy Sites & Bots", icon: Rocket },
  { id: "developer", label: "Developer Skills", icon: Code2 },
  { id: "history", label: "Download History", icon: History },
  { id: "schedules", label: "Scheduled Downloads", icon: CalendarClock },
  { id: "cloud", label: "Cloud Storage", icon: Cloud },
  { id: "profile", label: "User Profile", icon: User },
  { id: "settings", label: "Settings", icon: Settings },
  { id: "help", label: "Help & Support", icon: HelpCircle },
];

const DEFAULT_DEV_PROFILE = {
  name: "SHIVAM YADAV",
  brand: "SHIVAM DEVELOPER",
  headline: "Technical & Cybersecurity Skills",
  locked: true,
  skills: {
    "Cybersecurity & Security Operations": [
      "Windows Event Viewer & Windows Security Event Logs (Event ID 4625 log analysis)",
      "SIEM Fundamentals & Splunk (log search fundamentals)",
      "Wireshark (packet inspection)",
      "OSINT Basics (Sherlock, ExifTool, OSINT Framework)",
      "FFprobe / ExifTool Media Forensics",
      "Linux & Kali Linux Fundamentals, Authentication & Security Monitoring",
    ],
    "Programming Languages & Databases": [
      "Python, C++, Java (OOP Fundamentals)",
      "MySQL, SQL Fundamentals & CRUD Operations",
      "MongoDB (Mongoose / NoSQL Schema Design)",
      "SQLite & SQLAlchemy",
    ],
    "Web & Backend Development": [
      "HTML5, CSS3, JavaScript (ES6+, async/await, Fetch API)",
      "React.js, Next.js, Vite, Tailwind CSS",
      "Node.js, Express.js & FastAPI",
      "REST APIs, Webhooks, JSON & Data Validation / Error Handling",
    ],
    "Development, Cloud & Platform Tools": [
      "VS Code, Git & GitHub, Android Studio, NetBeans, Termux",
      "Railway, Netlify, Vercel & GitHub Pages Deployment",
      "Telegram Bot Automation & AI Application Development",
    ],
  },
};

const ADMIN_NAV = [
  { id: "admin-overview", label: "Admin Overview", icon: Activity },
  { id: "admin-logs", label: "Logs, Deeds & Activities", icon: Shield },
  { id: "admin-deploy", label: "Deploy Sites & Bots", icon: Rocket },
  { id: "admin-posts", label: "Posts, Media & Ads", icon: Megaphone },
  { id: "admin-users", label: "Users", icon: Users },
  { id: "admin-downloads", label: "Downloads", icon: FolderHeart },
  { id: "admin-analytics", label: "Analytics", icon: Sparkles },
  { id: "admin-api", label: "API & Broadcasts", icon: Terminal },
  { id: "admin-server", label: "Server Monitoring", icon: Server },
  { id: "admin-settings", label: "System Settings", icon: Sliders },
];

const DEED_LABELS = {
  BOT_START: "Started Telegram Bot",
  VERIFIED_MEMBER: "Verified Channel Membership",
  MEMBERSHIP_DENIED: "Blocked (Not Joined Channel)",
  DOWNLOAD_REQUEST: "Requested Bot Download",
  YOUTUBE_DOWNLOAD_REQUESTED: "Requested YouTube Download",
  DOWNLOAD_PROCESSING_STARTED: "Started Download Processing",
  DOWNLOAD_STARTED: "Started Download",
  DOWNLOAD_COMPLETED: "Completed Bot Download",
  DOWNLOAD_FAILED: "Bot Download Failed",
  DOWNLOAD_CANCELLED: "Cancelled Bot Download",
  WEB_DOWNLOAD_START: "Queued Web Download",
  WEB_DOWNLOAD_COMPLETED: "Completed Web Download",
  WEB_DOWNLOAD_FAILED: "Web Download Failed",
  WEB_DOWNLOAD_DELETED: "Deleted Download Job",
  WEB_JOB_ACTION: "Updated Download Job",
  WEB_PDF_TOOL: "Used PDF & Word Studio",
  BOT_PDF_TOOL: "Used Bot PDF Studio",
  WEB_VIDEO_TOOL: "Used Web Video Studio",
  WEB_AUDIO_TOOL: "Used Web Audio Studio",
  WEB_IMAGE_TOOL: "Used Web Image Studio",
  ADMIN_SITE_DEPLOYED: "Admin Deployed Website",
  USER_SITE_DEPLOYED: "User Deployed Website",
  ADMIN_BOT_DEPLOYED: "Admin Deployed Telegram Bot",
  USER_BOT_DEPLOYED: "User Deployed Telegram Bot",
  PROJECT_DELETED: "Deleted Deployed Site/Bot",
  ADMIN_POST_CREATED: "Published Post / Sponsored Ad",
  ADMIN_POST_TOGGLED: "Toggled Post / Ad Status",
  ADMIN_POST_DELETED: "Deleted Post / Ad",
  POST_AD_VIEWED: "Viewed / Played Video Ad",
  POST_AD_CLICKED: "Clicked Ad / Promo Link",
  DEV_DETAILS_UNLOCKED: "Unlocked Resume Details (Web)",
  UNAUTHORIZED_DEV_UNLOCK: "Failed Resume Unlock Attempt (Web)",
  DEV_RESUME_PDF_DOWNLOADED: "Downloaded Resume PDF (Web)",
  UNAUTHORIZED_DEV_PDF: "Blocked Resume PDF Attempt (Web)",
  BOT_DEV_UNLOCKED: "Unlocked Resume Details (Bot)",
  UNAUTHORIZED_BOT_DEV_UNLOCK: "Failed Resume Unlock Attempt (Bot)",
  BOT_DEV_PDF_DOWNLOADED: "Downloaded Resume PDF (Bot)",
  WEB_REGISTER: "Registered Web Account",
  WEB_REGISTER_BLOCKED: "Blocked Disposable Email Signup",
  WEB_LOGIN: "Logged Into Web Account",
  WEB_LOGIN_FAILED: "Failed Web Login Attempt",
  WEB_ADMIN_LOGIN: "Admin Logged Into Web Portal",
  UNAUTHORIZED_WEB_ADMIN: "Blocked Unauthorized Admin Login",
  UNAUTHORIZED_ADMIN: "Blocked Unauthorized Bot Admin",
  MINIAPP_ADMIN_LOGIN: "Admin Opened Telegram Mini App",
  MINIAPP_USER_LOGIN: "User Opened Telegram Mini App",
  WEB_2FA_ENABLED: "Enabled 2FA Authenticator",
  ADMIN_USER_STATUS: "Changed User Account Status",
  ADMIN_SETTINGS_UPDATED: "Updated System Settings",
  ADMIN_BACKUP_EXPORTED: "Exported Logs / System Backup",
  ADMIN_LOGS_CLEANED: "Cleaned Expired Activity Logs",
  ADMIN_WEB_BROADCAST: "Sent Broadcast to Telegram Users",
};

function parseIpFromMeta(meta = "") {
  const m = String(meta || "").match(/(?:^|;)ip=([^;\s]+)/i);
  return m ? m[1] : "";
}

export default function App() {
  const [nav, setNav] = useState("home");
  const [dark, setDark] = useState(true);
  const [lang, setLang] = useState("en");
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const [user, setUser] = useState(null);
  const [health, setHealth] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [schedules, setSchedules] = useState([]);
  const [presets, setPresets] = useState([]);
  const [toast, setToast] = useState(null);

  // Downloader states
  const [urlInput, setUrlInput] = useState("");
  const [bulkMode, setBulkMode] = useState(false);
  const [quality, setQuality] = useState("720p");
  const [format, setFormat] = useState("mp4");
  const [folder, setFolder] = useState("General");
  const [inspected, setInspected] = useState(null);
  const [inspecting, setInspecting] = useState(false);
  const [downloadBusy, setDownloadBusy] = useState(false);
  const [downloadError, setDownloadError] = useState("");
  const [autoSaveFiles, setAutoSaveFiles] = useState(true);
  const [watchedJobIds, setWatchedJobIds] = useState([]);
  const [qrJobId, setQrJobId] = useState(null);
  const [metaModal, setMetaModal] = useState(null);

  // History filters
  const [searchQ, setSearchQ] = useState("");
  const [filterPlatform, setFilterPlatform] = useState("All");
  const [filterStatus, setFilterStatus] = useState("All");
  const [favOnly, setFavOnly] = useState(false);

  // Auth modal & 2FA
  const [authModal, setAuthModal] = useState(null); // "user" | "admin" | null
  const [authMode, setAuthMode] = useState("login");
  const [authForm, setAuthForm] = useState({ email: "", name: "", password: "", username: "", totp_code: "" });
  const [totpSetup, setTotpSetup] = useState(null);
  const [totpVerifyCode, setTotpVerifyCode] = useState("");
  const [presetName, setPresetName] = useState("");

  // Media Studio state
  const [toolOp, setToolOp] = useState("convert");
  const [toolFile, setToolFile] = useState(null);
  const [toolParams, setToolParams] = useState({ format: "mp4", height: "720", start: "00:00:00", end: "00:00:10", crf: "28", degrees: "90", width: "720", volume: "1.5", quality: "80", size: "320" });
  const [toolBusy, setToolBusy] = useState(false);
  const [toolOutput, setToolOutput] = useState(null);

  // PDF & Word Studio state
  const [pdfOp, setPdfOp] = useState("merge");
  const [pdfFiles, setPdfFiles] = useState([]);
  const [pdfParams, setPdfParams] = useState({ pages: "all", degrees: "90", watermark: "SHIVAM DEVELOPER", page_numbers: "1", password: "", new_password: "", reverse_second: "false", title: "", author: "SHIVAM YADAV", subject: "", text: "" });
  const [pdfBusy, setPdfBusy] = useState(false);
  const [pdfOutput, setPdfOutput] = useState(null);

  // Admin state
  const [adminData, setAdminData] = useState({ overview: null, users: null, logs: null, posts: [], projects: [] });
  const [adminLogQ, setAdminLogQ] = useState("");
  const [adminLogCat, setAdminLogCat] = useState("all");
  const [adminLogStatus, setAdminLogStatus] = useState("");
  const [adminLiveAuto, setAdminLiveAuto] = useState(true);
  const [adminUserSearch, setAdminUserSearch] = useState("");
  const [adminBroadcastText, setAdminBroadcastText] = useState("");
  const [adminBroadcastBusy, setAdminBroadcastBusy] = useState(false);
  const [settingsDraft, setSettingsDraft] = useState({
    required_chat_id: "@reeldownloadershivam",
    invite_link: "https://t.me/reeldownloadershivam",
    log_retention_days: "30",
    notify_rate_limit_sec: "10",
  });
  const [publicPosts, setPublicPosts] = useState([]);

  // Admin Post/Ad form state
  const [postForm, setPostForm] = useState({ kind: "ad", title: "", body: "", cta_label: "Open Link", cta_url: "" });
  const [postFile, setPostFile] = useState(null);
  const [postBusy, setPostBusy] = useState(false);

  // Deploy Hub + Developer states
  const [siteForm, setSiteForm] = useState({ name: "", html_code: "" });
  const [siteFile, setSiteFile] = useState(null);
  const [botForm, setBotForm] = useState({ name: "", bot_token: "", code_text: "" });
  const [botFile, setBotFile] = useState(null);
  const [deployBusy, setDeployBusy] = useState(false);
  const [deployedProjects, setDeployedProjects] = useState([]);
  const [lastDeployedResult, setLastDeployedResult] = useState(null);
  const [botLogsModal, setBotLogsModal] = useState(null);
  const [evidenceModal, setEvidenceModal] = useState(null);
  const [viewedAds, setViewedAds] = useState({});
  const [devProfile, setDevProfile] = useState(DEFAULT_DEV_PROFILE);
  const [devSkillFilter, setDevSkillFilter] = useState("All");
  const [devUnlocked, setDevUnlocked] = useState(null);
  const [devSessionKey, setDevSessionKey] = useState("");
  const [devPasswordInput, setDevPasswordInput] = useState("");
  const [devUnlockBusy, setDevUnlockBusy] = useState(false);
  const [devPdfBusy, setDevPdfBusy] = useState(false);

  const notify = (msg, type = "info") => {
    setToast({ msg, type });
    setTimeout(() => setToast(null), 4000);
  };

  function trackAdView(postId) {
    if (!postId || viewedAds[postId]) return;
    setViewedAds((prev) => ({ ...prev, [postId]: true }));
    apiFetch(`/api/posts/${postId}/view`, { method: "POST" }).catch(() => {});
  }

  function openEvidence(title, kind, record) {
    let parsedJson = null;
    if (record?.report_json) {
      try { parsedJson = JSON.parse(record.report_json); } catch {}
    } else if (record?.metadata_json) {
      try { parsedJson = JSON.parse(record.metadata_json); } catch {}
    }
    setEvidenceModal({ title, kind, record, parsedJson, ip: parseIpFromMeta(record?.metadata) || record?.ip_address || "" });
  }

  async function loadCore() {
    try {
      const h = await apiFetch("/api/health");
      setHealth(h);
    } catch {}
    if (getToken()) {
      try {
        const me = await apiFetch("/api/auth/me");
        setUser(me.user);
      } catch {
        setToken("");
      }
    }
  }

  async function loadJobs() {
    try {
      const qs = new URLSearchParams();
      if (searchQ) qs.set("search", searchQ);
      if (filterPlatform !== "All") qs.set("platform", filterPlatform);
      if (filterStatus !== "All") qs.set("status", filterStatus);
      if (favOnly) qs.set("favorites", "true");
      const res = await apiFetch(`/api/downloads/list?${qs.toString()}`);
      setJobs(res.jobs || []);
    } catch {}
  }

  async function loadSchedulesAndPresets() {
    try {
      const [s, p] = await Promise.all([apiFetch("/api/schedules"), apiFetch("/api/presets")]);
      setSchedules(s.schedules || []);
      setPresets(p.presets || []);
    } catch {}
  }

  async function loadPublicPosts() {
    try {
      const r = await apiFetch("/api/posts");
      setPublicPosts(r.posts || []);
    } catch {}
  }

  async function loadDeployedProjects() {
    try {
      const r = await apiFetch("/api/deploy/list");
      setDeployedProjects(r.projects || []);
    } catch {}
  }

  async function loadDevProfile() {
    try {
      const r = await apiFetch("/api/developer/profile");
      if (r?.name) setDevProfile(r);
    } catch {}
  }

  async function handleDevUnlock(e) {
    e?.preventDefault();
    const entered = devPasswordInput.trim();
    if (!entered) return notify("Enter password to unlock developer details.", "error");
    setDevUnlockBusy(true);
    try {
      const r = await apiFetch("/api/developer/unlock", {
        method: "POST",
        body: JSON.stringify({ password: entered }),
      });
      if (r?.unlocked && r?.profile) {
        setDevSessionKey(entered);
        setDevUnlocked(r.profile);
        setDevPasswordInput("");
        notify("Developer details unlocked.", "success");
      }
    } catch (err) {
      notify(err.message || "Invalid developer password.", "error");
    } finally {
      setDevUnlockBusy(false);
    }
  }

  async function handleDevPdfDownload(encryptPdf = true) {
    if (!devSessionKey) return notify("Unlock developer details first.", "error");
    setDevPdfBusy(true);
    try {
      const res = await fetch(`${getApiBase()}/api/developer/resume-pdf`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ password: devSessionKey, encrypt_pdf: encryptPdf }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Failed to generate Resume PDF.");
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = encryptPdf ? "Shivam_Yadav_Resume_Protected.pdf" : "Shivam_Yadav_Resume_ATS.pdf";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      notify(encryptPdf ? "Downloaded Password-Protected Resume PDF." : "Downloaded ATS Resume PDF.", "success");
    } catch (err) {
      notify(err.message || "Resume PDF download failed.", "error");
    } finally {
      setDevPdfBusy(false);
    }
  }

  function fullPublicBase() {
    return getApiBase() || (typeof window !== "undefined" ? window.location.origin : "");
  }

  async function loadAdmin(overrides = {}) {
    if (user?.role !== "admin") return;
    try {
      const qVal = overrides.q !== undefined ? overrides.q : adminLogQ;
      const catVal = overrides.category !== undefined ? overrides.category : adminLogCat;
      const stVal = overrides.status !== undefined ? overrides.status : adminLogStatus;
      const qs = new URLSearchParams({ limit: "250" });
      if (qVal.trim()) qs.set("q", qVal.trim());
      if (catVal && catVal !== "all") qs.set("category", catVal);
      if (stVal && stVal !== "all") qs.set("status", stVal);

      const [ov, us, lg, ps, dp] = await Promise.all([
        apiFetch("/api/admin/overview"),
        apiFetch("/api/admin/users"),
        apiFetch(`/api/admin/logs?${qs.toString()}`),
        apiFetch("/api/admin/posts"),
        apiFetch("/api/admin/deploy/list"),
      ]);
      setAdminData({ overview: ov, users: us, logs: lg, posts: ps.posts || [], projects: dp.projects || [] });
      if (ov?.settings) {
        setSettingsDraft((prev) => ({
          required_chat_id: ov.settings.required_chat_id || prev.required_chat_id,
          invite_link: ov.settings.invite_link || prev.invite_link,
          log_retention_days: ov.settings.log_retention_days || prev.log_retention_days,
          notify_rate_limit_sec: ov.settings.notify_rate_limit_sec || prev.notify_rate_limit_sec,
        }));
      }
    } catch (e) {
      notify(e.message, "error");
    }
  }

  async function handleExportAuditLogs() {
    try {
      const res = await fetch(`${getApiBase()}/api/admin/logs/export`, {
        headers: { Authorization: `Bearer ${getToken()}` },
      });
      if (!res.ok) throw new Error("Failed to export audit logs.");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "reeltube_admin_audit_logs.json";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      notify("Exported full admin audit logs JSON.", "success");
    } catch (e) {
      notify(e.message || "Export failed.", "error");
    }
  }

  useEffect(() => {
    const initApp = async () => {
      try {
        const tgInit = window?.Telegram?.WebApp?.initData;
        if (tgInit && !getToken()) {
          window.Telegram.WebApp.ready?.();
          window.Telegram.WebApp.expand?.();
          const tgAuth = await apiFetch("/api/auth/telegram-webapp", {
            method: "POST",
            body: JSON.stringify({ init_data: tgInit }),
          });
          if (tgAuth?.token) {
            setToken(tgAuth.token);
            setUser(tgAuth.user);
          }
        }
      } catch {}
      loadCore();
      loadJobs();
      loadSchedulesAndPresets();
      loadPublicPosts();
      loadDeployedProjects();
      loadDevProfile();
    };
    initApp();
    const applyRoute = () => {
      const p = window.location.pathname.replace(/\/+$/, "").toLowerCase();
      if (window.location.hash === "#/shivam-admin-portal") setAuthModal("admin");
      else if (window.location.hash === "#/developer" || p === "/developer") setNav("developer");
      else if (window.location.hash === "#/deploy" || p === "/deploy-hub" || p === "/deploy") setNav("deploy-hub");
      else if (window.location.hash === "#/pdf" || p === "/pdf-studio" || p === "/pdf") setNav("pdf-tools");
      else if (p === "/downloader") setNav("downloader");
      else if (p === "/feed" || p === "/ads") setNav("feed");
    };
    applyRoute();
    window.addEventListener("hashchange", applyRoute);
    return () => window.removeEventListener("hashchange", applyRoute);
  }, []);

  // Visitor telemetry & time-spent tracking
  useEffect(() => {
    let sid = sessionStorage.getItem("rd_sid");
    if (!sid) {
      sid = `${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 10)}`;
      sessionStorage.setItem("rd_sid", sid);
    }
    const startedAt = Number(sessionStorage.getItem("rd_start") || Date.now());
    sessionStorage.setItem("rd_start", String(startedAt));

    const sendPulse = (isAction = false) => {
      const durationSec = Math.max(0, Math.round((Date.now() - startedAt) / 1000));
      apiFetch("/api/telemetry/heartbeat", {
        method: "POST",
        body: JSON.stringify({
          session_id: sid,
          page: nav,
          referrer: document.referrer || "",
          duration_sec: durationSec,
          action: isAction,
        }),
      }).catch(() => {});
    };

    sendPulse(false);
    const iv = setInterval(() => sendPulse(false), 15000);
    return () => clearInterval(iv);
  }, [nav, user]);

  useEffect(() => {
    loadJobs();
    const hasActive = jobs.some((j) => ["queued", "downloading"].includes(j.status));
    const timer = setInterval(loadJobs, hasActive ? 1200 : 4000);
    return () => clearInterval(timer);
  }, [searchQ, filterPlatform, filterStatus, favOnly, jobs.some((j) => ["queued", "downloading"].includes(j.status))]);

  useEffect(() => {
    if (!autoSaveFiles || !watchedJobIds.length) return;
    const ready = jobs.filter((j) => watchedJobIds.includes(j.id) && j.status === "completed");
    if (!ready.length) return;
    setWatchedJobIds((prev) => prev.filter((id) => !ready.some((r) => r.id === id)));
    ready.forEach((r) => {
      const a = document.createElement("a");
      a.href = downloadUrlForJob(r.id);
      a.download = "";
      document.body.appendChild(a);
      a.click();
      a.remove();
      notify(`Download ready! Saving ${r.title || "video"}...`, "success");
    });
  }, [jobs, autoSaveFiles, watchedJobIds]);

  useEffect(() => {
    const titles = {
      home: "ReelTube by Shivam — Reels Downloader, PDF Studio & Deploy Hub",
      downloader: "ReelTube Downloader — Instagram Reels, YouTube Shorts & TeraBox",
      "pdf-tools": "ReelTube PDF & Word Studio — Merge, Back-to-Back & Convert",
      "deploy-hub": "ReelTube Deploy Hub — Host Websites (ZIP) & Telegram Bots",
      developer: "Developer Skills — SHIVAM YADAV (SHIVAM DEVELOPER) | ReelTube",
    };
    document.title = titles[nav] || "ReelTube by Shivam — 3D Studio";
    if (nav.startsWith("admin-")) loadAdmin();
    if (nav === "deploy-hub" || nav === "admin-deploy") loadDeployedProjects();
    if (nav === "developer") loadDevProfile();
  }, [nav, user, adminLogCat, adminLogStatus]);

  useEffect(() => {
    if (user?.role !== "admin" || !nav.startsWith("admin-") || !adminLiveAuto) return;
    const iv = setInterval(() => {
      loadAdmin();
    }, 10000);
    return () => clearInterval(iv);
  }, [nav, user, adminLiveAuto, adminLogQ, adminLogCat, adminLogStatus]);

  async function handleInspect() {
    const firstUrl = urlInput.split(/\s+/)[0];
    if (!firstUrl) return notify("Paste a video URL first.", "error");
    setInspecting(true);
    setDownloadError("");
    try {
      const res = await apiFetch("/api/downloads/inspect", {
        method: "POST",
        body: JSON.stringify({ url: firstUrl }),
      });
      setInspected(res);
      if (res.warning) {
        notify(`URL accepted (${res.platform}). Preview metadata limited: ${res.warning}`, "info");
      } else {
        notify(`Detected ${res.platform}: ${res.title}`, "success");
      }
    } catch (e) {
      setDownloadError(e.message);
      notify(e.message, "error");
    } finally {
      setInspecting(false);
    }
  }

  async function handleStartDownload(e) {
    e?.preventDefault();
    setDownloadError("");
    const urls = urlInput
      .split(/[\n,\s]+/)
      .map((s) => s.trim())
      .filter(Boolean);
    if (!urls.length) {
      setDownloadError("Please paste at least one public video URL before clicking Download.");
      return notify("Please enter at least one URL.", "error");
    }
    setDownloadBusy(true);
    try {
      const res = await apiFetch("/api/downloads/start", {
        method: "POST",
        body: JSON.stringify({ urls, quality, format, folder }),
      });
      const newIds = (res.jobs || []).map((j) => j.id);
      if (newIds.length) setWatchedJobIds((prev) => [...new Set([...prev, ...newIds])]);
      notify(`Started ${res.jobs.length} download(s)! Tracking progress...`, "success");
      setUrlInput("");
      loadJobs();
    } catch (e) {
      setDownloadError(e.message);
      notify(e.message, "error");
    } finally {
      setDownloadBusy(false);
    }
  }

  async function handleJobAction(jobId, action) {
    try {
      await apiFetch(`/api/downloads/${jobId}/action`, {
        method: "POST",
        body: JSON.stringify({ action }),
      });
      loadJobs();
    } catch (e) {
      notify(e.message, "error");
    }
  }

  async function handleDeleteJob(jobId) {
    try {
      await apiFetch(`/api/downloads/${jobId}`, { method: "DELETE" });
      notify("Download deleted.", "success");
      loadJobs();
    } catch (e) {
      notify(e.message, "error");
    }
  }

  async function handlePasteClipboard() {
    try {
      const txt = await navigator.clipboard.readText();
      if (txt) {
        setUrlInput(txt.trim());
        notify("URL pasted from clipboard!", "success");
      }
    } catch {
      notify("Clipboard access blocked — please paste manually.", "error");
    }
  }

  async function handleAuthSubmit(e) {
    e.preventDefault();
    try {
      let res;
      if (authModal === "admin") {
        res = await apiFetch("/api/auth/admin/login", {
          method: "POST",
          body: JSON.stringify({ username: authForm.username, password: authForm.password }),
        });
        setNav("admin-overview");
        window.history.replaceState(null, "", "#/");
      } else if (authMode === "register") {
        res = await apiFetch("/api/auth/register", {
          method: "POST",
          body: JSON.stringify({ email: authForm.email, name: authForm.name, password: authForm.password }),
        });
      } else {
        res = await apiFetch("/api/auth/login", {
          method: "POST",
          body: JSON.stringify({ email: authForm.email, password: authForm.password, totp_code: authForm.totp_code || undefined }),
        });
      }
      setToken(res.token);
      setUser(res.user);
      setAuthModal(null);
      notify(`Welcome, ${res.user.name}!`, "success");
    } catch (e) {
      notify(e.message, "error");
    }
  }

  async function handleToolSubmit(category) {
    if (!toolFile) return notify("Please select a media file first.", "error");
    setToolBusy(true);
    setToolOutput(null);
    try {
      const fd = new FormData();
      fd.append("operation", toolOp);
      fd.append("params_json", JSON.stringify(toolParams));
      fd.append("file", toolFile);
      const res = await apiFetch(`/api/tools/${category}`, { method: "POST", body: fd });
      if (res instanceof Response) {
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        setToolOutput({ type: "file", url, name: `processed_${toolOp}.${toolParams.format || "out"}` });
        notify("Media processing completed!", "success");
      } else {
        setToolOutput({ type: "json", data: res.metadata });
        notify("Metadata extracted!", "success");
      }
    } catch (e) {
      notify(e.message, "error");
    } finally {
      setToolBusy(false);
    }
  }

  async function handlePdfSubmit() {
    if (!pdfFiles.length && pdfOp !== "text_to_pdf") return notify("Please select at least one PDF, Word (.docx), or Image file.", "error");
    setPdfBusy(true);
    setPdfOutput(null);
    try {
      const fd = new FormData();
      fd.append("operation", pdfOp);
      fd.append("params_json", JSON.stringify(pdfParams));
      pdfFiles.forEach((f) => fd.append("files", f));
      const res = await apiFetch("/api/tools/pdf", { method: "POST", body: fd });
      if (res instanceof Response) {
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const ext = pdfOp === "pdf_to_word" ? "docx" : pdfOp === "split_zip" ? "zip" : "pdf";
        setPdfOutput({ type: "file", url, name: `shivam_${pdfOp}.${ext}` });
        notify("PDF & Word Studio task completed!", "success");
      } else {
        setPdfOutput({ type: "json", data: res.metadata });
        notify("PDF inspected!", "success");
      }
    } catch (e) {
      notify(e.message, "error");
    } finally {
      setPdfBusy(false);
    }
  }

  const isPlatformTab = ["instagram", "youtube", "social"].includes(nav);
  const filteredJobs = isPlatformTab
    ? jobs.filter((j) => {
        const p = (j.platform || "").toLowerCase();
        if (nav === "instagram") return p.includes("instagram");
        if (nav === "youtube") return p.includes("youtube");
        return !p.includes("instagram") && !p.includes("youtube");
      })
    : jobs;

  const statsSummary = {
    total: jobs.length,
    completed: jobs.filter((j) => j.status === "completed").length,
    active: jobs.filter((j) => ["queued", "downloading"].includes(j.status)).length,
    failed: jobs.filter((j) => j.status === "failed").length,
  };

  return (
    <div className={dark ? "min-h-screen bg-slate-950 neon-mesh text-slate-100" : "min-h-screen bg-slate-50 text-slate-900"}>
      {/* Toast */}
      {toast && (
        <div className={`fixed bottom-5 right-5 z-50 rounded-xl px-4 py-3 shadow-2xl border text-sm font-medium ${toast.type === "error" ? "bg-rose-950/90 border-rose-500/40 text-rose-100" : "bg-emerald-950/90 border-emerald-500/40 text-emerald-100"}`}>
          {toast.msg}
        </div>
      )}

      <div className="flex min-h-screen">
        {/* Sidebar */}
        <aside className={`fixed inset-y-0 left-0 z-40 w-64 transform transition-transform duration-200 lg:static lg:translate-x-0 border-r ${dark ? "bg-slate-900/95 border-slate-800" : "bg-white border-slate-200"} ${sidebarOpen ? "translate-x-0" : "-translate-x-full"} flex flex-col`}>
          <div className="flex items-center justify-between px-5 py-4 border-b border-slate-800/60">
            <div className="flex items-center gap-2.5">
              <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-indigo-500 via-purple-500 to-pink-500 flex items-center justify-center text-white font-bold shadow-lg shadow-indigo-500/30">
                RT
              </div>
              <div>
                <button type="button" onClick={() => setNav("developer")} className="text-left group">
                  <div className="font-bold text-sm tracking-tight group-hover:text-indigo-300 transition">ReelTube</div>
                  <div className="text-[11px] text-indigo-400 font-semibold">by SHIVAM YADAV ↗</div>
                </button>
              </div>
            </div>
            <button onClick={() => setSidebarOpen(false)} className="lg:hidden p-1 text-slate-400">
              <X size={18} />
            </button>
          </div>

          <div className="flex-1 overflow-y-auto px-3 py-4 space-y-6">
            <div>
              <div className="px-3 mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">Workspace</div>
              <div className="space-y-1">
                {USER_NAV.map((item) => {
                  const Icon = item.icon;
                  const active = nav === item.id;
                  return (
                    <button
                      key={item.id}
                      onClick={() => { setNav(item.id); setSidebarOpen(false); }}
                      className={`w-full flex items-center gap-3 px-3 py-2 rounded-xl text-sm font-medium transition ${active ? "bg-gradient-to-r from-indigo-600 to-purple-600 text-white shadow-md" : dark ? "text-slate-300 hover:bg-slate-800/70" : "text-slate-700 hover:bg-slate-100"}`}
                    >
                      <Icon size={16} />
                      <span>{item.label}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            {user?.role === "admin" && (
              <div>
                <div className="px-3 mb-2 text-[11px] font-semibold uppercase tracking-wider text-amber-400/90 flex items-center gap-1.5">
                  <Lock size={11} /> Admin Panel
                </div>
                <div className="space-y-1">
                  {ADMIN_NAV.map((item) => {
                    const Icon = item.icon;
                    const active = nav === item.id;
                    return (
                      <button
                        key={item.id}
                        onClick={() => { setNav(item.id); setSidebarOpen(false); }}
                        className={`w-full flex items-center gap-3 px-3 py-2 rounded-xl text-sm font-medium transition ${active ? "bg-amber-600 text-white" : dark ? "text-slate-400 hover:bg-slate-800/70" : "text-slate-600 hover:bg-slate-100"}`}
                      >
                        <Icon size={16} />
                        <span>{item.label}</span>
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        </aside>

        {/* Main */}
        <div className="flex-1 flex flex-col min-w-0">
          {/* Topbar */}
          <header className={`sticky top-0 z-30 backdrop-blur border-b px-4 lg:px-8 py-3 flex items-center justify-between ${dark ? "bg-slate-950/80 border-slate-800" : "bg-white/80 border-slate-200"}`}>
            <div className="flex items-center gap-3">
              <button onClick={() => setSidebarOpen(true)} className="lg:hidden p-2 rounded-lg border border-slate-700">
                <Menu size={18} />
              </button>
              <div className="text-sm font-semibold capitalize">{nav.replace("-", " ")}</div>
              {health && (
                <span className="hidden sm:inline-flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
                  Bot & API Online ({health.ytdlp_version})
                </span>
              )}
            </div>

            <div className="flex items-center gap-2">
              <button onClick={() => setLang(lang === "en" ? "hi" : "en")} className="px-2.5 py-1.5 rounded-lg text-xs font-medium border border-slate-700 hover:bg-slate-800">
                {lang === "en" ? "EN" : "हिंदी"}
              </button>
              <button onClick={() => setDark(!dark)} className="p-2 rounded-lg border border-slate-700 hover:bg-slate-800">
                {dark ? <Sun size={16} /> : <Moon size={16} />}
              </button>
              {user ? (
                <div className="flex items-center gap-2">
                  <span className="text-xs px-2.5 py-1.5 rounded-lg bg-indigo-500/15 text-indigo-300 border border-indigo-500/30">
                    {user.name} ({user.role})
                  </span>
                  <button onClick={() => { setToken(""); setUser(null); setNav("home"); }} className="p-2 rounded-lg border border-slate-700 text-rose-400 hover:bg-rose-950/40">
                    <LogOut size={16} />
                  </button>
                </div>
              ) : (
                <div className="flex items-center gap-2">
                  <button onClick={() => { setAuthMode("login"); setAuthModal("user"); }} className="px-3.5 py-1.5 rounded-xl text-xs font-semibold bg-gradient-to-r from-indigo-600 to-purple-600 hover:opacity-95 text-white shadow-md shadow-indigo-500/20">
                    Sign In / Register
                  </button>
                </div>
              )}
            </div>
          </header>

          {/* Maintenance Mode Notice Banner */}
          {health?.maintenance_mode && (
            <div className="px-4 lg:px-8 py-2.5 bg-amber-500/15 border-b border-amber-500/40 text-amber-200 text-xs flex flex-wrap items-center justify-between gap-2">
              <span>
                🛠️ <strong>Maintenance Mode is currently ON</strong> — Non-admin downloads are temporarily paused.
              </span>
              {user?.role === "admin" && (
                <button
                  type="button"
                  onClick={async () => {
                    await apiFetch("/api/admin/settings", { method: "POST", body: JSON.stringify({ maintenance_mode: "0" }) });
                    loadCore();
                    loadAdmin();
                    notify("Maintenance Mode turned OFF! Website downloads are live for everyone.", "success");
                  }}
                  className="px-3 py-1 rounded-lg bg-emerald-600 text-white font-bold"
                >
                  Turn OFF Maintenance Mode Now
                </button>
              )}
            </div>
          )}

          {/* Content */}
          <main className="flex-1 p-4 lg:p-8 max-w-7xl w-full mx-auto space-y-6">
            {/* HOME */}
            {nav === "home" && (
              <>
                <div className="perspective-wrap">
                  <div className="card-3d relative overflow-hidden rounded-3xl p-6 lg:p-8 bg-gradient-to-br from-indigo-600/25 via-purple-600/20 to-pink-600/15 border border-indigo-400/40 shadow-2xl shadow-indigo-950/40">
                    <div className="grid lg:grid-cols-12 gap-6 items-center">
                      <div className="lg:col-span-7">
                        <button onClick={() => setNav("developer")} className="float-3d inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full text-xs font-bold bg-gradient-to-r from-indigo-500/25 to-pink-500/25 border border-indigo-300/40 text-indigo-100 mb-3 shadow-lg hover:border-indigo-300">
                          <Sparkles size={13} className="text-amber-400" />
                          ReelTube Studio • Developed by SHIVAM YADAV ↗
                        </button>
                        <h1 className="text-2xl lg:text-4xl font-extrabold tracking-tight bg-gradient-to-r from-white via-indigo-100 to-pink-200 bg-clip-text text-transparent">
                          {lang === "hi" ? "रीलट्यूब बाय शिवम — 3D मीडिया, PDF और डिप्लॉय स्टूडियो" : "ReelTube by Shivam — 3D Media, PDF & Deploy Studio"}
                        </h1>
                        <p className="mt-2.5 text-sm text-slate-300 leading-relaxed">
                          Download Instagram Reels with synced stereo audio, YouTube Shorts, TikTok &amp; TeraBox in HD — plus <strong className="text-purple-300">PDF Merger &amp; Word Studio</strong>, <strong className="text-emerald-300">Website ZIP → Live Link</strong>, &amp; <strong className="text-sky-300">Token + ZIP Telegram Bot Hosting</strong>!
                        </p>
                        <div className="mt-5 flex flex-wrap gap-2.5">
                          <button onClick={() => setNav("downloader")} className="btn-3d px-4 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 to-purple-600 text-white text-sm font-semibold flex items-center gap-2">
                            <Download size={16} /> Open Downloader
                          </button>
                          <button onClick={() => setNav("deploy-hub")} className="btn-3d px-4 py-2.5 rounded-xl bg-gradient-to-r from-emerald-600 to-teal-600 text-white text-sm font-semibold flex items-center gap-2">
                            <Rocket size={16} /> Deploy Website / Bot (ZIP)
                          </button>
                          <button onClick={() => setNav("pdf-tools")} className="btn-3d px-4 py-2.5 rounded-xl bg-gradient-to-r from-fuchsia-600 to-pink-600 text-white text-sm font-semibold flex items-center gap-2">
                            <FileText size={16} /> PDF &amp; Word Studio
                          </button>
                          <button onClick={() => setNav("developer")} className="px-4 py-2.5 rounded-xl bg-amber-500/15 border border-amber-400/40 text-amber-200 hover:bg-amber-500/25 text-sm font-semibold flex items-center gap-2">
                            <Code2 size={16} /> Developer Skills
                          </button>
                          <a href="https://t.me/Reeldownlaoderbyshivam27_bot" target="_blank" rel="noreferrer" className="px-4 py-2.5 rounded-xl border border-sky-400/50 bg-sky-500/15 text-sky-200 hover:bg-sky-500/25 text-sm font-semibold">
                            Try Telegram Bot ↗
                          </a>
                        </div>
                      </div>

                      {/* Embedded AI Promo Video */}
                      <div className="lg:col-span-5">
                        <div className="rounded-2xl overflow-hidden border border-indigo-400/40 bg-slate-950/90 shadow-2xl shadow-indigo-500/25">
                          <video
                            src="/promo-shivam.mp4"
                            controls
                            preload="none"
                            muted
                            loop
                            playsInline
                            onPlay={() => {
                              const vidAd = publicPosts.find((x) => x.media_type === "video");
                              if (vidAd) trackAdView(vidAd.id);
                            }}
                            className="w-full aspect-video object-cover"
                          />
                          <div className="px-3 py-2 flex items-center justify-between text-[11px] text-slate-300 border-t border-slate-800">
                            <span>🎬 Official AI Showcase Video Ad</span>
                            <button type="button" onClick={() => setNav("feed")} className="text-indigo-400 font-semibold hover:underline">
                              Posts &amp; Video Ads →
                            </button>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>

                {/* Telegram Bot Promotion Showcase Card */}
                <div className="card-3d rounded-2xl p-5 bg-gradient-to-r from-sky-600/15 via-indigo-600/15 to-emerald-600/15 border border-sky-500/30 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
                  <div className="space-y-1">
                    <div className="text-xs font-bold uppercase tracking-wider text-sky-400">ReelTube Official Telegram Bot &amp; Community</div>
                    <div className="text-base font-bold">ReelTube by Shivam: Download Reels, Merge PDFs &amp; Deploy Live Inside Telegram!</div>
                    <p className="text-xs text-slate-300">Send any link or PDF/Word file to <strong className="text-sky-300">@Reeldownlaoderbyshivam27_bot</strong> • Official channel: <strong className="text-emerald-300">@reeldownloadershivam</strong></p>
                  </div>
                  <div className="flex flex-wrap gap-2 shrink-0">
                    <a href="https://t.me/Reeldownlaoderbyshivam27_bot" target="_blank" rel="noreferrer" className="btn-3d px-4 py-2 rounded-xl bg-sky-600 text-white text-xs font-bold">Open Bot Now ↗</a>
                    <a href="https://t.me/reeldownloadershivam" target="_blank" rel="noreferrer" className="px-4 py-2 rounded-xl border border-emerald-400/50 text-emerald-300 text-xs font-bold hover:bg-emerald-500/10">Join Channel ↗</a>
                  </div>
                </div>

                {/* Quick Paste & Download Bar on Home */}
                <form onSubmit={handleStartDownload} className={`rounded-2xl p-4 border flex flex-col sm:flex-row gap-2.5 items-stretch sm:items-center ${dark ? "bg-slate-900/80 border-indigo-500/30" : "bg-white border-indigo-200"}`}>
                  <input
                    type="text"
                    value={urlInput}
                    onChange={(e) => setUrlInput(e.target.value)}
                    placeholder="Paste Instagram Reel, YouTube Short, TikTok, or Video URL here..."
                    className={`flex-1 rounded-xl px-3.5 py-2.5 text-sm border outline-none focus:ring-2 focus:ring-indigo-500 ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`}
                  />
                  <button type="submit" disabled={downloadBusy} className="btn-3d px-5 py-2.5 rounded-xl bg-gradient-to-r from-emerald-600 to-indigo-600 hover:opacity-95 text-white text-xs font-bold flex items-center justify-center gap-1.5 shrink-0 disabled:opacity-60">
                    <Download size={15} /> {downloadBusy ? "Starting..." : "Download Now"}
                  </button>
                </form>

                {/* Quick Taskbar */}
                <div className="flex flex-wrap gap-2">
                  {[
                    { label: "🌐 Deploy Website (ZIP)", action: () => setNav("deploy-hub") },
                    { label: "🤖 Deploy Bot (Token+ZIP)", action: () => setNav("deploy-hub") },
                    { label: "👨‍💻 Developer Skills", action: () => setNav("developer") },
                    { label: "PDF Merge / Edit", action: () => setNav("pdf-tools") },
                    { label: "Word ↔ PDF", action: () => { setPdfOp("word_to_pdf"); setNav("pdf-tools"); } },
                    { label: "Posts & Ads Hub", action: () => setNav("feed") },
                    { label: "Instagram Reels", action: () => setNav("instagram") },
                    { label: "YouTube Shorts", action: () => setNav("youtube") },
                    { label: "Video Studio", action: () => setNav("video-tools") },
                    { label: "Audio Studio", action: () => setNav("audio-tools") },
                    { label: "Image Studio", action: () => setNav("image-tools") },
                    { label: "2FA Security", action: () => setNav("profile") },
                  ].map((b) => (
                    <button key={b.label} onClick={b.action} className={`px-3 py-1.5 rounded-xl text-xs font-semibold border transition ${dark ? "bg-slate-900/70 border-slate-800 hover:border-indigo-500/50 text-slate-300" : "bg-white border-slate-200 hover:border-indigo-400 text-slate-700"}`}>
                      {b.label}
                    </button>
                  ))}
                </div>

                <div className="perspective-wrap grid grid-cols-2 lg:grid-cols-4 gap-4">
                  {[
                    { label: "Total Downloads", val: statsSummary.total, color: "text-indigo-400" },
                    { label: "Completed", val: statsSummary.completed, color: "text-emerald-400" },
                    { label: "Active Queue", val: statsSummary.active, color: "text-amber-400" },
                    { label: "Failed", val: statsSummary.failed, color: "text-rose-400" },
                  ].map((c) => (
                    <div key={c.label} className={`card-3d rounded-2xl p-4 border ${dark ? "bg-slate-900/75 border-slate-800" : "bg-white border-slate-200"}`}>
                      <div className="text-xs text-slate-400">{c.label}</div>
                      <div className={`text-2xl font-bold mt-1 ${c.color}`}>{c.val}</div>
                    </div>
                  ))}
                </div>

                {jobs.some((j) => j.status === "completed") && (
                  <div className={`rounded-2xl p-4 border space-y-2.5 ${dark ? "bg-slate-900/75 border-emerald-500/30" : "bg-white border-emerald-200"}`}>
                    <div className="flex items-center justify-between">
                      <h3 className="text-sm font-bold text-emerald-400 flex items-center gap-2"><Download size={15} /> Ready to Download</h3>
                      <button onClick={() => setNav("downloader")} className="text-xs text-indigo-400 underline">Open Downloader</button>
                    </div>
                    <div className="grid sm:grid-cols-2 gap-2.5">
                      {jobs.filter((j) => j.status === "completed").slice(0, 4).map((j) => (
                        <div key={j.id} className={`p-3 rounded-xl border flex items-center justify-between gap-2 ${dark ? "bg-slate-950/70 border-slate-800" : "bg-slate-50 border-slate-200"}`}>
                          <div className="min-w-0">
                            <div className="text-xs font-semibold truncate">{j.title}</div>
                            <div className="text-[11px] text-slate-400">{j.platform} • {j.quality}</div>
                          </div>
                          <a href={downloadUrlForJob(j.id)} download className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold flex items-center gap-1 shrink-0">
                            <Download size={13} /> Download
                          </a>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {publicPosts.length > 0 && (
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <h3 className="text-sm font-bold text-indigo-300 flex items-center gap-2"><Megaphone size={15} /> Featured Posts, Videos &amp; Sponsored Ads</h3>
                      <button onClick={() => setNav("feed")} className="text-xs text-indigo-400 underline">View All</button>
                    </div>
                    <div className="grid md:grid-cols-2 gap-4">
                      {publicPosts.slice(0, 4).map((p) => (
                        <div key={p.id} className={`card-3d rounded-2xl p-4 border ${p.kind === "ad" ? "border-amber-500/40 bg-amber-950/10" : "border-slate-800 bg-slate-900/70"} space-y-2`}>
                          <div className="flex items-center justify-between">
                            <span className={`text-[10px] font-bold uppercase px-2 py-0.5 rounded-full ${p.kind === "ad" ? "bg-amber-500/20 text-amber-300" : "bg-indigo-500/20 text-indigo-300"}`}>{p.kind === "ad" ? "Sponsored Ad" : "Media Post"}</span>
                            <span className="text-[11px] text-slate-400">{p.views || 0} views • {p.clicks || 0} clicks</span>
                          </div>
                          <div className="font-bold text-sm">{p.title}</div>
                          {p.body && <p className="text-xs text-slate-300">{p.body}</p>}
                          {p.has_media && p.media_type === "image" && <img src={`${getApiBase()}${p.media_url}`} alt={p.title} className="w-full max-h-48 object-cover rounded-xl" />}
                          {p.has_media && p.media_type === "video" && <video src={`${getApiBase()}${p.media_url}`} controls muted playsInline onPlay={() => trackAdView(p.id)} className="w-full max-h-48 rounded-xl bg-black" />}
                          <div className="flex flex-wrap gap-2">
                            {p.has_media && p.media_url && (
                              <a
                                href={`${getApiBase()}${p.media_url}`}
                                download
                                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold"
                              >
                                <Download size={12} /> Download Media
                              </a>
                            )}
                            {p.cta_url && (
                              <a
                                href={p.cta_url}
                                target="_blank"
                                rel="noreferrer"
                                onClick={() => apiFetch(`/api/posts/${p.id}/click`, { method: "POST" }).catch(() => {})}
                                className="inline-block px-3 py-1.5 rounded-lg bg-gradient-to-r from-indigo-600 to-purple-600 text-white text-xs font-semibold"
                              >
                                {p.cta_label || "Visit Link"} ↗
                              </a>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </>
            )}

            {/* POSTS & ADS HUB */}
            {nav === "feed" && (
              <div className={`card-3d rounded-2xl p-6 border ${dark ? "bg-slate-900/75 border-slate-800" : "bg-white border-slate-200"} space-y-4`}>
                <div className="flex items-center justify-between">
                  <h2 className="text-lg font-bold flex items-center gap-2"><Megaphone size={18} className="text-amber-400" /> Community Posts, Videos, Images &amp; Ads</h2>
                  <button onClick={loadPublicPosts} className="text-xs text-indigo-400 flex items-center gap-1"><RefreshCw size={12} /> Refresh</button>
                </div>
                {publicPosts.length === 0 ? (
                  <div className="text-xs text-slate-400 py-8 text-center border border-dashed border-slate-800 rounded-xl">No posts or ads published yet. Admin can upload video/image posts and sponsored ads from the Admin Portal.</div>
                ) : (
                  <div className="grid md:grid-cols-2 gap-4">
                    {publicPosts.map((p) => (
                      <div key={p.id} className={`card-3d rounded-2xl p-4 border ${p.kind === "ad" ? "border-amber-500/40 bg-amber-950/15" : "border-slate-800 bg-slate-950/60"} space-y-2.5`}>
                        <div className="flex justify-between items-center">
                          <span className={`text-[10px] font-bold uppercase px-2 py-0.5 rounded-full ${p.kind === "ad" ? "bg-amber-500/20 text-amber-300" : "bg-indigo-500/20 text-indigo-300"}`}>{p.kind === "ad" ? "Sponsored Ad" : "Video / Image Post"}</span>
                          <span className="text-[11px] text-slate-400">{p.views || 0} views • {p.clicks || 0} clicks</span>
                        </div>
                        <h3 className="font-bold text-sm">{p.title}</h3>
                        {p.body && <p className="text-xs text-slate-300">{p.body}</p>}
                        {p.has_media && p.media_type === "image" && <img src={`${getApiBase()}${p.media_url}`} alt={p.title} className="w-full max-h-60 object-cover rounded-xl" />}
                        {p.has_media && p.media_type === "video" && <video src={`${getApiBase()}${p.media_url}`} controls muted playsInline onPlay={() => trackAdView(p.id)} className="w-full max-h-60 rounded-xl bg-black" />}
                        {p.cta_url && (
                          <a
                            href={p.cta_url}
                            target="_blank"
                            rel="noreferrer"
                            onClick={() => apiFetch(`/api/posts/${p.id}/click`, { method: "POST" }).catch(() => {})}
                            className="inline-block btn-3d px-4 py-1.5 rounded-xl bg-indigo-600 text-white text-xs font-semibold"
                          >
                            {p.cta_label || "Open Link"} ↗
                          </a>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* DOWNLOADER & PLATFORM TABS */}
            {(nav === "downloader" || nav === "home" || isPlatformTab) && (
              <div className={`rounded-2xl p-5 lg:p-6 border ${dark ? "bg-slate-900/70 border-slate-800" : "bg-white border-slate-200"}`}>
                <div className="flex items-center justify-between mb-4">
                  <h2 className="text-lg font-bold flex items-center gap-2">
                    <Download size={18} className="text-indigo-400" />
                    {isPlatformTab ? `${nav.toUpperCase()} Downloader` : "Universal URL Downloader"}
                  </h2>
                  <div className="flex flex-wrap items-center gap-3">
                    <button type="button" onClick={handlePasteClipboard} className="px-2.5 py-1 rounded-lg text-xs border border-indigo-500/40 text-indigo-300 hover:bg-indigo-500/10">
                      Paste URL
                    </button>
                    <label className="px-2.5 py-1 rounded-lg text-xs border border-slate-700 text-slate-300 hover:bg-slate-800 cursor-pointer">
                      Import .TXT
                      <input
                        type="file"
                        accept=".txt"
                        className="hidden"
                        onChange={async (e) => {
                          const f = e.target.files?.[0];
                          if (!f) return;
                          const txt = await f.text();
                          setBulkMode(true);
                          setUrlInput(txt);
                          notify(`Imported URLs from ${f.name}`, "success");
                        }}
                      />
                    </label>
                    <label className="flex items-center gap-2 text-xs text-slate-400 cursor-pointer">
                      <input type="checkbox" checked={bulkMode} onChange={(e) => setBulkMode(e.target.checked)} className="rounded" />
                      Bulk URL Mode
                    </label>
                  </div>
                </div>

                <form onSubmit={handleStartDownload} className="space-y-4">
                  {bulkMode ? (
                    <textarea
                      rows={4}
                      value={urlInput}
                      onChange={(e) => setUrlInput(e.target.value)}
                      placeholder="Paste multiple URLs (one per line) from Instagram, YouTube, TikTok, Twitter/X, Vimeo..."
                      className={`w-full rounded-xl p-3.5 text-sm border outline-none focus:ring-2 focus:ring-indigo-500 ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`}
                    />
                  ) : (
                    <input
                      type="text"
                      value={urlInput}
                      onChange={(e) => setUrlInput(e.target.value)}
                      placeholder="Paste any public video URL (YouTube, Shorts, Instagram Reel, TikTok, TeraBox, Direct MP4)..."
                      className={`w-full rounded-xl p-3.5 text-sm border outline-none focus:ring-2 focus:ring-indigo-500 ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`}
                    />
                  )}

                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    <select value={quality} onChange={(e) => setQuality(e.target.value)} className={`rounded-xl px-3 py-2 text-sm border ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`}>
                      {["2160p", "1440p", "1080p", "720p", "480p", "360p"].map((q) => (
                        <option key={q} value={q}>{q}</option>
                      ))}
                    </select>
                    <select value={format} onChange={(e) => setFormat(e.target.value)} className={`rounded-xl px-3 py-2 text-sm border ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`}>
                      {["mp4", "webm", "mp3", "m4a", "wav"].map((f) => (
                        <option key={f} value={f}>{f.toUpperCase()}</option>
                      ))}
                    </select>
                    <input
                      type="text"
                      value={folder}
                      onChange={(e) => setFolder(e.target.value)}
                      placeholder="Folder (e.g. Reels)"
                      className={`rounded-xl px-3 py-2 text-sm border ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`}
                    />
                    <div className="flex flex-wrap gap-2">
                      <button type="button" onClick={handleInspect} disabled={inspecting} className="flex-1 rounded-xl px-3 py-2 text-xs font-semibold border border-slate-700 hover:bg-slate-800 disabled:opacity-60">
                        {inspecting ? "Inspecting..." : "Preview"}
                      </button>
                      <button type="submit" disabled={downloadBusy} className="flex-1 rounded-xl px-3 py-2 text-xs font-semibold bg-gradient-to-r from-indigo-600 to-purple-600 hover:opacity-95 text-white disabled:opacity-60">
                        {downloadBusy ? "Starting..." : "Download"}
                      </button>
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
                    <label className="flex items-center gap-2 cursor-pointer">
                      <input type="checkbox" checked={autoSaveFiles} onChange={(e) => setAutoSaveFiles(e.target.checked)} className="rounded" />
                      Auto-save file to browser when download completes
                    </label>
                    <span>Max 500 MB on Web • All platforms supported</span>
                  </div>
                </form>

                {downloadError && (
                  <div className="mt-4 p-3.5 rounded-xl border border-rose-500/40 bg-rose-950/30 text-rose-200 text-xs flex flex-wrap items-center justify-between gap-2">
                    <span>❌ <strong>Download Error:</strong> {downloadError}</span>
                    <button type="button" onClick={() => setDownloadError("")} className="px-2 py-0.5 rounded border border-rose-400/40 text-rose-300">Dismiss</button>
                  </div>
                )}

                {inspected && (
                  <div className="mt-4 p-4 rounded-xl border border-indigo-500/30 bg-indigo-950/20 flex flex-col sm:flex-row gap-4 items-start sm:items-center">
                    {inspected.thumbnail && <img src={inspected.thumbnail} alt="" className="w-32 h-20 object-cover rounded-lg" />}
                    <div className="flex-1 text-xs space-y-1">
                      <div className="font-bold text-sm">{inspected.title}</div>
                      <div className="text-slate-400">Platform: {inspected.platform} • Type: {inspected.media_type} • Uploader: {inspected.uploader || "-"}</div>
                      <div className="text-indigo-300">Available: {(inspected.available_resolutions || []).join(", ")}</div>
                    </div>
                    <button
                      type="button"
                      onClick={handleStartDownload}
                      disabled={downloadBusy}
                      className="px-4 py-2 rounded-xl bg-gradient-to-r from-emerald-600 to-indigo-600 hover:opacity-95 text-white text-xs font-bold flex items-center gap-1.5 shrink-0 disabled:opacity-60"
                    >
                      <Download size={14} /> {downloadBusy ? "Starting..." : "Download Now"}
                    </button>
                  </div>
                )}

                {/* Live Queue / Recent */}
                <div className="mt-6 space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-semibold text-slate-300">Download Queue & Recent</h3>
                    <button onClick={loadJobs} className="text-xs text-indigo-400 flex items-center gap-1"><RefreshCw size={12} /> Refresh</button>
                  </div>
                  {filteredJobs.length === 0 ? (
                    <div className="text-xs text-slate-500 py-6 text-center border border-dashed border-slate-800 rounded-xl">No downloads yet. Paste a link above to start!</div>
                  ) : (
                    filteredJobs.slice(0, 8).map((j) => (
                      <div key={j.id} className={`p-3.5 rounded-xl border flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${dark ? "bg-slate-950/70 border-slate-800" : "bg-slate-50 border-slate-200"}`}>
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center gap-2">
                            <span className="text-xs px-2 py-0.5 rounded bg-indigo-500/15 text-indigo-300">{j.platform}</span>
                            <span className="font-medium text-sm truncate">{j.title}</span>
                          </div>
                          <div className="mt-1 text-xs text-slate-400 flex flex-wrap gap-3">
                            <span>Status: <strong className={j.status === "completed" ? "text-emerald-400" : j.status === "failed" ? "text-rose-400" : "text-amber-400"}>{j.status}</strong></span>
                            <span>Quality: {j.quality}</span>
                            <span>Folder: {j.folder}</span>
                            {j.file_size > 0 && <span>{(j.file_size / (1024 * 1024)).toFixed(2)} MB</span>}
                          </div>
                          <div className="mt-1.5 w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
                            <div className={`h-full transition-all ${j.status === "completed" ? "bg-emerald-500" : j.status === "failed" ? "bg-rose-500" : "bg-indigo-500"}`} style={{ width: `${j.progress || (j.status === "completed" ? 100 : 25)}%` }} />
                          </div>
                          {j.error_message && <div className="mt-1 text-xs text-rose-400">{j.error_message}</div>}
                        </div>
                        <div className="flex items-center gap-1.5">
                          {j.status === "completed" && (
                            <>
                              <a href={downloadUrlForJob(j.id)} download className="px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold flex items-center gap-1 shadow-sm">
                                <Download size={13} /> Download
                              </a>
                              <button onClick={() => setQrJobId(j.id)} className="p-1.5 rounded-lg border border-slate-700 hover:bg-slate-800" title="QR Share"><QrCode size={14} /></button>
                              <button onClick={() => { navigator.clipboard?.writeText(downloadUrlForJob(j.id)); notify("Download link copied!", "success"); }} className="p-1.5 rounded-lg border border-slate-700 hover:bg-slate-800" title="Copy Share Link"><Share2 size={14} /></button>
                              {j.metadata_json && (
                                <button onClick={() => setMetaModal(JSON.parse(j.metadata_json))} className="px-2 py-1.5 rounded-lg border border-slate-700 text-xs">Meta</button>
                              )}
                            </>
                          )}
                          {["queued", "downloading"].includes(j.status) && (
                            <>
                              <button onClick={() => handleJobAction(j.id, "pause")} className="p-1.5 rounded-lg border border-slate-700"><Pause size={14} /></button>
                              <button onClick={() => handleJobAction(j.id, "cancel")} className="p-1.5 rounded-lg border border-rose-500/40 text-rose-400"><X size={14} /></button>
                            </>
                          )}
                          {["failed", "paused", "cancelled"].includes(j.status) && (
                            <button onClick={() => handleJobAction(j.id, "retry")} className="p-1.5 rounded-lg border border-indigo-500/40 text-indigo-400"><Play size={14} /></button>
                          )}
                          <button onClick={() => handleJobAction(j.id, "favorite")} className={`p-1.5 rounded-lg border border-slate-700 ${j.is_favorite ? "text-amber-400" : "text-slate-500"}`}><Star size={14} /></button>
                          <button onClick={() => handleDeleteJob(j.id)} className="p-1.5 rounded-lg border border-rose-500/30 text-rose-400 hover:bg-rose-950/30" title="Delete"><Trash2 size={14} /></button>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}

            {/* MEDIA STUDIO (VIDEO / AUDIO / IMAGE TOOLS) */}
            {["video-tools", "audio-tools", "image-tools"].includes(nav) && (
              <div className={`rounded-2xl p-6 border ${dark ? "bg-slate-900/70 border-slate-800" : "bg-white border-slate-200"}`}>
                <h2 className="text-lg font-bold mb-4 capitalize">{nav.replace("-", " ")} Studio</h2>
                <div className="grid sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs text-slate-400 mb-1">Operation</label>
                    <select value={toolOp} onChange={(e) => setToolOp(e.target.value)} className={`w-full rounded-xl px-3 py-2.5 text-sm border ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`}>
                      {nav === "video-tools" && ["convert", "resize", "trim", "compress", "rotate", "crop", "thumbnail", "metadata"].map((o) => <option key={o} value={o}>{o}</option>)}
                      {nav === "audio-tools" && ["extract", "convert", "trim", "volume", "metadata"].map((o) => <option key={o} value={o}>{o}</option>)}
                      {nav === "image-tools" && ["convert", "compress", "resize", "crop", "thumbnail", "metadata"].map((o) => <option key={o} value={o}>{o}</option>)}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs text-slate-400 mb-1">Upload File</label>
                    <input type="file" onChange={(e) => setToolFile(e.target.files?.[0] || null)} className="w-full text-xs file:mr-3 file:py-2 file:px-3 file:rounded-lg file:border-0 file:bg-indigo-600 file:text-white" />
                  </div>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-4">
                  <input placeholder="Format (mp4/webm/mp3/png/webp)" value={toolParams.format} onChange={(e) => setToolParams({ ...toolParams, format: e.target.value })} className={`rounded-xl px-3 py-2 text-xs border ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`} />
                  <input placeholder="Height (e.g. 720)" value={toolParams.height} onChange={(e) => setToolParams({ ...toolParams, height: e.target.value })} className={`rounded-xl px-3 py-2 text-xs border ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`} />
                  <input placeholder="Start (00:00:00)" value={toolParams.start} onChange={(e) => setToolParams({ ...toolParams, start: e.target.value })} className={`rounded-xl px-3 py-2 text-xs border ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`} />
                  <input placeholder="End (00:00:10)" value={toolParams.end} onChange={(e) => setToolParams({ ...toolParams, end: e.target.value })} className={`rounded-xl px-3 py-2 text-xs border ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`} />
                </div>

                <div className="flex flex-wrap gap-2 mt-3">
                  {nav === "video-tools" && (
                    <>
                      <button type="button" onClick={() => { setToolOp("crop"); setToolParams({ ...toolParams, width: "1080", height: "1920" }); }} className="px-2.5 py-1 rounded-lg border border-slate-700 text-xs">9:16 Reels Preset</button>
                      <button type="button" onClick={() => { setToolOp("resize"); setToolParams({ ...toolParams, height: "1080" }); }} className="px-2.5 py-1 rounded-lg border border-slate-700 text-xs">1080p Full HD</button>
                    </>
                  )}
                  {nav === "audio-tools" && (
                    <>
                      <button type="button" onClick={() => { setToolOp("volume"); setToolParams({ ...toolParams, volume: "1.8" }); }} className="px-2.5 py-1 rounded-lg border border-slate-700 text-xs">1.8x Bass/Volume Boost</button>
                      <button type="button" onClick={() => { setToolOp("trim"); setToolParams({ ...toolParams, start: "00:00:00", end: "00:00:30" }); }} className="px-2.5 py-1 rounded-lg border border-slate-700 text-xs">30s Ringtone Trim</button>
                    </>
                  )}
                  {nav === "image-tools" && (
                    <>
                      <button type="button" onClick={() => { setToolOp("resize"); setToolParams({ ...toolParams, width: "1080", height: "1080" }); }} className="px-2.5 py-1 rounded-lg border border-slate-700 text-xs">IG Post 1080×1080</button>
                      <button type="button" onClick={() => { setToolOp("resize"); setToolParams({ ...toolParams, width: "1280", height: "720" }); }} className="px-2.5 py-1 rounded-lg border border-slate-700 text-xs">YT Thumb 1280×720</button>
                    </>
                  )}
                </div>

                <button
                  onClick={() => handleToolSubmit(nav.split("-")[0])}
                  disabled={toolBusy}
                  className="mt-4 px-5 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 to-purple-600 text-white text-sm font-semibold flex items-center gap-2"
                >
                  <Upload size={16} /> {toolBusy ? "Processing..." : "Run Media Tool"}
                </button>

                {toolOutput?.type === "file" && (
                  <div className="mt-4 p-4 rounded-xl border border-emerald-500/30 bg-emerald-950/20 flex items-center justify-between">
                    <span className="text-sm text-emerald-300 flex items-center gap-2"><CheckCircle2 size={16} /> Processed file ready!</span>
                    <a href={toolOutput.url} download={toolOutput.name} className="px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold">Download Output</a>
                  </div>
                )}
                {toolOutput?.type === "json" && (
                  <pre className="mt-4 p-4 rounded-xl bg-slate-950 border border-slate-800 text-xs overflow-x-auto max-h-80">{JSON.stringify(toolOutput.data, null, 2)}</pre>
                )}
              </div>
            )}

            {/* PDF & WORD EDITOR / MERGER STUDIO */}
            {(nav === "pdf-tools" || nav === "home") && (
              <div className={`card-3d rounded-2xl p-6 border ${dark ? "bg-slate-900/75 border-slate-800" : "bg-white border-slate-200"} space-y-5`}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-lg font-bold flex items-center gap-2">
                      <FileText size={18} className="text-fuchsia-400" />
                      PDF Merger, Editor &amp; Word Converter Studio
                    </h2>
                    <p className="text-xs text-slate-400">Sequential Merge, Back-to-Back Interleave, Images→PDF, Word↔PDF, Split, Rotate, Watermark, Page Numbers, Compress, Protect &amp; Metadata</p>
                  </div>
                </div>

                {/* Quick Operation Buttons */}
                <div className="flex flex-wrap gap-2">
                  {[
                    { id: "merge", label: "🔗 Merge PDFs" },
                    { id: "interleave", label: "🔄 Back-to-Back (2 PDFs)" },
                    { id: "images_to_pdf", label: "🖼️ Images → PDF" },
                    { id: "word_to_pdf", label: "📝 Word (.docx) → PDF" },
                    { id: "pdf_to_word", label: "📄 PDF → Word (.docx)" },
                    { id: "text_to_pdf", label: "✍️ Text → PDF" },
                    { id: "split", label: "✂️ Extract Pages" },
                    { id: "split_zip", label: "📦 Burst All Pages (ZIP)" },
                    { id: "delete_pages", label: "🗑️ Delete Pages" },
                    { id: "reorder", label: "🔀 Reorder Pages" },
                    { id: "rotate", label: "🔄 Rotate Pages" },
                    { id: "stamp", label: "💧 Watermark + Page#" },
                    { id: "compress", label: "🗜️ Compress PDF" },
                    { id: "protect", label: "🔐 Lock Password" },
                    { id: "unlock", label: "🔓 Unlock PDF" },
                    { id: "edit_metadata", label: "🏷️ Edit Metadata" },
                    { id: "inspect", label: "🔍 Inspect PDF" },
                  ].map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => setPdfOp(item.id)}
                      className={`px-3 py-1.5 rounded-xl text-xs font-semibold border transition ${pdfOp === item.id ? "bg-gradient-to-r from-fuchsia-600 to-indigo-600 text-white border-transparent shadow-md" : "border-slate-700 text-slate-300 hover:bg-slate-800"}`}
                    >
                      {item.label}
                    </button>
                  ))}
                </div>

                <div className="grid sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs text-slate-400 mb-1">Upload PDF / Word (.docx) / Images (Select 1 or Multiple)</label>
                    <input
                      type="file"
                      multiple
                      accept=".pdf,.docx,.jpg,.jpeg,.png,.webp,.txt"
                      onChange={(e) => setPdfFiles(Array.from(e.target.files || []))}
                      className="w-full text-xs file:mr-3 file:py-2 file:px-3 file:rounded-lg file:border-0 file:bg-fuchsia-600 file:text-white"
                    />
                    {pdfFiles.length > 0 && (
                      <div className="mt-2 text-xs text-emerald-300">
                        Selected {pdfFiles.length} file(s): {pdfFiles.map((f) => f.name).join(" → ")}
                      </div>
                    )}
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <input placeholder="Pages (e.g. 1-3,5 / reverse)" value={pdfParams.pages} onChange={(e) => setPdfParams({ ...pdfParams, pages: e.target.value })} className={`rounded-xl px-3 py-2 text-xs border ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`} />
                    <input placeholder="Rotate (90 / 180 / 270)" value={pdfParams.degrees} onChange={(e) => setPdfParams({ ...pdfParams, degrees: e.target.value })} className={`rounded-xl px-3 py-2 text-xs border ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`} />
                    <input placeholder="Watermark Text" value={pdfParams.watermark} onChange={(e) => setPdfParams({ ...pdfParams, watermark: e.target.value })} className={`rounded-xl px-3 py-2 text-xs border ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`} />
                    <input type="password" placeholder="PDF Password / Unlock" value={pdfParams.new_password} onChange={(e) => setPdfParams({ ...pdfParams, new_password: e.target.value, password: e.target.value })} className={`rounded-xl px-3 py-2 text-xs border ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`} />
                  </div>
                </div>

                {(pdfOp === "interleave" || pdfOp === "edit_metadata" || pdfOp === "text_to_pdf") && (
                  <div className="space-y-3">
                    {pdfOp === "interleave" && (
                      <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
                        <input type="checkbox" checked={pdfParams.reverse_second === "true"} onChange={(e) => setPdfParams({ ...pdfParams, reverse_second: e.target.checked ? "true" : "false" })} />
                        Reverse page order of 2nd PDF (Back-side duplex scanner mode)
                      </label>
                    )}
                    {pdfOp === "edit_metadata" && (
                      <div className="grid sm:grid-cols-3 gap-2">
                        <input placeholder="PDF Title" value={pdfParams.title} onChange={(e) => setPdfParams({ ...pdfParams, title: e.target.value })} className={`rounded-xl px-3 py-2 text-xs border ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`} />
                        <input placeholder="Author" value={pdfParams.author} onChange={(e) => setPdfParams({ ...pdfParams, author: e.target.value })} className={`rounded-xl px-3 py-2 text-xs border ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`} />
                        <input placeholder="Subject" value={pdfParams.subject} onChange={(e) => setPdfParams({ ...pdfParams, subject: e.target.value })} className={`rounded-xl px-3 py-2 text-xs border ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`} />
                      </div>
                    )}
                    {pdfOp === "text_to_pdf" && (
                      <textarea rows={4} placeholder="Type or paste document text here to convert into a formatted PDF..." value={pdfParams.text} onChange={(e) => setPdfParams({ ...pdfParams, text: e.target.value })} className={`w-full rounded-xl p-3 text-xs border ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`} />
                    )}
                  </div>
                )}

                <button
                  onClick={handlePdfSubmit}
                  disabled={pdfBusy}
                  className="btn-3d px-5 py-2.5 rounded-xl bg-gradient-to-r from-fuchsia-600 to-indigo-600 text-white text-sm font-semibold flex items-center gap-2"
                >
                  <FileText size={16} /> {pdfBusy ? "Processing..." : `Run ${pdfOp.replace("_", " ").toUpperCase()}`}
                </button>

                {pdfOutput?.type === "file" && (
                  <div className="p-4 rounded-xl border border-emerald-500/30 bg-emerald-950/20 flex items-center justify-between">
                    <span className="text-sm text-emerald-300 flex items-center gap-2"><CheckCircle2 size={16} /> Output ready ({pdfOutput.name})!</span>
                    <a href={pdfOutput.url} download={pdfOutput.name} className="btn-3d px-4 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold">Download File</a>
                  </div>
                )}
                {pdfOutput?.type === "json" && (
                  <pre className="p-4 rounded-xl bg-slate-950 border border-slate-800 text-xs overflow-x-auto max-h-80">{JSON.stringify(pdfOutput.data, null, 2)}</pre>
                )}
              </div>
            )}

            {/* DEPLOY HUB (WORKSPACE & ADMIN SHARED VIEW — ZERO DUPLICATION) */}
            {(nav === "deploy-hub" || (nav === "admin-deploy" && user?.role === "admin")) && (
              <div className={`card-3d rounded-2xl p-6 border ${dark ? "bg-slate-900/75 border-slate-800" : "bg-white border-slate-200"} space-y-6 text-xs`}>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-xl font-bold text-emerald-300 flex items-center gap-2">
                      <Rocket size={20} className="text-emerald-400" />
                      Website &amp; Telegram Bot Deploy Hub
                    </h2>
                    <p className="text-slate-400 mt-1">
                      Import any Website <strong>.zip / .html</strong> for an instant live URL, or enter a <strong>BOT_TOKEN + .zip / .py</strong> to launch a live Telegram Bot — 100% synced with <code className="text-sky-300">@Reeldownlaoderbyshivam27_bot</code> (<code>/deploy</code>).
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    {!user && (
                      <button onClick={() => { setAuthMode("login"); setAuthModal("user"); }} className="px-3.5 py-2 rounded-xl bg-indigo-600 text-white font-semibold">
                        Sign In to Deploy
                      </button>
                    )}
                    <button onClick={() => { loadDeployedProjects(); if (user?.role === "admin") loadAdmin(); }} className="px-3 py-2 rounded-xl border border-slate-700 flex items-center gap-1.5">
                      <RefreshCw size={13} /> Refresh
                    </button>
                  </div>
                </div>

                {lastDeployedResult && (
                  <div className="p-4 rounded-2xl border border-emerald-400/40 bg-emerald-950/30 flex flex-wrap items-center justify-between gap-3">
                    <div className="space-y-1">
                      <div className="text-sm font-bold text-emerald-300 flex items-center gap-2">
                        <CheckCircle2 size={16} />
                        {lastDeployedResult.kind === "site" ? `Website Live: ${lastDeployedResult.name}` : `Telegram Bot Live: ${lastDeployedResult.name}`}
                      </div>
                      {lastDeployedResult.url && (
                        <div className="text-sky-300 break-all font-mono">{lastDeployedResult.url}</div>
                      )}
                      {lastDeployedResult.pid > 0 && (
                        <div className="text-slate-300">Status: <strong className="text-emerald-400">{lastDeployedResult.status}</strong> • PID: {lastDeployedResult.pid}</div>
                      )}
                    </div>
                    {lastDeployedResult.url && (
                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={() => { navigator.clipboard?.writeText(lastDeployedResult.url); notify("Live URL copied!", "success"); }}
                          className="px-3 py-1.5 rounded-xl border border-sky-400/40 text-sky-200 flex items-center gap-1.5"
                        >
                          <Copy size={13} /> Copy Link
                        </button>
                        <a href={lastDeployedResult.url} target="_blank" rel="noreferrer" className="btn-3d px-4 py-1.5 rounded-xl bg-emerald-600 text-white font-semibold flex items-center gap-1.5">
                          <ExternalLink size={13} /> Open Live Link
                        </a>
                      </div>
                    )}
                  </div>
                )}

                <div className="grid lg:grid-cols-2 gap-5">
                  {/* Deploy Website ZIP -> Live Link */}
                  <form
                    onSubmit={async (e) => {
                      e.preventDefault();
                      if (!user) {
                        setAuthMode("login");
                        setAuthModal("user");
                        notify("Please sign in or register first to host your website.", "info");
                        return;
                      }
                      setDeployBusy(true);
                      try {
                        const fd = new FormData();
                        fd.append("name", siteForm.name || siteFile?.name?.replace(/\.(zip|html|htm)$/i, "") || "my-site");
                        fd.append("html_code", siteForm.html_code);
                        if (siteFile) fd.append("file", siteFile);
                        const endpoint = user.role === "admin" ? "/api/admin/deploy/site" : "/api/deploy/site";
                        const r = await apiFetch(endpoint, { method: "POST", body: fd });
                        const fullUrl = `${fullPublicBase()}${r.url_path}`;
                        setLastDeployedResult({ kind: "site", name: r.project?.name || siteForm.name, url: fullUrl, status: "live" });
                        notify(`Website deployed live at ${r.url_path}!`, "success");
                        setSiteForm({ name: "", html_code: "" }); setSiteFile(null);
                        loadDeployedProjects();
                        if (user.role === "admin") loadAdmin();
                      } catch (err) { notify(err.message, "error"); }
                      finally { setDeployBusy(false); }
                    }}
                    className="p-5 rounded-2xl border border-indigo-500/35 bg-slate-950/70 space-y-3.5"
                  >
                    <h3 className="text-sm font-bold text-indigo-300 flex items-center gap-2"><Globe size={16} /> Import Website (.ZIP / .HTML) → Live Link</h3>
                    <input placeholder="Website Name / Slug (optional if uploading ZIP)" value={siteForm.name} onChange={(e) => setSiteForm({ ...siteForm, name: e.target.value })} className="w-full rounded-xl px-3 py-2.5 bg-slate-900 border border-slate-800" />
                    <label className="block rounded-xl border border-dashed border-indigo-500/40 bg-indigo-950/20 p-4 text-center cursor-pointer hover:border-indigo-400 transition">
                      <Upload size={18} className="mx-auto mb-1 text-indigo-400" />
                      <div className="font-semibold text-indigo-200">{siteFile ? `Selected: ${siteFile.name} (${(siteFile.size / 1024).toFixed(1)} KB)` : "Click to Import Website .ZIP or .HTML Archive"}</div>
                      <div className="text-[11px] text-slate-400 mt-0.5">Supports Vite/React dist ZIPs, static HTML/CSS/JS bundles &amp; single index.html</div>
                      <input type="file" accept=".zip,.html,.htm" onChange={(e) => setSiteFile(e.target.files?.[0] || null)} className="hidden" />
                    </label>
                    <textarea rows={3} placeholder="Or paste raw HTML directly..." value={siteForm.html_code} onChange={(e) => setSiteForm({ ...siteForm, html_code: e.target.value })} className="w-full rounded-xl p-2.5 bg-slate-900 border border-slate-800" />
                    <button disabled={deployBusy} type="submit" className="btn-3d w-full px-4 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 to-purple-600 text-white font-semibold">
                      {deployBusy ? "Deploying Website..." : "🚀 Import ZIP & Deploy Website Live"}
                    </button>
                  </form>

                  {/* Deploy Telegram Bot (BOT_TOKEN + ZIP / .py) */}
                  <form
                    onSubmit={async (e) => {
                      e.preventDefault();
                      if (!user) {
                        setAuthMode("login");
                        setAuthModal("user");
                        notify("Please sign in first to host your Telegram Bot.", "info");
                        return;
                      }
                      setDeployBusy(true);
                      try {
                        const fd = new FormData();
                        fd.append("name", botForm.name);
                        fd.append("bot_token", botForm.bot_token);
                        fd.append("code_text", botForm.code_text);
                        fd.append("auto_start", "true");
                        if (botFile) fd.append("file", botFile);
                        const endpoint = user.role === "admin" ? "/api/admin/deploy/bot" : "/api/deploy/bot";
                        const r = await apiFetch(endpoint, { method: "POST", body: fd });
                        const pr = r.project;
                        setLastDeployedResult({
                          kind: "bot",
                          name: pr?.name || botForm.name || "HostedBot",
                          url: pr?.bot_url || "",
                          status: pr?.live_status || "running",
                          pid: pr?.pid || 0,
                        });
                        notify("Telegram Bot deployed & running live!", "success");
                        setBotForm({ name: "", bot_token: "", code_text: "" }); setBotFile(null);
                        loadDeployedProjects();
                        if (user.role === "admin") loadAdmin();
                      } catch (err) { notify(err.message, "error"); }
                      finally { setDeployBusy(false); }
                    }}
                    className="p-5 rounded-2xl border border-emerald-500/35 bg-slate-950/70 space-y-3.5"
                  >
                    <h3 className="text-sm font-bold text-emerald-300 flex items-center gap-2"><Terminal size={16} /> Import Bot (.ZIP / .PY) + BOT_TOKEN → Live Bot</h3>
                    <input placeholder="Bot Name (auto-detected from @BotUsername if blank)" value={botForm.name} onChange={(e) => setBotForm({ ...botForm, name: e.target.value })} className="w-full rounded-xl px-3 py-2.5 bg-slate-900 border border-slate-800" />
                    <input required placeholder="Paste Telegram BOT_TOKEN (e.g. 123456:ABC...)" value={botForm.bot_token} onChange={(e) => setBotForm({ ...botForm, bot_token: e.target.value })} className="w-full rounded-xl px-3 py-2.5 bg-slate-900 border border-slate-800 font-mono" />
                    <label className="block rounded-xl border border-dashed border-emerald-500/40 bg-emerald-950/20 p-4 text-center cursor-pointer hover:border-emerald-400 transition">
                      <Upload size={18} className="mx-auto mb-1 text-emerald-400" />
                      <div className="font-semibold text-emerald-200">{botFile ? `Selected: ${botFile.name} (${(botFile.size / 1024).toFixed(1)} KB)` : "Click to Import Bot .ZIP or .PY File"}</div>
                      <div className="text-[11px] text-slate-400 mt-0.5">
                        {user?.role === "admin"
                          ? "Admin active: custom .zip / .py + requirements.txt supported & launched automatically"
                          : "Leave blank to launch Instant Token Starter Bot (custom .py/.zip upload requires Admin auth)"}
                      </div>
                      <input type="file" accept=".zip,.py" onChange={(e) => setBotFile(e.target.files?.[0] || null)} className="hidden" />
                    </label>
                    <textarea rows={2} placeholder="Optional: Paste Python bot code or leave blank for Instant Starter Bot" value={botForm.code_text} onChange={(e) => setBotForm({ ...botForm, code_text: e.target.value })} className="w-full rounded-xl p-2.5 bg-slate-900 border border-slate-800" />
                    <button disabled={deployBusy} type="submit" className="btn-3d w-full px-4 py-2.5 rounded-xl bg-gradient-to-r from-emerald-600 to-teal-600 text-white font-semibold">
                      {deployBusy ? "Launching Bot..." : "⚡ Deploy & Launch Live Telegram Bot"}
                    </button>
                  </form>
                </div>

                <div>
                  <h3 className="text-sm font-bold mb-2.5">Live Hosted Websites &amp; Telegram Bots ({(nav === "admin-deploy" ? adminData.projects : deployedProjects).length})</h3>
                  <div className="space-y-2">
                    {(nav === "admin-deploy" ? adminData.projects : deployedProjects).map((pr) => (
                      <div key={pr.id} className="p-3.5 rounded-xl border border-slate-800 bg-slate-950/60 flex flex-wrap items-center justify-between gap-2">
                        <div className="space-y-0.5">
                          <div>
                            <span className="px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-300 font-bold uppercase mr-2">{pr.kind}</span>
                            <strong>{pr.name}</strong> • Status: <strong className={pr.live_status === "running" || pr.live_status === "live" ? "text-emerald-400" : "text-amber-400"}>{pr.live_status}</strong>
                            {pr.masked_token && <span className="text-slate-400 ml-2">Token: {pr.masked_token} (PID {pr.pid})</span>}
                          </div>
                          {pr.url_path && (
                            <div className="flex flex-wrap items-center gap-2 pt-1">
                              <a href={`${fullPublicBase()}${pr.url_path}`} target="_blank" rel="noreferrer" className="text-sky-400 underline break-all">
                                {fullPublicBase()}{pr.url_path} ↗
                              </a>
                              <button
                                type="button"
                                onClick={() => { navigator.clipboard?.writeText(`${fullPublicBase()}${pr.url_path}`); notify("Live URL copied!", "success"); }}
                                className="px-2 py-0.5 rounded border border-slate-700 text-slate-300"
                              >
                                Copy URL
                              </button>
                            </div>
                          )}
                          {pr.bot_url && (
                            <div className="pt-1">
                              <a href={pr.bot_url} target="_blank" rel="noreferrer" className="text-emerald-300 underline">
                                Open @{pr.bot_username} on Telegram ↗
                              </a>
                            </div>
                          )}
                        </div>
                        <div className="flex items-center gap-1.5">
                          {pr.kind === "bot" && user && (
                            <>
                              <button onClick={async () => { await apiFetch(`/api/deploy/bots/${pr.id}/action`, { method: "POST", body: JSON.stringify({ action: "restart" }) }); loadDeployedProjects(); if (user?.role === "admin") loadAdmin(); }} className="px-2.5 py-1 rounded border border-emerald-500/40 text-emerald-300">Start/Restart</button>
                              <button onClick={async () => { await apiFetch(`/api/deploy/bots/${pr.id}/action`, { method: "POST", body: JSON.stringify({ action: "stop" }) }); loadDeployedProjects(); if (user?.role === "admin") loadAdmin(); }} className="px-2.5 py-1 rounded border border-amber-500/40 text-amber-300">Stop</button>
                              <button onClick={async () => { const r = await apiFetch(`/api/deploy/bots/${pr.id}/logs`); setBotLogsModal({ name: pr.name, logs: r.logs, status: r.live_status }); }} className="px-2.5 py-1 rounded border border-slate-700">Logs</button>
                            </>
                          )}
                          {user && (user.role === "admin" || !["site_reel-downloader-by-shivam", "site_resume-shivam"].includes(pr.id)) && (
                            <button onClick={async () => { try { await apiFetch(`/api/deploy/${pr.id}`, { method: "DELETE" }); loadDeployedProjects(); if (user?.role === "admin") loadAdmin(); notify("Project deleted", "info"); } catch (e) { notify(e.message, "error"); } }} className="px-2.5 py-1 rounded border border-rose-500/40 text-rose-400">Delete</button>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {/* DEVELOPER SKILLS & PASSWORD-PROTECTED DETAILS */}
            {nav === "developer" && (
              <div className="space-y-6">
                {/* Public Skills-Only Header */}
                <div className="perspective-wrap">
                  <div className="card-3d rounded-3xl p-6 lg:p-8 bg-gradient-to-br from-indigo-600/25 via-slate-900/90 to-emerald-600/20 border border-indigo-400/40 shadow-2xl">
                    <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
                      <div className="flex items-start gap-4">
                        <div className="h-16 w-16 shrink-0 rounded-2xl bg-gradient-to-br from-indigo-500 via-purple-500 to-pink-500 flex items-center justify-center text-white text-2xl font-extrabold shadow-xl shadow-indigo-500/40">
                          SY
                        </div>
                        <div className="space-y-1.5">
                          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-[11px] font-bold bg-indigo-500/20 border border-indigo-400/40 text-indigo-200">
                            <Shield size={12} /> Public Skills View • Personal Details Protected
                          </div>
                          <h2 className="text-2xl lg:text-3xl font-extrabold tracking-tight">
                            {devProfile.name} <span className="text-sm font-semibold text-indigo-300">({devProfile.brand})</span>
                          </h2>
                          <p className="text-sm text-indigo-200 font-medium">{devProfile.headline || "Technical & Cybersecurity Skills"}</p>
                        </div>
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        <a
                          href="/sites/resume-shivam/"
                          target="_blank"
                          rel="noreferrer"
                          className="px-3.5 py-2 rounded-xl border border-indigo-400/40 bg-indigo-500/15 text-indigo-200 text-xs font-semibold flex items-center gap-1.5"
                        >
                          <ExternalLink size={14} /> Resume Shivam Site
                        </a>
                        <a
                          href="https://t.me/developershivvam"
                          target="_blank"
                          rel="noreferrer"
                          className="px-3.5 py-2 rounded-xl border border-sky-400/40 bg-sky-500/15 text-sky-200 text-xs font-semibold flex items-center gap-1.5"
                        >
                          Contact @developershivvam
                        </a>
                        {devUnlocked ? (
                          <button
                            type="button"
                            onClick={() => {
                              setDevUnlocked(null);
                              setDevSessionKey("");
                            }}
                            className="px-4 py-2 rounded-xl border border-emerald-400/40 bg-emerald-500/15 text-emerald-200 text-xs font-semibold flex items-center gap-1.5"
                          >
                            <Lock size={14} /> Lock Developer Details
                          </button>
                        ) : (
                          <span className="px-3.5 py-2 rounded-xl border border-amber-400/40 bg-amber-500/10 text-amber-200 text-xs font-semibold flex items-center gap-1.5">
                            <Lock size={14} /> Details Password-Locked
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                </div>

                {/* Public Interactive Skills Matrix */}
                <div className={`card-3d rounded-2xl p-5 border ${dark ? "bg-slate-900/75 border-slate-800" : "bg-white border-slate-200"} space-y-4`}>
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <h3 className="text-base font-bold text-purple-300 flex items-center gap-2"><Shield size={17} /> Technical &amp; Cybersecurity Skills</h3>
                    <div className="flex flex-wrap gap-1.5">
                      {["All", ...Object.keys(devProfile.skills || {})].map((cat) => (
                        <button
                          key={cat}
                          type="button"
                          onClick={() => setDevSkillFilter(cat)}
                          className={`px-3 py-1 rounded-xl text-[11px] font-semibold border transition ${devSkillFilter === cat ? "bg-indigo-600 text-white border-transparent" : "border-slate-700 text-slate-300 hover:bg-slate-800"}`}
                        >
                          {cat}
                        </button>
                      ))}
                    </div>
                  </div>
                  <div className="grid md:grid-cols-2 gap-4">
                    {Object.entries(devProfile.skills || {})
                      .filter(([cat]) => devSkillFilter === "All" || devSkillFilter === cat)
                      .map(([cat, items]) => (
                        <div key={cat} className="p-4 rounded-xl border border-slate-800 bg-slate-950/60 space-y-2">
                          <div className="text-xs font-bold text-indigo-300 uppercase tracking-wider">{cat}</div>
                          <ul className="text-xs text-slate-300 space-y-1 list-disc pl-4">
                            {items.map((item) => <li key={item}>{item}</li>)}
                          </ul>
                        </div>
                      ))}
                  </div>
                </div>

                {/* Password-Protected Developer Details */}
                {!devUnlocked ? (
                  <form onSubmit={handleDevUnlock} className={`card-3d rounded-2xl p-6 border ${dark ? "bg-slate-900/80 border-amber-500/30" : "bg-white border-amber-300"} space-y-4`}>
                    <div className="flex items-start gap-3">
                      <div className="p-2.5 rounded-xl bg-amber-500/15 border border-amber-400/30 text-amber-300">
                        <Lock size={18} />
                      </div>
                      <div className="space-y-1">
                        <h3 className="text-base font-bold text-amber-200">Protected Developer Details</h3>
                        <p className="text-xs text-slate-400">
                          Developer background, academic details, projects, and handles are restricted. Enter the developer password to unlock.
                        </p>
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-3">
                      <input
                        type="password"
                        value={devPasswordInput}
                        onChange={(e) => setDevPasswordInput(e.target.value)}
                        placeholder="Enter developer password..."
                        className={`flex-1 min-w-[220px] px-4 py-2.5 rounded-xl text-sm border ${dark ? "bg-slate-950 border-slate-700 text-slate-100" : "bg-slate-50 border-slate-300"}`}
                      />
                      <button
                        type="submit"
                        disabled={devUnlockBusy}
                        className="btn-3d px-5 py-2.5 rounded-xl bg-gradient-to-r from-amber-500 to-indigo-600 text-white text-sm font-bold flex items-center gap-2 disabled:opacity-60"
                      >
                        <Lock size={15} /> {devUnlockBusy ? "Verifying..." : "Unlock Details"}
                      </button>
                    </div>
                  </form>
                ) : (
                  <div className="space-y-5">
                    {/* Unlocked Contact, Links & Password-Protected PDF Download */}
                    <div className={`card-3d rounded-2xl p-5 border ${dark ? "bg-slate-900/75 border-emerald-500/40" : "bg-white border-emerald-300"} space-y-4`}>
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <h3 className="text-base font-bold text-emerald-300 flex items-center gap-2">
                          <CheckCircle2 size={17} /> Unlocked Developer Details &amp; Resume PDF
                        </h3>
                        <div className="flex flex-wrap gap-2">
                          <button
                            type="button"
                            disabled={devPdfBusy}
                            onClick={() => handleDevPdfDownload(true)}
                            className="btn-3d px-3.5 py-1.5 rounded-xl bg-gradient-to-r from-indigo-600 to-purple-600 text-white text-xs font-bold flex items-center gap-1.5 disabled:opacity-60"
                          >
                            <Lock size={13} /> {devPdfBusy ? "Generating..." : "Download Password-Locked PDF"}
                          </button>
                          <button
                            type="button"
                            disabled={devPdfBusy}
                            onClick={() => handleDevPdfDownload(false)}
                            className="px-3.5 py-1.5 rounded-xl border border-emerald-400/40 bg-emerald-500/15 text-emerald-200 text-xs font-semibold flex items-center gap-1.5 disabled:opacity-60"
                          >
                            <FileText size={13} /> Download ATS PDF
                          </button>
                          {devUnlocked.linkedin && (
                            <a href={devUnlocked.linkedin} target="_blank" rel="noreferrer" className="px-3 py-1.5 rounded-xl border border-sky-400/40 bg-sky-500/15 text-sky-200 text-xs font-semibold flex items-center gap-1.5">
                              <ExternalLink size={13} /> LinkedIn
                            </a>
                          )}
                          {devUnlocked.github && (
                            <a href={devUnlocked.github} target="_blank" rel="noreferrer" className="px-3 py-1.5 rounded-xl border border-slate-700 bg-slate-950 text-slate-200 text-xs font-semibold flex items-center gap-1.5">
                              <Code2 size={13} /> GitHub
                            </a>
                          )}
                          {devUnlocked.telegram && (
                            <a href={devUnlocked.telegram} target="_blank" rel="noreferrer" className="px-3 py-1.5 rounded-xl border border-emerald-400/40 bg-emerald-500/15 text-emerald-200 text-xs font-semibold flex items-center gap-1.5">
                              Telegram ({devUnlocked.handle || "@developershivvam"})
                            </a>
                          )}
                          {devUnlocked.bot && (
                            <a href={devUnlocked.bot} target="_blank" rel="noreferrer" className="px-3 py-1.5 rounded-xl border border-indigo-400/40 bg-indigo-500/15 text-indigo-200 text-xs font-semibold flex items-center gap-1.5">
                              <Rocket size={13} /> Bot
                            </a>
                          )}
                        </div>
                      </div>

                      <p className="text-xs text-slate-200 font-medium">{devUnlocked.headline}</p>
                      <div className="flex flex-wrap gap-4 text-xs text-slate-300 pt-1">
                        {devUnlocked.location && <span className="flex items-center gap-1.5"><Globe size={13} className="text-sky-400" /> {devUnlocked.location}</span>}
                        {devUnlocked.email && (
                          <a href={`mailto:${devUnlocked.email}`} className="flex items-center gap-1.5 hover:text-white">
                            <Mail size={13} className="text-indigo-400" /> {devUnlocked.email}
                          </a>
                        )}
                        {devUnlocked.phone && (
                          <a href={`tel:${devUnlocked.phone}`} className="flex items-center gap-1.5 hover:text-white">
                            <Phone size={13} className="text-emerald-400" /> {devUnlocked.phone}
                          </a>
                        )}
                      </div>
                      {devUnlocked.summary && <p className="text-xs text-slate-300 leading-relaxed">{devUnlocked.summary}</p>}
                      {devUnlocked.objective && (
                        <div className="p-3 rounded-xl border border-indigo-500/30 bg-indigo-950/20 text-xs text-indigo-200">
                          <strong>Career Objective:</strong> {devUnlocked.objective}
                        </div>
                      )}
                    </div>

                    {/* Education & Internship */}
                    <div className="grid lg:grid-cols-2 gap-5">
                      <div className={`card-3d rounded-2xl p-5 border ${dark ? "bg-slate-900/75 border-slate-800" : "bg-white border-slate-200"} space-y-3`}>
                        <h3 className="text-base font-bold text-emerald-300 flex items-center gap-2"><GraduationCap size={17} /> Education</h3>
                        {(Array.isArray(devUnlocked.education) ? devUnlocked.education : []).map((edu) => (
                          <div key={edu.degree} className="p-3.5 rounded-xl border border-slate-800 bg-slate-950/60 space-y-1.5">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <div className="text-sm font-bold text-white">{edu.degree}</div>
                              <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 font-semibold">
                                Expected {edu.expected_graduation}
                              </span>
                            </div>
                            <div className="text-xs text-sky-300 font-medium">{edu.institution}</div>
                            <div className="text-xs text-slate-300">{edu.stage} • {edu.cgpa}</div>
                          </div>
                        ))}
                      </div>

                      {devUnlocked.internship && (
                        <div className={`card-3d rounded-2xl p-5 border ${dark ? "bg-slate-900/75 border-slate-800" : "bg-white border-slate-200"} space-y-3`}>
                          <h3 className="text-base font-bold text-purple-300 flex items-center gap-2"><Briefcase size={17} /> Internship Experience</h3>
                          <div className="p-3.5 rounded-xl border border-slate-800 bg-slate-950/60 space-y-2">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <div className="text-sm font-bold text-white">{devUnlocked.internship.company}</div>
                              <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-purple-500/15 text-purple-300 font-semibold">
                                {devUnlocked.internship.duration}
                              </span>
                            </div>
                            <div className="text-xs text-indigo-300 font-medium">
                              {devUnlocked.internship.role} — {devUnlocked.internship.project}
                            </div>
                            <ul className="text-xs text-slate-300 space-y-1 list-disc pl-4">
                              {(devUnlocked.internship.highlights || []).map((h) => <li key={h}>{h}</li>)}
                            </ul>
                          </div>
                        </div>
                      )}
                    </div>

                    {/* Projects + Labs & Career Focus */}
                    <div className="grid lg:grid-cols-12 gap-5">
                      <div className={`lg:col-span-7 card-3d rounded-2xl p-5 border ${dark ? "bg-slate-900/75 border-slate-800" : "bg-white border-slate-200"} space-y-3`}>
                        <h3 className="text-base font-bold text-amber-300 flex items-center gap-2">
                          <Rocket size={17} /> GitHub &amp; Academic Projects ({(devUnlocked.projects || []).length})
                        </h3>
                        <div className="space-y-3">
                          {(devUnlocked.projects || []).map((proj) => (
                            <div key={proj.title} className="p-3.5 rounded-xl border border-slate-800 bg-slate-950/60 space-y-1">
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <div className="text-sm font-bold text-white">{proj.title}</div>
                                {proj.url && (
                                  <a href={proj.url} target="_blank" rel="noreferrer" className="text-[11px] text-sky-300 hover:underline flex items-center gap-1">
                                    <ExternalLink size={11} /> Link
                                  </a>
                                )}
                              </div>
                              <div className="text-[11px] font-semibold text-indigo-300">{proj.stack}</div>
                              <p className="text-xs text-slate-300 leading-relaxed">{proj.desc}</p>
                            </div>
                          ))}
                        </div>
                      </div>

                      <div className={`lg:col-span-5 card-3d rounded-2xl p-5 border ${dark ? "bg-slate-900/75 border-slate-800" : "bg-white border-slate-200"} space-y-4`}>
                        <div className="space-y-2.5">
                          <h3 className="text-base font-bold text-sky-300 flex items-center gap-2"><Award size={17} /> SOC &amp; Security Labs</h3>
                          {(devUnlocked.labs || []).map((lab) => (
                            <div key={lab} className="p-3 rounded-xl border border-sky-900/40 bg-sky-950/15 text-xs text-slate-200 leading-relaxed">
                              {lab}
                            </div>
                          ))}
                        </div>
                        {devUnlocked.career_interests && (
                          <div className="space-y-2 pt-2 border-t border-slate-800">
                            <div className="text-xs font-bold text-emerald-300 uppercase tracking-wider">Career Focus</div>
                            {Object.entries(devUnlocked.career_interests).map(([group, roles]) => (
                              <div key={group} className="text-xs text-slate-300">
                                <span className="font-semibold text-white">{group}:</span> {roles.join(" • ")}
                              </div>
                            ))}
                          </div>
                        )}
                        {(devUnlocked.strengths || []).length > 0 && (
                          <div className="space-y-1.5 pt-2 border-t border-slate-800">
                            <div className="text-xs font-bold text-indigo-300 uppercase tracking-wider">Strengths</div>
                            <ul className="text-xs text-slate-300 space-y-1 list-disc pl-4">
                              {devUnlocked.strengths.map((s) => <li key={s}>{s}</li>)}
                            </ul>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* HISTORY */}
            {nav === "history" && (
              <div className={`rounded-2xl p-6 border ${dark ? "bg-slate-900/70 border-slate-800" : "bg-white border-slate-200"}`}>
                <div className="flex flex-wrap gap-3 mb-4">
                  <div className="flex-1 min-w-[200px] relative">
                    <Search size={14} className="absolute left-3 top-3 text-slate-400" />
                    <input value={searchQ} onChange={(e) => setSearchQ(e.target.value)} placeholder="Search history..." className={`w-full pl-9 pr-3 py-2 rounded-xl text-sm border ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`} />
                  </div>
                  <select value={filterPlatform} onChange={(e) => setFilterPlatform(e.target.value)} className={`rounded-xl px-3 py-2 text-sm border ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`}>
                    {["All", "YouTube", "YouTube Shorts", "Instagram", "TikTok", "TeraBox"].map((p) => <option key={p} value={p}>{p}</option>)}
                  </select>
                  <select value={filterStatus} onChange={(e) => setFilterStatus(e.target.value)} className={`rounded-xl px-3 py-2 text-sm border ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`}>
                    {["All", "completed", "failed", "queued", "cancelled"].map((s) => <option key={s} value={s}>{s}</option>)}
                  </select>
                  <button onClick={() => setFavOnly(!favOnly)} className={`px-3 py-2 rounded-xl text-xs border ${favOnly ? "border-amber-400 text-amber-300" : "border-slate-700"}`}>★ Favorites</button>
                </div>
                <div className="space-y-2">
                  {jobs.map((j) => (
                    <div key={j.id} className="p-3 rounded-xl border border-slate-800 flex items-center justify-between gap-3 text-xs">
                      <div className="truncate pr-3"><strong>{j.title}</strong> • {j.platform} • <span className={j.status === "completed" ? "text-emerald-400" : j.status === "failed" ? "text-rose-400" : "text-amber-400"}>{j.status}</span></div>
                      <div className="flex items-center gap-2 shrink-0">
                        {j.status === "completed" && (
                          <a href={downloadUrlForJob(j.id)} download className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-bold flex items-center gap-1">
                            <Download size={12} /> Download
                          </a>
                        )}
                        {["failed", "paused", "cancelled"].includes(j.status) && (
                          <button onClick={() => handleJobAction(j.id, "retry")} className="px-2.5 py-1.5 rounded-lg border border-indigo-500/40 text-indigo-300 font-semibold flex items-center gap-1">
                            <Play size={12} /> Retry
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* SCHEDULES */}
            {nav === "schedules" && (
              <div className={`rounded-2xl p-6 border ${dark ? "bg-slate-900/70 border-slate-800" : "bg-white border-slate-200"}`}>
                <h2 className="text-lg font-bold mb-3">Scheduled Downloads</h2>
                <div className="flex gap-2 mb-4">
                  <input value={urlInput} onChange={(e) => setUrlInput(e.target.value)} placeholder="URL to schedule..." className={`flex-1 rounded-xl px-3 py-2 text-sm border ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`} />
                  <button onClick={async () => {
                    try {
                      await apiFetch("/api/schedules", { method: "POST", body: JSON.stringify({ url: urlInput, quality, format, run_at: new Date(Date.now() + 3600000).toISOString() }) });
                      setUrlInput(""); loadSchedulesAndPresets(); notify("Download scheduled!", "success");
                    } catch (e) { notify(e.message, "error"); }
                  }} className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-semibold">Schedule (+1h)</button>
                </div>
                {schedules.map((s) => (
                  <div key={s.id} className="p-3 rounded-xl border border-slate-800 text-xs mb-2 flex justify-between">
                    <span className="truncate">{s.url}</span><span className="text-indigo-400">{s.run_at}</span>
                  </div>
                ))}
              </div>
            )}

            {/* CLOUD STORAGE */}
            {nav === "cloud" && (
              <div className={`rounded-2xl p-6 border ${dark ? "bg-slate-900/70 border-slate-800" : "bg-white border-slate-200"} space-y-4`}>
                <h2 className="text-lg font-bold">Cloud Storage &amp; Presets</h2>
                <p className="text-xs text-slate-400">Local server folder organization is active. Save quick presets below or connect Google Drive / Dropbox via OAuth env variables.</p>
                <div className="flex flex-wrap gap-2">
                  <input value={presetName} onChange={(e) => setPresetName(e.target.value)} placeholder="Preset name (e.g. HD Reels)" className={`rounded-xl px-3 py-2 text-xs border ${dark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-300"}`} />
                  <button onClick={async () => {
                    if (!presetName.trim()) return notify("Enter a preset name", "error");
                    await apiFetch("/api/presets", { method: "POST", body: JSON.stringify({ name: presetName, platform: "All", quality, format, folder }) });
                    setPresetName(""); loadSchedulesAndPresets(); notify("Preset saved!", "success");
                  }} className="px-3 py-2 rounded-xl bg-indigo-600 text-white text-xs font-semibold">Save Current Preset</button>
                </div>
                <div className="grid sm:grid-cols-2 gap-4">
                  {presets.map((p) => (
                    <div key={p.id} className="p-3 rounded-xl border border-slate-800 text-xs">
                      <strong>{p.name}</strong> — {p.platform} ({p.quality} / {p.format}) → Folder: {p.folder}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* PROFILE & SETTINGS */}
            {(nav === "profile" || nav === "settings") && (
              <div className={`rounded-2xl p-6 border ${dark ? "bg-slate-900/70 border-slate-800" : "bg-white border-slate-200"} space-y-4`}>
                <h2 className="text-lg font-bold">{nav === "profile" ? "User Profile" : "Preferences & Settings"}</h2>
                {user ? (
                  <div className="space-y-3 text-sm">
                    <div>Name: <strong>{user.name}</strong> ({user.email})</div>
                    <div className="flex flex-wrap gap-3">
                      <button onClick={async () => {
                        await apiFetch("/api/auth/profile", { method: "PUT", body: JSON.stringify({ theme: dark ? "light" : "dark", language: lang, default_quality: quality, default_format: format }) });
                        notify("Preferences saved!", "success");
                      }} className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-semibold">Save Preferences</button>
                      {user.role !== "admin" && (
                        <button onClick={async () => {
                          try {
                            const res = await apiFetch("/api/auth/2fa/setup", { method: "POST" });
                            setTotpSetup(res);
                          } catch (e) { notify(e.message, "error"); }
                        }} className="px-4 py-2 rounded-xl border border-emerald-500/40 text-emerald-300 text-xs font-semibold">Setup 2FA Authenticator</button>
                      )}
                    </div>
                    {totpSetup && (
                      <div className="p-4 rounded-xl border border-emerald-500/30 bg-emerald-950/15 space-y-3">
                        <div className="text-xs font-semibold text-emerald-300">Scan QR in Google Authenticator / Authy, then enter 6-digit code:</div>
                        <img src={totpSetup.qr_data_url} alt="2FA QR" className="w-40 h-40 rounded-lg bg-white p-2" />
                        <div className="text-xs text-slate-400">Manual Key: <code>{totpSetup.secret}</code></div>
                        <div className="flex gap-2">
                          <input value={totpVerifyCode} onChange={(e) => setTotpVerifyCode(e.target.value)} placeholder="6-digit code" className="rounded-xl px-3 py-2 text-xs bg-slate-950 border border-slate-800" />
                          <button onClick={async () => {
                            try {
                              await apiFetch("/api/auth/2fa/verify", { method: "POST", body: JSON.stringify({ code: totpVerifyCode }) });
                              setTotpSetup(null); setTotpVerifyCode(""); notify("2FA Authenticator enabled!", "success");
                            } catch (e) { notify(e.message, "error"); }
                          }} className="px-3 py-2 rounded-xl bg-emerald-600 text-white text-xs font-semibold">Verify &amp; Enable 2FA</button>
                        </div>
                      </div>
                    )}
                  </div>
                ) : (
                  <button onClick={() => setAuthModal("user")} className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-semibold">Sign In / Register to Save Profile</button>
                )}
              </div>
            )}

            {/* HELP */}
            {nav === "help" && (
              <div className="space-y-5 text-sm">
                <div className={`rounded-2xl p-6 border ${dark ? "bg-slate-900/70 border-slate-800" : "bg-white border-slate-200"} space-y-3`}>
                  <h2 className="text-xl font-bold">Help Manual &amp; Features Guide — SHIVAM DEVELOPER</h2>
                  <p className="text-slate-400">
                    Welcome to the **Ultimate All-in-One Video, Reels &amp; Media Downloader** ecosystem — combining our Telegram Bot (
                    <a className="text-indigo-400 underline" href="https://t.me/Reeldownlaoderbyshivam27_bot" target="_blank" rel="noreferrer">@Reeldownlaoderbyshivam27_bot</a>
                    ) with this full SaaS Web Dashboard &amp; Media Studio.
                  </p>
                  <div className="flex flex-wrap gap-3 pt-1">
                    <a className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-medium" href="https://t.me/Reeldownlaoderbyshivam27_bot" target="_blank" rel="noreferrer">Open Telegram Bot</a>
                    <a className="px-3 py-1.5 rounded-lg border border-slate-700 text-xs font-medium" href="https://t.me/reeldownloadershivam" target="_blank" rel="noreferrer">Join @reeldownloadershivam</a>
                  </div>
                </div>

                <div className="grid md:grid-cols-2 gap-4">
                  <div className={`rounded-2xl p-5 border ${dark ? "bg-slate-900/70 border-slate-800" : "bg-white border-slate-200"} space-y-2`}>
                    <h3 className="font-semibold text-indigo-400">1. Multi-Platform Downloader</h3>
                    <p className="text-slate-400 text-xs leading-relaxed">
                      Supports public links from **YouTube (Videos &amp; Shorts), Instagram (Reels, Posts, Carousels), TikTok, Facebook, X/Twitter, Pinterest, Reddit, LinkedIn, Vimeo, Dailymotion, Twitch, TeraBox**, and direct `.mp4` URLs.
                    </p>
                    <ul className="text-xs text-slate-400 list-disc pl-4 space-y-1">
                      <li>Single &amp; Bulk URL queue with Inspect preview</li>
                      <li>Pause, Resume, Cancel &amp; Retry controls</li>
                      <li>Automatic FFmpeg stereo audio-video merging</li>
                      <li>QR Code generation for easy file sharing</li>
                    </ul>
                  </div>

                  <div className={`rounded-2xl p-5 border ${dark ? "bg-slate-900/70 border-slate-800" : "bg-white border-slate-200"} space-y-2`}>
                    <h3 className="font-semibold text-emerald-400">2. Media Studio (Video, Audio &amp; Image)</h3>
                    <ul className="text-xs text-slate-400 list-disc pl-4 space-y-1">
                      <li><strong>Video Tools:</strong> MP4/WebM export, 360p–2160p scaling, trim, compress, rotate, crop, thumbnail extraction &amp; metadata.</li>
                      <li><strong>Audio Tools:</strong> MP3/WAV/AAC conversion, audio extraction, trim &amp; volume adjustment.</li>
                      <li><strong>Image Tools:</strong> JPG/PNG/WebP conversion, compress, resize, crop &amp; thumbnails.</li>
                    </ul>
                  </div>

                  <div className={`rounded-2xl p-5 border ${dark ? "bg-slate-900/70 border-slate-800" : "bg-white border-slate-200"} space-y-2`}>
                    <h3 className="font-semibold text-amber-400">3. Advanced Video Metadata Extractor</h3>
                    <p className="text-xs text-slate-400 leading-relaxed">
                      Every Telegram video download automatically generates a detailed report (plus optional JSON) using FFprobe &amp; Exif metadata:
                    </p>
                    <ul className="text-xs text-slate-400 list-disc pl-4 space-y-1">
                      <li>Technical specs: Codec, FPS, resolution, aspect ratio, bitrate, channels</li>
                      <li>Timestamps: Creation, file modified, download &amp; platform upload date</li>
                      <li>Embedded GPS coordinates + Google Maps link (when present in file)</li>
                      <li>Camera/device tags &amp; transparent status (`FOUND` / `NOT AVAILABLE`)</li>
                    </ul>
                  </div>

                  <div className={`rounded-2xl p-5 border ${dark ? "bg-slate-900/70 border-slate-800" : "bg-white border-slate-200"} space-y-2`}>
                    <h3 className="font-semibold text-sky-400">4. Telegram Bot Commands &amp; Tips</h3>
                    <ul className="text-xs text-slate-400 list-disc pl-4 space-y-1">
                      <li><code>/start</code> — Welcome menu, features &amp; channel verification</li>
                      <li><code>/deploy</code>, <code>/deploysite</code>, <code>/deploybot</code> — Import Website ZIP → Live Link, or Bot Token + ZIP → Live Bot</li>
                      <li><code>/studio</code> &amp; <code>/pdf</code> — Launch 3D Website &amp; PDF Merger inside Telegram</li>
                      <li><code>/developer</code> — View Developer Skills &amp; Unlock Protected Details</li>
                      <li><code>/help</code>, <code>/mydata</code>, <code>/unsubscribe</code> / <code>/subscribe</code></li>
                      <li><strong>Note:</strong> Telegram bots have a 50 MB send limit; use this Web Dashboard for larger files or Studio edits, and only use public/authorized URLs.</li>
                    </ul>
                  </div>

                  <div className={`rounded-2xl p-5 border md:col-span-2 ${dark ? "bg-slate-900/70 border-slate-800" : "bg-white border-slate-200"} space-y-2`}>
                    <h3 className="font-semibold text-fuchsia-400">5. Website &amp; Bot ZIP Deploy Hub + Developer Skills</h3>
                    <p className="text-xs text-slate-400 leading-relaxed">
                      Import any <code>.zip</code> website bundle to get a live hosted link (<code>/sites/&lt;slug&gt;/</code>), or launch a Telegram bot by providing its <code>BOT_TOKEN</code> (and <code>.zip</code>/<code>.py</code> archive for Admins). Open <strong>Deploy Sites &amp; Bots</strong> or <strong>Developer Skills</strong> right from the sidebar!
                    </p>
                  </div>
                </div>
              </div>
            )}

            {/* ADMIN PANEL */}
            {nav.startsWith("admin-") && nav !== "admin-deploy" && user?.role === "admin" && (
              <div className={`rounded-2xl p-6 border ${dark ? "bg-slate-900/70 border-slate-800" : "bg-white border-slate-200"} space-y-5`}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-lg font-bold text-amber-400">
                      {ADMIN_NAV.find((a) => a.id === nav)?.label || nav.replace("admin-", "Admin ")}
                    </h2>
                    <p className="text-[11px] text-slate-400">Full visibility across user deeds, downloads, security events, visitor IPs &amp; system controls.</p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <button
                      type="button"
                      onClick={() => setAdminLiveAuto((v) => !v)}
                      className={`px-3 py-1.5 rounded-lg border font-semibold flex items-center gap-1.5 ${adminLiveAuto ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300" : "border-slate-700 text-slate-400"}`}
                    >
                      <span className={`h-2 w-2 rounded-full ${adminLiveAuto ? "bg-emerald-400 animate-pulse" : "bg-slate-500"}`} />
                      Live 10s
                    </button>
                    {nav !== "admin-logs" && (
                      <button type="button" onClick={() => setNav("admin-logs")} className="px-3 py-1.5 rounded-lg border border-indigo-500/40 bg-indigo-500/15 text-indigo-200 font-semibold">
                        View All Logs &amp; Deeds
                      </button>
                    )}
                    <button type="button" onClick={handleExportAuditLogs} className="px-3 py-1.5 rounded-lg border border-slate-700 hover:bg-slate-800 font-semibold">
                      Export Audit JSON
                    </button>
                    <button type="button" onClick={() => loadAdmin()} className="px-3 py-1.5 rounded-lg border border-slate-700 hover:bg-slate-800 font-semibold flex items-center gap-1">
                      <RefreshCw size={12} /> Refresh
                    </button>
                  </div>
                </div>

                {nav === "admin-overview" && adminData.overview && (
                  <div className="space-y-6">
                    <div className="grid grid-cols-2 lg:grid-cols-6 gap-3">
                      <div className="p-4 rounded-xl border border-slate-800 bg-slate-950/50">
                        <div className="text-[11px] text-slate-400">TG / Web Users</div>
                        <div className="text-xl font-bold mt-1">{adminData.overview.telegram_stats.total_users} / {adminData.overview.web_users_total}</div>
                      </div>
                      <div className="p-4 rounded-xl border border-slate-800 bg-slate-950/50">
                        <div className="text-[11px] text-slate-400">Logged Deeds (24h / All)</div>
                        <div className="text-xl font-bold text-indigo-300 mt-1">
                          {adminData.overview.activity_summary?.events_24h ?? 0} / {adminData.overview.activity_summary?.total_events ?? adminData.overview.telegram_stats.total_events}
                        </div>
                      </div>
                      <div className="p-4 rounded-xl border border-slate-800 bg-slate-950/50">
                        <div className="text-[11px] text-slate-400">Web Jobs OK / Fail</div>
                        <div className="text-xl font-bold text-emerald-300 mt-1">{adminData.overview.web_jobs_completed} / {adminData.overview.web_jobs_failed}</div>
                      </div>
                      <div className="p-4 rounded-xl border border-rose-900/40 bg-rose-950/15">
                        <div className="text-[11px] text-rose-300">Security Alerts</div>
                        <div className="text-xl font-bold text-rose-400 mt-1">{adminData.overview.activity_summary?.security_events ?? 0}</div>
                      </div>
                      <div className="p-4 rounded-xl border border-sky-900/40 bg-sky-950/15">
                        <div className="text-[11px] text-sky-300">Visitor Sessions / IPs</div>
                        <div className="text-xl font-bold text-sky-300 mt-1">
                          {adminData.overview.activity_summary?.total_visitor_sessions ?? 0} / {adminData.overview.activity_summary?.unique_visitor_ips ?? 0}
                        </div>
                      </div>
                      <div className="p-4 rounded-xl border border-slate-800 bg-slate-950/50">
                        <div className="text-[11px] text-slate-400">Sites / Bots • Free GB</div>
                        <div className="text-xl font-bold mt-1">
                          {adminData.overview.deployed_sites_count ?? 0}/{adminData.overview.deployed_bots_count ?? 0} • {adminData.overview.storage_free_gb}G
                        </div>
                      </div>
                    </div>

                    {adminData.logs && (
                      <div className="grid lg:grid-cols-12 gap-4 text-xs">
                        <div className="lg:col-span-7 p-4 rounded-2xl border border-slate-800 bg-slate-950/60 space-y-3">
                          <div className="flex items-center justify-between gap-2">
                            <h3 className="font-bold text-sm text-indigo-300">Latest User Deeds &amp; Activities</h3>
                            <button type="button" onClick={() => setNav("admin-logs")} className="text-[11px] text-sky-300 hover:underline">
                              Filter &amp; Search All →
                            </button>
                          </div>
                          <div className="space-y-2 max-h-80 overflow-y-auto">
                            {(adminData.logs.activity_logs || []).slice(0, 15).map((l) => {
                              const ip = parseIpFromMeta(l.metadata);
                              return (
                                <div key={l.id} className="p-2.5 rounded-xl border border-slate-800/90 bg-slate-900/50 flex flex-wrap justify-between gap-2">
                                  <div className="min-w-0">
                                    <div className="font-semibold text-white">
                                      {DEED_LABELS[l.event_type] || l.event_type}{" "}
                                      <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">{l.event_type}</span>
                                    </div>
                                    <div className="text-slate-400 truncate">
                                      Actor: <strong className="text-slate-200">{l.username || `ID:${l.telegram_user_id}`}</strong>
                                      {ip ? ` • IP: ${ip}` : ""}
                                      {l.file_name ? ` • ${l.file_name}` : ""}
                                    </div>
                                  </div>
                                  <div className="text-right shrink-0 flex flex-col items-end gap-1">
                                    <div className="flex items-center gap-1.5">
                                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${["denied", "failed", "deleted"].includes((l.status || "").toLowerCase()) ? "bg-rose-500/20 text-rose-300" : "bg-emerald-500/20 text-emerald-300"}`}>
                                        {l.status || "ok"}
                                      </span>
                                      <button type="button" onClick={() => openEvidence(DEED_LABELS[l.event_type] || l.event_type, "Activity Deed", l)} className="px-2 py-0.5 rounded border border-indigo-500/40 text-indigo-300 text-[10px] hover:bg-indigo-500/20">
                                        Evidence
                                      </button>
                                    </div>
                                    <div className="text-[10px] text-slate-500">{l.timestamp}</div>
                                  </div>
                                </div>
                              );
                            })}
                          </div>
                        </div>

                        <div className="lg:col-span-5 p-4 rounded-2xl border border-slate-800 bg-slate-950/60 space-y-3">
                          <h3 className="font-bold text-sm text-sky-300">Recent Website &amp; Resume Visitors</h3>
                          <div className="space-y-2 max-h-80 overflow-y-auto">
                            {(adminData.logs.web_visitors || []).slice(0, 12).map((v) => (
                              <div key={v.session_id} className="p-2.5 rounded-xl border border-sky-900/40 bg-sky-950/15 space-y-1">
                                <div className="flex justify-between gap-2 items-center">
                                  <strong className="text-white">IP: {v.ip_address}</strong>
                                  <div className="flex items-center gap-1.5">
                                    <span className="text-emerald-300 font-semibold">{v.duration_sec}s</span>
                                    <button type="button" onClick={() => openEvidence(`Visitor ${v.ip_address}`, "Web Visitor Telemetry", v)} className="px-2 py-0.5 rounded border border-sky-500/40 text-sky-300 text-[10px] hover:bg-sky-500/20">
                                      Evidence
                                    </button>
                                  </div>
                                </div>
                                <div className="text-slate-400">
                                  Page: <span className="text-sky-300 font-semibold">/{v.page}</span> • {v.actions_count} pulses
                                  {v.user_email ? ` • ${v.user_email}` : ""}
                                </div>
                                <div className="text-[10px] text-slate-500">{v.last_seen_at}</div>
                              </div>
                            ))}
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                )}

                {nav === "admin-posts" && (
                  <div className="space-y-6 text-xs">
                    <form
                      onSubmit={async (e) => {
                        e.preventDefault();
                        setPostBusy(true);
                        try {
                          const fd = new FormData();
                          fd.append("kind", postForm.kind);
                          fd.append("title", postForm.title);
                          fd.append("body", postForm.body);
                          fd.append("cta_label", postForm.cta_label);
                          fd.append("cta_url", postForm.cta_url);
                          if (postFile) fd.append("file", postFile);
                          await apiFetch("/api/admin/posts", { method: "POST", body: fd });
                          notify("Post / Ad published!", "success");
                          setPostForm({ kind: "ad", title: "", body: "", cta_label: "Open Link", cta_url: "" }); setPostFile(null);
                          loadAdmin(); loadPublicPosts();
                        } catch (err) { notify(err.message, "error"); }
                        finally { setPostBusy(false); }
                      }}
                      className="p-4 rounded-2xl border border-amber-500/30 bg-slate-950/60 space-y-3"
                    >
                      <h3 className="text-sm font-bold text-amber-300">Publish Video Post, Image Post, or Sponsored Ad</h3>
                      <div className="grid sm:grid-cols-3 gap-2">
                        <select value={postForm.kind} onChange={(e) => setPostForm({ ...postForm, kind: e.target.value })} className="rounded-xl px-3 py-2 bg-slate-900 border border-slate-800">
                          <option value="ad">Sponsored Ad Banner</option>
                          <option value="post">Video / Image Post</option>
                        </select>
                        <input required placeholder="Post / Ad Title" value={postForm.title} onChange={(e) => setPostForm({ ...postForm, title: e.target.value })} className="sm:col-span-2 rounded-xl px-3 py-2 bg-slate-900 border border-slate-800" />
                      </div>
                      <textarea rows={2} placeholder="Description / Promo message..." value={postForm.body} onChange={(e) => setPostForm({ ...postForm, body: e.target.value })} className="w-full rounded-xl p-2.5 bg-slate-900 border border-slate-800" />
                      <div className="grid sm:grid-cols-3 gap-2">
                        <input placeholder="CTA Button Label" value={postForm.cta_label} onChange={(e) => setPostForm({ ...postForm, cta_label: e.target.value })} className="rounded-xl px-3 py-2 bg-slate-900 border border-slate-800" />
                        <input placeholder="Target URL (https://...)" value={postForm.cta_url} onChange={(e) => setPostForm({ ...postForm, cta_url: e.target.value })} className="rounded-xl px-3 py-2 bg-slate-900 border border-slate-800" />
                        <input type="file" accept="image/*,video/*" onChange={(e) => setPostFile(e.target.files?.[0] || null)} className="file:mr-2 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:bg-amber-600 file:text-white" />
                      </div>
                      <button disabled={postBusy} type="submit" className="btn-3d px-4 py-2 rounded-xl bg-amber-600 text-white font-semibold">Publish Now</button>
                    </form>

                    <div className="space-y-2">
                      {(adminData.posts || []).map((p) => (
                        <div key={p.id} className="p-3 rounded-xl border border-slate-800 flex flex-wrap items-center justify-between gap-2">
                          <div className="space-y-1">
                            <div>
                              <strong className="uppercase text-amber-400">[{p.kind} / {p.media_type}]</strong> <strong>{p.title}</strong>
                            </div>
                            <div className="text-slate-400">
                              {p.views || 0} views • {p.clicks || 0} clicks • {p.is_active ? "Active" : "Paused"} • {p.created_at}
                            </div>
                          </div>
                          <div className="flex flex-wrap gap-1.5">
                            <button
                              type="button"
                              onClick={() => {
                                setAdminLogCat("ads");
                                setAdminLogQ("");
                                setNav("admin-logs");
                                loadAdmin({ category: "ads", q: "" });
                              }}
                              className="px-2.5 py-1 rounded border border-indigo-500/40 text-indigo-300"
                            >
                              Ad Activity Logs
                            </button>
                            <button onClick={() => openEvidence(p.title, "Post / Video Ad Record", p)} className="px-2.5 py-1 rounded border border-sky-500/40 text-sky-300">Evidence</button>
                            <button onClick={async () => { await apiFetch(`/api/admin/posts/${p.id}/toggle?active=${p.is_active ? 0 : 1}`, { method: "POST" }); loadAdmin(); loadPublicPosts(); }} className="px-2.5 py-1 rounded border border-slate-700">{p.is_active ? "Pause" : "Activate"}</button>
                            <button onClick={async () => { await apiFetch(`/api/admin/posts/${p.id}`, { method: "DELETE" }); loadAdmin(); loadPublicPosts(); }} className="px-2.5 py-1 rounded border border-rose-500/40 text-rose-400">Delete</button>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {nav === "admin-users" && adminData.users && (
                  <div className="space-y-5 text-xs">
                    <div className="flex flex-wrap items-center gap-2">
                      <div className="flex-1 min-w-[220px] relative">
                        <Search size={14} className="absolute left-3 top-2.5 text-slate-400" />
                        <input
                          value={adminUserSearch}
                          onChange={(e) => setAdminUserSearch(e.target.value)}
                          placeholder="Search users by name, email, username, or Telegram ID..."
                          className="w-full pl-9 pr-3 py-2 rounded-xl border border-slate-700 bg-slate-950 text-slate-100"
                        />
                      </div>
                    </div>
                    <div>
                      <h3 className="font-semibold text-sm mb-2">Web Users ({adminData.users.web_users.length})</h3>
                      <div className="space-y-2 max-h-60 overflow-y-auto">
                        {adminData.users.web_users
                          .filter((u) => !adminUserSearch.trim() || `${u.name} ${u.email} ${u.id}`.toLowerCase().includes(adminUserSearch.trim().toLowerCase()))
                          .map((u) => (
                          <div key={u.id} className="p-3 rounded-xl border border-slate-800 flex flex-wrap items-center justify-between gap-2">
                            <span><strong>{u.name}</strong> ({u.email}) — <span className={u.status === "active" ? "text-emerald-400" : "text-rose-400"}>{u.status}</span></span>
                            <div className="flex items-center gap-1.5">
                              <button
                                type="button"
                                onClick={() => {
                                  setAdminLogQ(u.email);
                                  setAdminLogCat("all");
                                  setNav("admin-logs");
                                  loadAdmin({ q: u.email, category: "all" });
                                }}
                                className="px-2.5 py-1 rounded border border-indigo-500/40 text-indigo-300"
                              >
                                View Deeds
                              </button>
                              <button onClick={async () => {
                                await apiFetch(`/api/admin/users/${u.id}/status?status=${u.status === "active" ? "suspended" : "active"}`, { method: "POST" });
                                loadAdmin();
                              }} className="px-2.5 py-1 rounded border border-slate-700">{u.status === "active" ? "Suspend" : "Restore"}</button>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                    <div>
                      <h3 className="font-semibold text-sm mb-2">Telegram Bot Users ({adminData.users.telegram_users?.length || 0})</h3>
                      <div className="space-y-2 max-h-72 overflow-y-auto">
                        {(adminData.users.telegram_users || [])
                          .filter((tu) => !adminUserSearch.trim() || `${tu.first_name || ""} ${tu.username || ""} ${tu.user_id}`.toLowerCase().includes(adminUserSearch.trim().toLowerCase()))
                          .map((tu) => (
                          <div key={tu.user_id} className="p-3 rounded-xl border border-slate-800 flex flex-wrap items-center justify-between gap-2">
                            <span><strong>{tu.first_name || "User"}</strong> (@{tu.username || "no_username"}) • ID: <code>{tu.user_id}</code></span>
                            <div className="flex items-center gap-2">
                              <span className="text-slate-400">Status: <strong className="text-emerald-400">{tu.membership_status || "unknown"}</strong> • Subscribed: {tu.is_subscribed ? "Yes" : "No"}</span>
                              <button
                                type="button"
                                onClick={() => {
                                  const qVal = String(tu.user_id);
                                  setAdminLogQ(qVal);
                                  setAdminLogCat("all");
                                  setNav("admin-logs");
                                  loadAdmin({ q: qVal, category: "all" });
                                }}
                                className="px-2.5 py-1 rounded border border-indigo-500/40 text-indigo-300"
                              >
                                View Deeds
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                )}

                {nav === "admin-downloads" && adminData.logs && (
                  <div className="space-y-5 text-xs">
                    <div>
                      <h3 className="font-semibold text-sm mb-2">Web Download Jobs ({adminData.logs.web_jobs?.length || 0})</h3>
                      <div className="space-y-2 max-h-64 overflow-y-auto">
                        {(adminData.logs.web_jobs || []).map((j) => (
                          <div key={j.id} className="p-3 rounded-xl border border-slate-800 flex flex-wrap items-center justify-between gap-2">
                            <span className="truncate max-w-md"><strong>[{j.platform}]</strong> {j.title || j.url}</span>
                            <div className="flex items-center gap-2">
                              <span className={j.status === "completed" ? "text-emerald-400" : j.status === "failed" ? "text-rose-400" : "text-amber-400"}>{j.status} {j.error_message ? `— ${j.error_message}` : ""}</span>
                              <button type="button" onClick={() => openEvidence(j.title || j.url, "Web Download Evidence", j)} className="px-2 py-0.5 rounded border border-indigo-500/40 text-indigo-300 text-[10px]">Evidence</button>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                    <div>
                      <h3 className="font-semibold text-sm mb-2">Telegram Bot Downloads ({adminData.logs.recent_downloads?.length || 0})</h3>
                      <div className="space-y-2 max-h-64 overflow-y-auto">
                        {(adminData.logs.recent_downloads || []).map((d, idx) => (
                          <div key={idx} className="p-2.5 rounded-xl border border-slate-800 flex flex-wrap items-center justify-between gap-2">
                            <span className="truncate max-w-lg"><strong>@{d.username || d.user_id}</strong> • {d.platform} • {d.url}</span>
                            <div className="flex items-center gap-2">
                              <span className="text-slate-400">{d.status} • {d.timestamp}</span>
                              <button type="button" onClick={() => openEvidence(`Bot Download @${d.username || d.user_id}`, "Telegram Download Evidence", d)} className="px-2 py-0.5 rounded border border-indigo-500/40 text-indigo-300 text-[10px]">Evidence</button>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                )}

                {nav === "admin-logs" && adminData.logs && (
                  <div className="space-y-5 text-xs">
                    {/* Search & Category Filter Controls */}
                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        loadAdmin();
                      }}
                      className="p-4 rounded-2xl border border-indigo-500/30 bg-slate-950/60 space-y-3"
                    >
                      <div className="flex flex-wrap gap-2">
                        <div className="flex-1 min-w-[220px] relative">
                          <Search size={14} className="absolute left-3 top-2.5 text-slate-400" />
                          <input
                            value={adminLogQ}
                            onChange={(e) => setAdminLogQ(e.target.value)}
                            placeholder="Search username, Telegram ID, IP address, file, URL, or action..."
                            className="w-full pl-9 pr-3 py-2 rounded-xl border border-slate-700 bg-slate-900 text-slate-100"
                          />
                        </div>
                        <select
                          value={adminLogStatus}
                          onChange={(e) => setAdminLogStatus(e.target.value)}
                          className="rounded-xl px-3 py-2 border border-slate-700 bg-slate-900 text-slate-200"
                        >
                          <option value="">All Statuses</option>
                          <option value="ok">ok</option>
                          <option value="completed">completed</option>
                          <option value="denied">denied</option>
                          <option value="failed">failed</option>
                          <option value="deleted">deleted</option>
                          <option value="queued">queued</option>
                        </select>
                        <button type="submit" className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-semibold">
                          Search Deeds
                        </button>
                        {(adminLogQ || adminLogCat !== "all" || adminLogStatus) && (
                          <button
                            type="button"
                            onClick={() => {
                              setAdminLogQ("");
                              setAdminLogCat("all");
                              setAdminLogStatus("");
                              loadAdmin({ q: "", category: "all", status: "" });
                            }}
                            className="px-3 py-2 rounded-xl border border-slate-700 text-slate-300"
                          >
                            Reset
                          </button>
                        )}
                      </div>
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap gap-1.5">
                          {[
                            { id: "all", label: "All Deeds" },
                            { id: "downloads", label: "Downloads" },
                            { id: "ads", label: "Video Ads & Posts" },
                            { id: "resume", label: "Resume & PDF Unlocks" },
                            { id: "deploy", label: "Sites, Bots & Deletes" },
                            { id: "tools", label: "PDF & Media Tools" },
                            { id: "security", label: "Security Alerts" },
                            { id: "auth", label: "Auth, Logins & Settings" },
                          ].map((c) => (
                            <button
                              key={c.id}
                              type="button"
                              onClick={() => setAdminLogCat(c.id)}
                              className={`px-3 py-1 rounded-xl font-semibold border transition ${adminLogCat === c.id ? "bg-indigo-600 text-white border-transparent" : "border-slate-700 text-slate-300 hover:bg-slate-800"}`}
                            >
                              {c.label}
                            </button>
                          ))}
                        </div>
                        <button
                          type="button"
                          onClick={async () => {
                            await apiFetch("/api/admin/logs/cleanup", { method: "POST" });
                            loadAdmin();
                            notify("Old logs cleaned per retention policy.", "success");
                          }}
                          className="px-3 py-1 rounded-xl border border-amber-500/40 text-amber-300"
                        >
                          Clean Old Logs
                        </button>
                      </div>
                    </form>

                    {/* Activity & Security Split */}
                    <div className="grid md:grid-cols-2 gap-4">
                      <div>
                        <h3 className="font-semibold text-sm mb-2 text-indigo-300">All Bot &amp; Web Activities / Deeds ({adminData.logs.activity_logs?.length || 0})</h3>
                        <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
                          {(adminData.logs.activity_logs || []).length === 0 && (
                            <div className="p-4 rounded-xl border border-slate-800 text-slate-400">No matching deeds found.</div>
                          )}
                          {(adminData.logs.activity_logs || []).map((l) => {
                            const ip = parseIpFromMeta(l.metadata);
                            return (
                              <div key={l.id} className="p-2.5 rounded-xl border border-slate-800 bg-slate-950/50 space-y-1">
                                <div className="flex justify-between gap-2 items-center">
                                  <strong className="text-white">{DEED_LABELS[l.event_type] || l.event_type}</strong>
                                  <div className="flex items-center gap-1.5 shrink-0">
                                    <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${["denied", "failed", "deleted", "blocked"].includes((l.status || "").toLowerCase()) ? "bg-rose-500/20 text-rose-300" : "bg-emerald-500/20 text-emerald-300"}`}>
                                      {l.status || "ok"}
                                    </span>
                                    <button type="button" onClick={() => openEvidence(DEED_LABELS[l.event_type] || l.event_type, "Activity Deed", l)} className="px-2 py-0.5 rounded border border-indigo-500/40 text-indigo-300 text-[10px] hover:bg-indigo-500/20">
                                      Evidence
                                    </button>
                                  </div>
                                </div>
                                <div className="text-slate-300 flex flex-wrap gap-2">
                                  <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-slate-800 text-indigo-300">{l.event_type}</span>
                                  <span>User: <strong>{l.username || `ID:${l.telegram_user_id}`}</strong> ({l.telegram_user_id})</span>
                                  {ip && <span className="text-sky-300 font-semibold">IP: {ip}</span>}
                                </div>
                                {(l.file_name || l.metadata) && (
                                  <div className="text-slate-400 truncate">
                                    {l.file_name ? `Target: ${l.file_name}` : ""} {l.metadata ? `• ${l.metadata}` : ""}
                                  </div>
                                )}
                                <div className="text-[10px] text-slate-500">{l.timestamp}</div>
                              </div>
                            );
                          })}
                        </div>
                      </div>

                      <div>
                        <h3 className="font-semibold text-sm mb-2 text-rose-300">Security Events, Failures &amp; Deletions ({adminData.logs.security_events?.length || 0})</h3>
                        <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
                          {(adminData.logs.security_events || []).map((s) => {
                            const ip = parseIpFromMeta(s.metadata);
                            return (
                              <div key={s.id} className="p-2.5 rounded-xl border border-rose-900/40 bg-rose-950/15 space-y-1">
                                <div className="flex justify-between gap-2 items-center">
                                  <strong className="text-rose-200">{DEED_LABELS[s.event_type] || s.event_type}</strong>
                                  <div className="flex items-center gap-1.5 shrink-0">
                                    <span className="text-rose-400 font-bold">{s.status}</span>
                                    <button type="button" onClick={() => openEvidence(DEED_LABELS[s.event_type] || s.event_type, "Security Event Evidence", s)} className="px-2 py-0.5 rounded border border-rose-500/40 text-rose-300 text-[10px] hover:bg-rose-500/20">
                                      Evidence
                                    </button>
                                  </div>
                                </div>
                                <div className="text-slate-300">
                                  <span className="font-mono text-[10px] text-rose-300">{s.event_type}</span> • {s.username || s.telegram_user_id} {ip ? `• IP: ${ip}` : ""}
                                </div>
                                {(s.file_name || s.metadata) && (
                                  <div className="text-slate-400 truncate">{s.file_name ? `${s.file_name} • ` : ""}{s.metadata}</div>
                                )}
                                <div className="text-[10px] text-slate-500">{s.timestamp}</div>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    </div>

                    {/* Website & Resume Visitors */}
                    <div>
                      <h3 className="font-semibold text-sm mb-2 text-sky-300">Website &amp; Resume Shivam Visitors, IPs &amp; Time Spent ({adminData.logs.web_visitors?.length || 0})</h3>
                      <div className="space-y-1.5 max-h-64 overflow-y-auto">
                        {(adminData.logs.web_visitors || []).map((v) => (
                          <div key={v.session_id} className="p-2.5 rounded-xl border border-sky-900/40 bg-sky-950/10 flex flex-wrap justify-between items-center gap-2">
                            <span>
                              <strong>IP: {v.ip_address}</strong> • Page: <span className="text-sky-300 font-semibold">/{v.page}</span> • Time Spent: <strong className="text-emerald-400">{v.duration_sec}s</strong> ({v.actions_count} pulses)
                              {v.user_email ? ` • User: ${v.user_email}` : ""}
                              {v.user_agent ? ` • ${v.user_agent.slice(0, 60)}` : ""}
                            </span>
                            <div className="flex items-center gap-2 shrink-0">
                              <span className="text-slate-400">{v.last_seen_at}</span>
                              <button type="button" onClick={() => openEvidence(`Visitor ${v.ip_address}`, "Web Visitor Evidence", v)} className="px-2 py-0.5 rounded border border-sky-500/40 text-sky-300 text-[10px]">
                                Evidence
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>

                    {/* Video Forensics & Metadata Evidence Vault */}
                    <div>
                      <h3 className="font-semibold text-sm mb-2 text-purple-300">Video Forensics &amp; Metadata Evidence Reports ({adminData.logs.metadata_reports?.length || 0})</h3>
                      <div className="space-y-1.5 max-h-60 overflow-y-auto">
                        {(adminData.logs.metadata_reports || []).length === 0 && (
                          <div className="p-3 rounded-xl border border-slate-800 text-slate-400">No forensic metadata reports recorded yet.</div>
                        )}
                        {(adminData.logs.metadata_reports || []).map((mr) => (
                          <div key={mr.id} className="p-2.5 rounded-xl border border-purple-900/40 bg-purple-950/10 flex flex-wrap justify-between items-center gap-2">
                            <span className="truncate max-w-xl">
                              <strong>#{mr.id}</strong> • [{mr.platform}] <strong>{mr.video_title}</strong> • User: {mr.username || mr.user_id} • GPS: <strong className={mr.has_gps ? "text-emerald-300" : "text-slate-400"}>{mr.has_gps ? "FOUND" : "None"}</strong> • Device: <strong>{mr.has_device ? "FOUND" : "None"}</strong>
                            </span>
                            <div className="flex items-center gap-2 shrink-0">
                              <span className="text-slate-400">{mr.created_at}</span>
                              <button type="button" onClick={() => openEvidence(`Metadata #${mr.id}: ${mr.video_title}`, "Forensic Video Metadata Evidence", mr)} className="px-2.5 py-0.5 rounded border border-purple-400/40 text-purple-200 text-[10px] hover:bg-purple-500/20">
                                Inspect Evidence
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>

                    {/* Download Lifecycle */}
                    <div>
                      <h3 className="font-semibold text-sm mb-2 text-emerald-300">Download Activity Stream ({adminData.logs.download_activity?.length || 0})</h3>
                      <div className="space-y-1.5 max-h-56 overflow-y-auto">
                        {(adminData.logs.download_activity || []).map((da) => (
                          <div key={da.id} className="p-2 rounded-xl border border-slate-800 flex justify-between items-center gap-2">
                            <span className="truncate"><strong>{DEED_LABELS[da.event_type] || da.event_type}</strong> • {da.username || da.telegram_user_id} • {da.file_name || da.file_type || ""}</span>
                            <div className="flex items-center gap-2 shrink-0">
                              <span className="text-slate-400">{da.status} • {da.timestamp}</span>
                              <button type="button" onClick={() => openEvidence(DEED_LABELS[da.event_type] || da.event_type, "Download Evidence", da)} className="px-2 py-0.5 rounded border border-emerald-500/40 text-emerald-300 text-[10px]">
                                Evidence
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                )}

                {nav === "admin-analytics" && (
                  <div className="space-y-5 text-xs">
                    <div className="grid grid-cols-2 lg:grid-cols-6 gap-3">
                      {[
                        { label: "Total Events", val: adminData.overview?.activity_summary?.total_events ?? 0, cls: "text-white" },
                        { label: "Downloads", val: adminData.overview?.activity_summary?.download_events ?? 0, cls: "text-emerald-300" },
                        { label: "Resume & PDFs", val: adminData.overview?.activity_summary?.resume_events ?? 0, cls: "text-amber-300" },
                        { label: "Deploys & Posts", val: adminData.overview?.activity_summary?.deploy_events ?? 0, cls: "text-sky-300" },
                        { label: "PDF & Media Tools", val: adminData.overview?.activity_summary?.tool_events ?? 0, cls: "text-purple-300" },
                        { label: "Security Alerts", val: adminData.overview?.activity_summary?.security_events ?? 0, cls: "text-rose-400" },
                      ].map((m) => (
                        <div key={m.label} className="p-4 rounded-xl border border-slate-800 bg-slate-950/60">
                          <div className="text-slate-400">{m.label}</div>
                          <div className={`text-xl font-bold mt-1 ${m.cls}`}>{m.val}</div>
                        </div>
                      ))}
                    </div>

                    {adminData.overview?.metadata_stats && (
                      <div className="p-4 rounded-2xl border border-slate-800 bg-slate-950/60 space-y-2">
                        <h3 className="font-bold text-sm text-indigo-300">Video Forensics &amp; Metadata Extraction Analytics</h3>
                        <div className="flex flex-wrap gap-4 text-slate-300">
                          <span>Reports: <strong>{adminData.overview.metadata_stats.total_reports}</strong></span>
                          <span>GPS Found: <strong className="text-emerald-300">{adminData.overview.metadata_stats.gps_found}</strong></span>
                          <span>Device Tags Found: <strong className="text-sky-300">{adminData.overview.metadata_stats.device_found}</strong></span>
                          <span>Avg Missing Fields: <strong>{adminData.overview.metadata_stats.avg_missing}</strong></span>
                          <span>Errors: <strong className="text-rose-400">{adminData.overview.metadata_stats.processing_errors}</strong></span>
                        </div>
                      </div>
                    )}

                    <div className="p-4 rounded-2xl border border-slate-800 bg-slate-950/60 space-y-2">
                      <h3 className="font-bold text-sm text-amber-300">Broadcast History ({adminData.logs?.broadcast_history?.length || 0})</h3>
                      <div className="space-y-2 max-h-60 overflow-y-auto">
                        {(adminData.logs?.broadcast_history || []).map((b) => (
                          <div key={b.id} className="p-2.5 rounded-xl border border-slate-800 flex flex-wrap justify-between gap-2">
                            <span><strong>[{b.message_type}]</strong> {b.preview_text}</span>
                            <span className="text-slate-400">{b.successful}/{b.total_recipients} sent • {b.status} • {b.created_at}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                )}

                {nav === "admin-api" && (
                  <div className="space-y-5 text-xs">
                    <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
                      <div className="p-4 rounded-xl border border-slate-800 bg-slate-950/60">
                        <div className="text-slate-400">API Status</div>
                        <div className="text-lg font-bold text-emerald-400 mt-1">{health?.status?.toUpperCase() || "OK"}</div>
                      </div>
                      <div className="p-4 rounded-xl border border-slate-800 bg-slate-950/60">
                        <div className="text-slate-400">yt-dlp Engine</div>
                        <div className="text-sm font-bold text-sky-300 mt-1">{health?.ytdlp_version || "-"}</div>
                      </div>
                      <div className="p-4 rounded-xl border border-slate-800 bg-slate-950/60">
                        <div className="text-slate-400">FFmpeg Ready</div>
                        <div className="text-sm font-bold text-emerald-300 mt-1">{health?.ffmpeg_available ? "Ready" : "Unavailable"}</div>
                      </div>
                      <div className="p-4 rounded-xl border border-slate-800 bg-slate-950/60">
                        <div className="text-slate-400">Telegram Bot</div>
                        <div className="text-sm font-bold text-indigo-300 mt-1">{health?.telegram_bot || "@Reeldownlaoderbyshivam27_bot"}</div>
                      </div>
                    </div>

                    <form
                      onSubmit={async (e) => {
                        e.preventDefault();
                        if (!adminBroadcastText.trim()) return notify("Enter an announcement message.", "error");
                        setAdminBroadcastBusy(true);
                        try {
                          const r = await apiFetch("/api/admin/broadcast", {
                            method: "POST",
                            body: JSON.stringify({ message: adminBroadcastText }),
                          });
                          notify(`Broadcast sent to ${r.successful}/${r.total} subscribed users!`, "success");
                          setAdminBroadcastText("");
                          loadAdmin();
                        } catch (err) {
                          notify(err.message || "Broadcast failed.", "error");
                        } finally {
                          setAdminBroadcastBusy(false);
                        }
                      }}
                      className="p-4 rounded-2xl border border-indigo-500/30 bg-slate-950/60 space-y-3"
                    >
                      <h3 className="text-sm font-bold text-indigo-300">Send Telegram Broadcast from Web Admin</h3>
                      <textarea
                        rows={3}
                        value={adminBroadcastText}
                        onChange={(e) => setAdminBroadcastText(e.target.value)}
                        placeholder="Write announcement to deliver to all subscribed bot users..."
                        className="w-full rounded-xl p-3 bg-slate-900 border border-slate-800"
                      />
                      <button disabled={adminBroadcastBusy} type="submit" className="btn-3d px-4 py-2 rounded-xl bg-indigo-600 text-white font-semibold disabled:opacity-60">
                        {adminBroadcastBusy ? "Sending Broadcast..." : "Send Broadcast to Subscribed Users"}
                      </button>
                    </form>
                  </div>
                )}

                {nav === "admin-server" && (
                  <div className="space-y-4 text-xs">
                    <div className="grid sm:grid-cols-3 gap-3">
                      <div className="p-4 rounded-xl border border-slate-800 bg-slate-950/60">
                        <div className="text-slate-400">Storage Used / Free</div>
                        <div className="text-lg font-bold mt-1">{adminData.overview?.storage_used_gb ?? 0} GB / {adminData.overview?.storage_free_gb ?? 0} GB</div>
                      </div>
                      <div className="p-4 rounded-xl border border-slate-800 bg-slate-950/60">
                        <div className="text-slate-400">Total Visitor Time Spent</div>
                        <div className="text-lg font-bold text-emerald-300 mt-1">{adminData.overview?.activity_summary?.total_visitor_time_sec ?? 0}s</div>
                      </div>
                      <div className="p-4 rounded-xl border border-slate-800 bg-slate-950/60">
                        <div className="text-slate-400">Hosted Bots Logs</div>
                        <div className="text-lg font-bold text-sky-300 mt-1">{adminData.logs?.hosted_bots_logs?.length ?? 0} bots</div>
                      </div>
                    </div>

                    <div className="p-4 rounded-2xl border border-slate-800 bg-slate-950 space-y-2">
                      <h3 className="font-bold text-sm text-sky-300">Live Server &amp; Bot Runtime Logs</h3>
                      <pre className="text-[11px] text-emerald-300 overflow-x-auto max-h-80 overflow-y-auto whitespace-pre-wrap">
                        {(adminData.logs?.server_logs || []).length ? adminData.logs.server_logs.join("\n") : "No runtime log entries captured yet."}
                      </pre>
                    </div>

                    {(adminData.logs?.hosted_bots_logs || []).length > 0 && (
                      <div className="space-y-2">
                        <h3 className="font-bold text-sm text-amber-300">Hosted Child Bot Logs</h3>
                        {adminData.logs.hosted_bots_logs.map((hb) => (
                          <div key={hb.id} className="p-3 rounded-xl border border-slate-800 bg-slate-950 space-y-1">
                            <div className="font-semibold text-white">{hb.name} ({hb.status})</div>
                            <pre className="text-[11px] text-slate-300 whitespace-pre-wrap max-h-40 overflow-y-auto">{hb.logs}</pre>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {nav === "admin-settings" && (
                  <div className="space-y-4 text-xs">
                    <div className="flex flex-wrap gap-2">
                      <button onClick={async () => {
                        const cur = adminData.overview?.settings?.maintenance_mode === "1" ? "0" : "1";
                        await apiFetch("/api/admin/settings", { method: "POST", body: JSON.stringify({ maintenance_mode: cur }) });
                        await Promise.all([loadCore(), loadAdmin()]);
                        notify(cur === "0" ? "Maintenance Mode OFF — downloads live for everyone!" : "Maintenance Mode ON — non-admin downloads paused.", "success");
                      }} className={`px-3.5 py-2 rounded-xl text-white font-semibold ${adminData.overview?.settings?.maintenance_mode === "1" ? "bg-rose-600 hover:bg-rose-500" : "bg-slate-800 border border-slate-700 hover:bg-slate-700"}`}>
                        Maintenance Mode: {adminData.overview?.settings?.maintenance_mode === "1" ? "ON (Downloads Paused)" : "OFF (Live)"}
                      </button>
                      <button onClick={async () => {
                        const cur = adminData.overview?.settings?.force_join_enabled === "1" ? "0" : "1";
                        await apiFetch("/api/admin/settings", { method: "POST", body: JSON.stringify({ force_join_enabled: cur }) });
                        loadAdmin(); notify("Force Join setting updated!", "success");
                      }} className="px-3.5 py-2 rounded-xl bg-indigo-600 text-white font-semibold">
                        Force Join: {adminData.overview?.settings?.force_join_enabled === "1" ? "ON" : "OFF"}
                      </button>
                      <button onClick={async () => {
                        const cur = adminData.overview?.settings?.live_notifications === "1" ? "0" : "1";
                        await apiFetch("/api/admin/settings", { method: "POST", body: JSON.stringify({ live_notifications: cur }) });
                        loadAdmin(); notify("Telegram live notifications updated!", "success");
                      }} className="px-3.5 py-2 rounded-xl bg-emerald-600 text-white font-semibold">
                        Bot Alerts: {adminData.overview?.settings?.live_notifications === "1" ? "ON" : "OFF"}
                      </button>
                      <button onClick={async () => {
                        const b = await apiFetch("/api/admin/backup");
                        const blob = new Blob([JSON.stringify(b, null, 2)], { type: "application/json" });
                        const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "system_backup.json"; a.click();
                      }} className="px-3.5 py-2 rounded-xl border border-slate-700 font-semibold">Export Full System Backup</button>
                    </div>

                    <form
                      onSubmit={async (e) => {
                        e.preventDefault();
                        await apiFetch("/api/admin/settings", { method: "POST", body: JSON.stringify(settingsDraft) });
                        loadAdmin();
                        notify("All system settings saved!", "success");
                      }}
                      className="p-4 rounded-2xl border border-slate-800 bg-slate-950/60 grid sm:grid-cols-2 gap-3"
                    >
                      <div>
                        <label className="block text-slate-400 mb-1">Required Channel / Chat ID</label>
                        <input value={settingsDraft.required_chat_id} onChange={(e) => setSettingsDraft({ ...settingsDraft, required_chat_id: e.target.value })} className="w-full rounded-xl px-3 py-2 bg-slate-900 border border-slate-800" />
                      </div>
                      <div>
                        <label className="block text-slate-400 mb-1">Channel Invite Link</label>
                        <input value={settingsDraft.invite_link} onChange={(e) => setSettingsDraft({ ...settingsDraft, invite_link: e.target.value })} className="w-full rounded-xl px-3 py-2 bg-slate-900 border border-slate-800" />
                      </div>
                      <div>
                        <label className="block text-slate-400 mb-1">Log Retention (Days)</label>
                        <input value={settingsDraft.log_retention_days} onChange={(e) => setSettingsDraft({ ...settingsDraft, log_retention_days: e.target.value })} className="w-full rounded-xl px-3 py-2 bg-slate-900 border border-slate-800" />
                      </div>
                      <div>
                        <label className="block text-slate-400 mb-1">Notification Cooldown (Seconds)</label>
                        <input value={settingsDraft.notify_rate_limit_sec} onChange={(e) => setSettingsDraft({ ...settingsDraft, notify_rate_limit_sec: e.target.value })} className="w-full rounded-xl px-3 py-2 bg-slate-900 border border-slate-800" />
                      </div>
                      <div className="sm:col-span-2">
                        <button type="submit" className="btn-3d px-4 py-2 rounded-xl bg-indigo-600 text-white font-semibold">Save Settings</button>
                      </div>
                    </form>
                  </div>
                )}
              </div>
            )}
          </main>

          <footer className={`border-t px-4 lg:px-8 py-4 text-xs flex flex-wrap items-center justify-between gap-2 ${dark ? "border-slate-800/80 text-slate-400" : "border-slate-200 text-slate-600"}`}>
            <div>Built &amp; Maintained by <button type="button" onClick={() => setNav("developer")} className="text-indigo-400 font-semibold hover:underline">SHIVAM YADAV (SHIVAM DEVELOPER)</button></div>
            <div className="flex flex-wrap gap-3">
              <button type="button" onClick={() => setNav("deploy-hub")} className="hover:text-emerald-300">🚀 Deploy Sites &amp; Bots</button>
              <button type="button" onClick={() => setNav("developer")} className="hover:text-indigo-300">👨‍💻 Developer Skills</button>
              <button type="button" onClick={() => setNav("help")} className="hover:text-sky-300">❓ Help</button>
            </div>
          </footer>
        </div>
      </div>

      {/* Auth Modal */}
      {authModal && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4">
          <form onSubmit={handleAuthSubmit} className="w-full max-w-md rounded-2xl bg-slate-900 border border-slate-800 p-6 space-y-4">
            <div className="flex justify-between items-center">
              <h3 className="font-bold text-lg">{authModal === "admin" ? "Administrator Login" : authMode === "login" ? "User Sign In" : "Create Account"}</h3>
              <button type="button" onClick={() => setAuthModal(null)}><X size={18} /></button>
            </div>
            {authModal === "admin" ? (
              <input required placeholder="Admin username" value={authForm.username} onChange={(e) => setAuthForm({ ...authForm, username: e.target.value })} className="w-full rounded-xl px-3 py-2.5 text-sm bg-slate-950 border border-slate-800" />
            ) : (
              <>
                {authMode === "register" && <input required placeholder="Full Name" value={authForm.name} onChange={(e) => setAuthForm({ ...authForm, name: e.target.value })} className="w-full rounded-xl px-3 py-2.5 text-sm bg-slate-950 border border-slate-800" />}
                <input required type="email" placeholder="Email" value={authForm.email} onChange={(e) => setAuthForm({ ...authForm, email: e.target.value })} className="w-full rounded-xl px-3 py-2.5 text-sm bg-slate-950 border border-slate-800" />
              </>
            )}
            <input required type="password" placeholder="Password" value={authForm.password} onChange={(e) => setAuthForm({ ...authForm, password: e.target.value })} className="w-full rounded-xl px-3 py-2.5 text-sm bg-slate-950 border border-slate-800" />
            {authModal === "user" && authMode === "login" && (
              <input placeholder="2FA Authenticator Code (if enabled)" value={authForm.totp_code} onChange={(e) => setAuthForm({ ...authForm, totp_code: e.target.value })} className="w-full rounded-xl px-3 py-2.5 text-sm bg-slate-950 border border-slate-800" />
            )}
            {authModal === "user" && authMode === "register" && (
              <p className="text-[11px] text-slate-400">Only real, valid email domains are accepted (disposable/fake emails are blocked).</p>
            )}
            <button type="submit" className="w-full py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-sm">Continue</button>
            {authModal === "user" && (
              <button type="button" onClick={() => setAuthMode(authMode === "login" ? "register" : "login")} className="w-full text-xs text-indigo-400">
                {authMode === "login" ? "Need an account? Register" : "Already registered? Sign In"}
              </button>
            )}
          </form>
        </div>
      )}

      {/* QR Modal */}
      {qrJobId && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4" onClick={() => setQrJobId(null)}>
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 text-center space-y-3" onClick={(e) => e.stopPropagation()}>
            <h3 className="font-bold">Share File via QR</h3>
            <img src={qrUrlForJob(qrJobId)} alt="QR Code" className="w-48 h-48 mx-auto rounded-lg bg-white p-2" />
            <button onClick={() => setQrJobId(null)} className="px-4 py-1.5 rounded-lg bg-slate-800 text-xs">Close</button>
          </div>
        </div>
      )}

      {/* Metadata Modal */}
      {metaModal && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4" onClick={() => setMetaModal(null)}>
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 max-w-2xl w-full max-h-[80vh] overflow-y-auto space-y-3" onClick={(e) => e.stopPropagation()}>
            <div className="flex justify-between items-center"><h3 className="font-bold">Extracted Video Metadata</h3><button onClick={() => setMetaModal(null)}><X size={18} /></button></div>
            <pre className="text-xs bg-slate-950 p-4 rounded-xl overflow-x-auto">{JSON.stringify(metaModal, null, 2)}</pre>
          </div>
        </div>
      )}

      {/* Digital Evidence Dossier Modal */}
      {evidenceModal && (
        <div className="fixed inset-0 z-50 bg-black/75 flex items-center justify-center p-4" onClick={() => setEvidenceModal(null)}>
          <div className="bg-slate-900 border border-indigo-500/40 rounded-2xl p-6 max-w-2xl w-full max-h-[85vh] overflow-y-auto space-y-4 text-xs" onClick={(e) => e.stopPropagation()}>
            <div className="flex justify-between items-center gap-3">
              <div>
                <div className="text-[11px] font-bold uppercase text-indigo-400">{evidenceModal.kind}</div>
                <h3 className="font-bold text-base text-white">{evidenceModal.title}</h3>
              </div>
              <button type="button" onClick={() => setEvidenceModal(null)} className="p-1.5 rounded-lg border border-slate-700"><X size={16} /></button>
            </div>
            <div className="grid sm:grid-cols-2 gap-2.5">
              <div className="p-3 rounded-xl border border-slate-800 bg-slate-950/70">
                <div className="text-slate-400">IP / Network</div>
                <div className="font-semibold text-sky-300">{evidenceModal.ip || "Internal / Telegram"}</div>
              </div>
              <div className="p-3 rounded-xl border border-slate-800 bg-slate-950/70">
                <div className="text-slate-400">Actor / User</div>
                <div className="font-semibold text-white">{evidenceModal.record?.username || evidenceModal.record?.user_email || evidenceModal.record?.telegram_user_id || evidenceModal.record?.user_id || "system"}</div>
              </div>
              <div className="p-3 rounded-xl border border-slate-800 bg-slate-950/70">
                <div className="text-slate-400">Timestamp</div>
                <div className="font-semibold text-slate-200">{evidenceModal.record?.timestamp || evidenceModal.record?.last_seen_at || evidenceModal.record?.created_at || "-"}</div>
              </div>
              <div className="p-3 rounded-xl border border-slate-800 bg-slate-950/70">
                <div className="text-slate-400">Status</div>
                <div className="font-semibold text-emerald-300">{evidenceModal.record?.status || "verified"}</div>
              </div>
            </div>
            <div className="space-y-1">
              <div className="font-semibold text-slate-300">Complete Raw Record &amp; Forensic Evidence</div>
              <pre className="text-[11px] bg-slate-950 border border-slate-800 p-4 rounded-xl overflow-x-auto max-h-72 overflow-y-auto">{JSON.stringify({ ...evidenceModal.record, parsed_forensics: evidenceModal.parsedJson || undefined }, null, 2)}</pre>
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => {
                  const blob = new Blob([JSON.stringify({ kind: evidenceModal.kind, title: evidenceModal.title, ip: evidenceModal.ip, record: evidenceModal.record, parsed_forensics: evidenceModal.parsedJson }, null, 2)], { type: "application/json" });
                  const u = URL.createObjectURL(blob);
                  const a = document.createElement("a");
                  a.href = u;
                  a.download = `evidence_${Date.now()}.json`;
                  a.click();
                  URL.revokeObjectURL(u);
                }}
                className="px-4 py-2 rounded-xl bg-indigo-600 text-white font-semibold"
              >
                Download Evidence JSON
              </button>
              <button type="button" onClick={() => setEvidenceModal(null)} className="px-4 py-2 rounded-xl border border-slate-700 text-slate-300">Close</button>
            </div>
          </div>
        </div>
      )}

      {/* Hosted Bot Logs Modal */}
      {botLogsModal && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4" onClick={() => setBotLogsModal(null)}>
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 max-w-2xl w-full max-h-[80vh] overflow-y-auto space-y-3" onClick={(e) => e.stopPropagation()}>
            <div className="flex justify-between items-center">
              <h3 className="font-bold">Bot Logs: {botLogsModal.name} ({botLogsModal.status})</h3>
              <button onClick={() => setBotLogsModal(null)}><X size={18} /></button>
            </div>
            <pre className="text-xs bg-slate-950 p-4 rounded-xl overflow-x-auto whitespace-pre-wrap">{botLogsModal.logs}</pre>
          </div>
        </div>
      )}
    </div>
  );
}
