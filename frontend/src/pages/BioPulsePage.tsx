import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import { MessageSquarePlus, Send, Sparkles, Trash2 } from 'lucide-react';
import { FormattedText } from '../components/FormattedText';
import {
  deleteConversation,
  fetchConversationDetail,
  fetchConversations,
  sendBioPulseChat,
} from '../lib/api';
import type { AIMessage, ConversationSummary, CycleStatus } from '../lib/types';

const STARTER_PROMPTS = [
  'What Indian breakfast ideas work well for my current phase?',
  'Why can energy and appetite shift across the menstrual cycle?',
  'What gentle self-care and warm foods can help with menstrual cramps?',
  'How should I interpret cycle length variations?',
];

export function BioPulsePage({ cycleStatus }: { cycleStatus: CycleStatus | null }) {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<AIMessage[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [modelUsed, setModelUsed] = useState<string>('openai/gpt-oss-120b');

  const scrollRef = useRef<HTMLDivElement | null>(null);

  const loadConversations = useCallback(async () => {
    try {
      const list = await fetchConversations();
      setConversations(list);
    } catch {
      // Non-fatal on initial load
    }
  }, []);

  useEffect(() => {
    void loadConversations();
  }, [loadConversations]);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, sending]);

  async function selectConversation(convId: string) {
    setError(null);
    setActiveConvId(convId);
    try {
      const detail = await fetchConversationDetail(convId);
      setMessages(detail.messages);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load conversation.');
    }
  }

  function startNewChat() {
    setActiveConvId(null);
    setMessages([]);
    setError(null);
  }

  async function handleDeleteConversation(convId: string) {
    try {
      await deleteConversation(convId);
      if (activeConvId === convId) {
        startNewChat();
      }
      await loadConversations();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete conversation.');
    }
  }

  async function sendText(text: string) {
    const trimmed = text.trim();
    if (!trimmed || sending) return;

    setError(null);
    setInput('');
    const optimisticUserMsg: AIMessage = {
      id: `temp-${Date.now()}`,
      role: 'user',
      content: trimmed,
      model_used: null,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUserMsg]);
    setSending(true);

    try {
      const res = await sendBioPulseChat({
        message: trimmed,
        conversation_id: activeConvId,
      });
      setModelUsed(res.model_used);
      if (!res.ok) {
        setError(res.reply);
      }
      if (res.conversation_id) {
        setActiveConvId(res.conversation_id);
        const detail = await fetchConversationDetail(res.conversation_id);
        setMessages(detail.messages);
      } else if (res.ok) {
        setMessages((prev) => [
          ...prev,
          {
            id: `reply-${Date.now()}`,
            role: 'assistant',
            content: res.reply,
            model_used: res.model_used,
            created_at: new Date().toISOString(),
          },
        ]);
      }
      await loadConversations();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not reach BioPulse.');
    } finally {
      setSending(false);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    void sendText(input);
  }

  return (
    <div className="space-y-4 pb-animate-in">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs uppercase tracking-[0.16em] text-[var(--pb-text-muted)]">
            Contextual Cycle-Health Assistant
          </p>
          <h1 className="font-editorial text-3xl sm:text-4xl mt-0.5">BioPulse AI</h1>
        </div>
        <div className="flex items-center gap-2 text-xs">
          {cycleStatus?.has_period_data && (
            <span className="px-3 py-1 rounded-full bg-white/[0.04] border border-[var(--pb-border)] text-[var(--pb-text-secondary)]">
              Context: Day {cycleStatus.cycle_day} · {cycleStatus.phase_name}
            </span>
          )}
          <span className="px-3 py-1 rounded-full bg-[var(--pb-rose-soft)] border border-[var(--pb-border-hover)] text-[var(--pb-rose)]">
            {modelUsed}
          </span>
        </div>
      </div>

      <div className="grid lg:grid-cols-12 gap-4 min-h-[68vh]">
        {/* Conversation History Sidebar */}
        <aside className="pb-card p-4 lg:col-span-4 xl:col-span-3 flex flex-col gap-3 max-h-[68vh]">
          <button type="button" onClick={startNewChat} className="pb-btn-primary w-full text-xs py-2.5">
            <MessageSquarePlus size={14} /> New Conversation
          </button>

          <div className="text-[10px] uppercase tracking-wider text-[var(--pb-text-muted)] px-1 pt-1">
            Saved Chats ({conversations.length})
          </div>

          <div className="flex-1 overflow-y-auto space-y-1.5 pr-1">
            {conversations.length === 0 ? (
              <p className="text-xs text-[var(--pb-text-muted)] px-1 py-2">
                Your BioPulse conversations are saved here automatically.
              </p>
            ) : (
              conversations.map((c) => (
                <div
                  key={c.id}
                  className={`group flex items-center justify-between gap-1.5 rounded-xl px-3 py-2 text-xs transition-colors ${
                    activeConvId === c.id
                      ? 'bg-[var(--pb-rose-soft)] border border-[var(--pb-border-hover)] text-white'
                      : 'hover:bg-white/[0.04] text-[var(--pb-text-secondary)]'
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => void selectConversation(c.id)}
                    className="flex-1 text-left truncate cursor-pointer py-0.5"
                  >
                    {c.title}
                  </button>
                  <button
                    type="button"
                    aria-label="Delete conversation"
                    onClick={() => void handleDeleteConversation(c.id)}
                    className="opacity-60 hover:opacity-100 hover:text-[#f59cb2] p-1 cursor-pointer"
                  >
                    <Trash2 size={13} />
                  </button>
                </div>
              ))
            )}
          </div>
        </aside>

        {/* Chat Thread Workspace */}
        <section className="pb-card lg:col-span-8 xl:col-span-9 flex flex-col max-h-[68vh] overflow-hidden">
          <div ref={scrollRef} className="flex-1 overflow-y-auto p-5 space-y-4">
            {messages.length === 0 && !sending ? (
              <div className="h-full flex flex-col items-center justify-center text-center max-w-lg mx-auto py-8 space-y-5">
                <span className="p-3.5 rounded-2xl bg-[var(--pb-rose-soft)] border border-[var(--pb-border-hover)] text-[var(--pb-rose)]">
                  <Sparkles size={24} />
                </span>
                <div className="space-y-1.5">
                  <h2 className="font-editorial text-3xl">Ask BioPulse Anything</h2>
                  <p className="text-xs text-[var(--pb-text-secondary)] leading-relaxed">
                    BioPulse uses your estimated cycle phase and recent journal logs (server-side)
                    to provide warm, science-informed nutrition and cycle wellness information.
                  </p>
                </div>
                <div className="grid sm:grid-cols-2 gap-2 w-full">
                  {STARTER_PROMPTS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => void sendText(q)}
                      className="pb-card-subtle p-3 text-left text-xs text-[var(--pb-text-secondary)] hover:text-white hover:border-[var(--pb-border-hover)] transition-colors cursor-pointer"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  <div
                    className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm pb-animate-in ${
                      msg.role === 'user'
                        ? 'bg-gradient-to-br from-[var(--pb-rose)] to-[var(--pb-rose-deep)] text-white rounded-br-sm'
                        : 'bg-[var(--pb-surface-2)] border border-[var(--pb-border)] text-[var(--pb-text)] rounded-bl-sm'
                    }`}
                  >
                    {msg.role === 'assistant' ? (
                      <FormattedText text={msg.content} />
                    ) : (
                      <p className="leading-relaxed whitespace-pre-wrap">{msg.content}</p>
                    )}
                  </div>
                </div>
              ))
            )}

            {sending && (
              <div className="flex justify-start">
                <div className="bg-[var(--pb-surface-2)] border border-[var(--pb-border)] rounded-2xl rounded-bl-sm px-4 py-3 flex items-center gap-2">
                  <div className="pb-dot" />
                  <div className="pb-dot" />
                  <div className="pb-dot" />
                </div>
              </div>
            )}
          </div>

          {error && (
            <div className="mx-5 mb-2 rounded-xl px-3.5 py-2 text-xs bg-[rgba(217,98,128,0.12)] border border-[rgba(217,98,128,0.4)] text-[#f59cb2]">
              {error}
            </div>
          )}

          <form
            onSubmit={handleSubmit}
            className="p-4 border-t border-[var(--pb-border)] bg-black/15 flex items-center gap-2.5"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about hormones, symptoms, Indian foods, or your phase..."
              maxLength={1500}
              disabled={sending}
              className="pb-input flex-1 rounded-full py-2.5 px-4"
            />
            <button
              type="submit"
              disabled={sending || !input.trim()}
              aria-label="Send message"
              className="pb-btn-primary px-5 py-2.5"
            >
              <Send size={15} />
              <span className="hidden sm:inline">Send</span>
            </button>
          </form>
        </section>
      </div>

      <p className="text-[11px] text-[var(--pb-text-muted)]">
        BioPulse provides general cycle-health information only and does not replace professional
        medical advice, diagnosis, or treatment. Seek medical care for severe, sudden, or persistent
        symptoms.
      </p>
    </div>
  );
}
