import { useCallback, useEffect, useMemo, useState, type FormEvent, type ReactNode } from "react"
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom"
import {
  Activity, ArrowDownToLine, ArrowRight, BookOpen, Check, ChevronDown, CircleHelp,
  Clock3, FileText, Inbox, LayoutDashboard, LogOut, Mail, Menu, MessageCircle,
  MoreHorizontal, Plus, RefreshCw, Search, Settings2, ShieldCheck, Sparkles,
} from "lucide-react"
import { toast, Toaster } from "sonner"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Separator } from "@/components/ui/separator"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"

// API payloads are dynamically shaped by Django serializers.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Row = Record<string, any>
type Tokens = { access?: string; refresh?: string; user?: { email?: string; role?: string } }
type AppWindow = Window & { CSRF_TOKEN?: string; APP_STATE?: { user?: string; role?: string; authenticated?: boolean; approved?: boolean } }
const TOKEN_KEY = "oh_tokens"
const getTokens = (): Tokens => {
  try {
    const value: unknown = JSON.parse(localStorage.getItem(TOKEN_KEY) || "{}")
    return value && typeof value === "object" ? value as Tokens : {}
  } catch { return {} }
}
async function api(path: string, body?: Row) {
  const token = getTokens().access
  const response = await fetch(path, {
    method: body ? "POST" : "GET",
    headers: {
      "Content-Type": "application/json",
      "X-CSRFToken": (window as AppWindow).CSRF_TOKEN || document.cookie.match(/csrftoken=([^;]+)/)?.[1] || "",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    credentials: "same-origin",
    ...(body ? { body: JSON.stringify(body) } : {}),
  })
  const data = await response.json().catch(() => ({}))
  if (response.status === 401 && !["/", "/login", "/register"].includes(window.location.pathname)) {
    localStorage.removeItem(TOKEN_KEY)
    window.location.assign("/login")
  }
  if (response.status === 403 && data.error === "account_pending_approval") {
    window.location.assign("/pending")
  }
  if (!response.ok) throw new Error(data.detail || data.error || `Request failed (${response.status})`)
  return data
}
const dateText = (value?: string) => value ? new Date(value).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "—"
const initials = (email?: string) => (email || "OH").slice(0, 2).toUpperCase()
const dashboardGreeting = () => new Date().getHours() < 12 ? "Good morning" : new Date().getHours() < 17 ? "Good afternoon" : "Good evening"
const dashboardDate = () => new Date().toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" }).toUpperCase()
const stateTone = (value = "") => {
  const key = value.toLowerCase()
  if (["accepted", "delivered", "auto_sent", "sent", "connected"].includes(key)) return "default"
  if (["held", "blocked_24h_window", "review", "queued"].includes(key)) return "secondary"
  if (["failed", "error", "suppressed"].includes(key)) return "destructive"
  return "outline"
}

function Shell({ children }: { children: ReactNode }) {
  const location = useLocation()
  const [mobileOpen, setMobileOpen] = useState(false)
  const email = (window as AppWindow).APP_STATE?.user || getTokens().user?.email || "Instructor"
  const links = [
    { to: "/dashboard", label: "Overview", icon: LayoutDashboard },
    { to: "/dashboard/inbox", label: "Review inbox", icon: Inbox },
    { to: "/dashboard/history", label: "Message history", icon: Clock3 },
    { to: "/onboarding", label: "Connections", icon: MessageCircle },
    { to: "/dashboard/settings", label: "AI behavior", icon: Settings2 },
  ]
  if ((window as AppWindow).APP_STATE?.role === "admin" || getTokens().user?.role === "admin") {
    links.push({ to: "/cms", label: "Admin", icon: ShieldCheck })
  }
  const currentLabel = links.find(x => x.to === location.pathname)?.label || (location.pathname === "/packages" ? "Plans & access" : "Office Hours")
  return <div className="app-frame">
    <a href="#main-content" className="skip-link">Skip to main content</a>
    <aside className={`app-sidebar ${mobileOpen ? "is-open" : ""}`} aria-label="Workspace navigation">
      <Link to="/dashboard" className="brand-lockup" onClick={() => setMobileOpen(false)}>
        <span className="brand-icon"><Sparkles size={17} /></span>
        <span>office hours<span className="brand-caption">PERSONAL AI WORK CLONE</span></span>
      </Link>
      <div className="workspace-switch"><div className="workspace-avatar">A</div><div><strong>Argon course</strong><small>Instructor workspace</small></div><ChevronDown size={15} /></div>
      <p className="nav-heading">WORKSPACE</p>
      <nav className="side-nav" aria-label="Workspace">
        {links.map(({ to, label, icon: Icon }) => <Link key={to} to={to} onClick={() => setMobileOpen(false)} aria-current={location.pathname === to ? "page" : undefined} className={`side-link ${location.pathname === to ? "active" : ""}`}><Icon size={17} aria-hidden="true" /><span>{label}</span>{label === "Review inbox" && <span className="nav-dot" aria-hidden="true" />}</Link>)}
      </nav>
      <Separator className="my-5 bg-white/10" />
      <div className="sidebar-note"><div className="flex items-center gap-2 text-xs font-semibold"><ShieldCheck size={15} aria-hidden="true" />Private by design</div><p>Replies stay in review until you enable autopilot for a channel.</p><Link to="/dashboard/settings">Review safety settings <ArrowRight size={13} aria-hidden="true" /></Link></div>
      <div className="sidebar-bottom"><Link className={`side-link ${location.pathname === "/packages" ? "active" : ""}`} aria-current={location.pathname === "/packages" ? "page" : undefined} to="/packages" onClick={() => setMobileOpen(false)}><BookOpen size={16} aria-hidden="true" />Plans & access</Link><Link className="side-link" to="/dashboard/settings" onClick={() => setMobileOpen(false)}><CircleHelp size={16} aria-hidden="true" />Help & safety</Link></div>
      <button className="profile-button" onClick={() => { localStorage.removeItem(TOKEN_KEY); window.location.href = "/login" }}>
        <Avatar className="size-8"><AvatarFallback>{initials(email)}</AvatarFallback></Avatar><span className="profile-copy"><strong>{email.split("@")[0]}</strong><small>{email}</small></span><LogOut size={15} />
      </button>
    </aside>
    {mobileOpen && <button className="mobile-backdrop" aria-label="Close menu" onClick={() => setMobileOpen(false)} />}
    <div className="app-main">
      <header className="topbar"><Button variant="ghost" size="icon" className="mobile-menu" onClick={() => setMobileOpen(!mobileOpen)} aria-label="Toggle navigation" aria-expanded={mobileOpen}><Menu size={19} /></Button><div className="breadcrumbs"><span>Workspace</span><span aria-hidden="true">/</span><strong>{currentLabel}</strong></div><div className="topbar-actions"><div className="connection-indicator"><span aria-hidden="true" />All systems operational</div><Button variant="outline" size="sm" asChild><Link to="/onboarding"><Plus size={15} aria-hidden="true" /> Add connection</Link></Button></div></header>
      <main id="main-content" tabIndex={-1} className="page-content">{children}</main>
      <footer className="app-footer"><span>Office Hours · Team Argon</span><span>Replies are reviewed or sent according to your channel settings.</span></footer>
    </div>
    <Toaster position="bottom-right" richColors />
  </div>
}

function PageTitle({ eyebrow, title, description, actions }: { eyebrow?: string; title: string; description?: string; actions?: ReactNode }) {
  return <div className="page-title-row"><div>{eyebrow && <div className="eyebrow">{eyebrow}</div>}<h1>{title}</h1>{description && <p>{description}</p>}</div>{actions && <div className="page-actions">{actions}</div>}</div>
}
function LoadingCard() { return <Card><CardContent className="space-y-3 p-5"><Skeleton className="h-4 w-1/3" /><Skeleton className="h-8 w-2/3" /></CardContent></Card> }

function Dashboard() {
  const [connections, setConnections] = useState<Row[]>([])
  const [history, setHistory] = useState<Row[]>([])
  const [audit, setAudit] = useState<Row[]>([])
  const [loading, setLoading] = useState(true)
  const [scanning, setScanning] = useState(false)
  const refresh = useCallback(async () => {
    try {
      const [c, h, a] = await Promise.all([api("/api/connections"), api("/api/history"), api("/api/audit")])
      setConnections(c.connections || []); setHistory(h.items || []); setAudit(a.events || [])
    } catch (error) { toast.error((error as Error).message) } finally { setLoading(false) }
  }, [])
  useEffect(() => {
    let active = true
    Promise.all([api("/api/connections"), api("/api/history"), api("/api/audit")])
      .then(([c, h, a]) => {
        if (!active) return
        setConnections(c.connections || [])
        setHistory(h.items || [])
        setAudit(a.events || [])
      })
      .catch(error => toast.error(error.message))
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])
  const counts = useMemo(() => ({
    review: history.filter(x => x.decision === "review").length,
    sent: history.filter(x => ["sent", "auto_sent"].includes(x.decision)).length,
    held: history.filter(x => ["held", "suppressed"].includes(x.decision)).length,
  }), [history])
  async function scan() {
    setScanning(true)
    try {
      const result = await api("/api/inbox/scan", {})
      toast.success(`Scan complete · ${result.scanned} checked, ${result.ingested} new`)
      if (result.errors?.length) toast.warning(result.errors.join(" · "))
      await refresh()
    } catch (error) { toast.error((error as Error).message) } finally { setScanning(false) }
  }
  async function setMode(connection: Row, enabled: boolean) {
    try {
      await api(`/api/connections/${connection.id}/mode`, { mode: enabled ? "auto_send" : "review" })
      toast.success(enabled ? "Autopilot enabled" : "Review mode enabled")
      await refresh()
    } catch (error) { toast.error((error as Error).message) }
  }
  async function setPause(connection: Row, paused: boolean) {
    try { await api(`/api/connections/${connection.id}/pause`, { paused }); toast.success(paused ? "Channel paused" : "Channel resumed"); await refresh() }
    catch (error) { toast.error((error as Error).message) }
  }
  return <div className="content-stack">
    <PageTitle eyebrow={`${dashboardDate()} · YOUR COURSE AT A GLANCE`} title={dashboardGreeting()} description="Here's what’s happening across your connected channels." actions={<><Button variant="outline" onClick={() => void refresh()}><RefreshCw size={15} /> Refresh</Button><Button onClick={() => void scan()} disabled={scanning}><RefreshCw size={15} className={scanning ? "animate-spin" : ""} />{scanning ? "Scanning inbox…" : "Refresh & scan"}</Button></>} />
    <div className="metric-grid">
      {[{ label: "Awaiting review", value: counts.review, icon: Inbox, note: "Needs your attention" }, { label: "Replies sent", value: counts.sent, icon: Check, note: "Accepted or delivered" }, { label: "Held by rules", value: counts.held, icon: ShieldCheck, note: "Safety rules applied" }, { label: "Connected channels", value: connections.filter(c => c.is_connected).length, icon: Activity, note: "Gmail and WhatsApp" }].map(item => <Card className="metric-card" key={item.label}><CardContent className="p-5"><div className="metric-top"><span>{item.label}</span><item.icon size={17} /></div><div className="metric-value">{loading ? "—" : item.value}</div><div className="metric-note">{item.note}</div></CardContent></Card>)}
    </div>
    <div className="dashboard-grid">
      <Card className="channels-card"><CardHeader className="card-heading"><div><CardTitle>Channels</CardTitle><CardDescription>Manage reply mode and delivery status per connection.</CardDescription></div><Button variant="ghost" size="sm" asChild><Link to="/onboarding">Manage <ArrowRight size={14} /></Link></Button></CardHeader><CardContent className="channel-list">
        {loading ? <LoadingCard /> : connections.length ? connections.map(c => <div className="channel-row" key={c.id}><div className={`channel-icon ${c.channel}`} >{c.channel === "gmail" ? <Mail size={18} /> : <MessageCircle size={18} />}</div><div className="channel-info"><strong>{c.channel === "gmail" ? "Gmail" : "WhatsApp Business"}</strong><span>{c.account_id}</span></div><Badge variant={stateTone(c.connection_status)}>{c.connection_status}</Badge><div className="mode-control"><span>{c.mode === "auto_send" ? "Autopilot" : "Review"}</span><Switch checked={c.mode === "auto_send"} onCheckedChange={value => void setMode(c, value)} aria-label={`Autopilot for ${c.account_id}`} /></div><div className="pause-control"><span>{c.is_paused ? "Paused" : "Sending active"}</span><Switch checked={c.is_paused} onCheckedChange={value => void setPause(c, value)} aria-label={`Pause ${c.account_id}`} /></div></div>) : <Empty icon={<MessageCircle />} title="No channels connected" action={<Button asChild><Link to="/onboarding">Connect a channel</Link></Button>} />}
      </CardContent></Card>
      <Card><CardHeader className="card-heading"><div><CardTitle>Recent activity</CardTitle><CardDescription>Latest actions across your workspace.</CardDescription></div><Button variant="ghost" size="icon" aria-label="More activity"><MoreHorizontal size={18} /></Button></CardHeader><CardContent className="activity-list">{loading ? <Skeleton className="h-24" /> : audit.slice(0, 5).map((event, index) => <div className="activity-item" key={`${event.created_at}-${index}`}><span className="activity-bullet"><Activity size={13} /></span><div><strong>{(event.action || "activity").replaceAll(".", " ")}</strong><span>{dateText(event.created_at)}</span></div></div>)}{!loading && audit.length === 0 && <p className="empty-hint">Your channel activity will show here.</p>}</CardContent></Card>
    </div>
    <Card><CardHeader className="card-heading"><div><CardTitle>Recent messages</CardTitle><CardDescription>Latest incoming messages and their reply outcomes.</CardDescription></div><Button variant="outline" size="sm" asChild><Link to="/dashboard/history">View all messages <ArrowRight size={14} /></Link></Button></CardHeader><CardContent className="p-0">{loading ? <div className="p-5"><Skeleton className="h-20" /></div> : <MessageTable rows={history.slice(0, 8)} />}</CardContent></Card>
  </div>
}

function Empty({ icon, title, detail, action }: { icon: ReactNode; title: string; detail?: string; action?: ReactNode }) {
  return <div className="empty-state"><span className="empty-icon">{icon}</span><strong>{title}</strong>{detail && <p>{detail}</p>}{action}</div>
}
function MessageTable({ rows }: { rows: Row[] }) {
  if (!rows.length) return <Empty icon={<Inbox size={20} />} title="No messages yet" detail="When a message arrives, its draft and delivery status will appear here." />
  return <div className="message-table"><div className="message-table-head"><span>MESSAGE</span><span>CHANNEL</span><span>STATUS</span><span>RECEIVED</span></div>{rows.map((row, index) => <Link to={`/dashboard/inbox?message=${row.inbound_id}`} className="message-row" key={row.inbound_id || index}><div className="message-main"><Avatar className="size-9"><AvatarFallback>{initials(row.sender)}</AvatarFallback></Avatar><div><strong>{row.sender}</strong><span>{row.body || "Message content unavailable"}</span>{row.reply && <small>Reply: {row.reply}</small>}</div></div><span className="message-channel">{row.channel === "gmail" ? <Mail size={15} /> : <MessageCircle size={15} />}{row.channel}</span><Badge variant={stateTone(row.decision || row.badge)}>{(row.decision || row.badge || "review").replaceAll("_", " ")}</Badge><span className="message-date">{dateText(row.received_at)}</span></Link>)}</div>
}

function InboxPage() {
  const [items, setItems] = useState<Row[]>([])
  const [filter, setFilter] = useState("all")
  const [query, setQuery] = useState("")
  const [selected, setSelected] = useState<Row | null>(null)
  const [draftBody, setDraftBody] = useState("")
  const [draftOption, setDraftOption] = useState("")
  const [replyAll, setReplyAll] = useState(false)
  const [replyTone, setReplyTone] = useState("professional")
  const [replyLength, setReplyLength] = useState("standard")
  const [rephraseBusy, setRephraseBusy] = useState(false)
  const [generatedStyle, setGeneratedStyle] = useState<Row | null>(null)
  const load = useCallback(async () => { try { const result = await api("/api/inbox"); setItems(result.items || []) } catch (error) { toast.error((error as Error).message) } }, [])
  useEffect(() => { void Promise.resolve().then(load) }, [load])
  const visible = items.filter(row => (filter === "all" || row.badge === filter) && `${row.sender} ${row.body}`.toLowerCase().includes(query.toLowerCase()))
  function selectMessage(row: Row) {
    setSelected(row)
    setReplyAll(false)
    setGeneratedStyle(null)
    const bundle = row.bundle || {}
    const option = bundle.selected_option || bundle.recommended_option || row.recommended || ""
    setDraftOption(option)
    setDraftBody(bundle.final_body || bundle.options?.[option] || row.reply || "")
  }
  async function rephrase() {
    if (!selected || !draftBody.trim()) return
    setRephraseBusy(true)
    try {
      const result = await api(`/api/inbox/${selected.inbound_id}/rephrase`, {
        current_draft: draftBody.trim(),
        tone: replyTone,
        length: replyLength,
      })
      setDraftBody(result.text)
      setGeneratedStyle(result)
      toast.success(`Generated ${result.tone} ${result.length} reply`)
    } catch (error) {
      toast.error((error as Error).message)
    } finally {
      setRephraseBusy(false)
    }
  }
  async function action(kind: string) {
    if (!selected) return
    try {
      if (kind === "dismiss") await api(`/api/review/${selected.inbound_id}/dismiss`, {})
      else if (kind === "takeover") await api(`/api/review/${selected.inbound_id}/takeover`, {})
      else {
        let revision = selected.revision || 1
        if (draftBody.trim() && draftBody.trim() !== (selected.reply || "")) {
          const saved = await api(`/api/review/${selected.inbound_id}/drafts`, { body: draftBody.trim() })
          revision = saved.revision
        }
        await api(`/api/review/${selected.inbound_id}/approve`, { revision })
        await api(`/api/dispatch/${selected.inbound_id}`, {
          revision,
          reply_all: selected.channel === "gmail" && replyAll,
        })
      }
      toast.success(kind === "approve" ? "Reply approved and dispatched" : `Message ${kind === "dismiss" ? "dismissed" : "taken over"}`)
      setSelected(null); await load()
    } catch (error) { toast.error((error as Error).message) }
  }
  return <div className="content-stack"><PageTitle eyebrow="YOUR MESSAGE WORKFLOW" title="Review inbox" description="Read incoming messages, review AI suggestions, and decide what happens next." actions={<Button variant="outline" onClick={() => void load()}><RefreshCw size={15} /> Refresh</Button>} />
    <div className="inbox-layout"><Card className="inbox-list-card"><CardContent className="p-0"><div className="inbox-toolbar"><div className="search-wrap"><Search size={16} /><Input value={query} onChange={e => setQuery(e.target.value)} placeholder="Search messages…" /></div><Tabs value={filter} onValueChange={setFilter}><TabsList><TabsTrigger value="all">All</TabsTrigger><TabsTrigger value="review">Review</TabsTrigger><TabsTrigger value="held">Held</TabsTrigger><TabsTrigger value="accepted">Sent</TabsTrigger></TabsList></Tabs></div>{visible.length ? visible.map(row => <button key={row.inbound_id} className={`inbox-row ${selected?.inbound_id === row.inbound_id ? "selected" : ""}`} onClick={() => selectMessage(row)}><Avatar className="size-9"><AvatarFallback>{initials(row.sender)}</AvatarFallback></Avatar><span className="inbox-row-copy"><span><strong>{row.sender}</strong><small>{dateText(row.received_at)}</small></span><span className="inbox-preview">{row.body}</span><span className="inbox-row-meta"><Badge variant={stateTone(row.badge)}>{row.badge?.replaceAll("_", " ") || "review"}</Badge><span>{row.channel}</span></span></span></button>) : <Empty icon={<Inbox size={20} />} title="Nothing matches this view" detail="Try another status or search term." />}</CardContent></Card>
      <Card className="message-detail"><CardHeader><CardDescription>MESSAGE DETAILS</CardDescription><CardTitle>{selected?.sender || "Select a message"}</CardTitle>{selected && <div className="flex items-center gap-2"><Badge variant="outline">{selected.channel}</Badge><span className="text-xs text-muted-foreground">{dateText(selected.received_at)}</span></div>}</CardHeader><CardContent>{selected ? <><div className="detail-message">{selected.body}</div><div className="ai-heading"><span className="ai-spark"><Sparkles size={15} /></span><div><strong>AI suggested reply</strong><span>{selected.bundle?.generator || "Course-grounded draft"}{selected.bundle?.recommended_option ? ` · recommended ${selected.bundle.recommended_option}` : ""}</span></div></div>{selected.bundle?.options && <div className="draft-options">{Object.entries(selected.bundle.options).map(([key, value]) => <Button key={key} size="sm" variant={draftOption === key ? "default" : "outline"} onClick={() => { setDraftOption(key); setDraftBody(String(value || "")); setGeneratedStyle(null) }}>{key}</Button>)}</div>}{selected.mode === "review" && <><div className="rephrase-controls"><div className="form-field"><Label htmlFor="reply-tone">Tone</Label><select id="reply-tone" className="ui-select" value={replyTone} onChange={e => setReplyTone(e.target.value)}><option value="professional">Professional</option><option value="friendly">Friendly</option><option value="warm">Warm</option><option value="empathetic">Empathetic</option><option value="concise">Concise</option></select></div><div className="form-field"><Label htmlFor="reply-length">Reply length</Label><select id="reply-length" className="ui-select" value={replyLength} onChange={e => setReplyLength(e.target.value)}><option value="short">Short · 25–50 words</option><option value="standard">Standard · 50–100 words</option><option value="detailed">Detailed · 100–160 words</option></select></div><Button variant="outline" onClick={() => void rephrase()} disabled={!draftBody.trim() || rephraseBusy}>{rephraseBusy ? "Rephrasing…" : "Rephrase"}</Button></div><p className="draft-length-note">{generatedStyle ? `Generated ${generatedStyle.tone} · ${generatedStyle.length} · target ${generatedStyle.target_min_words}–${generatedStyle.target_max_words} words; actual ${generatedStyle.word_count} words` : `Current draft · ${draftBody.trim() ? draftBody.trim().split(/\s+/).length : 0} words`}</p></>}<Textarea className="reply-editor" aria-label="Edit AI suggested reply" value={draftBody} onChange={e => { setDraftBody(e.target.value); setGeneratedStyle(null) }} placeholder="Write or edit your reply…" />{selected.channel === "gmail" && selected.mode === "review" && <div className="reply-all-control"><Switch checked={replyAll} onCheckedChange={setReplyAll} aria-label="Reply all to original email recipients" /><div><strong>Reply all</strong><span>Include the original email’s other To and Cc recipients.</span></div></div>}{selected.ai_reason && <p className="ai-reason">{selected.ai_reason}</p>}<div className="detail-actions"><Button onClick={() => void action("approve")} disabled={!draftBody.trim()}>Approve & send</Button><Button variant="outline" onClick={() => void action("takeover")}>Take over</Button><Button variant="ghost" onClick={() => void action("dismiss")}>Dismiss</Button></div></> : <Empty icon={<FileText size={20} />} title="Choose a message" detail="Message content and the AI draft will appear here." />}</CardContent></Card>
    </div>
  </div>
}

function HistoryPage() {
  const [items, setItems] = useState<Row[]>([])
  const [filter, setFilter] = useState("all")
  useEffect(() => { api("/api/history").then(r => setItems(r.items || [])).catch(e => toast.error(e.message)) }, [])
  const filtered = items.filter(row => filter === "all" || row.decision === filter)
  function exportCsv() {
    const columns = ["received_at", "channel", "sender", "body", "decision", "reply", "delivery", "hold_reason"]
    const escapeCsv = (value: unknown) => `"${String(value ?? "").replaceAll('"', '""').replaceAll("\r", " ").replaceAll("\n", " ")}"`
    const csv = [columns.join(","), ...filtered.map(row => columns.map(column => escapeCsv(row[column])).join(","))].join("\r\n")
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }))
    const anchor = document.createElement("a")
    anchor.href = url
    anchor.download = `office-hours-history-${new Date().toISOString().slice(0, 10)}.csv`
    anchor.click()
    URL.revokeObjectURL(url)
  }
  return <div className="content-stack"><PageTitle eyebrow="AUDITABLE BY DEFAULT" title="Message history" description="A complete timeline of inbound messages, decisions, and delivery outcomes." actions={<Button variant="outline" onClick={exportCsv}><ArrowDownToLine size={15} /> Export CSV</Button>} /><Card><CardHeader className="history-head"><div><CardTitle>All conversations</CardTitle><CardDescription>{filtered.length} messages · newest first</CardDescription></div><Tabs value={filter} onValueChange={setFilter}><TabsList>{["all", "sent", "auto_sent", "review", "held"].map(v => <TabsTrigger key={v} value={v}>{v.replace("_", " ")}</TabsTrigger>)}</TabsList></Tabs></CardHeader><CardContent className="p-0"><MessageTable rows={filtered} /></CardContent></Card></div>
}

function SettingsPage() {
  const [form, setForm] = useState<Row>({ persona: "", tone: "", knowledge_base_text: "", allowlist: { senders: [], topics: [] }, exception_rules: [] })
  const [sections, setSections] = useState<Row[]>([])
  const [sectionDraft, setSectionDraft] = useState({ topic: "", title: "", body: "" })
  const [saving, setSaving] = useState(false)
  const loadSections = useCallback(() => api("/api/sections").then(r => setSections(r.sections || [])).catch(e => toast.error(e.message)), [])
  useEffect(() => {
    let active = true
    Promise.all([api("/api/ai-behavior"), api("/api/sections")])
      .then(([behavior, knowledge]) => {
        if (!active) return
        setForm(behavior)
        setSections(knowledge.sections || [])
      })
      .catch(e => toast.error(e.message))
    return () => { active = false }
  }, [])
  async function save() { setSaving(true); try { await api("/api/ai-behavior/save", form); toast.success("AI behavior saved") } catch (e) { toast.error((e as Error).message) } finally { setSaving(false) } }
  async function addSection(event: FormEvent) {
    event.preventDefault()
    try {
      await api("/api/sections/save", sectionDraft)
      toast.success("Course source added as a draft")
      setSectionDraft({ topic: "", title: "", body: "" })
      await loadSections()
    } catch (e) { toast.error((e as Error).message) }
  }
  async function publishSection(section: Row) {
    try {
      await api(`/api/sections/${section.id}/transition`, { action: section.state === "published" ? "retire" : "publish" })
      toast.success(section.state === "published" ? "Source retired" : "Source published")
      await loadSections()
    } catch (e) { toast.error((e as Error).message) }
  }
  return <div className="content-stack"><PageTitle eyebrow="MAKE EVERY REPLY SOUND LIKE YOU" title="AI behavior" description="Tune your assistant's voice and what it can use to answer course questions." actions={<Button onClick={() => void save()} disabled={saving}>{saving ? "Saving…" : "Save changes"}</Button>} /><div className="settings-layout"><div className="settings-main"><Card><CardHeader><CardTitle>Writing style</CardTitle><CardDescription>Set the default voice used for suggested replies.</CardDescription></CardHeader><CardContent className="form-stack"><div className="form-field"><Label htmlFor="persona">Assistant persona</Label><Textarea id="persona" rows={4} value={form.persona} onChange={e => setForm({ ...form, persona: e.target.value })} placeholder="A clear, helpful course instructor…" /></div><div className="form-field"><Label htmlFor="tone">Tone</Label><Input id="tone" value={form.tone} onChange={e => setForm({ ...form, tone: e.target.value })} placeholder="Warm, concise, and professional" /></div></CardContent></Card><Card><CardHeader><CardTitle>Course knowledge</CardTitle><CardDescription>Approved course guidance used to ground answers.</CardDescription></CardHeader><CardContent><Textarea rows={9} value={form.knowledge_base_text} onChange={e => setForm({ ...form, knowledge_base_text: e.target.value })} placeholder="Add approved course information and policies…" /></CardContent></Card><Card><CardHeader><CardTitle>Published course sources</CardTitle><CardDescription>Only published sources are used as approved evidence. Keep a versioned record of course rules.</CardDescription></CardHeader><CardContent className="source-list">{sections.map(section => <div className="source-row" key={section.id}><div><strong>{section.title}</strong><span>{section.topic} · {section.state}</span><p>{section.body}</p></div><Button size="sm" variant={section.state === "published" ? "outline" : "secondary"} onClick={() => void publishSection(section)}>{section.state === "published" ? "Retire" : "Publish"}</Button></div>)}<form className="source-form" onSubmit={addSection}><div className="form-field"><Label htmlFor="source-title">Add course source</Label><Input id="source-title" required value={sectionDraft.title} onChange={e => setSectionDraft({ ...sectionDraft, title: e.target.value })} placeholder="Source title" /></div><div className="form-field"><Label htmlFor="source-topic">Topic</Label><Input id="source-topic" required value={sectionDraft.topic} onChange={e => setSectionDraft({ ...sectionDraft, topic: e.target.value })} placeholder="deadline, format…" /></div><div className="form-field"><Label htmlFor="source-body">Approved guidance</Label><Textarea required rows={3} value={sectionDraft.body} onChange={e => setSectionDraft({ ...sectionDraft, body: e.target.value })} placeholder="What should the assistant rely on?" /></div><Button type="submit"><Plus size={14} /> Save source draft</Button></form></CardContent></Card><Card><CardHeader><CardTitle>Allowed senders & topics</CardTitle><CardDescription>Autopilot only sends when the message is within these rules.</CardDescription></CardHeader><CardContent className="form-stack"><div className="form-field"><Label>Sender allowlist (one per line)</Label><Textarea rows={3} value={(form.allowlist?.senders || []).join("\n")} onChange={e => setForm({ ...form, allowlist: { ...form.allowlist, senders: e.target.value.split("\n").map((x: string) => x.trim()).filter(Boolean) } })} placeholder="student@example.edu" /></div><div className="form-field"><Label>Topic allowlist (one per line)</Label><Textarea rows={3} value={(form.allowlist?.topics || []).join("\n")} onChange={e => setForm({ ...form, allowlist: { ...form.allowlist, topics: e.target.value.split("\n").map((x: string) => x.trim()).filter(Boolean) } })} placeholder="assignments, deadlines" /></div></CardContent></Card></div><aside className="settings-aside"><Card><CardHeader><div className="settings-icon"><ShieldCheck size={18} /></div><CardTitle>Safety first</CardTitle><CardDescription>Autopilot follows per-channel controls and approved rules. When uncertain, it holds the message for review.</CardDescription></CardHeader><CardContent><Badge variant="secondary">Fail-safe defaults enabled</Badge></CardContent></Card><Card><CardHeader><CardTitle>Current model</CardTitle><CardDescription>{form.ai_provider || "Loading provider…"}</CardDescription></CardHeader><CardContent><span className="model-label">{form.ai_model || "Configured by your administrator"}</span></CardContent></Card></aside></div></div>
}

function ConnectionsPage() {
  const [connections, setConnections] = useState<Row[]>([])
  const [channel, setChannel] = useState("gmail")
  const [account, setAccount] = useState("")
  const [credentials, setCredentials] = useState<Row>({})
  const [script, setScript] = useState<Row | null>(null)
  const [saving, setSaving] = useState(false)
  const [editingId, setEditingId] = useState<number | null>(null)
  const load = useCallback(() => api("/api/connections").then(r => setConnections(r.connections || [])).catch(e => toast.error(e.message)), [])
  useEffect(() => { void load() }, [load])
  async function connect() {
    setSaving(true)
    try {
      const result = await api("/api/connections/create", { channel, account_id: account, credentials })
      toast.success(editingId ? "Connection credentials updated securely" : "Credentials saved securely")
      setScript(result.automation_script || null)
      setCredentials({})
      setEditingId(null)
      await load()
    }
    catch (e) { toast.error((e as Error).message) } finally { setSaving(false) }
  }
  function startUpdate(connection: Row) {
    setEditingId(connection.id)
    setChannel(connection.channel)
    setAccount(connection.account_id)
    setCredentials({})
    setScript(null)
    requestAnimationFrame(() => {
      document.getElementById("connection-form")?.scrollIntoView({ behavior: "smooth", block: "start" })
    })
  }
  function cancelUpdate() {
    setEditingId(null)
    setCredentials({})
    setScript(null)
    setAccount("")
  }
  async function testConnection(id: number) {
    try { const result = await api(`/api/connections/${id}/test`, {}); toast.success(result.detail || "Credentials checked"); await load() }
    catch (e) { toast.error((e as Error).message); await load() }
  }
  async function setPollInterval(id: number, interval: number) {
    try {
      await api(`/api/connections/${id}/poll-interval`, { poll_interval_seconds: interval })
      setConnections(current => current.map(item =>
        item.id === id ? { ...item, poll_interval_seconds: interval } : item
      ))
      toast.success(`Gmail will check every ${interval < 60 ? `${interval} seconds` : `${interval / 60} minute${interval === 60 ? "" : "s"}`}`)
    } catch (error) {
      toast.error((error as Error).message)
    }
  }
  const fields = channel === "gmail"
    ? [["client_id", "OAuth client ID", "text"], ["client_secret", "OAuth client secret", "password"], ["refresh_token", "Refresh token", "password"]]
    : [["access_token", "Permanent access token", "password"], ["verify_token", "Webhook verify token", "password"], ["app_secret", "Meta app secret", "password"]]
  return <div className="content-stack"><PageTitle eyebrow="BRING YOUR CHANNELS TOGETHER" title="Connections" description="Connect Gmail or WhatsApp, then test credentials before enabling replies." /><div className="connections-grid">{connections.map(c => <Card key={c.id}><CardHeader><div className="connection-card-head"><span className={`channel-icon ${c.channel}`}>{c.channel === "gmail" ? <Mail size={18} /> : <MessageCircle size={18} />}</span><Badge variant={stateTone(c.connection_status)}>{c.connection_status}</Badge></div><CardTitle>{c.channel === "gmail" ? "Gmail" : "WhatsApp Business"}</CardTitle><CardDescription>{c.account_id}</CardDescription>{c.channel === "gmail" && <div className="poll-interval-control"><Label htmlFor={`poll-interval-${c.id}`}>Check inbox every</Label><select id={`poll-interval-${c.id}`} className="ui-select" value={c.poll_interval_seconds || 15} onChange={event => void setPollInterval(c.id, Number(event.target.value))}><option value={15}>15 seconds</option><option value={30}>30 seconds</option><option value={60}>1 minute</option><option value={120}>2 minutes</option><option value={300}>5 minutes</option></select><span>New mail is drafted and enters your selected Review or Autopilot flow.</span></div>}</CardHeader><CardContent className="connection-card-foot"><span>Reply mode <strong>{c.mode === "auto_send" ? "Autopilot" : "Review"}</strong></span><div className="flex flex-wrap items-center justify-end gap-2"><Button size="sm" variant="ghost" onClick={() => startUpdate(c)}>Update credentials</Button><Button size="sm" variant="outline" onClick={() => void testConnection(c.id)}>Test connection</Button></div></CardContent></Card>)}<Card className="add-connection-card" id="connection-form"><CardHeader><CardTitle><Plus size={18} /> {editingId !== null ? `Update ${channel === "gmail" ? "Gmail" : "WhatsApp"} credentials` : connections.length ? "Add or update connection" : "Connect your first channel"}</CardTitle><CardDescription>{editingId !== null ? "Enter replacement credentials for this connection. Existing secrets are never shown; saving replaces them and resets the connection to pending until you test it." : "Credentials are encrypted at rest and never shown again. Use authorized sandbox credentials during setup."}</CardDescription></CardHeader><CardContent className="form-stack">{editingId !== null && <div className="connection-edit-banner"><div><strong>Updating {channel === "gmail" ? "Gmail" : "WhatsApp"} · {account}</strong><span>All credential fields are required. Your stored values cannot be displayed.</span></div><Button type="button" size="sm" variant="ghost" onClick={cancelUpdate}>Cancel</Button></div>}<div className="form-field"><Label htmlFor="channel">Channel</Label><select id="channel" className="ui-select" value={channel} disabled={editingId !== null} onChange={e => { setChannel(e.target.value); setCredentials({}) }}><option value="gmail">Gmail</option><option value="whatsapp">WhatsApp Business</option></select></div><div className="form-field"><Label htmlFor="account-ref">{channel === "gmail" ? "Authorized email address" : "Phone Number ID"}</Label><Input id="account-ref" value={account} disabled={editingId !== null} onChange={e => setAccount(e.target.value)} placeholder={channel === "gmail" ? "instructor@example.edu" : "Meta Phone Number ID"} /></div>{fields.map(([key, label, type]) => <div className="form-field" key={key}><Label htmlFor={key}>{label}</Label><Input id={key} type={type} autoComplete="new-password" value={credentials[key] || ""} onChange={e => setCredentials({ ...credentials, [key]: e.target.value })} /></div>)}<Button disabled={!account.trim() || saving || fields.some(([key]) => !credentials[key])} onClick={() => void connect()}>{saving ? "Encrypting and saving…" : editingId !== null ? "Update credentials" : "Save credentials"} <ArrowRight size={15} /></Button>{script && <pre className="connection-script">{JSON.stringify(script, null, 2)}</pre>}<p className="connection-safety"><ShieldCheck size={14} /> Provider credentials are encrypted at rest. Delivery stays in DRY_RUN until DevOps enables live sending.</p></CardContent></Card></div></div>
}

function AuthPage({ register = false }: { register?: boolean }) {
  const navigate = useNavigate()
  const [email, setEmail] = useState("")
  const [name, setName] = useState("")
  const [password, setPassword] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(null)
    try {
      const data = await api(register ? "/api/auth/register" : "/api/auth/login", { email, password, ...(register ? { name } : {}) })
      localStorage.setItem(TOKEN_KEY, JSON.stringify({ access: data.access, refresh: data.refresh, user: data.user }))
      if (!data.user?.approved) navigate("/pending")
      else navigate("/dashboard")
    } catch (e) {
      const msg = (e as Error).message
      setError(msg)
      toast.error(msg)
    } finally { setBusy(false) }
  }
  return <div className="auth-page"><aside className="auth-aside" aria-label="Workspace overview"><Link to="/" className="brand-lockup"><span className="brand-icon"><Sparkles size={17} aria-hidden="true" /></span><span>office hours<span className="brand-caption">PERSONAL AI WORK CLONE</span></span></Link><div className="auth-pitch"><span className="eyebrow">A LITTLE MORE SPACE TO TEACH</span><h2>More time for the work that matters.</h2><p>Let AI help with the routine questions while you stay in control of every reply.</p><div className="auth-quote">“A calm inbox gives me room to focus on my students.”<small>— Built for instructors</small></div></div><span className="auth-footnote">Private by design · Review-first by default</span></aside><main className="auth-form-side"><div className="auth-form-wrap"><div className="mobile-brand"><Link to="/" className="brand-lockup"><span className="brand-icon"><Sparkles size={17} aria-hidden="true" /></span>office hours</Link></div><span className="eyebrow">{register ? "START YOUR WORKSPACE" : "WELCOME BACK"}</span><h1>{register ? "Create your account" : "Sign in to Office Hours"}</h1><p className="auth-subtitle">{register ? "Set up your instructor workspace in a couple of minutes." : "Your course inbox is ready when you are."}</p>{error && <div className="cms-alert cms-alert-error mb-4" role="alert">{error}</div>}<form className="form-stack auth-form" onSubmit={submit}>{register && <div className="form-field"><Label htmlFor="name">Your name</Label><Input id="name" value={name} onChange={e => setName(e.target.value)} autoComplete="name" required /></div>}<div className="form-field"><Label htmlFor="email">Email address</Label><Input id="email" type="email" value={email} onChange={e => setEmail(e.target.value)} autoComplete="email" required /></div><div className="form-field"><div className="label-between"><Label htmlFor="password">Password</Label></div><Input id="password" type="password" value={password} onChange={e => setPassword(e.target.value)} autoComplete={register ? "new-password" : "current-password"} minLength={register ? 10 : undefined} required /></div><Button type="submit" className="w-full" disabled={busy}>{busy ? "Please wait…" : register ? "Create account" : "Sign in"} <ArrowRight size={16} aria-hidden="true" /></Button></form><p className="auth-switch">{register ? "Already have an account?" : "New to Office Hours?"} <Link to={register ? "/login" : "/register"}>{register ? "Sign in" : "Create an account"}</Link></p><p className="auth-legal">By continuing, you agree to use this workspace with approved course material and authorized communication channels.</p></div></main><Toaster position="bottom-right" richColors /></div>
}

function PublicLanding() {
  return <div className="landing-page"><a href="#main-content" className="skip-link">Skip to main content</a><header className="landing-nav"><Link to="/" className="brand-lockup"><span className="brand-icon"><Sparkles size={17} aria-hidden="true" /></span>office hours</Link><nav aria-label="Primary"><a href="#how-it-works">How it works</a><a href="#safety">Safety</a><Button variant="ghost" asChild><Link to="/login">Sign in</Link></Button><Button asChild><Link to="/register">Get started</Link></Button></nav></header><main id="main-content" tabIndex={-1}><section className="landing-hero"><div className="hero-copy"><Badge variant="secondary"><Sparkles size={13} aria-hidden="true" /> A calmer course inbox</Badge><h1>Give every student a thoughtful answer.<em> Keep your time, too.</em></h1><p>Office Hours helps instructors draft replies to common course questions, with review controls that keep you in charge.</p><div className="hero-actions"><Button size="lg" asChild><Link to="/register">Create your workspace <ArrowRight size={16} aria-hidden="true" /></Link></Button><Button size="lg" variant="outline" asChild><a href="#how-it-works">See how it works</a></Button></div><div className="hero-trust"><ShieldCheck size={15} aria-hidden="true" /> Review-first controls · Gmail and WhatsApp · Course-grounded replies</div></div><div className="hero-preview" aria-hidden="true"><div className="preview-window"><div className="preview-top"><span /><span /><span /><small>Review inbox</small></div><div className="preview-toolbar"><strong>Messages</strong><Badge variant="secondary">3 awaiting review</Badge></div>{[["Amina Rahman","Could you confirm the submission format for our report?","The report should be submitted as one PDF file."],["Daniel Chowdhury","Is the quiz open until Friday evening?","The quiz closes Friday at 5 pm."],["Nadia Islam","Can I send my draft for feedback?","Please share it during office hours."]].map(([name, message, reply]) => <div className="preview-message" key={name}><Avatar className="size-8"><AvatarFallback>{initials(name)}</AvatarFallback></Avatar><div><strong>{name} <Badge variant="outline">Review</Badge></strong><p>{message}</p><div className="preview-reply"><Sparkles size={13} />{reply}</div></div></div>)}</div></div></section><section className="landing-benefits" id="how-it-works">{[{ n: "01", title: "Grounded in your course", text: "Teach your assistant from the policies and materials you approve." }, { n: "02", title: "You stay in control", text: "Review every draft, or enable autopilot for trusted topics." }, { n: "03", title: "Know what happened", text: "See message history and delivery states in one place." }].map(i => <div key={i.n}><span>{i.n}</span><h3>{i.title}</h3><p>{i.text}</p></div>)}</section><section id="safety" className="landing-safety"><ShieldCheck size={22} aria-hidden="true" /><div><strong>Built for careful communication</strong><p>Review mode is the default. Pausing a channel blocks sends. Uncertain outcomes stay visible for reconciliation.</p></div><Button variant="outline" asChild><Link to="/register">Try the workspace <ArrowRight size={15} aria-hidden="true" /></Link></Button></section></main><footer className="landing-footer"><Link to="/" className="brand-lockup"><span className="brand-icon"><Sparkles size={15} aria-hidden="true" /></span>office hours</Link><span>Built for Team Argon · Private instructor workspace</span></footer></div>
}

function PackagesPage() {
  const [packages, setPackages] = useState<Row[]>([])
  useEffect(() => { api("/api/packages").then(r => setPackages(r.packages || [])).catch(e => toast.error(e.message)) }, [])
  return <div className="content-stack"><PageTitle eyebrow="YOUR WORKSPACE ACCESS" title="Plans & access" description="Your available workspace packages and channel limits." /><div className="connections-grid">{packages.map(p => <Card key={p.code}><CardHeader><CardTitle>{p.name}</CardTitle><CardDescription>{p.tagline}</CardDescription></CardHeader><CardContent className="package-card-content"><div><strong>{p.price_label || "Pilot access"}</strong><span>{p.channel_limit ? `${p.channel_limit} channel connections` : "Flexible channel connections"}</span></div><ul>{(p.features || []).map((feature: string) => <li key={feature}><Check size={13} />{feature}</li>)}</ul><Button onClick={() => api("/api/packages/activate", { code: p.code }).then(() => toast.success("Package activated")).catch(e => toast.error(e.message))}>Choose package <ArrowRight size={15} /></Button></CardContent></Card>)}</div></div>
}
function CmsPage() {
  const [users, setUsers] = useState<Row[]>([])
  const [enabled, setEnabled] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [togglingMaster, setTogglingMaster] = useState(false)
  const [confirmMaster, setConfirmMaster] = useState<boolean | null>(null)
  const [busyUserId, setBusyUserId] = useState<number | null>(null)
  const [confirmRevokeId, setConfirmRevokeId] = useState<number | null>(null)
  const load = useCallback(async () => {
    setError(null)
    try {
      const [userData, master] = await Promise.all([api("/api/cms/users"), api("/api/cms/autopilot-master")])
      setUsers(userData.users || [])
      setEnabled(Boolean(master.enabled))
    } catch (err) {
      const msg = (err as Error).message
      setError(msg)
      toast.error(msg)
    } finally {
      setLoading(false)
    }
  }, [])
  useEffect(() => {
    let active = true
    Promise.all([api("/api/cms/users"), api("/api/cms/autopilot-master")])
      .then(([userData, master]) => {
        if (!active) return
        setUsers(userData.users || [])
        setEnabled(Boolean(master.enabled))
      })
      .catch(err => {
        if (!active) return
        const msg = (err as Error).message
        setError(msg)
        toast.error(msg)
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])
  async function approve(user: Row) {
    setBusyUserId(user.id)
    setError(null)
    try {
      const endpoint = user.approved ? "revoke" : "approve"
      await api(`/api/cms/users/${user.id}/${endpoint}`, {})
      toast.success(user.approved ? `Access revoked for ${user.email}` : `Account approved for ${user.email}`)
      setConfirmRevokeId(null)
      await load()
    } catch (err) {
      const msg = (err as Error).message
      setError(msg)
      toast.error(msg)
    } finally {
      setBusyUserId(null)
    }
  }
  async function toggleMaster(value: boolean) {
    setTogglingMaster(true)
    setError(null)
    try {
      const result = await api("/api/cms/autopilot-master/toggle", { enabled: value })
      setEnabled(Boolean(result.enabled))
      setConfirmMaster(null)
      toast.success(result.enabled ? "Global autopilot enabled" : "Global autopilot paused")
    } catch (err) {
      const msg = (err as Error).message
      setError(msg)
      toast.error(msg)
    } finally {
      setTogglingMaster(false)
    }
  }
  return <div className="content-stack"><PageTitle eyebrow="WORKSPACE ADMINISTRATION" title="Admin console" description="Manage account approvals and the global autopilot safeguard." actions={<Button variant="outline" onClick={() => void load()} disabled={loading}><RefreshCw size={15} aria-hidden="true" /> Refresh</Button>} />
    {error && <div className="cms-alert cms-alert-error" role="alert"><span>{error}</span><Button size="sm" variant="outline" onClick={() => void load()}>Retry</Button></div>}
    <Card><CardHeader className="card-heading"><div><CardTitle>Global autopilot</CardTitle><CardDescription>When paused, automated sending is blocked across all channels and accounts.</CardDescription></div><div className="cms-master-control"><Badge variant={enabled ? "default" : "secondary"}>{enabled ? "Enabled" : "Paused"}</Badge><Switch checked={enabled} disabled={togglingMaster || loading} onCheckedChange={value => setConfirmMaster(value)} aria-label="Toggle global autopilot" /></div></CardHeader>{confirmMaster !== null && <CardContent className="cms-confirm-bar" role="region" aria-label="Confirm global autopilot change"><span>{confirmMaster ? "Enable global autopilot across all eligible channels?" : "Pause global autopilot for all channels immediately?"}</span><div className="flex flex-wrap gap-2"><Button size="sm" variant={confirmMaster ? "default" : "destructive"} disabled={togglingMaster} onClick={() => void toggleMaster(confirmMaster)}>{togglingMaster ? "Updating…" : confirmMaster ? "Confirm enable" : "Confirm pause"}</Button><Button size="sm" variant="ghost" disabled={togglingMaster} onClick={() => setConfirmMaster(null)}>Cancel</Button></div></CardContent>}</Card>
    <Card><CardHeader><CardTitle>Accounts</CardTitle><CardDescription>Review access requests and role assignments for this installation.</CardDescription></CardHeader><CardContent className="p-0">{loading ? <div className="p-5"><LoadingCard /></div> : users.length ? <div className="px-5">{users.map(user => {
      const isBusy = busyUserId === user.id
      const confirmingRevoke = confirmRevokeId === user.id
      return <div className="admin-user-row" key={user.id}><Avatar className="size-9"><AvatarFallback>{initials(user.email)}</AvatarFallback></Avatar><div className="admin-user-copy"><strong>{user.name || "Unnamed account"}</strong><span>{user.email}</span></div><div className="admin-user-badges"><Badge variant="outline" className="capitalize">{user.role || "instructor"}</Badge><Badge variant={user.approved ? "default" : "secondary"}>{user.approved ? "Approved" : "Pending"}</Badge></div><div className="admin-user-actions">{confirmingRevoke ? <><Button size="sm" variant="destructive" disabled={isBusy} onClick={() => void approve(user)} aria-label={`Confirm revoke access for ${user.email}`}>{isBusy ? "Revoking…" : "Confirm revoke"}</Button><Button size="sm" variant="ghost" disabled={isBusy} onClick={() => setConfirmRevokeId(null)}>Cancel</Button></> : <Button size="sm" variant={user.approved ? "outline" : "default"} disabled={user.role === "admin" || isBusy} aria-label={`${user.approved ? "Revoke" : "Approve"} access for ${user.email}`} onClick={() => user.approved ? setConfirmRevokeId(user.id) : void approve(user)}>{isBusy ? "Updating…" : user.approved ? "Revoke" : "Approve"}</Button>}</div></div>
    })}</div> : <Empty icon={<ShieldCheck size={20} />} title="No accounts found" detail="Registered instructor and administrator accounts will appear here." />}</CardContent></Card></div>
}
function PendingPage() { return <main className="pending-page"><div className="brand-icon"><Clock3 size={21} aria-hidden="true" /></div><h1>Your account is under review</h1><p>An administrator will approve access to the instructor workspace. Your account and course information are private while you wait.</p><Button variant="outline" onClick={() => { localStorage.removeItem(TOKEN_KEY); window.location.href = "/login" }}>Sign out</Button></main> }
function AppRoutes() {
  const path = window.location.pathname
  const publicPage = path === "/" || path === "/login" || path === "/register" || path === "/pending"
  const appState = (window as AppWindow).APP_STATE
  const route = <Routes><Route path="/" element={<PublicLanding />} /><Route path="/login" element={<AuthPage />} /><Route path="/register" element={<AuthPage register />} /><Route path="/pending" element={<PendingPage />} /><Route path="/dashboard" element={<Dashboard />} /><Route path="/dashboard/inbox" element={<InboxPage />} /><Route path="/dashboard/history" element={<HistoryPage />} /><Route path="/dashboard/settings" element={<SettingsPage />} /><Route path="/onboarding" element={<ConnectionsPage />} /><Route path="/packages" element={<PackagesPage />} /><Route path="/cms" element={<CmsPage />} /><Route path="*" element={<Navigate to="/dashboard" replace />} /></Routes>
  if (!publicPage && appState?.authenticated && !appState.approved) return <PendingPage />
  return publicPage ? <>{route}<Toaster position="bottom-right" richColors /></> : <Shell>{route}</Shell>
}
export default function App() { return <BrowserRouter><AppRoutes /></BrowserRouter> }
