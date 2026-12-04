/**
 * StadiumIQ — AI Copilot Panel
 * Operator-facing conversational AI backed by ARIA/Tournament Ops agent.
 * Supports quick-action prompts, streaming responses, and executive brief generation.
 */
import { useEffect, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Bot, Send, Sparkles, Loader2, User, FileText, Zap, AlertTriangle, BarChart3,
} from 'lucide-react';
import { useMutation } from '@tanstack/react-query';
import { formatDistanceToNow } from 'date-fns';
import { v4 as uuidv4 } from 'uuid';
import { api } from '../../api/client';
import { useStore, type CopilotMessage } from '../../store/useStore';
import toast from 'react-hot-toast';

const QUICK_PROMPTS = [
  { label: 'Executive Brief', icon: FileText, prompt: 'Generate an executive operational brief for the current match.' },
  { label: 'Crowd Status', icon: BarChart3, prompt: 'What is the current crowd situation? Are there any dangerous zones?' },
  { label: 'Emergency Summary', icon: AlertTriangle, prompt: 'Summarise all active incidents and recommended responses.' },
  { label: 'Energy Report', icon: Zap, prompt: 'Give me the current energy consumption and sustainability score.' },
];

function MessageBubble({ msg }: { msg: CopilotMessage }) {
  const isUser = msg.role === 'user';
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      className={`flex gap-2 ${isUser ? 'flex-row-reverse' : 'flex-row'}`}
    >
      {/* Avatar */}
      <div className={`
        w-7 h-7 rounded-full flex items-center justify-center shrink-0 mt-1
        ${isUser ? 'bg-blue-600' : 'bg-violet-700'}
      `}>
        {isUser
          ? <User size={14} className="text-white" aria-hidden="true" />
          : <Bot size={14} className="text-white" aria-hidden="true" />
        }
      </div>

      {/* Bubble */}
      <div className={`
        max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed
        ${isUser
          ? 'bg-blue-600 text-white rounded-tr-sm'
          : 'bg-white/8 text-slate-200 border border-white/10 rounded-tl-sm'
        }
      `}>
        {/* Render with basic markdown-like formatting */}
        <div className="whitespace-pre-wrap break-words">
          {msg.content.split('\n').map((line, i) => {
            if (line.startsWith('## ')) {
              return <p key={i} className="font-bold text-white mt-2 mb-1">{line.slice(3)}</p>;
            }
            if (line.startsWith('**') && line.endsWith('**')) {
              return <p key={i} className="font-semibold text-white">{line.slice(2, -2)}</p>;
            }
            if (line.startsWith('- ') || line.startsWith('• ')) {
              return <p key={i} className="ml-2">{line}</p>;
            }
            return <p key={i}>{line}</p>;
          })}
        </div>

        {/* Sources */}
        {msg.sources && msg.sources.length > 0 && (
          <div className="mt-2 pt-2 border-t border-white/10">
            <span className="text-[10px] text-slate-500">
              Sources: {msg.sources.join(', ')}
            </span>
          </div>
        )}

        <div className="mt-1">
          <span className="text-[10px] text-slate-500">
            {formatDistanceToNow(msg.timestamp, { addSuffix: true })}
          </span>
        </div>
      </div>
    </motion.div>
  );
}

function TypingIndicator() {
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      className="flex items-center gap-2 text-slate-400 text-xs"
    >
      <Bot size={14} className="text-violet-400" aria-hidden="true" />
      <span>AI Copilot is thinking</span>
      <div className="flex gap-1" aria-label="Loading">
        {[0, 1, 2].map(i => (
          <motion.div
            key={i}
            animate={{ y: [0, -4, 0] }}
            transition={{ duration: 0.6, delay: i * 0.15, repeat: Infinity }}
            className="w-1.5 h-1.5 rounded-full bg-violet-400"
          />
        ))}
      </div>
    </motion.div>
  );
}

export function AICopilot() {
  const {
    venueId, copilotMessages, addCopilotMessage,
    copilotSessionId, setCopilotSessionId, copilotLoading, setCopilotLoading,
  } = useStore();

  const [input, setInput] = useState('');
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  // Auto-scroll to bottom on new messages
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [copilotMessages, copilotLoading]);

  const sendMutation = useMutation({
    mutationFn: (message: string) =>
      api.sendChat({
        message,
        session_id: copilotSessionId ?? undefined,
        venue_id: venueId,
      }),
    onSuccess: (data) => {
      if (!copilotSessionId) setCopilotSessionId(data.session_id);
      addCopilotMessage({
        id: uuidv4(),
        role: 'assistant',
        content: data.reply,
        timestamp: new Date(),
        sources: data.sources,
      });
    },
    onError: (err: Error) => {
      toast.error(`Copilot error: ${err.message}`);
      addCopilotMessage({
        id: uuidv4(),
        role: 'assistant',
        content: 'I encountered an error processing your request. Please try again.',
        timestamp: new Date(),
      });
    },
    onSettled: () => setCopilotLoading(false),
  });

  const handleSend = (message: string) => {
    const trimmed = message.trim();
    if (!trimmed || copilotLoading) return;

    addCopilotMessage({
      id: uuidv4(),
      role: 'user',
      content: trimmed,
      timestamp: new Date(),
    });

    setInput('');
    setCopilotLoading(true);
    sendMutation.mutate(trimmed);
    inputRef.current?.focus();
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend(input);
    }
  };

  return (
    <div className="flex flex-col h-full gap-0">
      {/* Header */}
      <div className="flex items-center gap-2 pb-3 border-b border-white/10 shrink-0">
        <div className="w-7 h-7 rounded-full bg-violet-700 flex items-center justify-center">
          <Sparkles size={14} className="text-white" aria-hidden="true" />
        </div>
        <div>
          <div className="text-sm font-semibold text-white">AI Copilot</div>
          <div className="text-[10px] text-slate-500">Tournament Operations Agent</div>
        </div>
        <div className="ml-auto flex items-center gap-1">
          <div className="w-2 h-2 rounded-full bg-green-400 animate-pulse" aria-hidden="true" />
          <span className="text-[11px] text-green-400">Live</span>
        </div>
      </div>

      {/* Messages */}
      <div
        className="flex-1 overflow-y-auto flex flex-col gap-3 py-3"
        role="log"
        aria-label="AI Copilot conversation"
        aria-live="polite"
      >
        {copilotMessages.map(msg => (
          <MessageBubble key={msg.id} msg={msg} />
        ))}
        {copilotLoading && <TypingIndicator />}
        <div ref={bottomRef} />
      </div>

      {/* Quick prompts */}
      <div className="flex gap-1.5 flex-wrap pb-2 shrink-0">
        {QUICK_PROMPTS.map(qp => {
          const Icon = qp.icon;
          return (
            <button
              key={qp.label}
              onClick={() => handleSend(qp.prompt)}
              disabled={copilotLoading}
              className="flex items-center gap-1 text-[11px] bg-white/8 hover:bg-white/15 border border-white/10
                         text-slate-300 rounded-lg px-2 py-1 transition-colors disabled:opacity-40"
              aria-label={`Quick prompt: ${qp.label}`}
            >
              <Icon size={11} aria-hidden="true" />
              {qp.label}
            </button>
          );
        })}
      </div>

      {/* Input */}
      <div className="flex gap-2 items-end shrink-0 pt-2 border-t border-white/10">
        <textarea
          ref={inputRef}
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Ask ARIA anything about venue operations…"
          disabled={copilotLoading}
          rows={2}
          className="
            flex-1 resize-none rounded-xl bg-white/8 border border-white/15
            text-sm text-white placeholder-slate-500
            px-3 py-2 focus:outline-none focus:border-violet-500/60
            disabled:opacity-50 transition-colors
          "
          aria-label="Message input for AI Copilot"
        />
        <button
          onClick={() => handleSend(input)}
          disabled={copilotLoading || !input.trim()}
          className="
            w-9 h-9 rounded-xl bg-violet-600 hover:bg-violet-500
            flex items-center justify-center transition-colors
            disabled:opacity-40 disabled:cursor-not-allowed shrink-0
          "
          aria-label="Send message"
        >
          {copilotLoading
            ? <Loader2 size={15} className="text-white animate-spin" aria-hidden="true" />
            : <Send size={15} className="text-white" aria-hidden="true" />
          }
        </button>
      </div>
    </div>
  );
}
