import { useState, useRef, useEffect } from 'react'
import {
  Bot,
  User,
  Send,
  Sparkles,
  RotateCcw,
  ShieldCheck,
  Loader2,
  AlertCircle,
  ChevronRight,
  X,
  FileSearch,
} from 'lucide-react'
import { api } from '../../api/client'
import type {
  AssistantMessage,
  DisputeDetailResponse,
  ProviderTelemetry,
  SourceCitation,
} from '../../types'
import { CitationChips } from './CitationChips'
import { cn } from '../../lib/format'

interface CaseAnalystChatProps {
  disputeId: string
  detail?: DisputeDetailResponse
  onInspectCitation?: (citation: SourceCitation) => void
  onClose?: () => void
  isDrawer?: boolean
}

interface ChatEntry extends AssistantMessage {
  id: string
  suggestedFollowups?: string[]
  telemetry?: ProviderTelemetry
}

const DEFAULT_SUGGESTED_QUESTIONS = [
  'Explain the promo discount math & eligibility',
  'What cross-source conflicts were detected?',
  'Why is this recommendation & refund amount proposed?',
  'What is the customer risk profile and dispute history?',
  'What does the merchant log state about fulfillment and delivery?',
]

export function CaseAnalystChat({
  disputeId,
  onInspectCitation,
  onClose,
  isDrawer = false,
}: CaseAnalystChatProps) {
  const [messages, setMessages] = useState<ChatEntry[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [activeFollowups, setActiveFollowups] = useState<string[]>(DEFAULT_SUGGESTED_QUESTIONS)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages, loading])

  // Reset chat when disputeId changes
  useEffect(() => {
    setMessages([])
    setActiveFollowups(DEFAULT_SUGGESTED_QUESTIONS)
    setError(null)
  }, [disputeId])

  const handleSend = async (questionText?: string) => {
    const q = (questionText || input).trim()
    if (!q || loading) return

    setError(null)
    const userMsg: ChatEntry = {
      id: `usr-${Date.now()}`,
      role: 'user',
      content: q,
      timestamp: new Date().toISOString(),
    }

    const nextHistory = [...messages, userMsg]
    setMessages(nextHistory)
    setInput('')
    setLoading(true)

    try {
      const apiHistory: AssistantMessage[] = nextHistory.map((m) => ({
        role: m.role,
        content: m.content,
        timestamp: m.timestamp,
        citations: m.citations || [],
      }))

      const res = await api.askAnalyst(disputeId, {
        messages: apiHistory,
        question: q,
      })

      const assistantMsg: ChatEntry = {
        id: `asst-${Date.now()}`,
        role: 'assistant',
        content: res.reply,
        timestamp: new Date().toISOString(),
        citations: res.citations,
        suggestedFollowups: res.suggested_followups,
        telemetry: res.provider_telemetry,
      }

      setMessages((prev) => [...prev, assistantMsg])
      if (res.suggested_followups && res.suggested_followups.length > 0) {
        setActiveFollowups(res.suggested_followups)
      }
    } catch (err: unknown) {
      const errMsg = err instanceof Error ? err.message : 'Failed to retrieve assistant answer'
      setError(errMsg)
    } finally {
      setLoading(false)
      setTimeout(() => inputRef.current?.focus(), 100)
    }
  }

  const handleClearHistory = () => {
    setMessages([])
    setActiveFollowups(DEFAULT_SUGGESTED_QUESTIONS)
    setError(null)
  }

  return (
    <div
      className={cn(
        'flex flex-col bg-slate-900 text-slate-100 shadow-2xl',
        isDrawer ? 'h-full w-full' : 'rounded-2xl border border-slate-800'
      )}
    >
      {/* Header */}
      <div className="flex shrink-0 items-center justify-between border-b border-slate-800 bg-slate-950/80 px-4 py-3 backdrop-blur-md">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-tr from-sky-500 to-indigo-500 text-white shadow-md shadow-sky-500/20">
            <Bot className="h-4 w-4" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-100">
                Ask ProofPilot Copilot
              </span>
              <span className="inline-flex items-center gap-1 rounded bg-sky-500/10 px-1.5 py-0.5 text-[10px] font-semibold text-sky-400 ring-1 ring-inset ring-sky-500/20">
                <ShieldCheck className="h-2.5 w-2.5" />
                Read-Only
              </span>
            </div>
            <p className="text-[11px] text-slate-400">
              Evidence-grounded Q&A for dispute{' '}
              <span className="font-mono font-semibold text-slate-300">{disputeId}</span>
            </p>
          </div>
        </div>

        <div className="flex items-center gap-1">
          {messages.length > 0 && (
            <button
              type="button"
              onClick={handleClearHistory}
              title="Clear conversation history"
              className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-slate-200 transition"
            >
              <RotateCcw className="h-4 w-4" />
            </button>
          )}
          {onClose && (
            <button
              type="button"
              onClick={onClose}
              title="Close copilot"
              className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-slate-200 transition"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {/* Message List */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4 text-xs leading-relaxed">
        {/* Welcome Banner */}
        {messages.length === 0 && (
          <div className="rounded-xl border border-slate-800/80 bg-slate-950/40 p-4 text-slate-300">
            <div className="flex items-center gap-2 font-medium text-slate-200 mb-1.5">
              <Sparkles className="h-4 w-4 text-sky-400" />
              <span>Multi-Turn AI Dispute Analyst Assistant</span>
            </div>
            <p className="text-[11px] text-slate-400 mb-3">
              Ask deep questions about promo rule checks, ledger transactions, merchant logs,
              tracking records, or customer dispute velocity. Every answer is grounded in verified
              Phase 1 evidence citations.
            </p>

            <div className="space-y-1.5">
              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                Suggested Prompts
              </span>
              <div className="flex flex-col gap-1.5">
                {activeFollowups.map((prompt, idx) => (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => handleSend(prompt)}
                    className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-800/50 px-3 py-2 text-left text-[11px] text-slate-200 hover:border-sky-500/40 hover:bg-sky-500/10 hover:text-sky-300 transition group"
                  >
                    <span>{prompt}</span>
                    <ChevronRight className="h-3 w-3 shrink-0 text-slate-500 group-hover:text-sky-400 transition" />
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* Conversation Bubbles */}
        {messages.map((m) => (
          <div
            key={m.id}
            className={cn('flex gap-2.5', m.role === 'user' ? 'justify-end' : 'justify-start')}
          >
            {m.role === 'assistant' && (
              <div className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-gradient-to-tr from-sky-500 to-indigo-500 text-white mt-0.5">
                <Bot className="h-3.5 w-3.5" />
              </div>
            )}

            <div
              className={cn(
                'max-w-[88%] rounded-2xl px-3.5 py-2.5 shadow-sm',
                m.role === 'user'
                  ? 'bg-sky-600 text-white rounded-br-xs'
                  : 'bg-slate-800/90 text-slate-200 border border-slate-700/60 rounded-bl-xs'
              )}
            >
              <div className="whitespace-pre-wrap leading-relaxed">{m.content}</div>

              {/* Citations Attached */}
              {m.role === 'assistant' && m.citations && m.citations.length > 0 && (
                <div className="mt-2.5 pt-2 border-t border-slate-700/50">
                  <div className="flex items-center gap-1 text-[10px] font-semibold text-slate-400 mb-1">
                    <FileSearch className="h-3 w-3 text-sky-400" />
                    <span>Evidence Citations ({m.citations.length})</span>
                  </div>
                  <CitationChips
                    citations={m.citations}
                    onInspectCitation={onInspectCitation}
                    compact
                  />
                </div>
              )}

              {/* Telemetry Footnote */}
              {m.telemetry && (
                <div className="mt-2 text-[10px] text-slate-400 flex items-center justify-between gap-2 border-t border-slate-700/30 pt-1">
                  <span>
                    Provider: <strong className="text-slate-300">{m.telemetry.provider_mode}</strong>
                    {m.telemetry.latency_ms !== null && ` (${m.telemetry.latency_ms}ms)`}
                  </span>
                  {m.telemetry.fallback_used && (
                    <span className="text-amber-400 text-[9px] font-medium">Local Fallback</span>
                  )}
                </div>
              )}
            </div>

            {m.role === 'user' && (
              <div className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-slate-700 text-slate-300 mt-0.5">
                <User className="h-3.5 w-3.5" />
              </div>
            )}
          </div>
        ))}

        {/* Loading Bubble */}
        {loading && (
          <div className="flex gap-2.5 justify-start">
            <div className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-gradient-to-tr from-sky-500 to-indigo-500 text-white animate-pulse">
              <Bot className="h-3.5 w-3.5" />
            </div>
            <div className="flex items-center gap-2 rounded-2xl bg-slate-800/90 px-3.5 py-2.5 text-slate-400 border border-slate-700/60 rounded-bl-xs">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-sky-400" />
              <span className="text-[11px]">Reasoning over dispute facts & allowlist citations...</span>
            </div>
          </div>
        )}

        {/* Error Banner */}
        {error && (
          <div className="rounded-lg border border-rose-800/80 bg-rose-950/40 p-2.5 text-rose-300 flex items-start gap-2">
            <AlertCircle className="h-4 w-4 shrink-0 text-rose-400 mt-0.5" />
            <div className="flex-1 text-[11px]">
              <span className="font-semibold">Assistant Error:</span> {error}
            </div>
          </div>
        )}

        {/* Followup Chips if conversation is ongoing */}
        {messages.length > 0 && !loading && activeFollowups.length > 0 && (
          <div className="pt-2">
            <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500 mb-1.5 block">
              Suggested Follow-ups
            </span>
            <div className="flex flex-wrap gap-1.5">
              {activeFollowups.map((f, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => handleSend(f)}
                  className="rounded-full border border-slate-700 bg-slate-800/80 px-2.5 py-1 text-[10px] text-slate-300 hover:border-sky-500/50 hover:bg-sky-500/10 hover:text-sky-300 transition"
                >
                  {f}
                </button>
              ))}
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input Form */}
      <div className="shrink-0 border-t border-slate-800 bg-slate-950/80 p-3">
        <form
          onSubmit={(e) => {
            e.preventDefault()
            handleSend()
          }}
          className="flex items-center gap-2"
        >
          <input
            ref={inputRef}
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask Copilot about promo rules, ledger, conflicts..."
            disabled={loading}
            className="flex-1 rounded-xl border border-slate-700 bg-slate-800/80 px-3.5 py-2 text-xs text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:bg-slate-800 focus:outline-none focus:ring-1 focus:ring-sky-500 disabled:opacity-50"
          />
          <button
            type="submit"
            disabled={!input.trim() || loading}
            className="flex h-8 w-8 items-center justify-center rounded-xl bg-sky-600 text-white shadow-md shadow-sky-600/30 hover:bg-sky-500 transition disabled:opacity-40 disabled:cursor-not-allowed"
          >
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
          </button>
        </form>
        <div className="mt-1.5 flex items-center justify-between text-[10px] text-slate-500">
          <span>Read-only assistant grounded in dispute records</span>
          <span>Human approval mandatory</span>
        </div>
      </div>
    </div>
  )
}
